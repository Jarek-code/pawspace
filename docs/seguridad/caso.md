# Caso transversal

El esquema de seguridad completo sobre las cuatro dimensiones de la unidad:
disponibilidad, durabilidad, recuperabilidad y trazabilidad. Los números que
aparecen aquí están medidos en este entorno, no estimados.

## Objetivos por fuente

| Fuente | Criticidad | RPO | RTO | Disponibilidad | Respaldo |
|---|---|---|---|---|---|
| MariaDB `pawspace` | Alta | 0 al perder una instancia · hasta la cota al perder el volumen | 15 min · 30 min | Réplica parcial y total con conmutación por GTID | Completo semanal, incremental diario, lógico diario, binlog archivado |
| OODB (adjuntos) | Alta | 24 h | 4 h | Proceso único con volumen propio | Volcado en cada ciclo |
| MongoDB `pawspace_logs` | Media | 24 h | 4 h | Nodo con autenticación | `mongodump` en cada ciclo |
| PostgreSQL `ayuda` | Baja | 24 h | 4 h | Nodo único | `pg_dump -Fc` en cada ciclo |
| Redis (mensajería) | Baja | No aplica | 5 min | Nodo único | Sin respaldo: estado efímero |

Solo el negocio exige RPO 0; el registro de logs y el contenido editorial admiten
perder el día. Esa clasificación es la que justifica dónde se gasta.

## Arquitectura

```
                    ┌── dn_a (maestro, semisíncrono) ── rep_a
   backend ── spider ┤
                    └── dn_b (fragmento impar) ──────── rep_b

   respaldos ── mariabackup + binlog + mongodump + pg_dump + volumen OODB
   monitoreo ── Prometheus + exporters + Grafana      (profile observabilidad)
   auditoría ── server_audit ─┐
   aplicación ─ eventos Mongo ┴─ Wazuh                (profile seguridad)
```

## Incidente de referencia

Pérdida del volumen de `dn_a` en horario laboral, con la aplicación escribiendo.

| Instante | Hecho | Evidencia |
|---|---|---|
| T+0 | Se pierde el volumen de `dn_a`; la aplicación empieza a fallar | Log del backend |
| T+2 min | `NodoCaido` y `ReplicaDetenida` en Prometheus | Alerta disparada (verificado: la de réplica se probó deteniendo el hilo SQL) |
| T+4 min | Se declara el incidente y se congelan las escrituras | Registro del incidente |
| T+6 min | Se verifica que `rep_a` está al día por GTID y se promueve | `promover-replica.sh`: **171 ms medidos** de `STOP SLAVE` a aceptar escrituras |
| T+8 min | Se redirige `DB_HOST` del backend a `rep_a` | Configuración del servicio |
| T+15 min | Validación: `mariadb-check` y conteos de tablas y fragmentos | Salida de la validación |
| T+40 min | `dn_a` se reconstruye desde el respaldo y el binlog y vuelve como réplica | `recuperar-a-instante.sh` y reposición por GTID |

RTO efectivo del servicio: unos 8 minutos; el nodo perdido tarda más, pero no
bloquea la operación. RPO efectivo: 0, porque la promoción no pierde transacciones
confirmadas (`Rpl_semi_sync_master_yes_tx` lo respalda).

Acción correctiva que sale del caso: automatizar la redirección de la aplicación
tras la promoción. La conmutación ya cuesta milisegundos; lo que domina el RTO es
la decisión humana.

## Catálogo de eventos auditables del proyecto

| Evento | Dónde queda |
|---|---|
| Acceso correcto y fallido | `eventos` de Mongo (`cuenta.acceder`, `cuenta.fallar`) y traza `CONNECT` |
| Cambio de privilegios | Traza `QUERY_DCL` |
| DDL en cualquier base | Traza `QUERY_DDL` |
| Cambio de estado de una cuenta | `eventos` (`cuenta.actualizar`) |
| Resolución de un reporte o apelación | `eventos` (`moderacion.resolver`) + columnas de atribución |
| Suspensión de una cuenta | `eventos` (`cuenta.suspender`) |
| Ajuste de parámetros de réplica, respaldo o auditoría | Traza y vigilancia de integridad de los `.cnf` |
| Lectura de la propia traza | Acceso al volumen `auditoria_*` vigilado por el SIEM |

## Registro de evidencia

| Control | Dónde está la prueba |
|---|---|
| Respaldo | `respaldos-pawspace/bitacora.csv` y `manifiestos/` con huellas |
| Restaurabilidad | `verificar-respaldo.sh`: prepara, arranca y valida (29 tablas, conteos y fragmentos) |
| Recuperación a un instante | `recuperar-a-instante.sh` y el acta del ensayo |
| Espejeo | `Rpl_semi_sync_master_status=ON`, `clients=2`, `yes_tx` |
| Réplica | `SHOW SLAVE STATUS`: `IO=Yes`, `SQL=Yes`, `Using_Gtid=Slave_Pos` |
| Monitoreo | Tablero aprovisionado y alerta disparada |
| Auditoría | `server_audit` con la prueba de `CREATE`/`DROP` (2 líneas) |
| Trazabilidad de la aplicación | Colecciones `eventos` y `sesiones` con catálogo cerrado |

## Límites asumidos

- La promoción es manual: no hay testigo ni monitor externo que la automatice.
- El SIEM todavía no analiza con decodificadores propios de `server_audit`; recibe
  las trazas pero la detección por regla está en curso.
- No hay cifrado en reposo de los respaldos ni encadenamiento de hashes en la traza.
- La migración del centro de ayuda está en el paso 2 de expandir–contraer: la
  lectura aún no se cortó en el backend.
