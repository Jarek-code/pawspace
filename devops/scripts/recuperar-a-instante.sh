#!/usr/bin/env bash
# Recupera un nodo a un instante anterior a un incidente: restaura el respaldo
# fisico y reaplica el registro binario hasta la cota.
#
#     ./devops/scripts/recuperar-a-instante.sh --cota "2026-11-27 14:36:59" --si
#     ./devops/scripts/recuperar-a-instante.sh --solo-comando --cota "..."   # imprime y no toca nada
#
# Destruye y reemplaza el contenido del volumen del nodo: exige --si.
# Requiere un respaldo hecho con respaldar.sh y los binlogs en la misma carpeta.

set -uo pipefail

RAIZ="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$RAIZ"
[ -f .env ] && set -a && . ./.env && set +a

DESTINO="${RESPALDO_DESTINO:-$RAIZ/../respaldos-pawspace}"
FISICO="$DESTINO/fisico"
BINLOG="$DESTINO/binlog"
IMG="mariadb:11.4"
NODO="dn_a"
SERVICIO="dn-a"
VOLUMEN="pawspace_dn_a_data"
COTA=""
POSICION=""
CONFIRMA=0
SOLO_COMANDO=0

while [ $# -gt 0 ]; do
    case "$1" in
        --cota) COTA="$2"; shift 2 ;;
        --posicion) POSICION="$2"; shift 2 ;;
        --si) CONFIRMA=1; shift ;;
        --solo-comando) SOLO_COMANDO=1; shift ;;
        *) echo "opcion desconocida: $1"; exit 2 ;;
    esac
done

log() { printf '  %-26s %s\n' "$1" "$2"; }
fallo() { echo "  !! $1"; exit 1; }

BASE="$(ls -1d "$FISICO"/full_* 2>/dev/null | sort | tail -1)"
[ -n "$BASE" ] || fallo "no hay respaldo completo en $FISICO"
[ -n "$COTA" ] || [ -n "$POSICION" ] || fallo "indica --cota o --posicion"

# Posicion del registro donde termino el respaldo aplicado. Es el punto desde el
# que se reaplica; sin ella el PITR arrancaria desde el principio de los tiempos.
INFO="$BASE/mariadb_backup_binlog_info"
[ -f "$INFO" ] || INFO="$BASE/xtrabackup_binlog_info"
ORIGEN="$(awk 'NR==1 {print $1}' "$INFO" 2>/dev/null)"
DESDE="$(awk 'NR==1 {print $2}' "$INFO" 2>/dev/null)"
[ -n "${POSICION:-}" ] && DESDE="$POSICION"
log "respaldo" "$(basename "$BASE")"
log "registro" "${ORIGEN:-?}:${DESDE:-?}"

ARCHIVOS="$(ls -1 "$BINLOG"/dn-a-bin.[0-9]* 2>/dev/null | sort | tr '\n' ' ')"
REPLAY="mariadb-binlog --start-position=${DESDE:-0}"
[ -n "$COTA" ] && REPLAY="$REPLAY --stop-datetime=\"$COTA\""
REPLAY="$REPLAY $(for a in $ARCHIVOS; do echo -n "/binlog/$(basename "$a") "; done) | mariadb -uroot -p\"\$DB_ROOT_PASSWORD\" pawspace"

if [ "$SOLO_COMANDO" = 1 ]; then
    echo
    echo "  Reaplicacion preparada:"
    echo "    docker run --rm -v \"$BINLOG\":/binlog:ro $IMG $REPLAY"
    exit 0
fi

[ "$CONFIRMA" = 1 ] || fallo "esto reemplaza el contenido de $VOLUMEN; repite con --si"

echo "### 1. detener el nodo"
docker compose stop "$SERVICIO" >/dev/null 2>&1
log "contenedor" "detenido"

echo "### 2. preparar el respaldo sobre una copia de trabajo"
docker run --rm -v "$FISICO":/fisico:ro -v "$VOLUMEN":/destino "$IMG" bash -c '
    set -e
    rm -rf /tmp/base && cp -a /fisico/'"$(basename "$BASE")"' /tmp/base
    for inc in /fisico/inc_*; do
        [ -d "$inc" ] || continue
        [ "$inc" -nt /fisico/'"$(basename "$BASE")"' ] || continue
        mariabackup --prepare --target-dir=/tmp/base --incremental-dir="$inc" >/dev/null
    done
    mariabackup --prepare --target-dir=/tmp/base >/dev/null
    find /destino -mindepth 1 -delete
    mariabackup --copy-back --target-dir=/tmp/base --datadir=/destino >/dev/null
    chown -R mysql:mysql /destino
' >/tmp/prepare.log 2>&1 || { tail -5 /tmp/prepare.log | sed 's/^/    /'; fallo "la restauracion fisica fallo"; }
log "datos" "copiados al volumen"

echo "### 3. arrancar el nodo"
docker compose start "$SERVICIO" >/dev/null 2>&1
for i in $(seq 1 60); do
    docker exec pawspace-dn-a mariadb-admin -uroot -p"${DB_ROOT_PASSWORD:-rootpass}" ping >/dev/null 2>&1 \
        && { log "nodo" "arriba (${i}s)"; break; }
    sleep 1
    [ "$i" = 60 ] && fallo "el nodo no arranca; revisa docker logs pawspace-dn-a"
done

echo "### 4. reaplicar el registro hasta la cota"
if [ -z "$ARCHIVOS" ]; then
    log "binlog" "no hay archivos archivados; se queda en el instante del respaldo"
else
    eval "docker run --rm -v \"$BINLOG\":/binlog:ro $IMG $REPLAY" > /tmp/replay.log 2>&1 \
        && log "reaplicacion" "hasta ${COTA:-posicion $DESDE}" \
        || { tail -5 /tmp/replay.log | sed 's/^/    /'; echo "  !! revisar la reaplicacion"; }
fi

echo "### 5. validar"
docker exec pawspace-dn-a mariadb-check -uroot -p"${DB_ROOT_PASSWORD:-rootpass}" \
    --check --databases pawspace >/tmp/check.log 2>&1 \
    && log "mariadb-check" "sin errores" \
    || { tail -5 /tmp/check.log | sed 's/^/    /'; echo "  !! la validacion encontro errores"; }
docker exec pawspace-dn-a mariadb -uroot -p"${DB_ROOT_PASSWORD:-rootpass}" --batch -e "
    SELECT COUNT(*) AS publicaciones FROM pawspace.PUBLICACION;" 2>/dev/null | tail -1

cat <<'FIN'

### 6. reconectar las replicas
  Las replicas quedaron por delante del maestro restaurado. Hay que reposicionarlas
  desde el respaldo, no desde su posicion actual:

    ./devops/scripts/construir-bd.sh            # si se puede rehacer
    -- o --
    STOP REPLICA; CHANGE MASTER TO ... MASTER_LOG_FILE='<archivo>', MASTER_LOG_POS=<pos>; START REPLICA;

  El RPO efectivo es la distancia entre la cota y el ultimo cambio confirmado que
  no alcanzo a entrar; el RTO es la suma de estos seis pasos. Anotalos.
FIN
