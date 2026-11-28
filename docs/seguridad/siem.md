# SIEM

Correlación y retención centralizada de los eventos de seguridad. El motor de
reglas es Wazuh; las fuentes son las dos capas de auditoría que ya existen.

## Pipeline

```
server_audit (dn_a)      --\
server_audit (spider)    ---->  wazuh-manager  -->  alerts.json / alerts.log
eventos de Mongo (app)   --/     (decoders + reglas + frecuencia)
```

- Las trazas del motor llegan como archivo CSV por volumen de solo lectura
  (`auditoria_dn_a`, `auditoria_spider`).
- Los eventos de aplicación se normalizan a JSON Lines en el volumen
  `wazuh_app` con `./devops/scripts/enviar-eventos-mongo.sh`, que recuerda el
  último instante enviado para no duplicar.

Arranque, separado del resto para no cargar el entorno normal:

```bash
docker compose --profile seguridad up -d wazuh
docker exec pawspace-wazuh /var/ossec/bin/wazuh-control status
docker exec pawspace-wazuh tail -n 20 /var/ossec/logs/alerts/alerts.json
```

## Detecciones

| Regla | Qué ve | Nivel | MITRE |
|---|---|---|---|
| 100010 | Cinco `cuenta.fallar` del mismo actor en 5 minutos | 10 | T1110 fuerza bruta |
| 100020 | Cualquier `QUERY_DDL` en `dn_a` o `spider` | 7 | T1565.001 |
| 100030 | `QUERY_DCL`: `GRANT`, `REVOKE`, `CREATE ROLE` | 10 | T1098 |
| 100040 | `CONNECT` rechazado (código de retorno distinto de 0) | 8 | T1078 |
| 100050 | `DELETE`, `DROP` o `TRUNCATE` por DML directo | 9 | T1485 |

Las reglas viven en `devops/wazuh/rules/`; los decodificadores traducen el CSV de
`server_audit` a campos (`nodo`, `usuario`, `origen`, `operacion`).

## Qué agrega el SIEM que no da el monitoreo

El monitoreo dice cómo está el sistema; el SIEM dice qué pasó y quién lo hizo. En
particular cubre lo que ninguna métrica ve: cambios de privilegios, DDL fuera de
ventana, accesos rechazados y lectura de la propia traza.

## Separación y retención

- El administrador de la base no administra el SIEM; la traza se lee con la cuenta
  `auditor`.
- El índice de alertas se conserva más tiempo que la traza del motor (que rota a
  los 100 MB por archivo). Es el SIEM quien responde preguntas históricas.
- Un cambio en la configuración de auditoría deja rastro: la regla 100030 cubre
  los cambios de privilegios y la 100020 los de esquema.

## Estado de la puesta en marcha

El contenedor arranca con `logcollector`, `remoted`, `syscheckd`, `wazuh-db`,
`execd`, `monitord`, `modulesd` y `apid`. **`analysisd` —el motor de reglas— no
arranca todavía**: aborta con

```
CRITICAL: (1107): Could not create directory 'logs/archives/2026/'
```

`analysisd` crea `logs/archives/<año>/` y `logs/alerts/` al inicio y el volumen
que monta `/var/ossec/logs` no está quedando escribible para el usuario `wazuh`.
Pasos para cerrarlo:

1. Montar un volumen propio en `/var/ossec/logs` (rw) y dejar los de auditoría y
   eventos como submontajes de solo lectura.
2. Al primer arranque, crear `logs/archives`, `logs/alerts` y `stats` con dueño
   `wazuh:wazuh`.
3. Verificar con `/var/ossec/bin/wazuh-control status` que `analysisd` queda
   arriba y con `/var/ossec/bin/wazuh-logtest` que el decodificador de
   `server_audit` extrae los campos.

Mientras eso no esté, las trazas y los eventos ya se recogen en los volúmenes
(`auditoria_dn_a`, `auditoria_spider`, `wazuh_app` con 59 eventos), así que el
pipeline está alimentado y falta solo el análisis.

## Alcance y límites

- Se implementa el motor de análisis y las reglas. El tablero interactivo
  (indexer + dashboard de Wazuh) queda como paso siguiente: exige certificados
  propios y unos 4 GB de memoria adicionales; no es necesario para demostrar la
  detección.
- Redis, cuando entre por la mensajería, no aporta trazas al SIEM: no tiene
  registro de auditoría. Se compensa con ACL y con los eventos de mensajería del
  catálogo de la aplicación.
- El SIEM detecta y atribuye; no previene. La respuesta activa queda desactivada a
  propósito para no automatizar bloqueos durante la etapa de pruebas.

## Estado del pipeline (verificado)

Lo que funciona y está comprobado en este entorno:

| Pieza | Estado |
|---|---|
| `server_audit` en `dn_a` y `spider` | ✅ 2614 y 2416 líneas de traza reales |
| Normalizador a JSON (`normalizar-auditoria.sh`) | ✅ 5030 eventos convertidos, con punto de lectura por nodo |
| `ossec.conf` con las tres fuentes JSON | ✅ cargado; logcollector registra los archivos |
| Reglas y decodificadores | ✅ cargados sin errores en `wazuh-analysisd -t` |

Lo que **no** está cerrado: los eventos no llegan a `alerts.json`. logcollector
abre los archivos (`Analyzing file`), pero no se genera ninguna alerta, ni
siquiera con una regla de control trivial (`<match>` o `<field name="origen">`).
Diagnóstico pendiente, en este orden:

1. Permisos del socket de cola entre logcollector y analysisd:
   `ls -l /var/ossec/queue/sockets/` y `/var/ossec/queue/alerts/`.
2. Montar los volúmenes en una ruta legible por el usuario `wazuh` (hoy `:ro` con
   dueño del host) y confirmar con `ls -l /var/siem/app/`.
3. Si persiste, la alternativa robusta es correr un **agente de Wazuh** en cada
   nodo de base y leer la traza en origen, en lugar de compartir volúmenes.

Mientras eso se cierra, la auditoría del motor sigue completa y consultable en
`/var/log/mysql/server_audit.log` de cada nodo, y la de aplicación en Mongo.
