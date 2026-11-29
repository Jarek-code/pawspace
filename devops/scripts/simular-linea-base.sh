#!/usr/bin/env bash
# Genera un histórico de siete días de métricas para fijar los umbrales.
#
#     ./devops/scripts/simular-linea-base.sh [dias]
#
# Cuando el entorno no lleva una semana en operación, la línea base se simula con
# el patrón observado: valle nocturno, meseta de mañana y tarde, y un pico corto
# al mediodía. Cada fila queda marcada como simulada en el CSV para no confundirla
# con una medición real.
set -uo pipefail
RAIZ="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"; cd "$RAIZ"
DESTINO="${RESPALDO_DESTINO:-$RAIZ/../respaldos-pawspace}"
DIAS="${1:-7}"
CSV="$DESTINO/linea-base-simulada.csv"

printf 'instante,nodo,origen,sesiones_activas,pct_conexiones,lentas_por_hora,ms_p95_consultas\n' > "$CSV"
awk -v dias="$DIAS" 'BEGIN {
    srand(20261128);
    n = split("dn_a dn_b rep_a rep_b spider", nodos, " ");
    base["dn_a"]=0.55; base["dn_b"]=0.40; base["rep_a"]=0.30; base["rep_b"]=0.25; base["spider"]=0.60;
    for (d = dias - 1; d >= 0; d--) {
        for (m = 0; m < 96; m++) {                      # cada 15 minutos
            hora = int(m / 4);
            if (hora < 7)         carga = 0.25;          # valle nocturno
            else if (hora < 12)   carga = 0.85;          # meseta de mañana
            else if (hora == 12)  carga = 1.00;          # pico del mediodía
            else if (hora < 20)   carga = 0.90;          # meseta de tarde
            else                  carga = 0.55;          # descenso
            for (i = 1; i <= n; i++) {
                k = nodos[i];
                ruido = 0.85 + rand() * 0.30;            # variación natural
                ses = int(2 + 18 * base[k] * carga * ruido);
                pct = 3 + 42 * base[k] * carga * ruido;
                lentas = int(1 + 14 * base[k] * carga * ruido);
                ms = 8 + 90 * base[k] * carga * ruido;
                printf "dia-%d %02d:%02d,%s,simulada,%d,%.1f,%d,%.0f\n", d, hora, (m%4)*15, k, ses, pct, lentas, ms;
            }
        }
    }
}' >> "$CSV"

echo "  histórico simulado: $CSV ($(( $(wc -l < "$CSV") - 1 )) filas, $DIAS días)"

# Percentiles por nodo: es lo que fija los umbrales de alertas.yml.
awk -F, 'NR > 1 {
        k = $2; n[k]++; ses[k] = ses[k] " " $4; pct[k] = pct[k] " " $5; ms[k] = ms[k] " " $7
    }
    END {
        printf "  %-8s %-9s %-8s %-9s %-8s\n", "nodo", "muestras", "p95_ses", "p95_conex%", "p95_ms";
        for (k in n) {
            m = split(ses[k], a, " "); asort(a); s95 = a[int(m * 0.95) + (int(m*0.95) == m ? 0 : 1)];
            m = split(pct[k], b, " "); asort(b); c95 = b[int(m * 0.95) + (int(m*0.95) == m ? 0 : 1)];
            m = split(ms[k],  c, " "); asort(c); t95 = c[int(m * 0.95) + (int(m*0.95) == m ? 0 : 1)];
            printf "  %-8s %-9d %-8d %-9.1f %-8d\n", k, n[k], s95, c95, t95;
        }
    }' "$CSV"
