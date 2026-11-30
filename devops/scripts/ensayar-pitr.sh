#!/usr/bin/env bash
# Ensayo de recuperación a un instante (PITR) sin tocar el clúster: restaura el
# respaldo en una instancia desechable y reaplica el registro binario hasta la
# cota. Deja el conteo antes y después, que es la evidencia del ensayo.
#
#     ./devops/scripts/ensayar-pitr.sh --cota "2026-11-27 23:00:00"
#     ./devops/scripts/ensayar-pitr.sh                # cota = ahora - 30 min

set -uo pipefail

RAIZ="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$RAIZ"
[ -f .env ] && set -a && . ./.env && set +a
[ -f .env.local ] && set -a && . ./.env.local && set +a

DESTINO="${RESPALDO_DESTINO:-$RAIZ/../respaldos-pawspace}"
FISICO="$DESTINO/fisico"
BINLOG="$DESTINO/binlog"
IMG="mariadb:11.4"
NOMBRE="pawspace-pitr"
TMP="$DESTINO/ensayo/$(date +%Y%m%d-%H%M%S)"
PW="${DB_ROOT_PASSWORD:-rootpass}"
COTA=""
SIN_INC=0
RESPALDO=""
while [ $# -gt 0 ]; do
    case "$1" in
        --cota) COTA="$2"; shift 2 ;;
        # Con esta bandera se restaura solo el completo: asi se ve lo que aporta
        # el registro binario hasta la cota.
        --sin-incrementales) SIN_INC=1; shift ;;
        --respaldo) RESPALDO="$2"; shift 2 ;;
        *) echo "opcion desconocida: $1"; exit 2 ;;
    esac
done
[ -n "$COTA" ] || COTA="$(date -d '30 minutes ago' '+%Y-%m-%d %H:%M:%S')"

log() { printf '  %-30s %s\n' "$1" "$2"; }
fallo() { echo "  !! $1"; docker rm -f "$NOMBRE" >/dev/null 2>&1; exit 1; }

BASE="${RESPALDO:-$(ls -1d "$FISICO"/full_* 2>/dev/null | sort | tail -1)}"
[ -n "$BASE" ] || fallo "no hay respaldo completo"
mkdir -p "$TMP"
log "respaldo" "$(basename "$BASE")"
# El cliente mariadb-binlog del contenedor interpreta la cota en UTC: si se le
# pasa la hora local, el corte queda desplazado y no reaplica nada.
COTA_UTC="$(date -u -d "$COTA" '+%Y-%m-%d %H:%M:%S')"
log "cota" "$COTA (UTC $COTA_UTC)"

echo "### 1. preparar el respaldo en una copia de trabajo"
cp -a "$BASE" "$TMP/base"
# Primero se prepara el completo; los incrementales se aplican encima, en orden.
docker run --rm -v "$TMP":/t "$IMG" mariabackup --prepare --target-dir=/t/base >/dev/null 2>&1 \
    || fallo "no se pudo preparar el completo"
log "completo preparado" "$(basename "$BASE")"

# El incremental se copia junto al completo: mariabackup renombra archivos entre
# el incremental y el destino, y en sistemas de archivos distintos eso falla.
for inc in $(ls -1d "$FISICO"/inc_* 2>/dev/null | sort); do
    [ "$SIN_INC" = 1 ] && break
    [ "$inc" -nt "$BASE" ] || continue
    # Los archivos preparados quedan de root: la limpieza se hace en contenedor.
    docker run --rm -v "$TMP":/t "$IMG" rm -rf /t/tmp-inc >/dev/null 2>&1
    cp -a "$inc" "$TMP/tmp-inc"
    docker run --rm -v "$TMP":/t "$IMG" mariabackup --prepare --target-dir=/t/base \
        --incremental-dir=/t/tmp-inc >/dev/null 2>&1 || fallo "incremental $(basename "$inc")"
    rm -rf "$TMP/tmp-inc"
    log "incremental aplicado" "$(basename "$inc")"
done

