#!/usr/bin/env bash
# Verifica que el ultimo respaldo fisico se puede restaurar: lo prepara, arranca
# una instancia desechable con esos datos y valida integridad y contenido.
# Es la condicion que la unidad llama "restaurabilidad demostrada".
#
#     ./devops/scripts/verificar-respaldo.sh

set -uo pipefail

RAIZ="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$RAIZ"
[ -f .env ] && set -a && . ./.env && set +a
[ -f .env.local ] && set -a && . ./.env.local && set +a

DESTINO="${RESPALDO_DESTINO:-$RAIZ/../respaldos-pawspace}"
FISICO="$DESTINO/fisico"
IMG="mariadb:11.4"
MARIABACKUP_IMG="pawspace-verificacion"
TMP="$DESTINO/verificacion/$(date +%Y%m%d-%H%M%S)"
PW="${DB_ROOT_PASSWORD:-rootpass}"

log() { printf '  %-26s %s\n' "$1" "$2"; }
fallo() { echo "  !! $1"; exit 1; }

BASE="$(ls -1d "$FISICO"/full_* 2>/dev/null | sort | tail -1)"
[ -n "$BASE" ] || fallo "no hay ningun respaldo completo en $FISICO"

mkdir -p "$TMP"
log "completo" "$(basename "$BASE")"
cp -a "$BASE" "$TMP/base"
# El completo se prepara antes de aplicar incrementales.
docker run --rm -v "$TMP":/verif "$IMG" mariabackup --prepare --target-dir=/verif/base \
    >/dev/null 2>&1 || fallo "no se pudo preparar el completo"

# Los incrementales se aplican en orden sobre el completo.
for inc in $(ls -1d "$FISICO"/inc_* 2>/dev/null | sort); do
    [ "$inc" -nt "$BASE" ] || continue
    log "incremental" "$(basename "$inc")"
    # Se copia junto al completo: mariabackup renombra archivos entre el
    # incremental y el destino, y entre sistemas de archivos eso falla.
    docker run --rm -v "$TMP":/verif "$IMG" rm -rf /verif/inc-tmp >/dev/null 2>&1
    cp -a "$inc" "$TMP/inc-tmp"
    docker run --rm -v "$TMP":/verif "$IMG" \
        mariabackup --prepare --target-dir=/verif/base \
        --incremental-dir=/verif/inc-tmp >/dev/null 2>&1 \
        || fallo "no se pudo preparar $(basename "$inc")"
    docker run --rm -v "$TMP":/verif "$IMG" rm -rf /verif/inc-tmp >/dev/null 2>&1
done


# Instancia desechable con los datos restaurados. No publica puerto al host.
docker rm -f "$MARIABACKUP_IMG" >/dev/null 2>&1
docker run -d --name "$MARIABACKUP_IMG" \
    -v "$TMP/base":/var/lib/mysql "$IMG" >/dev/null || fallo "no arranca la instancia de prueba"

printf '  %-26s ' "esperando la instancia"
for i in $(seq 1 60); do
    if docker exec "$MARIABACKUP_IMG" mariadb-admin -uroot -p"$PW" ping >/dev/null 2>&1; then
        echo "lista (${i}s)"; break
    fi
    sleep 1
    [ "$i" = 60 ] && { echo "sin respuesta"; docker logs --tail 5 "$MARIABACKUP_IMG"; fallo "la instancia no arranca"; }
done

q() { docker exec -i "$MARIABACKUP_IMG" mariadb -uroot -p"$PW" --batch --skip-column-names -e "$1" 2>/dev/null; }

echo
echo "### integridad"
docker exec "$MARIABACKUP_IMG" mariadb-check -uroot -p"$PW" --check --databases pawspace \
    > /tmp/check.log 2>&1 && log "mariadb-check" "sin errores" \
    || { tail -5 /tmp/check.log | sed 's/^/    /'; fallo "mariadb-check encontro errores"; }

echo "### contenido"
q "SELECT 'tablas', COUNT(*) FROM information_schema.tables WHERE table_schema='pawspace'
   UNION ALL SELECT 'mascotas', COUNT(*) FROM pawspace.MASCOTA
   UNION ALL SELECT 'publicaciones', COUNT(*) FROM pawspace.PUBLICACION
   UNION ALL SELECT 'comentarios', COUNT(*) FROM pawspace.COMENTARIO
   UNION ALL SELECT 'usuarios', COUNT(*) FROM pawspace.USUARIO;" | while read -r t v; do
    printf '  %-26s %s\n' "$t" "$v"
done

echo "### fragmentacion conservada"
q "SELECT 'ME_GUSTA_PUBLICACION', COUNT(*) FROM pawspace.ME_GUSTA_PUBLICACION
   UNION ALL SELECT 'HISTORIA_VISTA', COUNT(*) FROM pawspace.HISTORIA_VISTA
   UNION ALL SELECT 'NOTIFICACION', COUNT(*) FROM pawspace.NOTIFICACION;" | while read -r t v; do
    printf '  %-26s %s\n' "$t" "$v"
done

docker rm -f "$MARIABACKUP_IMG" >/dev/null 2>&1
# Los archivos preparados son de root: se borran desde un contenedor.
docker run --rm -v "$DESTINO/verificacion":/v "$IMG" rm -rf "/v/$(basename "$TMP")" >/dev/null 2>&1 \
    || rm -rf "$TMP" 2>/dev/null
echo
echo "  RESTAURABLE: el respaldo se preparo, arranco y paso la validacion."
