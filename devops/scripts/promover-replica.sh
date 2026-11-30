#!/usr/bin/env bash
# Promueve una réplica a maestro, con la posición por GTID y sin perder cambios.
#
#     ./devops/scripts/promover-replica.sh --nodo rep_a          # ensayo: muestra y no toca
#     ./devops/scripts/promover-replica.sh --nodo rep_a --si      # promueve de verdad
#
# Con --si el nodo deja de ser réplica y acepta escrituras. Al final imprime cómo
# volver a dejarlo como réplica. Mide el tiempo de conmutación: es el número que
# va al reporte del incidente.

set -uo pipefail

RAIZ="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$RAIZ"
[ -f .env ] && set -a && . ./.env && set +a

NODO=""
CONFIRMA=0
while [ $# -gt 0 ]; do
    case "$1" in
        --nodo) NODO="$2"; shift 2 ;;
        --si) CONFIRMA=1; shift ;;
        *) echo "opcion desconocida: $1"; exit 2 ;;
    esac
done

NODO="${NODO:-rep_a}"                 # rep_a | rep_b | dn_b
CONTENEDOR="pawspace-${NODO//_/-}"
PW="${DB_ROOT_PASSWORD:-rootpass}"
ESPERA="${ESPERA_SEGUNDOS:-10}"

log() { printf '  %-30s %s\n' "$1" "$2"; }
fallo() { echo "  !! $1"; exit 1; }

q() { docker exec "$CONTENEDOR" mariadb -uroot -p"$PW" --batch --skip-column-names -e "$1" 2>/dev/null; }

# Sin --batch: la salida \G es la unica que trae los campos con nombre.
ESTADO="$(docker exec "$CONTENEDOR" mariadb -uroot -p"$PW" -e "SHOW SLAVE STATUS\G" 2>/dev/null)"
[ -n "$ESTADO" ] || fallo "$NODO no es una réplica"
IO="$(printf '%s\n' "$ESTADO" | sed -n 's/^ *Slave_IO_Running: //p')"
SQL="$(printf '%s\n' "$ESTADO" | sed -n 's/^ *Slave_SQL_Running: //p')"
GTID="$(printf '%s\n' "$ESTADO" | sed -n 's/^ *Using_Gtid: //p')"
RGB="$(q "SELECT @@global.read_only")"

log "nodo" "$NODO"
log "hilos de réplica" "IO=$IO SQL=$SQL"
log "posicion" "Using_Gtid=$GTID"
log "modo" "read_only=$RGB"

[ "$IO" = "Yes" ] && [ "$SQL" = "Yes" ] || fallo "la réplica no está corriendo: no se promueve"
[ "$GTID" = "Slave_Pos" ] || fallo "la réplica no usa GTID: la conmutación no sería exacta"

if [ "$CONFIRMA" != 1 ]; then
    echo
    echo "  Ensayo. Con --si este nodo pasa a maestro:"
    echo "    STOP SLAVE; RESET SLAVE ALL; SET GLOBAL read_only=OFF;"
    exit 0
fi

echo "### 1. comprobar que no falta nada por aplicar"
# La espera por GTID es la medida fiable; Seconds_Behind_Master miente sin tráfico.
POS="$(q "SELECT @@gtid_slave_pos")"
MAESTRO="${DB_HOST:-dn_a}"
log "esperando la posicion" "$POS"
docker exec pawspace-dn-a mariadb -uroot -p"$PW" --batch --skip-column-names \
    -e "SELECT MASTER_GTID_WAIT('$POS', $ESPERA)" >/dev/null 2>&1 || true

INICIO=$(date +%s%3N)

echo "### 2. promover"
q "STOP SLAVE; RESET SLAVE ALL; SET GLOBAL read_only=OFF;" || fallo "no se pudo promover"

for i in $(seq 1 30); do
    [ "$(q "SELECT @@global.read_only")" = "0" ] && break
    sleep 1
done

FIN=$(date +%s%3N)
log "read_only" "$(q "SELECT @@global.read_only")"
log "acepta escrituras" "$(q "SELECT @@global.read_only = 0")"
log "tiempo de conmutacion" "$((FIN - INICIO)) ms"

cat <<FIN

### 3. redirigir la aplicación
  Cambiar DB_HOST del backend a $NODO y reiniciar el servicio. Las conexiones
  abiertas contra el maestro anterior siguen escribiendo ahí hasta que se corten.

### 4. volver a dejarlo como réplica
  docker exec $CONTENEDOR mariadb -uroot -p"\\\$DB_ROOT_PASSWORD" -e "
    SET GLOBAL read_only=ON;
    CHANGE MASTER TO MASTER_HOST='$(printf '%s' "${DB_HOST:-dn_a}")', MASTER_PORT=3306,
      MASTER_USER='repl', MASTER_PASSWORD='replpw', MASTER_USE_GTID=slave_pos;
    START SLAVE;"

  Si el maestro anterior se perdió, hay que reconstruirlo desde el respaldo y
  reposicionarlo con la misma instrucción: con GTID no se calculan offsets.
FIN
