# Requisitos

## Software necesario

| Pieza | Para qué |
|---|---|
| Docker | Contenedores de las dos fuentes y de la API |
| Docker Compose | Arranque del conjunto |
| Git | Control de versiones |

## Software opcional

| Pieza | Para qué |
|---|---|
| Python 3.11 o superior | Ejecutar la API fuera de Docker |
| MariaDB 11.4 | Revisar el esquema sin contenedores |
| Rust y Cargo | Compilar la base de objetos |
| `mongosh` | Consultar el registro desde el equipo |

## Recursos

| Recurso | Mínimo |
|---|---|
| Memoria | 5 GB |
| Disco | 12 GB para imágenes y volúmenes, más los respaldos |
| Contenedores | 13 en ejecución (más 9 con el perfil observabilidad y 4 con el de seguridad) |

Las cinco instancias de MariaDB consumen entre 150 y 250 MB cada una con los datos de ejemplo.
MongoDB ocupa alrededor de 300 MB.

## Puertos

| Puerto | Servicio |
|---|---|
| 3000 | Interfaz web |
| 8000 | API |
| 8081 | Adminer |
| 8082 | DBGate |
| 27017 | MongoDB |
| 8787 | Base de objetos |
| 5432 | PostgreSQL del centro de ayuda (el host lo publica en `PG_PUERTO_PUBLICO`; en producción, 15432) |
| 9090 | Prometheus (perfil observabilidad) |
| 3001 | Grafana (perfil observabilidad) |
| 1514 | Wazuh (perfil seguridad) |
| 14306 a 14310 | Nodos de MariaDB |

Los puertos de las bases se publican solo en `127.0.0.1`. Se cambian con las variables del archivo
`.env`. El contenedor de PostgreSQL siempre escucha en 5432: lo que cambia es el puerto del host.

### Inventario de servicios

El número sale de contarlas, no de escribirlo a mano:

```bash
docker compose config --services | wc -l                                  # 13 (base)
docker compose --profile observabilidad config --services | wc -l         # 22
docker compose --profile observabilidad --profile seguridad config --services | wc -l   # 26
```

- **Base (13)**: `spider`, `dn_a`, `dn_b`, `rep_a`, `rep_b`, `backend`, `frontend`, `postgres`,
  `mongo`, `redis`, `oodb`, `adminer`, `dbgate`.
- **Observabilidad (9)**: `prometheus`, `grafana`, `node_exporter`, `mongodb_exporter` y los cinco
  `exporter_*` de MariaDB.
- **Seguridad (4)**: `wazuh`, `wazuh-indexer`, `wazuh-dashboard`, `wazuh-agente`.

## Comprobación

```bash
docker --version
docker compose version
git --version
```

El usuario del equipo necesita permisos para ejecutar `docker` sin `sudo`. Si no los tiene:

```bash
sudo usermod -aG docker "$USER"
```

Después hay que cerrar y abrir la sesión.
