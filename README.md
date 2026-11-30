# PawSpace

Red social para mascotas. El actor es la mascota: es quien publica, comenta, reacciona, sigue y
mantiene conversaciones. La persona tutora administra la cuenta y puede tutelar a varias mascotas.

El sistema es una **base de datos multibase**: cinco fuentes que cooperan y que conservan su
autonomía.

| Fuente | Qué guarda | Motor |
|---|---|---|
| Base distribuida | Cuentas, tutela, contenido, mensajería, moderación y ayuda | MariaDB 11.4 en cinco nodos, fragmentada por la paridad del dueño y con cortes verticales |
| Base de objetos | Imágenes y vídeos de publicaciones, historias, comentarios, mensajes y soporte | Motor propio en Rust sobre un almacén clave-valor, con identidad por objeto y ancla a la fila |
| Registro | Accesos, sesiones, acciones y errores | MongoDB 8 |
| Centro de ayuda y legal | Artículos, categorías y documentos legales versionados | PostgreSQL 17 |
| Caché y avisos | Bandeja e hilo de mensajería y avisos en vivo | Redis 7 |

## Contenido del repositorio

| Carpeta | Qué hay |
|---|---|
| `backend/` | API en FastAPI: 20 módulos de rutas, controladores, servicios y modelos |
| `frontend/` | Aplicación de una sola página con Vite: 56 rutas, 17 módulos de servicio y sus mocks |
| `database/` | Esquema lógico, distribución generada, migraciones, contenido editorial y validaciones |
| `oodb/` | Base de objetos en Rust: motor, modelo, servicio HTTP y línea de comandos |
| `logs/` | Paquete `pawspace-logs`: cliente del registro y catálogo de acciones |
| `devops/` | Compose, configuración de motores, observabilidad, SIEM y guiones de operación |
| `docs/` | Contrato de la API, instalación, esquema, seguridad, registro y plan |
| `ui-ux/` | Sistema de diseño, marca y prototipos |
| `tools/` | Plugin de DBGate para revisar la base de objetos |

## Arranque en desarrollo

```bash
cp .env.example .env
docker compose up -d
./devops/scripts/construir-bd.sh
```

Los valores de `.env.example` son **sólo para desarrollo**. En producción el archivo se genera con
claves propias; los servicios exigen `DB_ROOT_PASSWORD`, `DB_PASSWORD`, `MONGO_ROOT_PASSWORD`,
`REDIS_PASSWORD` y `GRAFANA_PASSWORD`, y si falta una el arranque se detiene en lugar de usar una clave
conocida.

| Servicio | Dirección |
|---|---|
| Interfaz web | http://localhost:3000 |
| API | http://localhost:8000 |
| Documentación interactiva | http://localhost:8000/docs |
| Base de objetos | http://localhost:8787/salud |
| Adminer | http://localhost:8081 |
| DBGate | http://localhost:8082 |
| Prometheus y Grafana | http://localhost:9090 · http://localhost:3001 |
| Tablero del SIEM | https://localhost:5601 |

Los perfiles añaden lo que no hace falta para desarrollar: `--profile observabilidad` (exportadores,
Prometheus y Grafana) y `--profile seguridad` (Wazuh).

## Cómo está repartido

<details>
<summary>MariaDB: cinco nodos y una sola puerta para la aplicación</summary>

La aplicación entra por un nodo de acceso que reparte las escrituras por la paridad del dueño y
reconstruye las lecturas con vistas. Cuatro cortes verticales mueven columnas a satélites 1:1. Las
réplicas dan continuidad ante la caída de un nodo: no son respaldos, porque replican también el borrado.
El diseño, las validaciones y los procedimientos están en `docs/seguridad/` y en `database/distribuida/`.
</details>

<details>
<summary>Base de objetos: adjuntos con identidad propia</summary>

Guarda imágenes y vídeos como objetos con identidad propia, agrupados por el contenido al que cuelgan y
anclados a la fila que los originó por pareja de tabla e identificador. Se consulta por HTTP en el puerto
8787 y tiene línea de comandos para revisar, verificar y compactar el almacén.
</details>

<details>
<summary>Registro: accesos, sesiones y acciones</summary>

Cada acceso correcto abre un documento de sesión y escribe un evento. Cada intento rechazado escribe un
evento con el motivo y una huella del identificador, sin guardar el correo. Los documentos caducan por
índice de retención. El contrato está en `docs/mongo/contrato.md`.
</details>

## Recomendación

Las sugerencias de seguimiento y el orden de las publicaciones los decide un motor de lógica difusa:
afinidad de especie y raza, actividad, popularidad y trato previo, con doce reglas y salida en cuatro
niveles. El diseño, las reglas y sus límites están en [`docs/recomendacion.md`](docs/recomendacion.md).

```bash
GET /api/sugerencias                      # ordenado por relevancia
GET /api/feed?orden=relevancia            # publicaciones de los últimos 7 días, por relevancia
```

## Pruebas y verificación

```bash
./devops/scripts/probar-api.sh        # prueba de humo sobre el contrato
./devops/scripts/probar-contrato.py   # forma de las respuestas contra los mocks
cd frontend && npm test               # pruebas unitarias de la interfaz
```

Las validaciones de la distribución se ejecutan archivo por archivo desde
`database/distribuida/validaciones/`, y los ensayos de operación (respaldos, recuperación a un instante,
promoción de una réplica) desde `devops/scripts/`.

## Documentación

| Archivo | Contenido |
|---|---|
| [`docs/instalacion.md`](docs/instalacion.md) | Puesta en marcha paso a paso |
| [`docs/requisitos.md`](docs/requisitos.md) | Software, recursos y puertos |
| [`docs/api.md`](docs/api.md) | Rutas de la API y forma de las respuestas |
| [`docs/dbgate.md`](docs/dbgate.md) | Gestor de bases de datos del entorno |
| [`docs/mongo/contrato.md`](docs/mongo/contrato.md) | Colecciones, campos y garantías del registro |
| [`docs/esquema/README.md`](docs/esquema/README.md) | Diagramas del esquema |
| [`docs/seguridad/`](docs/seguridad/) | Marco, espejeo, respaldos, recuperación, monitoreo, auditoría y SIEM |

## Despliegue

El servidor no guarda historial de versiones: el código se copia y se reconstruye. El guion hace las
tres cosas que no se pueden olvidar, en orden, y comprueba el resultado.

```bash
cd ~/Projects/pawspace
./devops/scripts/desplegar-cambios.sh            # migraciones, reconstrucción y comprobación
./devops/scripts/desplegar-cambios.sh --solo-ver # sólo mirar cómo está
```

La web y la API se publican únicamente en `127.0.0.1`: la entrada pública es el túnel, no un puerto
abierto en el servidor.
