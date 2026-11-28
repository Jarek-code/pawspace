#!/usr/bin/env bash
# Respaldo de PawSpace: fisico, logico, binarios de replicacion, Mongo y OODB.
#
#     ./devops/scripts/respaldar.sh              # incremental (o completo si toca)
#     ./devops/scripts/respaldar.sh --completo   # fuerza el fisico completo
#
# Politica: completo el domingo, incremental los demas dias, logico siempre y
# binlogs archivados para poder recuperar a un instante. Regla 3-2-1: el destino
# local y, si RESPALDO_SECUNDARIO esta definido, una segunda copia en otro medio.
#
# Los respaldos viven fuera del repositorio y de los volumenes de datos.

set -uo pipefail

RAIZ="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$RAIZ"
[ -f .env ] && set -a && . ./.env && set +a
[ -f .env.local ] && set -a && . ./.env.local && set +a

DESTINO="${RESPALDO_DESTINO:-$RAIZ/../respaldos-pawspace}"
SECUNDARIO="${RESPALDO_SECUNDARIO:-}"
RETENCION_DIAS="${RESPALDO_RETENCION_DIAS:-14}"
RETENCION_SEMANAS="${RESPALDO_RETENCION_SEMANAS:-8}"
IMG="mariadb:11.4"
RED="pawspace-red-bd"
NODO="pawspace-dn-a"
FISICO="$DESTINO/fisico"
HOY="$(date +%F)"
DIA="$(date +%u)"          # 7 = domingo
MARCA="$(date +%Y%m%d-%H%M%S)"
INICIO="$(date +%s)"
BITACORA="$DESTINO/bitacora.csv"

COMPLETO=0
[ "${1:-}" = "--completo" ] && COMPLETO=1
[ "$DIA" = "7" ] && COMPLETO=1

mkdir -p "$FISICO" "$DESTINO/logico" "$DESTINO/binlog" "$DESTINO/mongo" \
         "$DESTINO/oodb" "$DESTINO/postgres" "$DESTINO/manifiestos"

log()  { printf '  %-28s %s\n' "$1" "$2"; }
fallo() { echo "  !! $1"; exit 1; }

# Cliente MariaDB con la cuenta de respaldo, desde la red de datos: la cuenta
# solo acepta conexiones desde ahi, no desde el socket local.
mdb() {
    docker run --rm --network "$RED" "$IMG" mariadb -h "$NODO" \
        -u respaldo -p"$DB_RESPALDO_PASSWORD" --batch --skip-column-names \
        -e "$1" 2>/dev/null
}

echo "### respaldo $HOY  ($([ "$COMPLETO" = 1 ] && echo completo || echo incremental))"

# 1. Frontera limpia en el registro binario: lo que venga despues es recuperable
#    a partir del logico.
mdb "FLUSH BINARY LOGS;" >/dev/null || fallo "no se pudo cerrar el registro binario"
log "frontera de binlog" "cerrada"

# 2. Fisico con mariabackup. Se ejecuta en un contenedor con la carpeta montada,
#    para que el respaldo quede en el host y no dentro del volumen de datos.
ULTRAMO="$(ls -1d "$FISICO"/full_* "$FISICO"/inc_* 2>/dev/null | sort | tail -1)"
BASE="$(ls -1d "$FISICO"/full_* 2>/dev/null | sort | tail -1)"
if [ "$COMPLETO" = 1 ] || [ -z "$BASE" ]; then
    TIPO="full"
    ARGS=""
else
    TIPO="inc"
    ARGS="--incremental-basedir=/respaldos/fisico/$(basename "$ULTRAMO")"
fi
DESTINO_FISICO="$FISICO/${TIPO}_$MARCA"

# mariabackup trabaja sobre los archivos del directorio de datos: se ejecuta
# dentro del nodo, que es el unico que los ve, y escribe en /respaldos.
INCR=""
[ "$TIPO" = "inc" ] && INCR="--incremental-basedir=/respaldos/fisico/$(basename "$BASE")"
docker exec "$NODO" mariabackup --backup \
    --target-dir="/respaldos/fisico/${TIPO}_$MARCA" $INCR \
    --user=respaldo --password="$DB_RESPALDO_PASSWORD" >/tmp/mariabackup.log 2>&1 \
    || { sed 's/^/    /' /tmp/mariabackup.log | tail -5; fallo "mariabackup fallo"; }
# Los archivos los escribe root dentro del nodo: se devuelven al usuario del host
# para poder revisarlos y restaurarlos sin sudo.
docker exec "$NODO" chown -R "$(id -u):$(id -g)" "/respaldos/fisico/${TIPO}_$MARCA"
log "fisico ($TIPO)" "$(du -sh "$DESTINO_FISICO" | cut -f1)"

# 3. Logico: instantanea transaccional con rutinas, disparadores y eventos.
docker run --rm --network "$RED" "$IMG" mariadb-dump -h "$NODO" \
    -u respaldo -p"$DB_RESPALDO_PASSWORD" --single-transaction --routines \
    --triggers --events --databases pawspace 2>/dev/null \
    | gzip > "$DESTINO/logico/pawspace_$MARCA.sql.gz" \
    || fallo "mariadb-dump fallo"
log "logico" "$(du -sh "$DESTINO/logico/pawspace_$MARCA.sql.gz" | cut -f1)"

