# Monitoreo

Observación continua de las métricas del SGBD para detectar desviaciones,
anticipar la saturación y sostener decisiones de capacidad. Se distingue de la
auditoría (`auditoria.md`), que registra acciones atribuidas, y del SIEM
(`siem.md`), que correlaciona eventos.

## Cuatro niveles

| Nivel | Qué se mide | Fuente |
|---|---|---|
| Sistema operativo | CPU, memoria, E/S | `node_exporter` |
| Instancia | Conexiones, buffer pool, espacio, consultas | `mysqld_exporter` por nodo |
| Carga | Digest de consultas, consultas lentas, esperas y bloqueos | `performance_schema` y slow log |
| Réplica | Estado de los hilos, retraso, GTID | `SHOW SLAVE STATUS` vía exportador |

`performance_schema` está activo en los cinco nodos y el registro lento corta en
0,5 s. El digest de consultas se consulta así:

```sql
SELECT LEFT(DIGEST_TEXT, 70) AS consulta, COUNT_STAR AS ejecuciones,
       ROUND(SUM_TIMER_WAIT / 1e9, 1) AS ms_total,
       ROUND(AVG_TIMER_WAIT / 1e9, 2) AS ms_promedio
  FROM performance_schema.events_statements_summary_by_digest
 ORDER BY SUM_TIMER_WAIT DESC LIMIT 10;
```

## Pila

```bash
docker compose --profile observabilidad up -d
# Prometheus http://127.0.0.1:9090  ·  Grafana http://127.0.0.1:3001
```

Servicios: `prometheus`, `grafana`, un `mysqld_exporter` por nodo (cada uno necesita
su DSN), `mongodb_exporter` y `node_exporter`. El perfil `observabilidad` mantiene
el arranque normal en sus once contenedores.

El tablero `devops/observabilidad/grafana/dashboards/pawspace.json` se aprovisiona
solo: nodos vivos, conexiones, consultas por segundo, lentas, bloqueos, retraso de
réplica, hilos de réplica y buffer pool.

## Línea base y umbrales

La línea base es la distribución de cada métrica en periodos comparables, y el
umbral se fija sobre un percentil, no sobre el promedio:

```sql
-- p95 de consultas lentas por nodo en los últimos 7 días de operación
SELECT nodo,
       PERCENTILE_CONT(0.95) WITHIN GROUP (ORDER BY lentas) OVER (PARTITION BY nodo) AS p95
  FROM metricas_diarias;
```

Mientras no haya histórico suficiente, los umbrales de
`devops/observabilidad/alertas.yml` son los que se justifican a mano:

| Alerta | Umbral | Por qué |
|---|---|---|
| `ReplicaDetenida` | hilo IO o SQL en 0 por 1 min | Los datos de ese nodo dejan de converger |
| `RetrasoReplica` | > 30 s por 5 min | El secundario no absorbe la carga |
| `ConexionesAltas` | 80 % de `max_connections` por 5 min | Se acerca el rechazo de conexiones |
| `ConsultasLentas` | > 20 en 10 min | Cambio de plan o consulta nueva sin índice |
| `BloqueosLargos` | > 5 esperas por 3 min | Transacción abierta reteniendo filas |
| `NodoCaido` | `up == 0` por 1 min | El exportador no puede leer la instancia |

Una alerta es accionable si dice qué nodo, qué umbral y qué revisar; y no debe
repetirse sin cambio de estado. Prometheus evalúa cada 15 s y mantiene el estado,
así que una condición sostenida genera una sola alerta activa.

## Qué no cubre

- El monitoreo dice cómo está el sistema, no quién hizo qué: eso es auditoría.
- No vigila el contenido ni la corrección del dato: para eso están los respaldos
  verificados y `mariadb-check`.
- `redis_exporter` queda pendiente hasta que el backend agregue Redis para la
  mensajería.
