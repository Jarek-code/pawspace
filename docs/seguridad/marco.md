# Marco de seguridad

Esquema de seguridad del sistema: qué fuentes existen, qué se puede perder y en
cuánto tiempo hay que volver, con el control y el responsable de cada amenaza.
Un control sin evidencia es una intención: la columna de evidencia dice dónde
está la prueba.

## Inventario de fuentes

| Fuente | Qué guarda | Criticidad | RPO | RTO | Respaldo | Disponibilidad |
|---|---|---|---|---|---|---|
| MariaDB `pawspace` (5 nodos) | Cuentas, contenido, mensajería, moderación, ayuda | Alta | 0 al perder una instancia; 24 h al perder el sitio | 15 min / 2 h | Completo semanal, incremental diario, lógico diario, binlog archivado | Réplica parcial y total, promoción manual |
| OODB (Rust) | Imágenes y vídeos anclados | Alta: no se reconstruye desde MariaDB | 24 h | 4 h | Volcado del volumen en cada respaldo | Volumen propio, un solo proceso |
| MongoDB `pawspace_logs` | Eventos y sesiones (auditoría derivada) | Media: su pérdida quita trazabilidad | 24 h | 4 h | `mongodump` en cada respaldo | Nodo suelto con autenticación |
| PostgreSQL (centro de ayuda) | Artículos y documentos legales | Baja: contenido editorial | 24 h | 4 h | `pg_dump -Fc` | Un nodo |
| Redis (mensajería) | Estado efímero: presencia, contadores, colas de envío | Baja | No aplica: se reconstruye del origen | 5 min | Sin respaldo, por decisión | Un nodo |

RPO = cuánto dato se acepta perder. RTO = cuánto tiempo se acepta estar caído.
El registro de logs admite RPO mayor que el negocio: es derivado y su fallo no
detiene la aplicación.

## Catálogo de amenazas y controles

| Amenaza | Vector típico | Control | Evidencia | Responsable |
|---|---|---|---|---|
| Error humano | `DELETE` sin `WHERE`, migración mal aplicada | Respaldo verificado + recuperación a un instante | `respaldar.sh` en bitácora, `verificar-respaldo.sh`, runbook de recuperación | BD |
| Falla de hardware | Disco o nodo perdido | Réplica con promoción + respaldo físico | `SHOW SLAVE STATUS`, `promover-replica.sh`, acta del ensayo | BD/DevOps |
| Corrupción lógica | Página dañada, índice inconsistente | Respaldos y `mariadb-check` tras restaurar | Salida de `mariadb-check` en `verificar-respaldo.sh` | BD |
| Acceso no autorizado | Credenciales filtradas, privilegios excesivos | Roles por función, redes separadas, autenticación en las tres fuentes | `SHOW GRANTS`, `crear-usuarios.sh`, `mongodump` rechazado sin credenciales | BD |
| Ransomware | Cifrado masivo de datos y copias | Segunda copia en otro medio, retención por semanas | `RESPALDO_SECUNDARIO` y manifiesto con huellas | DevOps |
| Indisponibilidad prolongada | Fallo no detectado, saturación | Monitoreo con umbrales y alertas; healthchecks | Tablero y alerta disparada | DevOps |
| Deriva de configuración | Cambio de parámetros sin control | Auditoría de DDL, DCL y de la propia configuración | Traza de `server_audit` en el SIEM | BD |

## Principios aplicados

- **Menor privilegio.** Cada cuenta puede lo que su función exige:
  `rol_lectura`, `rol_escritura`, `rol_operacion`, `rol_respaldo`, `rol_auditor`
  y `rol_administracion`. La cuenta de la aplicación no tiene DDL; la de respaldo
  no tiene escritura.
- **Separación de funciones.** Quien administra el esquema no es quien opera ni
  quien audita: `dbadmin`, `operador` y `auditor` son cuentas distintas, y la
  traza la lee `auditor`, no `dbadmin`.
- **Aislamiento por red.** La aplicación entra por la red `pawspace-net` y la
  operación por `red_bd`; cada cuenta solo acepta conexiones desde su red.
- **Defensa en profundidad.** Contraseñas fuera del repositorio (`.env`), motor
  con autenticación, registro de auditoría en el motor y en la aplicación, y
  trazas centralizadas.
- **Privacidad por diseño.** El registro guarda hash de correo y de dirección, no
  el valor; las trazas del motor no incluyen SELECT, así que no copian contenido.

## Condiciones de validez

El marco solo es operativo si se cumplen estas tres condiciones:

1. El inventario anterior se actualiza cuando entra una fuente nueva (por
   ejemplo Redis o PostgreSQL).
2. Cada control tiene un responsable y una evidencia con fecha.
3. Las pruebas de restauración se ejecutan y se registran; sin ensayo, el
   respaldo es una suposición.

Evidencias que se revisan en cada ciclo: `respaldos-pawspace/bitacora.csv`,
`respaldos-pawspace/manifiestos/`, la salida de `verificar-respaldo.sh`, la traza
de `server_audit` y las alertas del SIEM.

## Limitaciones asumidas

- La segunda copia depende de que el medio secundario esté montado; si no lo
  está, el ciclo queda con una sola copia y se anota en la bitácora.
- La promoción de réplica es manual: el RTO medido incluye el tiempo de decisión.
- Redis no se respalda a propósito: si se pierde, se reconstruye del origen y se
  pierde como mucho el estado en vuelo de la mensajería.
- El cifrado en reposo de los respaldos queda fuera del alcance por ahora: exige
  gestión de llaves separada.
