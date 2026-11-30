#!/usr/bin/env bash
# Migra el centro de ayuda de MariaDB a PostgreSQL: carga, reconciliacion por
# huella y reajuste de identidades. Es el paso 2 de expandir-contraer.
#
#     ./devops/scripts/migrar-ayuda.sh              # carga y reconcilia
#     ./devops/scripts/migrar-ayuda.sh --solo-huella # solo compara, no escribe
#
# MariaDB sigue siendo la fuente hasta que la lectura se corte (paso 3).

set -uo pipefail

RAIZ="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$RAIZ"
[ -f .env ] && set -a && . ./.env && set +a

PW="${DB_ROOT_PASSWORD:-rootpass}"
NODO="pawspace-dn-a"
PGS="pawspace-postgres"
PGU="${PG_USER:-pawspace}"
PGD="${PG_BD:-ayuda}"
SOLO_HUELLA=0
[ "${1:-}" = "--solo-huella" ] && SOLO_HUELLA=1

log() { printf '  %-30s %s\n' "$1" "$2"; }
fallo() { echo "  !! $1"; exit 1; }

maria() { docker exec -i "$NODO" mariadb -uroot -p"$PW" --batch --skip-column-names pawspace -e "$1" 2>/dev/null; }
pg()    { docker exec -i "$PGS" psql -U "$PGU" -d "$PGD" -qAt -v ON_ERROR_STOP=1 -c "$1" 2>/dev/null; }

# Huella: cuenta de filas y MD5 de la concatenacion ordenada. Es el criterio de
# aceptacion de la migracion: si no coincide, no se corta la lectura.
huella_maria() {
    maria "SET SESSION group_concat_max_len = 1073741824;
           SELECT CONCAT(COUNT(*), ':', IFNULL(MD5(GROUP_CONCAT(
               CONCAT_WS('|', id, categoria_id, slug, titulo, estado)
               ORDER BY id SEPARATOR ',')), '-'))
             FROM AYUDA_ARTICULO;"
}

huella_pg() {
    pg "SELECT COUNT(*) || ':' || coalesce(md5(string_agg(
              id || '|' || categoria_id || '|' || slug || '|' || titulo || '|' || estado,
              ',' ORDER BY id)), '-')
          FROM ayuda_articulo;"
}

echo "### 1. categorias"
if [ "$SOLO_HUELLA" = 0 ]; then
    maria "SELECT id, slug, nombre, IFNULL(descripcion, ''), orden, activo FROM AYUDA_CATEGORIA ORDER BY id;" \
    | while IFS=$'\t' read -r id slug nombre descripcion orden activo; do
        pg "INSERT INTO ayuda_categoria (id, slug, nombre, descripcion, orden, activo)
            VALUES ($id, '$slug', '${nombre//\'/\'\'}', NULLIF('$descripcion',''), $orden, $([ "$activo" = 1 ] && echo true || echo false))
            ON CONFLICT (id) DO UPDATE
               SET slug = EXCLUDED.slug, nombre = EXCLUDED.nombre,
                   descripcion = EXCLUDED.descripcion, orden = EXCLUDED.orden,
                   activo = EXCLUDED.activo;" || fallo "categoria $id"
    done
fi
log "categorias en destino" "$(pg "SELECT COUNT(*) FROM ayuda_categoria")"

echo "### 2. articulos"
if [ "$SOLO_HUELLA" = 0 ]; then
    # autor_usuario_id llega con la migracion 02 (atribucion del panel); si esa
    # migracion no esta aplicada, se carga como nulo.
    AUTOR="IFNULL(autor_usuario_id,'')"
    maria "SELECT id, categoria_id, slug, titulo, IFNULL(resumen,''), contenido, minutos_lectura,
                  estado, $AUTOR, orden
             FROM AYUDA_ARTICULO ORDER BY id;" > /tmp/articulos.tsv 2>/dev/null
    if [ ! -s /tmp/articulos.tsv ]; then
        maria "SELECT id, categoria_id, slug, titulo, IFNULL(resumen,''), contenido, minutos_lectura,
                      estado, '', orden
                 FROM AYUDA_ARTICULO ORDER BY id;" > /tmp/articulos.tsv
    fi
    # Los textos llevan comas y comillas: se cargan desde PostgreSQL leyendo el
    # archivo, para no construir SQL con el contenido dentro.
    docker cp /tmp/articulos.tsv "$PGS":/tmp/articulos.tsv >/dev/null
    docker exec -i "$PGS" psql -U "$PGU" -d "$PGD" -q -v ON_ERROR_STOP=1 <<'SQL' || fallo "carga de articulos"
