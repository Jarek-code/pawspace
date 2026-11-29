#!/usr/bin/env bash
# Normaliza la traza de server_audit a JSON Lines para el SIEM.
#
#     ./devops/scripts/normalizar-auditoria.sh
#
# El plugin escribe CSV; el decodificador JSON nativo de Wazuh es más fiable que
# un decodificador propio, así que aquí se separan los campos y se deja un
# evento por línea. El punto de lectura de cada nodo se guarda en el volumen del
# SIEM, así que se puede correr en bucle sin duplicar eventos.

set -uo pipefail

RAIZ="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$RAIZ"

VOLUMEN="${VOLUMEN_SIEM:-pawspace_wazuh_app}"
IMG="mariadb:11.4"          # solo se usa por el shell y printf
NODOS="dn_a spider"

log() { printf '  %-24s %s\n' "$1" "$2"; }

TOTAL=0
for NODO in $NODOS; do
    VOL_AUDIT="pawspace_auditoria_$NODO"
    # El punto de lectura viaja en el propio volumen del SIEM: un archivo por nodo.
    ESTADO="/app/leido_$NODO.txt"
    LINEAS="$(docker run --rm -v "$VOL_AUDIT":/audit:ro -v "$VOLUMEN":/app "$IMG" sh -c "
        archivo=/audit/server_audit.log
        [ -f \"\$archivo\" ] || { echo LEIDAS=0; exit 0; }
        # El punto de lectura se guarda como «LEIDAS=<n>», no como un número
        # suelto: leerlo con cat daba un valor no numérico y el guion avisaba
        # «Illegal number» y no enviaba nada más.
        desde=\$(sed -n 's/^LEIDAS=//p' $ESTADO 2>/dev/null | tail -1)
        desde=\${desde:-0}
        total=\$(wc -l < \"\$archivo\")
        # Si el archivo rotó, se empieza de nuevo en lugar de saltar líneas.
        [ \"\$total\" -lt \"\$desde\" ] && desde=0
        tail -n +\$((desde + 1)) \"\$archivo\" \\
          | awk -F, 'NF >= 9 {
                objeto = \$9; gsub(/^'\"'\"'|'\"'\"'\$/, \"\", objeto);
                printf \"{\\\"origen\\\":\\\"server_audit\\\",\\\"nodo\\\":\\\"%s\\\",\\\"instante\\\":\\\"%s\\\",\\\"usuario\\\":\\\"%s\\\",\\\"host\\\":\\\"%s\\\",\\\"conexion\\\":%s,\\\"consulta\\\":%s,\\\"operacion\\\":\\\"%s\\\",\\\"base\\\":\\\"%s\\\",\\\"objeto\\\":\\\"%s\\\",\\\"codigo\\\":%s}\\n\", \\
                       \$2, \$1, \$3, \$4, \$5, \$6, \$7, \$8, objeto, \$10 }'
        # Se guarda el punto de lectura y además se imprime: el guion descarta
        # esa última línea y la usa para informar del total de líneas leídas.
        echo \"LEIDAS=\$total\" > $ESTADO
        echo \"LEIDAS=\$total\"
    " | tr -d '\r')"

    NUEVAS="$(printf '%s\n' "$LINEAS" | sed '$d' | sed '/^[[:space:]]*$/d')"
    CUENTA="$(printf '%s\n' "$LINEAS" | sed -n 's/^LEIDAS=//p' | tail -1)"

    if [ -n "$NUEVAS" ]; then
        printf '%s\n' "$NUEVAS" | docker run --rm -i -v "$VOLUMEN":/app "$IMG" \
            sh -c 'cat >> /app/auditoria.jsonl'
        ENVIADAS="$(printf '%s\n' "$NUEVAS" | wc -l)"
        TOTAL=$((TOTAL + ENVIADAS))
        log "$NODO" "$ENVIADAS eventos (leídas $CUENTA líneas)"
    else
        log "$NODO" "sin eventos nuevos ($CUENTA líneas leídas)"
    fi
done

log "total" "$TOTAL eventos al SIEM"
