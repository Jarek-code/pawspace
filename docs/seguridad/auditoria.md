# Auditoría

Registro estructurado de los eventos de seguridad y de cambio, con atribución de
sujeto, objeto, instante y resultado. Hay dos capas porque miran cosas distintas:
el **motor** ve el SQL que llega, la **aplicación** ve el significado del hecho.

## Capa 1: auditoría del motor (`server_audit`)

Activa en `dn_a` (maestro) y en `spider` (nodo de acceso), configurada en
`database/conf/dn_a.cnf` y `database/conf/spider.cnf`.

| Parámetro | Valor | Por qué |
|---|---|---|
| `server_audit_events` | `CONNECT,QUERY_DDL,QUERY_DCL,QUERY_DML_NO_SELECT` | Cubre accesos, cambios de esquema, privilegios y cambios de datos. `QUERY` completo incluiría cada `SELECT` y es caro |
| `server_audit_output_type` | `FILE` | En contenedor no hay `syslog` local; el archivo se comparte con el SIEM |
| `server_audit_file_path` | `/var/log/mysql/server_audit.log` | Volumen `auditoria_dn_a` / `auditoria_spider` |
| `server_audit_file_rotate_size` | 100 MB, 20 rotaciones | Retención acotada y previsible |
| `plugin_load_add` + `FORCE_PLUS_PERMANENT` | persistente | El plugin no se puede descargar en caliente: protege la evidencia |

Cada línea trae instante, nodo, usuario, host de origen, identificador de
conexión, operación, base, objeto y código de retorno. Ejemplo real de la
verificación:

```
20261127 22:24:31,nodo-dn-a,root,localhost,13,37,QUERY,pawspace,'DROP TABLE prueba_auditoria',0
```

## Capa 2: auditoría de aplicación

MongoDB `pawspace_logs` con dos colecciones y un catálogo de acciones:
`eventos` (acción, actor, entidad, resultado, origen con hash), `sesiones`
(apertura, actividad, cierre) y `acciones` (vocabulario cerrado). Retención por
TTL: 180 días para eventos y 400 para sesiones.

## Cobertura por tipo

| Tipo | Motor | Aplicación | Dónde se consulta |
|---|---|---|---|
| De acceso | `CONNECT` y `QUERY_DCL` fallidos | `cuenta.acceder`, `cuenta.fallar` | Traza + `eventos` |
| DML | `QUERY_DML_NO_SELECT` | `publicacion.crear`, `mensaje.enviar`, etc. | Traza + `eventos` |
| DDL | `QUERY_DDL` | — | Traza |
| De privilegios | `QUERY_DCL` (`GRANT`, `REVOKE`, `CREATE ROLE`) | — | Traza |
| De configuración | cambio de `server_audit%` (queda registrado) y FIM del SIEM sobre los `.cnf` | — | Traza + SIEM |
| Operación privilegiada | toda sentencia de `root` y de `dbadmin` | — | Traza |

Las trazas no se solapan del todo: un `DELETE` sin `WHERE` aparece en el motor
con el texto del SQL, mientras que en la aplicación aparece como la acción de
negocio que lo provocó. Para reconstruir un incidente se cruzan las dos por
instante y usuario.

## Ciclo operativo

**Activar.** Ya está en los `.cnf`; se aplica al recrear los nodos:

```bash
docker compose up -d dn_a spider
docker exec pawspace-dn-a mariadb -uroot -p"$DB_ROOT_PASSWORD" \
  -e "SHOW VARIABLES LIKE 'server_audit%';"
```

**Verificar.** Se genera un evento conocido y se busca en la traza:

```bash
docker exec pawspace-dn-a mariadb -uroot -p"$DB_ROOT_PASSWORD" pawspace -e \
  "CREATE TABLE prueba_auditoria (id INT); DROP TABLE prueba_auditoria;"
docker exec pawspace-dn-a grep -c prueba_auditoria /var/log/mysql/server_audit.log   # 2
```

**Desactivar.** Es un cambio controlado: se justifica, tiene vigencia y queda
registrado, porque el propio `SET GLOBAL` pasa por la traza si los eventos de
consulta están activos.

```bash
SET GLOBAL server_audit_logging = OFF;   -- requiere justificación y fecha
```

Para que la desactivación sobreviva a un reinicio hay que editar el `.cnf`, y ese
cambio también se audita (el SIEM vigila la integridad de los archivos de
configuración).

## Separación de funciones

- `dbadmin` administra el esquema y no lee la traza.
- `operador` diagnostica (procesos, réplica) y no modifica datos ni esquema.
- `auditor` solo lee la traza y el estado; no tiene DML ni DDL.

Ninguna de las tres puede cambiar la configuración de auditoría sin dejar rastro.
El acceso al propio archivo de traza es un evento auditable: el SIEM avisa cuando
alguien lo lee fuera del procedimiento.

## Retención y hallazgos

El motor rota a los 100 MB con 20 archivos; el SIEM conserva más tiempo y es
quien responde preguntas históricas. Revisión mensual mínima: accesos fallidos por
motivo, cambios de privilegios, DDL fuera de ventana de mantenimiento y lecturas
de la traza.

Pendiente cuando el backend sume Redis: Redis no tiene registro de auditoría
propio, así que se compensa con ACL por usuario, `rename-command` sobre comandos
peligrosos, `slowlog` y eventos de mensajería en el catálogo de la aplicación.
Como Redis solo guarda estado efímero de mensajería, no entra en el catálogo de
eventos de negocio.

## Limitaciones

- La traza del motor no distingue el usuario de aplicación de la persona: ambos
  llegan como `pawuser`. La atribución a la persona la da la capa de aplicación
  (`eventos` con `actor`), y por eso las dos capas son necesarias.
- `server_audit` no audita lecturas; si se necesitara, el costo de `QUERY`
  completo haría inviable el sistema con el tráfico normal.
- La integridad de la traza se apoya en el volumen y en la copia del SIEM; el
  encadenamiento de hashes queda como mejora.