CREATE TEMP TABLE carga (
    id bigint, categoria_id smallint, slug text, titulo text, resumen text,
    contenido text, minutos_lectura smallint, estado text, autor bigint, orden smallint
);
\copy carga FROM '/tmp/articulos.tsv' WITH (FORMAT text, DELIMITER E'\t', NULL '')
INSERT INTO ayuda_articulo
    (id, categoria_id, slug, titulo, resumen, contenido, minutos_lectura, estado,
     autor_usuario_id, orden, actualizado_en)
SELECT id, categoria_id, slug, titulo, NULLIF(resumen, ''), contenido, minutos_lectura,
       estado::ayuda_estado, NULLIF(autor, 0), orden, now()
  FROM carga
ON CONFLICT (id) DO UPDATE
   SET categoria_id = EXCLUDED.categoria_id, slug = EXCLUDED.slug,
       titulo = EXCLUDED.titulo, resumen = EXCLUDED.resumen,
       contenido = EXCLUDED.contenido, minutos_lectura = EXCLUDED.minutos_lectura,
       estado = EXCLUDED.estado, autor_usuario_id = EXCLUDED.autor_usuario_id,
       orden = EXCLUDED.orden, actualizado_en = now();
SQL
    rm -f /tmp/articulos.tsv
fi

echo "### 3. utilidad de articulos"
if [ "$SOLO_HUELLA" = 0 ]; then
    maria "SELECT articulo_id, mascota_id, util FROM AYUDA_ARTICULO_UTIL ORDER BY articulo_id;" \
    | while IFS=$'\t' read -r articulo mascota util; do
        [ -n "${articulo:-}" ] || continue
        pg "INSERT INTO ayuda_articulo_util (articulo_id, mascota_id, util)
            VALUES ($articulo, $mascota, $([ "$util" = 1 ] && echo true || echo false))
            ON CONFLICT (articulo_id, mascota_id) DO UPDATE SET util = EXCLUDED.util;" \
            || fallo "utilidad $articulo/$mascota"
    done
fi

echo "### 4. reajustar identidades"
if [ "$SOLO_HUELLA" = 0 ]; then
    pg "SELECT setval(pg_get_serial_sequence('ayuda_categoria','id'),
                      (SELECT coalesce(max(id),0)+1 FROM ayuda_categoria), false);" >/dev/null
    pg "SELECT setval(pg_get_serial_sequence('ayuda_articulo','id'),
                      (SELECT coalesce(max(id),0)+1 FROM ayuda_articulo), false);" >/dev/null
    pg "SELECT setval(pg_get_serial_sequence('documento_legal','id'),
                      (SELECT coalesce(max(id),0)+1 FROM documento_legal), false);" >/dev/null
    log "secuencias" "reajustadas al maximo cargado"
fi

echo "### 5. reconciliacion"
H_MARIA="$(huella_maria)"
H_PG="$(huella_pg)"
FILAS_MARIA="$(maria "SELECT COUNT(*) FROM AYUDA_ARTICULO;")"
FILAS_PG="$(pg "SELECT COUNT(*) FROM ayuda_articulo")"
log "filas MariaDB / PostgreSQL" "$FILAS_MARIA / $FILAS_PG"
log "huella MariaDB" "$H_MARIA"
log "huella PostgreSQL" "$H_PG"

if [ "$H_MARIA" = "$H_PG" ]; then
    echo
    echo "  EQUIVALENTES: conteo y huella coinciden. La lectura se puede cortar."
else
    echo
    echo "  DIVERGENCIA: no cortar la lectura. La reversion se activa cuando la"
    echo "  diferencia de filas o la huella no coinciden."
    exit 1
fi
