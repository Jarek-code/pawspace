#!/usr/bin/env bash
# Línea base de métricas: toma una muestra de los cinco nodos y guarda p50/p95.
#
#     ./devops/scripts/linea-base.sh              # una muestra y percentiles
#     ./devops/scripts/linea-base.sh --bucle 300  # una muestra cada 5 minutos
#
# El histórico vive en $RESPALDO_DESTINO/linea-base.csv y es de donde salen los
# umbrales de devops/observabilidad/alertas.yml.

set -uo pipefail
RAIZ="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$RAIZ"
[ -f .env ] && set -a && . ./.env && set +a
[ -f .env.local ] && set -a && . ./.env.local && set +a

DESTINO="${RESPALDO_DESTINO:-$RAIZ/../respaldos-pawspace}"
CSV="$DESTINO/linea-base.csv"
PW="${DB_ROOT_PASSWORD:-rootpass}"
BUCLE=0

case "${1:-}" in
    --bucle) BUCLE="${2:-300}" ;;
esac

muestra() {
    for nodo in dn_a dn_b rep_a rep_b spider; do
        docker exec "pawspace-${nodo//_/-}" mariadb -uroot -p"$PW" --batch --skip-column-names -e "
            SELECT '$nodo' AS nodo,
                   COUNT(*) AS sesiones,
                   ROUND(MAX(CASE WHEN VARIABLE_NAME = 'THREADS_CONNECTED'
                                  THEN VARIABLE_VALUE END) / @@max_connections * 100, 2) AS pct,
                   MAX(CASE WHEN VARIABLE_NAME = 'SLOW_QUERIES'
                            THEN VARIABLE_VALUE END) AS lentas,
                   (SELECT IFNULL(ROUND(SUM(SUM_TIMER_WAIT)/1e9, 2), 0)
                      FROM performance_schema.events_statements_summary_by_digest
                     WHERE SCHEMA_NAME = 'pawspace') AS ms
              FROM information_schema.processlist, information_schema.global_status
             WHERE VARIABLE_NAME IN ('THREADS_CONNECTED', 'SLOW_QUERIES')
               AND command <> 'Sleep';" 2>/dev/null
    done
}

registrar() {
    [ -f "$CSV" ] || echo "instante,nodo,sesiones_activas,pct_conexiones,lentas_totales,ms_consultas" > "$CSV"
    local ahora; ahora="$(date -Iseconds)"
    muestra | while IFS=$'\t' read -r nodo sesiones pct lentas ms; do
        [ -n "${nodo:-}" ] || continue
        printf '%s,%s,%s,%s,%s,%s\n' "$ahora" "$nodo" "$sesiones" "$pct" "$lentas" "$ms" >> "$CSV"
    done
    printf '  %-24s %s\n' "muestra registrada" "$CSV ($(($(wc -l < "$CSV") - 1)) filas)"
}

while :; do
    registrar
    [ "$BUCLE" = 0 ] && break
    sleep "$BUCLE"
done

# Percentiles sobre el histórico disponible, calculados con los datos del CSV.
if [ -s "$CSV" ]; then
    awk -F, 'NR>1 { n[$2]++; s[$2]+=$3; if ($3>ms[$2]) ms[$2]=$3;
                    p[$2]=p[$2]" "$4 }
             END { printf "  %-8s %-8s %-9s %-9s\n", "nodo", "muestras", "p50_ses", "max_conex%";
                   for (k in n) {
                       c=split(p[k], v, " "); asort(v);
                       printf "  %-8s %-8d %-9.1f %-9s\n", k, n[k], v[int((c+1)/2)], ms[k];
                   } }' "$CSV" 2>/dev/null \
    || echo "  (para percentiles exactos: PERCENTILE_CONT sobre el histórico en MariaDB)"
fi

echo "  histórico: $CSV"
echo "  con 7 días de muestras, los umbrales de alertas.yml se fijan con el p95 de cada nodo."