INFO="$TMP/base/mariadb_backup_binlog_info"
[ -f "$INFO" ] || INFO="$TMP/base/xtrabackup_binlog_info"
ORIGEN="$(awk 'NR==1 {print $1}' "$INFO" 2>/dev/null)"
DESDE="$(awk 'NR==1 {print $2}' "$INFO" 2>/dev/null)"
log "posicion de partida" "${ORIGEN:-?}:${DESDE:-0}"

echo "### 2. arrancar la instancia de ensayo"
docker rm -f "$NOMBRE" >/dev/null 2>&1
# El registro que se reaplica es el del volumen del nodo: en un incidente logico
# (borrado sin WHERE) el volumen sigue ahi y trae el binlog activo, que los
# respaldos archivados todavia no incluyen.
docker run -d --name "$NOMBRE" -v "$TMP/base":/var/lib/mysql \
    -v "$BINLOG":/binlog:ro -v pawspace_dn_a_data:/vivo:ro "$IMG" >/dev/null \
    || fallo "no arranca la instancia"
printf '  %-30s ' "esperando"
for i in $(seq 1 60); do
    docker exec "$NOMBRE" mariadb-admin -uroot -p"$PW" ping >/dev/null 2>&1 && { echo "lista (${i}s)"; break; }
    sleep 1
    [ "$i" = 60 ] && fallo "la instancia no arranca"
done

q() { docker exec -i "$NOMBRE" mariadb -uroot -p"$PW" --batch --skip-column-names pawspace -e "$1" 2>/dev/null; }

echo "### 3. estado antes de reaplicar"
ANTES="$(q "SELECT COUNT(*) FROM PUBLICACION")"
log "publicaciones" "$ANTES"
log "ultimo cambio" "$(q "SELECT IFNULL(MAX(creado_en),'-') FROM PUBLICACION")"

echo "### 4. reaplicar el registro hasta la cota"
RUTA="/vivo"
docker exec "$NOMBRE" sh -c 'ls /vivo/dn-a-bin.[0-9]* >/dev/null 2>&1' || RUTA="/binlog"
# Sólo se reaplican los archivos desde el que anotó el respaldo: empezar en el
# primero de todos repetiría transacciones ya incluidas en el respaldo.
DESDE_ARCHIVO="$(printf '%s' "${ORIGEN:-}" | sed 's/.*\.//')"
ARCHIVOS="$(docker exec "$NOMBRE" sh -c "ls -1 $RUTA/dn-a-bin.[0-9]* 2>/dev/null | grep -v '[.]idx$' | awk -F. -v d=${DESDE_ARCHIVO:-0} '\$NF+0 >= d+0' | sort | tr '\\n' ' '")"
if [ -z "$ARCHIVOS" ]; then
    log "registro" "sin archivos archivados; nada que reaplicar"
else
    docker exec "$NOMBRE" sh -c "
        mariadb-binlog --start-position=${DESDE:-0} --stop-datetime='$COTA_UTC' $ARCHIVOS \
        | mariadb --binary-mode -uroot -p'$PW' pawspace" 2>&1 | tail -2
    log "reaplicacion" "hasta $COTA"
fi

echo "### 5. validar"
DESPUES="$(q "SELECT COUNT(*) FROM PUBLICACION")"
log "publicaciones despues" "$DESPUES"
log "diferencia" "$((DESPUES - ANTES)) filas"
docker exec "$NOMBRE" mariadb-check -uroot -p"$PW" --check --databases pawspace \
    >/dev/null 2>&1 && log "mariadb-check" "sin errores" || echo "  !! la validacion encontro errores"

echo "### 6. limpiar"
docker rm -f "$NOMBRE" >/dev/null 2>&1
docker run --rm -v "$DESTINO/ensayo":/e "$IMG" rm -rf "/e/$(basename "$TMP")" >/dev/null 2>&1 || rm -rf "$TMP"
log "instancia de ensayo" "retirada"

echo
echo "  Ensayo cerrado: la cota, la secuencia y la diferencia de filas son la"
echo "  evidencia de la práctica de recuperación."
