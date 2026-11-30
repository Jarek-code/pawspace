# Instalación

Puesta en marcha del proyecto en un equipo con Docker. Los comandos se ejecutan desde la raíz del
repositorio.

## 1. Archivo de entorno

```bash
cp .env.example .env
```

Ese archivo guarda las contraseñas de las dos fuentes y los puertos publicados. No se sube al
repositorio.

<details>
<summary>Qué variables hay</summary>

| Grupo | Variables |
|---|---|
| MariaDB | `DB_ROOT_PASSWORD`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT` |
| MongoDB | `MONGO_PORT`, `MONGO_BD`, `MONGO_URL`, `LOGS_SAL`, `LOGS_MUESTREO`, `LOGS_RETENCION_DIAS` |
| Base de objetos | `OODB_URL`, `OODB_TOKEN`, `OODB_TIEMPO_MAX`, `OODB_ARCHIVOS` |
| Arranque | `ADMINER_PORT`, `DBGATE_PORT` |
</details>

## 2. Contenedores y base distribuida

```bash
docker compose up -d
./devops/scripts/construir-bd.sh
```

El primer comando levanta los contenedores. El segundo crea el esquema en los cinco nodos, arranca la
replicación y deja la aplicación en marcha.

Si la base ya está construida, el script avisa y no toca nada. Para rehacerla:

```bash
./devops/scripts/construir-bd.sh --desde-cero
```

El script borra los volúmenes de las dos fuentes cuando se usa `--desde-cero`. Para bajar todo sin
tocar los datos:

```bash
docker compose down
```

### Correo saliente (verificación y soporte)

Sin configurar, el enlace de verificación se escribe en el registro del servicio
(`docker logs pawspace-backend`). Para que salga de verdad hay dos caminos, en el `.env`:

```bash
# API de Brevo (recomendado: una llamada HTTP, sin puertos SMTP)
CORREO_BREVO_CLAVE=xkeysib-...
CORREO_DESDE=no-responder@tudominio.com

# o un relay SMTP cualquiera
CORREO_SMTP_HOST=smtp.ejemplo.com
CORREO_SMTP_PUERTO=587
CORREO_SMTP_USUARIO=...
CORREO_SMTP_CLAVE=...
CORREO_SMTP_SEGURIDAD=starttls   # o ssl / ninguna
CORREO_DESDE=no-responder@tudominio.com
```

Con Brevo hay que **autenticar el dominio** para poder firmar con DKIM: su panel da los
registros (dos CNAME `brevo1/brevo2._domainkey`, un TXT `brevo-code`, un TXT `_dmarc`) y
conviene añadir `v=spf1 include:spf.brevo.com ~all`. El remitente de `CORREO_DESDE` tiene
que ser de ese dominio.

`PUBLIC_URL` es el dominio público del sitio: se usa en los enlaces del correo y en las
direcciones de los adjuntos. Si queda en `http://localhost:8000`, los enlaces llegan
apuntando a la máquina.

## 3. Comprobar que responde

```bash
curl http://localhost:8000/health
```

La respuesta esperada es `{"status":"healthy"}`.

Después conviene revisar que el registro de accesos escriba. Se inicia sesión con una cuenta de
prueba y se consulta la colección:

```bash
docker exec -i pawspace-mongo mongosh --quiet pawspace_logs \
  --eval 'print(db.eventos.countDocuments(), db.sesiones.countDocuments())'
```

## 4. Dónde queda cada servicio

| Servicio | Dirección |
|---|---|
| API y documentación | http://localhost:8000 y `/docs` |
| Interfaz web | http://localhost:3000 |
| Adminer | http://localhost:8081 |
| DBGate | http://localhost:8082 |
| MongoDB | `127.0.0.1:27017` |
| Base de objetos | `127.0.0.1:8787` |
| Nodo de acceso de MariaDB | `127.0.0.1:14306` |
| Nodos de datos | `127.0.0.1:14307` y `14308` |
| Respaldos | `127.0.0.1:14309` y `14310` |

