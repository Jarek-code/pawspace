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
| 100011 acceso fallido | 15 | Eventos `cuenta.fallar` de la aplicación |
| 100010 cinco fallos en cinco minutos | 3 | Cinco `cuenta.fallar` del mismo actor |
| 100020 cambio de esquema | 2 | `CREATE` y `DROP` de una tabla de prueba |
| 100002 (prueba de llegada) | 2 | Regla temporal, ya retirada del archivo |

Los disparos se acumulan: cada ensayo nuevo suma. Se cuentan con
`grep -oE '"id":"1000[0-9]+"' alerts.json | sort | uniq -c`.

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

## El tablero

Sin tablero, el SIEM se lee con `grep`; con tablero se mira. La cadena completa es:

    server_audit -> normalizador -> agente -> analysisd -> alerts.json
                                                             |
                                                          Filebeat
                                                             |
                                                     wazuh-indexer -> wazuh-dashboard

Se levanta con `./devops/scripts/preparar-tablero-wazuh.sh`, que hace tres cosas
en orden: emite los certificados, arranca el indexador y crea el índice de
seguridad con `securityadmin.sh`. Después el tablero entra con el perfil:

```bash
docker compose --profile seguridad up -d wazuh-indexer wazuh-dashboard
```

El tablero queda en <https://127.0.0.1:5601> y el índice en
<https://127.0.0.1:9200>. La CA es propia, así que el navegador avisará de que
no la conoce; es lo esperado.

### Cinco cosas que hubo que resolver

1. **Los certificados van dentro de `/usr/share/wazuh-indexer/certs`.** El
   `opensearch.yml` que trae la imagen apunta a `/etc/wazuh-indexer/certs`, pero
   el gestor de seguridad sólo concede permiso de lectura sobre
   `${opensearch.path.conf}` y el nodo muere con `AccessControlException:
   access denied ("java.io.FilePermission" ... "read")`. Por eso hay un
   `opensearch.yml` propio en `devops/wazuh/`.
2. **`wazuh-certs-tool.sh` no sirve aquí.** Aborta con `OpenSSL not installed`:
   la imagen del indexador no lleva el binario. Los certificados los emite el
   `openssl` del equipo desde el guion de preparación.
3. **El certificado de administración necesita `clientAuth`.** Con `serverAuth`,
   `securityadmin.sh` recibe `SSLHandshakeException: Received fatal alert:
   certificate_unknown`, porque el indexador lo rechaza como certificado de
   cliente. El del indexador lleva los dos usos.
4. **`securityadmin.sh` necesita `JAVA_HOME` y `OPENSEARCH_PATH_CONF`.** El
   propio script los busca con `which`, que no existe en la imagen, y se queda
   sin JVM sin decir por qué.
5. **La memoria directa del indexador.** Con `-Xmx512m`, la memoria directa por
   omisión queda en 256 MB y el nodo muere al arrancar con
   `OutOfMemoryError: Cannot reserve 291650519 bytes of direct buffer memory`.
   Se declara `-XX:MaxDirectMemorySize=1g` junto al giga de heap.
6. **Filebeat apuntaba a otro host.** El `filebeat.yml` de fábrica usa
   `https://wazuh.indexer:9200`; el servicio de este compose se llama
   `wazuh-indexer`. Sin corregirlo el tablero arranca sin índice de alertas y
   esconde los módulos. Se corrige con `INDEXER_URL`, `INDEXER_USERNAME` y
   `INDEXER_PASSWORD`, que recoge `/etc/cont-init.d/1-config-filebeat`.
7. **El almacén de claves del tablero.** El arranque guarda el usuario y la
   contraseña en `/etc/wazuh-dashboard`, que en la imagen no existe y el proceso
   no puede crear porque corre sin privilegios. Se monta un `tmpfs` con
   `uid=1000`; el aviso `FATAL CLI ERROR Error: EACCES` desaparece y las
   credenciales no quedan en disco.

### Comprobarlo

```bash
curl -sk -u admin:admin https://127.0.0.1:9200/_cat/indices/wazuh-alerts-*?v
curl -sk -u admin:admin https://127.0.0.1:9200/wazuh-alerts-*/_count
```

### Límite conocido

El nombre del manager (`manager.name` en cada alerta) sale del nombre del
contenedor. Al recrearlo cambia, y el tablero filtra por ese nombre, así que las
alertas anteriores a una recreación dejan de verse en la vista de eventos. En
producción se fija con un nombre de nodo estable; aquí se asume y se documenta.