# 4. Registros binarios cerrados: son la cadena que permite recuperar a un
#    instante. El activo se copia en el ciclo siguiente.
for archivo in $(mdb "SHOW BINARY LOGS;" | awk '{print $1}' | grep -E '\.[0-9]+$'); do
    docker cp "$NODO:/var/lib/mysql/$archivo" "$DESTINO/binlog/$archivo" 2>/dev/null \
        && log "binlog" "$archivo"
done
mdb "SHOW BINARY LOGS;" > "$DESTINO/binlog/indice_$MARCA.txt"

# 5. Registro de accesos de Mongo. Es un almacen derivado, pero su perdida
#    quita la auditoria.
URI="mongodb://${MONGO_ROOT_USER:-root}:${MONGO_ROOT_PASSWORD:-rootpass}@127.0.0.1:27017/?authSource=admin"
# --oplog solo existe en replica sets; esta instancia es un nodo suelto.
docker exec -e URI="$URI" pawspace-mongo sh -c \
    'mongodump --uri="$URI" --gzip --archive' \
    > "$DESTINO/mongo/logs_$MARCA.archive.gz" 2>/dev/null \
    && log "mongo" "$(du -sh "$DESTINO/mongo/logs_$MARCA.archive.gz" | cut -f1)" \
    || log "mongo" "omitido (sin credenciales o sin servicio)"

# 6. Base de objetos: los archivos anclados a publicaciones e historias.
docker run --rm -v pawspace_oodb_data:/datos:ro "$IMG" \
    tar -czf - -C /datos . 2>/dev/null > "$DESTINO/oodb/oodb_$MARCA.tar.gz" \
    && log "oodb" "$(du -sh "$DESTINO/oodb/oodb_$MARCA.tar.gz" | cut -f1)" \
    || log "oodb" "omitido"

# 6b. Centro de ayuda y documentos legales, en PostgreSQL.
docker exec pawspace-postgres pg_dump -U "${PG_USER:-pawspace}" -d "${PG_BD:-ayuda}" -Fc \
    > "$DESTINO/postgres/ayuda_$MARCA.dump" 2>/dev/null \
    && log "postgres (ayuda)" "$(du -sh "$DESTINO/postgres/ayuda_$MARCA.dump" | cut -f1)" \
    || log "postgres (ayuda)" "omitido"

# 7. Manifiesto con tamano y huella de cada pieza.
MANIFIESTO="$DESTINO/manifiestos/manifiesto_$MARCA.csv"
echo "archivo,bytes,sha256" > "$MANIFIESTO"
for pieza in "$DESTINO_FISICO" "$DESTINO/logico/pawspace_$MARCA.sql.gz" \
             "$DESTINO/mongo/logs_$MARCA.archive.gz" "$DESTINO/oodb/oodb_$MARCA.tar.gz" \
             "$DESTINO/postgres/ayuda_$MARCA.dump"; do
    [ -e "$pieza" ] || continue
    if [ -d "$pieza" ]; then
        find "$pieza" -type f -exec sha256sum {} + >> "$MANIFIESTO.sha"
        printf '%s,%s,%s\n' "$(basename "$pieza")" "$(du -sb "$pieza" | cut -f1)" "ver .sha" >> "$MANIFIESTO"
    else
        printf '%s,%s,%s\n' "$(basename "$pieza")" "$(stat -c %s "$pieza")" \
            "$(sha256sum "$pieza" | cut -d' ' -f1)" >> "$MANIFIESTO"
    fi
done

# 8. Segunda copia (3-2-1). Si el destino secundario no esta montado, se avisa y
#    se sigue: mejor un respaldo local que ninguno.
if [ -n "$SECUNDARIO" ]; then
    mkdir -p "$SECUNDARIO"
    if rsync -a --delete "$DESTINO/" "$SECUNDARIO/" 2>/dev/null; then
        log "copia secundaria" "$SECUNDARIO"
    else
        log "copia secundaria" "FALLO: revisar $SECUNDARIO"
    fi
else
    log "copia secundaria" "sin definir (RESPALDO_SECUNDARIO)"
fi

# 9. Retencion: diaria por dias, y el completo de los domingos por semanas.
find "$FISICO" -maxdepth 1 -name 'inc_*' -mtime +"$RETENCION_DIAS" -exec rm -rf {} + 2>/dev/null
find "$FISICO" -maxdepth 1 -name 'full_*' -mtime +$((RETENCION_SEMANAS * 7)) -exec rm -rf {} + 2>/dev/null
find "$DESTINO/logico" "$DESTINO/binlog" "$DESTINO/mongo" "$DESTINO/oodb" \
     -type f -mtime +"$RETENCION_DIAS" -delete 2>/dev/null

DURACION=$(( $(date +%s) - INICIO ))
TAMANO="$(du -sh "$DESTINO" 2>/dev/null | cut -f1)"
[ -f "$BITACORA" ] || echo "fecha,tipo,duracion_s,tamano_destino,estado" > "$BITACORA"
printf '%s,%s,%s,%s,ok\n' "$(date -Iseconds)" "$TIPO" "$DURACION" "$TAMANO" >> "$BITACORA"

echo
log "duracion" "${DURACION}s"
log "tamano del destino" "$TAMANO"
log "manifiesto" "$MANIFIESTO"
log "bitacora" "$BITACORA"
echo
echo "  Para comprobar que este respaldo se puede restaurar:"
echo "    ./devops/scripts/verificar-respaldo.sh"