Desde el equipo anfitrión se usa `127.0.0.1`. Dentro de la red de los contenedores se usan los
nombres de servicio.

## 5. Backend sin Docker

```bash
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pip install -e ../logs
uvicorn src.main:app --reload --port 8000
```

El segundo `pip` instala el paquete del registro, que no está publicado. Las variables de entorno se
leen del archivo `.env` del directorio desde el que se arranca, así que conviene exportarlas a mano.

## 6. Comandos útiles

```bash
docker compose ps                    # estado de los servicios
docker compose logs -f backend       # registro de la API
docker compose logs -f dn_a          # registro de un nodo
docker compose restart backend       # reinicia solo la API
```

## 7. Regenerar el SQL distribuido

```bash
python3 devops/scripts/generar_sql.py
```

El script reescribe los archivos que llevan la cabecera de generación. Los que se escriben a mano no
se tocan: el despliegue del plugin de Spider, el usuario de la aplicación, los usuarios de
replicación y las validaciones.

## 8. Cuentas y roles

Las cuentas de base de datos no se crean con contrasenas escritas en el repositorio.
Los roles estan en `database/seguridad/01-roles.sql` y las cuentas las crea un script que lee los
secretos del `.env`:

```bash
./devops/scripts/crear-usuarios.sh
```

Deja las cuentas por funcion (`pawuser`, `pawlector`, `operador`, `auditor`, `respaldo`, `dbadmin`) y
guarda en `.env.local` las claves que haya tenido que generar. Ese archivo no se versiona.

MongoDB arranca con autenticacion: la cuenta de la aplicacion solo escribe en la base del registro.

## 9. Respaldos y recuperacion

```bash
./devops/scripts/respaldar.sh              # incremental diario (completo los domingos)
./devops/scripts/respaldar.sh --completo   # fuerza el fisico completo
./devops/scripts/verificar-respaldo.sh     # restaura en una instancia desechable y valida
./devops/scripts/recuperar-a-instante.sh --cota "2026-11-27 14:36:59" --si
```

Los respaldos van a `RESPALDO_DESTINO` (por omision `../respaldos-pawspace`, fuera del repositorio).
El nodo `dn_a` monta esa carpeta en `/respaldos` porque `mariabackup` lee el directorio de datos.
El procedimiento completo esta en `docs/seguridad/recuperacion.md`.

## 10. Auditoria y SIEM

`server_audit` registra conexiones, DDL, privilegios y DML en `/var/log/mysql/server_audit.log`,
dentro de los volumenes `auditoria_dn_a` y `auditoria_spider`.

El SIEM se levanta aparte para no cargar el entorno normal:

```bash
docker compose --profile seguridad up -d wazuh
./devops/scripts/enviar-eventos-mongo.sh
docker exec pawspace-wazuh tail -n 20 /var/ossec/logs/alerts/alerts.json
```

Los detalles estan en `docs/seguridad/auditoria.md` y `docs/seguridad/siem.md`.

## 11. Centro de ayuda en PostgreSQL

Las tablas editoriales y los documentos legales viven en PostgreSQL: la busqueda
de texto completo no cruza el envoltorio de Spider.

```bash
docker compose up -d postgres
docker exec -i pawspace-postgres psql -U pawspace -d ayuda -c "\dt"
./devops/scripts/migrar-ayuda.sh             # carga y reconcilia contra MariaDB
./devops/scripts/migrar-ayuda.sh --solo-huella
```

El consentimiento de los documentos legales (`ACEPTACION_DOCUMENTO`) se queda en
MariaDB. Detalles en `docs/seguridad/migracion.md`.

## 12. Monitoreo

```bash
docker compose --profile observabilidad up -d
# Prometheus http://127.0.0.1:9090   Grafana http://127.0.0.1:3001
```

Los umbrales y el tablero estan en `docs/seguridad/monitoreo.md`.

## 13. Conmutacion

```bash
./devops/scripts/promover-replica.sh --nodo rep_a        # ensayo
./devops/scripts/promover-replica.sh --nodo rep_a --si   # promueve
```

Detalles en `docs/seguridad/espejeo.md`.

