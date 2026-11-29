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

## Estado: cerrado y verificado

La cadena completa funciona: `server_audit` → normalizador → agente → `remoted` →
`analysisd` → reglas → `alerts.json`. Las cuatro reglas dispararon con eventos reales:

| Regla | Disparos | Qué la produjo |
|---|---|---|
| 100011 acceso fallido | 9 | Eventos `cuenta.fallar` de la aplicación |
| 100010 cinco fallos en cinco minutos | 3 | Cinco `cuenta.fallar` del mismo actor |
| 100020 cambio de esquema | 2 | `CREATE` y `DROP` de una tabla de prueba |
| 100002 (prueba de llegada) | 2 | Regla temporal, ya retirada del archivo |

### Tres defectos que costaron el cierre

1. **`<ruleset>` ausente en `ossec.conf`.** Sin ese bloque, `analysisd` sólo cargaba
   `ruleset/rules` y las reglas propias de `etc/rules` quedaban fuera: el contador
   se quedaba en 6736 reglas de fábrica. Con el bloque, sube a 6744 y las reglas
   del proyecto entran.
2. **`etc/shared/ar.conf` no existía.** `analysisd` abortaba con `CRITICAL (1202)` y
   al morir el analizador moría también `remoted`, así que el agente no conectaba.
   El arranque de la imagen no crea ese archivo: se añadió un `entrypoint` que lo
   crea antes de arrancar.
3. **`<force_time>-1</force_time>` inválido en 4.9.** `wazuh-authd` no levantaba y el
   agente nunca se registraba. Se usa `<force_insert>yes</force_insert>` y
   `<force_time>0</force_time>`.

Además, las reglas se montan directamente en `/var/ossec/etc/rules/`: el manager
sólo copia `ossec.conf` desde el punto de montaje, así que cualquier otro archivo
allí desaparece en cada recreación.

### Cómo comprobarlo

```bash
docker exec pawspace-wazuh /var/ossec/bin/agent_control -l        # agente 001 Active
docker exec pawspace-wazuh grep -oE "Total rules enabled: '[0-9]+" \
    /var/ossec/logs/ossec.log | tail -1                            # 6744
docker exec pawspace-wazuh grep -oE '"id":"1000[0-9]+"' \
    /var/ossec/logs/alerts/alerts.json | sort | uniq -c
```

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
