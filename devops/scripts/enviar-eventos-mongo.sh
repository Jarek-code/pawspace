#!/usr/bin/env bash
# Lleva al SIEM los eventos de aplicación que ya están en MongoDB.
#
#     ./devops/scripts/enviar-eventos-mongo.sh
#
# Los eventos del registro llevan actor, acción, entidad y resultado; el SIEM los
# recibe como JSON y aplica reglas sobre ellos (por ejemplo, cinco accesos
# fallidos en cinco minutos). El último instante enviado se guarda en el volumen
# del SIEM, así que el script se puede correr en bucle sin duplicar.

set -uo pipefail

RAIZ="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$RAIZ"
[ -f .env ] && set -a && . ./.env && set +a

BD="${MONGO_BD:-pawspace_logs}"
VOLUMEN="pawspace_wazuh_app"
URI="mongodb://${MONGO_ROOT_USER:-root}:${MONGO_ROOT_PASSWORD:-rootpass}@127.0.0.1:27017/?authSource=admin"
IMG="mariadb:11.4"

# Instante del último envío, guardado en el volumen del SIEM.
ULTIMO="$(docker run --rm -v "$VOLUMEN":/app "$IMG" \
    sh -c 'cat /app/ultimo.txt 2>/dev/null || echo 1970-01-01T00:00:00Z' | tr -d '\r\n')"
AHORA="$(date -u +%Y-%m-%dT%H:%M:%SZ)"

EVENTOS="$(docker exec -e DESDE="$ULTIMO" -e BD="$BD" pawspace-mongo mongosh \
    "mongodb://${MONGO_ROOT_USER:-root}:${MONGO_ROOT_PASSWORD:-rootpass}@127.0.0.1:27017/$BD?authSource=admin" \
    --quiet --eval '
        const desde = new Date(process.env.DESDE);
        const db = db.getSiblingDB(process.env.BD);
        const docs = db.eventos
            .find({ ocurrido_en: { $gt: desde } })
            .sort({ ocurrido_en: 1 })
            .limit(500)
            .toArray();
        docs.forEach(d => print(JSON.stringify({
            integracion: "pawspace",
            ocurrido_en: d.ocurrido_en,
            accion: d.accion,
            categoria: d.categoria,
            resultado: d.resultado,
            actor: d.actor,
            entidad: d.entidad || null,
            sesion_id: d.sesion_id || null,
        })));
        print("TOTAL=" + docs.length);
    ' 2>/dev/null)"

TOTAL="$(printf '%s\n' "$EVENTOS" | sed -n 's/^TOTAL=//p' | tail -1)"
CUERPO="$(printf '%s\n' "$EVENTOS" | sed '/^TOTAL=/d' | sed '/^[[:space:]]*$/d')"

if [ "${TOTAL:-0}" = "0" ] || [ -z "$CUERPO" ]; then
    echo "  sin eventos nuevos desde $ULTIMO"
else
    printf '%s\n' "$CUERPO" | docker run --rm -i -v "$VOLUMEN":/app "$IMG" \
        sh -c 'cat >> /app/eventos.jsonl'
    echo "  $TOTAL eventos enviados al SIEM"
fi

docker run --rm -v "$VOLUMEN":/app "$IMG" sh -c "printf '%s' '$AHORA' > /app/ultimo.txt"
echo "  último instante enviado: $AHORA"
