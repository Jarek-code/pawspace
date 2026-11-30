#!/usr/bin/env bash
# Despliegue de los cambios en el servidor de producción.
#
#   ./devops/scripts/desplegar-cambios.sh            # migraciones, reconstrucción y comprobación
#   ./devops/scripts/desplegar-cambios.sh --solo-ver # sólo comprueba cómo está el servidor
#
# Se ejecuta EN el servidor, desde el directorio del proyecto (~/Projects/pawspace),
# después de copiar el código nuevo. El código se copia sin historial de versiones
# y las migraciones son idempotentes, así que el guion se puede repetir.
#
# Lo que hace, en orden:
#
#   1. Comprueba que los contenedores están arriba.
#   2. Aplica las migraciones pendientes (08 y 09) en los dos nodos de datos y en
#      el nodo de acceso.
#   3. Reconstruye y reinicia backend y frontend.
#   4. Comprueba contratos mínimos: salud de la API, alta de comentario y alta de
#      publicación sin adjuntos (los dos fallos que este despliegue corrige).
set -uo pipefail

RAIZ="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$RAIZ" || exit 1

# La contraseña de root de MariaDB no es la misma en todos los entornos: se lee
# del archivo de entorno que usa el propio compose. Sin él, el guion no adivina.
if [ -f .env ]; then
  set -a
  # shellcheck disable=SC1091
  . ./.env
  set +a
fi

CLAVE_ROOT="${DB_ROOT_PASSWORD:-}"
if [ -z "$CLAVE_ROOT" ]; then
  echo "Falta DB_ROOT_PASSWORD: no se puede hablar con los nodos de datos."
  echo "Se lee del archivo .env del proyecto (~/Projects/pawspace/.env)."
  exit 2
fi

BD=pawspace
DN_A=pawspace-dn-a
DN_B=pawspace-dn-b
SPIDER=pawspace-spider
API=http://127.0.0.1:8000

SOLO_VER=0
[ "${1:-}" = "--solo-ver" ] && SOLO_VER=1

rojo() { printf '\033[31m%s\033[0m\n' "$*"; }
verde() { printf '\033[32m%s\033[0m\n' "$*"; }
paso() { printf '\n== %s ==\n' "$*"; }

fallos=0
comprobar() {
  local nombre="$1" esperado="$2" obtenido="$3"

  if [ "$obtenido" = "$esperado" ]; then
    verde "  ok    $nombre ($obtenido)"
  else
    rojo "  FALLA $nombre: se esperaba $esperado y llegó $obtenido"
    fallos=$((fallos + 1))
  fi
}

mysql_root() {
  local nodo="$1"; shift
  docker exec -i "$nodo" mariadb -uroot -p"$CLAVE_ROOT" "$@"
}

paso "1. Estado de los contenedores"
docker compose ps --format '{{.Name}} {{.State}}' | head -12
arriba=$(docker compose ps --format '{{.State}}' | grep -c running)
if [ "$arriba" -lt 10 ]; then
  rojo "Sólo hay $arriba contenedores en marcha: se detiene el despliegue."
  exit 1
fi

if [ "$SOLO_VER" -eq 1 ]; then
  paso "Migraciones aplicadas"
  mysql_root "$DN_A" -N -e "SELECT version, archivo FROM $BD.MIGRACION ORDER BY version" 2>/dev/null
  paso "Claves foráneas en tablas fragmentadas (debe ser 0)"
  mysql_root "$DN_A" -N -e "SELECT COUNT(*) FROM information_schema.KEY_COLUMN_USAGE
     WHERE TABLE_SCHEMA='$BD' AND REFERENCED_TABLE_NAME IS NOT NULL
       AND TABLE_NAME IN ('ME_GUSTA_PUBLICACION','ME_GUSTA_COMENTARIO','ME_GUSTA_HISTORIA',
                          'HISTORIA_VISTA','MENSAJE_LECTURA','NOTIFICACION')" 2>/dev/null
  exit 0
fi

paso "2. Migraciones"
# 08: las tablas fragmentadas no llevan claves foráneas (la fila referenciada
# puede llegar después por replicación). 09: limpieza de avisos repetidos.
for nodo in "$DN_A" "$DN_B"; do
  echo "  · $nodo 08-fragmentos-sin-fk.sql"
  mysql_root "$nodo" "$BD" < database/migraciones/08-fragmentos-sin-fk.sql || fallos=$((fallos + 1))
done

echo "  · $SPIDER 09-avisos-repetidos.sql"
mysql_root "$SPIDER" "$BD" < database/migraciones/09-avisos-repetidos.sql || fallos=$((fallos + 1))

paso "3. Backend y frontend"
docker compose build backend frontend || { rojo "Falló la construcción"; exit 1; }
docker compose up -d backend frontend || { rojo "Falló el arranque"; exit 1; }

echo "  · esperando a que la API responda…"
for _ in $(seq 1 40); do
  codigo=$(curl -s -o /dev/null -w '%{http_code}' "$API/health" || true)
  [ "$codigo" = "200" ] && break
  sleep 2
done

paso "4. Comprobaciones"
comprobar "la API responde" 200 "$(curl -s -o /dev/null -w '%{http_code}' "$API/health")"

# Publicar sin adjuntos: el cuerpo lleva `media` como lista vacía. Antes llegaba
# como nulo o como objeto y la respuesta era 422.
token=$(curl -s -X POST "$API/api/usuarios/login" -H 'Content-Type: application/json' \
  -d '{"email":"'"${DESPLIEGUE_EMAIL:-}"'","contrasena":"'"${DESPLIEGUE_CLAVE:-}"'"}' \
  | python3 -c 'import json,sys;print((json.load(sys.stdin) or {}).get("token_acceso",""))' 2>/dev/null)

if [ -z "$token" ]; then
  echo "  · sin DESPLIEGUE_EMAIL y DESPLIEGUE_CLAVE no se prueban las altas (sólo salud)"
else
  mascota=$(curl -s "$API/api/mascotas" -H "Authorization: Bearer $token" \
    | python3 -c 'import json,sys;d=json.load(sys.stdin);print((d.get("mascotas") or [{}])[0].get("id",""))' 2>/dev/null)
  curl -s -X POST "$API/api/mascotas/$mascota/seleccionar" -H "Authorization: Bearer $token" >/dev/null

  publicacion=$(curl -s -X POST "$API/api/feed" -H "Authorization: Bearer $token" \
    -H 'Content-Type: application/json' \
    -d '{"texto":"comprobación del despliegue","media":[]}' \
    | python3 -c 'import json,sys;d=json.load(sys.stdin);print((d.get("publicacion") or {}).get("id",""))' 2>/dev/null)
  comprobar "publicar sin adjuntos devuelve id" "si" "$([ -n "$publicacion" ] && echo si || echo no)"

  codigo=$(curl -s -o /dev/null -w '%{http_code}' -X POST "$API/api/feed/$publicacion/comentarios" \
    -H "Authorization: Bearer $token" -H 'Content-Type: application/json' \
    -d '{"texto":"comentario de la comprobación"}')
  comprobar "comentar devuelve 201" 201 "$codigo"

  # Se retira lo que dejó la comprobación.
  curl -s -X DELETE "$API/api/feed/$publicacion" -H "Authorization: Bearer $token" >/dev/null
fi

paso "Resultado"
if [ "$fallos" -eq 0 ]; then
  verde "Despliegue terminado sin fallos."
else
  rojo "Despliegue terminado con $fallos fallo(s). Revisar arriba."
fi
exit "$fallos"
