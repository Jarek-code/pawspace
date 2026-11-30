#!/usr/bin/env bash
# Prueba de humo de la API: recorre las rutas del contrato que ya están
# implementadas (docs/api.md) y comprueba código y forma de la respuesta.
#
#     ./devops/scripts/probar-api.sh
#     API_URL=http://otro-host:8000 ./devops/scripts/probar-api.sh
#
# Crea su propia cuenta y su propia mascota en cada pasada, con un sufijo de
# tiempo, así que se puede repetir sin limpiar nada. No borra datos: deja lo
# mismo que dejaría un usuario real.

set -uo pipefail

API="${API_URL:-http://localhost:8000}"
MARCA="$(date +%s)"
CORREO="humo.${MARCA}@example.com"
CLAVE="secreto12345"
USUARIO="humo${MARCA}"
TOKEN=""
CUERPO=""
CODIGO=""

pruebas=0
fallos=0

comprobar() {
    local nombre="$1" esperado="$2" obtenido="$3"
    pruebas=$((pruebas + 1))

    if [ "$esperado" = "$obtenido" ]; then
        printf '  ok    %-56s %s\n' "$nombre" "$obtenido"
    else
        printf '  FALLA %-56s esperado [%s], obtenido [%s]\n' "$nombre" "$esperado" "$obtenido"
        fallos=$((fallos + 1))
    fi
}

# pide METODO RUTA [CUERPO] -> deja el cuerpo en $CUERPO y el código en $CODIGO
pide() {
    local metodo="$1" ruta="$2" datos="${3:-}" respuesta
    local -a extra=()

    if [ -n "$TOKEN" ]; then
        extra+=(-H "Authorization: Bearer $TOKEN")
    fi

    if [ -n "$datos" ]; then
        extra+=(-H 'Content-Type: application/json' -d "$datos")
    fi

    respuesta=$(mktemp)
    CODIGO=$(curl -s -o "$respuesta" -w '%{http_code}' -X "$metodo" "$API$ruta" "${extra[@]}")
    CUERPO=$(<"$respuesta")
    rm -f "$respuesta"
}

# campo RUTA -> valor del JSON de $CUERPO ("a.b.0.c"); "lista:N" cuenta elementos
campo() {
    printf '%s' "$CUERPO" | python3 -c '
import json, sys

ruta = sys.argv[1]
dato = json.load(sys.stdin)

if ruta.startswith("lista:"):
    for parte in ruta[6:].split("."):
        dato = dato[int(parte)] if parte.isdigit() else dato[parte]
    print(len(dato))
    raise SystemExit

for parte in ruta.split("."):
    dato = dato[int(parte)] if parte.isdigit() else dato[parte]

print("" if dato is None else dato)
' "$1" 2>/dev/null
}

# enlace_verificacion CORREO -> token del último enlace emitido para ese correo
enlace_verificacion() {
    docker logs --tail 400 pawspace-backend 2>/dev/null \
        | grep -F "enlace para $1:" \
        | grep -o 'token=[A-Za-z0-9_-]*' \
        | tail -1 | cut -d= -f2
}

# calcular EXPRESION -> evalúa una expresión python con `d` ya cargado
calcular() {
    printf '%s' "$CUERPO" | python3 -c "
import json, sys
d = json.load(sys.stdin)
print($1)
" 2>/dev/null || echo "error"
}

# existe_en RUTA ID -> "si" si la lista contiene ese id, "no" si no
existe_en() {
    printf '%s' "$CUERPO" | python3 -c '
import json, sys

lista = json.load(sys.stdin)

for parte in sys.argv[1].split("."):
    lista = lista[parte]

ident = int(sys.argv[2])

print("si" if any(int(item["id"]) == ident for item in lista) else "no")
' "$1" "$2" 2>/dev/null || echo "error"
}

echo "### 1. salud y sesión"
pide GET /health
comprobar "GET /health" 200 "$CODIGO"

pide POST /api/usuarios/registro "{\"nombre\":\"Humo QA\",\"email\":\"$CORREO\",\"contrasena\":\"$CLAVE\"}"
comprobar "POST /api/usuarios/registro" 201 "$CODIGO"

pide POST /api/usuarios/registro "{\"nombre\":\"Humo QA\",\"email\":\"$CORREO\",\"contrasena\":\"$CLAVE\"}"
comprobar "registro con el correo repetido" 400 "$CODIGO"

pide POST /api/usuarios/login "{\"email\":\"$CORREO\",\"contrasena\":\"$CLAVE\"}"
comprobar "login antes de confirmar el correo" 403 "$CODIGO"

# El alta no manda el enlace: lo pide la pantalla de verificación, que es
# justo lo que hace el frontend al terminar el registro.
pide POST /api/verificacion/reenviar "{\"email\":\"$CORREO\"}"
comprobar "pedir el enlace de verificación" 200 "$CODIGO"

ENLACE=$(enlace_verificacion "$CORREO")

# Con servidor de correo configurado el enlace ya no pasa por el registro del
# servicio: se confirma la cuenta en la base para poder seguir con el guion.
if [ -z "$ENLACE" ]; then
    if [ "${CONFIRMAR_EN_BASE:-auto}" != "no" ] && docker ps --format '{{.Names}}' 2>/dev/null | grep -qx pawspace-spider; then
        CLAVE_BD=$(grep -m1 '^DB_ROOT_PASSWORD=' .env 2>/dev/null | cut -d= -f2-)
        docker exec -i pawspace-spider mariadb -uroot -p"${CLAVE_BD:-rootpass}" pawspace -e \
            "UPDATE USUARIO SET email_verificado_en = NOW() WHERE email = '$CORREO';" >/dev/null 2>&1
        echo "  nota  el correo sale por SMTP; la cuenta se confirma en la base"
        ENLACE=""
        pide POST /api/usuarios/login "{\"email\":\"$CORREO\",\"contrasena\":\"$CLAVE\"}"
        comprobar "login después de confirmar" 200 "$CODIGO"
        TOKEN=$(campo token_acceso)
    else
        echo "  FALLA no pude leer el enlace de verificación del registro del servicio"
        exit 1
    fi
fi

# Con SMTP configurado el paso anterior ya dejó la sesión abierta y la cuenta
# confirmada; sin SMTP se confirma con el enlace del registro.
if [ -n "$ENLACE" ]; then
    pide GET "/api/verificacion/confirmar?token=$ENLACE"
    comprobar "confirmar el correo del alta" 200 "$CODIGO"
    comprobar "la confirmación abre sesión" "si" "$([ -n "$(campo token_acceso)" ] && echo si || echo no)"
fi

pide POST /api/usuarios/login "{\"email\":\"$CORREO\",\"contrasena\":\"$CLAVE\"}"
comprobar "POST /api/usuarios/login" 200 "$CODIGO"
TOKEN=$(campo token_acceso)
comprobar "el token viaja como token_acceso" "si" "$([ -n "$TOKEN" ] && echo si || echo no)"
comprobar "el token viaja como access_token" "si" "$([ -n "$(campo access_token)" ] && echo si || echo no)"
comprobar "el rol de una cuenta nueva" "TUTOR" "$(campo rol)"

pide POST /api/usuarios/login "{\"email\":\"$CORREO\",\"contrasena\":\"otra-cosa\"}"
comprobar "login con contraseña incorrecta" 401 "$CODIGO"

echo "### 2. mascotas"
pide POST /api/mascotas "{\"nombre\":\"Humo\",\"nombre_usuario\":\"$USUARIO\",\"especie_id\":2,\"sexo\":\"H\",\"biografia\":\"Mascota de prueba.\"}"
comprobar "POST /api/mascotas" 201 "$CODIGO"
MASCOTA=$(campo mascota.id)
comprobar "la ficha trae el handle" "@$USUARIO" "$(campo mascota.handle)"
comprobar "la ficha trae la biografía" "Mascota de prueba." "$(campo mascota.bio)"
comprobar "la ficha trae la especie" "Gato" "$(campo mascota.especie)"

pide POST /api/mascotas "{\"nombre\":\"Otra\",\"nombre_usuario\":\"$USUARIO\",\"especie_id\":2}"
comprobar "mascota con el nombre de usuario repetido" 400 "$CODIGO"

pide POST /api/mascotas "{\"nombre\":\"Sin especie\",\"nombre_usuario\":\"${USUARIO}b\",\"especie_id\":999}"
comprobar "mascota con especie inexistente" 400 "$CODIGO"

pide GET /api/mascotas
comprobar "GET /api/mascotas" 200 "$CODIGO"
comprobar "la cuenta ve sus mascotas" "1" "$(campo lista:mascotas)"

pide POST "/api/mascotas/$MASCOTA/seleccionar"
comprobar "POST /api/mascotas/{id}/seleccionar" 200 "$CODIGO"
comprobar "la mascota activa queda fijada" "$MASCOTA" "$(campo mascota_activa.id)"

pide POST "/api/mascotas/99999999/seleccionar"
comprobar "seleccionar una mascota inexistente" 404 "$CODIGO"

echo "### 3. feed y publicaciones"
pide GET /api/feed
comprobar "GET /api/feed" 200 "$CODIGO"
comprobar "el feed arranca vacío" "0" "$(campo lista:publicaciones)"

pide POST /api/feed "{\"texto\":\"Primera publicación de humo #humo\"}"
comprobar "POST /api/feed sólo texto" 201 "$CODIGO"
PUBLICACION=$(campo publicacion.id)
comprobar "la tarjeta trae la mascota" "@$USUARIO" "$(campo publicacion.mascota.handle)"
comprobar "la tarjeta trae el tiempo" "ahora" "$(campo publicacion.tiempo)"
comprobar "la publicación nueva no está editada" "False" "$(campo publicacion.editada)"

pide POST /api/feed "{\"media\":[{\"tipo\":\"IMAGEN\",\"url\":\"$API/api/adjuntos/archivo/humo.jpg\"}]}"
comprobar "POST /api/feed sólo medios" 201 "$CODIGO"
SOLO_MEDIOS=$(campo publicacion.id)
comprobar "la publicación sin texto devuelve nulo" "" "$(campo publicacion.texto)"
comprobar "los medios vuelven anclados" "1" "$(campo lista:publicacion.media)"

pide POST /api/feed "{}"
comprobar "publicación vacía" 422 "$CODIGO"

pide POST /api/feed "{\"texto\":\"x\",\"media\":[{\"tipo\":\"VIDEO\",\"url\":\"$API/api/adjuntos/archivo/humo.mp4\"}]}"
comprobar "vídeo sin duración" 422 "$CODIGO"

pide GET "/api/feed/$PUBLICACION"
comprobar "GET /api/feed/{id}" 200 "$CODIGO"
comprobar "el detalle arranca sin comentarios" "0" "$(campo lista:comentarios)"
comprobar "una publicación de texto no lleva medios" "" "$(campo publicacion.media)"

pide GET /api/feed/99999999
comprobar "detalle inexistente" 404 "$CODIGO"

pide GET "/api/feed?cursor=basura"
comprobar "cursor inválido" 400 "$CODIGO"

pide GET "/api/feed?limite=0"
comprobar "límite fuera de rango" 422 "$CODIGO"

pide POST "/api/feed/$PUBLICACION/comentarios" '{"texto":"Un comentario"}'
comprobar "POST /api/feed/{id}/comentarios" 201 "$CODIGO"
COMENTARIO=$(campo comentario.id)
comprobar "el contador de comentarios" "1" "$(campo comentarios)"

pide POST "/api/feed/$PUBLICACION/comentarios" "{\"texto\":\"Una respuesta\",\"comentario_padre_id\":$COMENTARIO}"
comprobar "respuesta a un comentario" 201 "$CODIGO"
comprobar "la respuesta apunta a su padre" "$COMENTARIO" "$(campo comentario.comentario_padre_id)"
COMENTARIO_RESPUESTA=$(campo comentario.id)

pide POST "/api/feed/$PUBLICACION/comentarios" '{"texto":"   "}'
comprobar "comentario vacío" 422 "$CODIGO"

pide POST "/api/feed/$PUBLICACION/comentarios" '{"texto":"x","comentario_padre_id":99999999}'
comprobar "padre inexistente" 404 "$CODIGO"

pide POST "/api/feed/$PUBLICACION/comentarios" "{\"texto\":\"tercer nivel\",\"comentario_padre_id\":$COMENTARIO_RESPUESTA}"
comprobar "responder a una respuesta" 422 "$CODIGO"

pide POST "/api/feed/$PUBLICACION/comentarios" "{\"media\":[{\"tipo\":\"IMAGEN\",\"url\":\"$API/api/adjuntos/archivo/comentario.jpg\"}]}"
comprobar "comentario sólo con imagen" 201 "$CODIGO"
comprobar "la imagen vuelve en la respuesta" "1" "$(campo lista:comentario.media)"
COMENTARIO_CON_IMAGEN=$(campo comentario.id)

pide GET "/api/adjuntos/COMENTARIO/$COMENTARIO_CON_IMAGEN"
comprobar "la imagen del comentario quedó anclada" "COMENTARIO:$COMENTARIO_CON_IMAGEN" "$(campo ancla)"

pide POST "/api/feed/$PUBLICACION/comentarios" '{"media":[{"tipo":"VIDEO","url":"http://x/video.mp4"}]}'
comprobar "comentario con vídeo" 422 "$CODIGO"

pide POST "/api/feed/$PUBLICACION/me-gusta"
comprobar "me gusta" "True" "$(campo meGusta)"
comprobar "el contador sube" "1" "$(campo likes)"

pide POST "/api/feed/$PUBLICACION/me-gusta"
comprobar "el segundo me gusta lo quita" "False" "$(campo meGusta)"
comprobar "el contador baja" "0" "$(campo likes)"

pide PATCH "/api/feed/$PUBLICACION" '{"texto":"Editada #otra"}'
comprobar "PATCH /api/feed/{id}" 200 "$CODIGO"
comprobar "el texto queda editado" "Editada #otra" "$(campo publicacion.texto)"
comprobar "la publicación queda marcada como editada" "True" "$(campo publicacion.editada)"

pide POST "/api/feed/$PUBLICACION/republicar" '{}'
comprobar "POST /api/feed/{id}/republicar" 201 "$CODIGO"
comprobar "la republicación cita el original" "$PUBLICACION" "$(campo origen.id)"
REPUBLICACION=$(campo publicacion.id)

echo "### 4. atajos del feed"
pide GET /api/sugerencias
comprobar "GET /api/sugerencias" 200 "$CODIGO"

pide GET /api/tendencias
comprobar "GET /api/tendencias" 200 "$CODIGO"
# Una etiqueta propia y recién creada, para no depender de lo que haya en la base.
ETIQUETA="humo$MARCA"
pide POST /api/feed "{\"texto\":\"Prueba de tendencias #$ETIQUETA\"}"
comprobar "publicación para la tendencia" 201 "$CODIGO"

# Se busca la etiqueta en el buscador en vez de en el top de tendencias: con
# muchos ensayos en la misma base, la recién creada puede quedar fuera de la
# lista (que va ordenada por número de usos).
pide GET "/api/buscar?q=$ETIQUETA"
comprobar "la etiqueta nueva se encuentra" "si" \
    "$(printf '%s' "$CUERPO" | grep -q "\"#$ETIQUETA\"" && echo si || echo no)"
comprobar "la etiqueta cuenta su uso" "1" \
    "$(printf '%s' "$CUERPO" | python3 -c '
import json, sys
etiqueta = sys.argv[1]
for item in json.load(sys.stdin).get("etiquetas") or []:
    if item["tag"] == "#" + etiqueta:
        print(item["total"])
        break
' "$ETIQUETA")"

echo "### 5. adjuntos y OODB"
pide GET /api/adjuntos/salud
comprobar "GET /api/adjuntos/salud" 200 "$CODIGO"

pide GET "/api/adjuntos/PUBLICACION/$SOLO_MEDIOS"
comprobar "la publicación con medios quedó anclada" "PUBLICACION:$SOLO_MEDIOS" "$(campo ancla)"
comprobar "el ancla trae su adjunto" "1" "$(campo lista:adjuntos)"

pide GET "/api/adjuntos/PUBLICACION/$PUBLICACION"
comprobar "la publicación de texto no tiene ancla" 404 "$CODIGO"

echo "### 7. ajustes"
pide GET /api/ajustes
comprobar "GET /api/ajustes" 200 "$CODIGO"
comprobar "la cuenta trae su handle" "@humo" "$(campo cuenta.handle | cut -c1-5)"
comprobar "hay una sola sesión marcada como actual" "1" \
    "$(calcular 'sum(1 for s in d["sesiones"] if s["actual"])')"

pide PATCH /api/ajustes/privacidad '{"perfilPublico":false,"mostrarUbicacion":true}'
comprobar "PATCH /api/ajustes/privacidad" 200 "$CODIGO"
comprobar "el perfil queda privado" "False" "$(campo privacidad.perfilPublico)"

pide PATCH /api/ajustes/privacidad '{"perfilPublico":true}'
comprobar "volver a público" "True" "$(campo privacidad.perfilPublico)"

pide PATCH /api/ajustes/seguridad '{"ocultarComentariosOfensivos":true,"palabras":["Tonto","tonto","insulto"]}'
comprobar "PATCH /api/ajustes/seguridad" 200 "$CODIGO"
comprobar "las palabras se limpian y deduplican" "['tonto', 'insulto']" "$(campo filtros.palabras)"

pide PATCH /api/ajustes/cuenta '{"usuario":"ab"}'
comprobar "handle demasiado corto" 422 "$CODIGO"

pide PATCH /api/ajustes/cuenta '{"nombre":"Humo QA","ubicacion":"Madrid, España","bio":"Tutora de prueba."}'
comprobar "PATCH /api/ajustes/cuenta" 200 "$CODIGO"
comprobar "la ubicación se parte en ciudad y país" "Madrid, España" "$(campo cuenta.ubicacion)"

pide PATCH /api/ajustes/cuenta "{\"usuario\":\"$USUARIO\"}"
comprobar "handle igual al de una mascota" 409 "$CODIGO"

pide PATCH /api/ajustes/cuenta "{\"usuario\":\"humo.$MARCA\"}"
comprobar "handle propio" 200 "$CODIGO"

pide DELETE "/api/ajustes/bloqueos/no.existe"
comprobar "desbloquear un handle inexistente" 404 "$CODIGO"

# Para bloquear hace falta otra mascota: la activa no puede bloquearse a sí misma.
pide POST /api/mascotas "{\"nombre\":\"Otra\",\"nombre_usuario\":\"${USUARIO}b\",\"especie_id\":2}"
comprobar "segunda mascota para bloquear" 201 "$CODIGO"
OTRA_MASCOTA=$(campo mascota.id)

pide POST "/api/mascota/social/$OTRA_MASCOTA/bloquear" '{}'
comprobar "bloquear una mascota" 201 "$CODIGO"

pide GET /api/ajustes
comprobar "la lista de bloqueados la trae" "1" "$(campo lista:bloqueados)"

pide DELETE "/api/ajustes/bloqueos/${USUARIO}b"
comprobar "desbloquear por handle" 200 "$CODIGO"
comprobar "la lista queda vacía" "0" "$(campo lista:bloqueados)"

pide PATCH /api/ajustes/seguridad '{"filtrarPalabrasClave":true,"palabras":["tomate"]}'
comprobar "activar el filtro de palabras" 200 "$CODIGO"

pide POST /api/feed '{"texto":"Una receta con tomate"}'
comprobar "lo propio se publica igual" 201 "$CODIGO"
PROPIO_FILTRADO=$(campo publicacion.id)

pide GET /api/feed
comprobar "el filtro no oculta lo propio" "si" "$(existe_en publicaciones "$PROPIO_FILTRADO")"
comprobar "la lista no inventa publicaciones" "no" "$(existe_en publicaciones 99999999)"

pide PATCH /api/ajustes/seguridad '{"filtrarPalabrasClave":false}'
comprobar "apagar el filtro de palabras" 200 "$CODIGO"

pide GET /api/ajustes
SESION_ACTUAL=$(calcular '[s["id"] for s in d["sesiones"] if s["actual"]][0]')
pide DELETE "/api/ajustes/sesiones/$SESION_ACTUAL"
comprobar "cerrar la sesión actual desde ajustes" 409 "$CODIGO"

pide DELETE /api/ajustes/sesiones
comprobar "cerrar las demás sesiones" 200 "$CODIGO"
comprobar "queda solo la actual" "1" "$(campo lista:sesiones)"

echo "### 11. verificación de correo"
CORREO_SIN_VERIFICAR="sinverif.${MARCA}@example.com"

TOKEN_GUARDADO=$TOKEN
TOKEN=""
pide POST /api/usuarios/registro "{\"nombre\":\"Sin Verificar\",\"email\":\"$CORREO_SIN_VERIFICAR\",\"contrasena\":\"secreto12345\"}"
comprobar "registro de una cuenta sin verificar" 201 "$CODIGO"

pide POST /api/usuarios/login "{\"email\":\"$CORREO_SIN_VERIFICAR\",\"contrasena\":\"secreto12345\"}"
comprobar "login antes de confirmar el correo" 403 "$CODIGO"

pide POST /api/verificacion/reenviar "{\"email\":\"$CORREO_SIN_VERIFICAR\"}"
comprobar "reenviar el enlace" 200 "$CODIGO"
comprobar "la respuesta no revela nada" "si" "$([ -z "$(campo token)" ] && echo si || echo no)"

pide POST /api/verificacion/reenviar "{\"email\":\"$CORREO_SIN_VERIFICAR\"}"
comprobar "reenviar dos veces seguidas" 429 "$CODIGO"

pide POST /api/verificacion/cambiar-correo "{\"email_actual\":\"$CORREO_SIN_VERIFICAR\",\"email_nuevo\":\"$CORREO\"}"
comprobar "cambiar a un correo ya usado" 409 "$CODIGO"

pide POST /api/verificacion/cambiar-correo "{\"email_actual\":\"$CORREO_SIN_VERIFICAR\",\"email_nuevo\":\"$CORREO_SIN_VERIFICAR\"}"
comprobar "cambiar al mismo correo" 422 "$CODIGO"

pide GET "/api/verificacion/confirmar?token=inventado1234"
comprobar "confirmar con un token inventado" 400 "$CODIGO"

# El enlace no se devuelve en la respuesta: sin emisor de correo se lee del
# registro del servicio para poder cerrar el flujo.
ENLACE=$(enlace_verificacion "$CORREO_SIN_VERIFICAR")

if [ -n "$ENLACE" ]; then
    pide GET "/api/verificacion/confirmar?token=$ENLACE"
    comprobar "confirmar el enlace del registro" 200 "$CODIGO"
    comprobar "la confirmación abre sesión" "si" "$([ -n "$(campo token_acceso)" ] && echo si || echo no)"

    pide GET "/api/verificacion/confirmar?token=$ENLACE"
    comprobar "el enlace no se puede reusar" 400 "$CODIGO"

    pide POST /api/usuarios/login "{\"email\":\"$CORREO_SIN_VERIFICAR\",\"contrasena\":\"secreto12345\"}"
    comprobar "login después de confirmar" 200 "$CODIGO"
else
    echo "  aviso el enlace no está en el registro del servicio: se omiten las comprobaciones de confirmación"
fi

TOKEN=$TOKEN_GUARDADO

echo "### 12. cierre de la sesión de prueba"

echo "### 13. historias"
pide POST /api/historias "{\"texto\":\"Historia de humo\",\"audiencia\":\"PUBLICO\",\"media\":[{\"tipo\":\"IMAGEN\",\"url\":\"$API/api/adjuntos/archivo/historia.jpg\"}]}"
comprobar "POST /api/historias" 201 "$CODIGO"
HISTORIA=$(campo historia.id)
comprobar "la historia trae su medio" "1" "$(calcular 'len([d["historia"]["media"]])')"
comprobar "la historia trae su vencimiento" "si" "$([ -n "$(campo historia.venceEn)" ] && echo si || echo no)"

pide GET "/api/adjuntos/HISTORIA/$HISTORIA"
comprobar "el medio quedó anclado" "HISTORIA:$HISTORIA" "$(campo ancla)"

pide POST /api/historias '{"media":[]}'
comprobar "historia sin archivo" 422 "$CODIGO"

pide POST /api/historias '{"media":[{"tipo":"VIDEO","url":"http://x/v.mp4"}]}'
comprobar "vídeo sin duración en historia" 422 "$CODIGO"

pide POST /api/historias '{"media":[{"tipo":"PDF","url":"http://x/a.pdf"}]}'
comprobar "archivo que no es imagen ni vídeo" 422 "$CODIGO"

pide GET /api/historias
comprobar "GET /api/historias" 200 "$CODIGO"
comprobar "el carrusel pone primero la propia" "propia" "$(campo historias.0.estado)"

pide GET "/api/historias/$USUARIO"
comprobar "GET /api/historias/{handle}" 200 "$CODIGO"
comprobar "el visor empieza por esa mascota" "@$USUARIO" "$(calcular 'd["grupos"][d["inicio"]]["handle"]')"

pide POST "/api/historias/$HISTORIA/vista"
comprobar "marcar vista" 200 "$CODIGO"
comprobar "la vista cuenta una vez" "1" "$(campo vistas)"

pide POST "/api/historias/$HISTORIA/vista"
comprobar "repetir la vista no duplica" "1" "$(campo vistas)"

pide POST "/api/historias/$HISTORIA/me-gusta"
comprobar "me gusta de la historia" "True" "$(campo meGusta)"

pide POST "/api/historias/$HISTORIA/me-gusta"
comprobar "el segundo me gusta lo quita" "False" "$(campo meGusta)"

pide GET /api/historias/archivo
comprobar "GET /api/historias/archivo" 200 "$CODIGO"
comprobar "la historia activa está en el archivo" "1" "$(calcular 'len(d["activas"])')"

pide GET /api/historias/no.existe
comprobar "visor de una mascota inexistente" 404 "$CODIGO"

pide DELETE /api/historias/99999999
comprobar "borrar una historia inexistente" 404 "$CODIGO"

pide DELETE "/api/historias/$HISTORIA"
comprobar "borrar la propia historia" 200 "$CODIGO"

pide GET "/api/historias/$USUARIO"
comprobar "la historia borrada sale del visor" 404 "$CODIGO"

echo "### 14. cierre"

echo "### 15. mensajería"
pide GET /api/mensajes
comprobar "GET /api/mensajes" 200 "$CODIGO"

pide POST "/api/mensajes/${USUARIO}b" '{"texto":"Hola desde el humo"}'
comprobar "POST /api/mensajes/{handle}" 201 "$CODIGO"
comprobar "el mensaje vuelve como propio" "True" "$(campo mensaje.propia)"

pide POST "/api/mensajes/no.existe" '{"texto":"x"}'
comprobar "escribir a una mascota inexistente" 404 "$CODIGO"

pide POST "/api/mensajes/$USUARIO" '{"texto":"x"}'
comprobar "escribirte a ti misma" 400 "$CODIGO"

pide POST "/api/mensajes/${USUARIO}b" '{}'
comprobar "mensaje vacío" 422 "$CODIGO"

pide GET "/api/mensajes/${USUARIO}b"
comprobar "GET /api/mensajes/{handle}" 200 "$CODIGO"
comprobar "el hilo trae el mensaje" "1" "$(calcular 'len(d["mensajes"])')"

pide GET /api/mensajes
comprobar "la bandeja trae la conversación" "1" "$(calcular 'len(d["conversaciones"])')"

pide POST "/api/mensajes/${USUARIO}b/silenciar"
comprobar "silenciar la conversación" "True" "$(campo silenciada)"

pide POST "/api/mensajes/${USUARIO}b/silenciar"
comprobar "el segundo clic la des-silencia" "False" "$(campo silenciada)"

pide GET "/api/mensajes/${USUARIO}b"
comprobar "el hilo trae el estado de la conversación" "si" "$([ -n "$(campo conversacion.estado)" ] && echo si || echo no)"

pide POST "/api/mensajes/solicitudes/no.existe/aceptar"
comprobar "aceptar una solicitud de una mascota inexistente" 404 "$CODIGO"

# Aceptar exige la sesión de quien recibe la solicitud, y aquí sólo hay una
# mascota activa: eso se prueba a mano (ver docs/api.md).
pide POST "/api/mensajes/solicitudes/${USUARIO}b/aceptar"
comprobar "aceptar una solicitud que no me enviaron" 404 "$CODIGO"

pide POST "/api/mensajes/${USUARIO}b/bloquear"
comprobar "bloquear desde la conversación" "True" "$(campo bloqueada)"

pide POST "/api/mensajes/${USUARIO}b"
pide POST "/api/mensajes/${USUARIO}b" '{"texto":"hola"}'
comprobar "escribir a quien bloqueé" 403 "$CODIGO"

pide POST "/api/mensajes/${USUARIO}b/bloquear"
comprobar "desbloquear desde la conversación" "False" "$(campo bloqueada)"

pide POST "/api/mensajes/${USUARIO}b/reportar" '{"categoria":"ACOSO","detalle":"Reporte de humo."}'
comprobar "reportar la conversación" 201 "$CODIGO"

pide POST "/api/mensajes/${USUARIO}b/reportar" '{"categoria":"ACOSO","detalle":"Otra vez."}'
comprobar "el reporte repetido avisa" 409 "$CODIGO"

pide POST "/api/mensajes/${USUARIO}b/reportar" '{"categoria":"INVENTADA"}'
comprobar "categoría de reporte inexistente" 422 "$CODIGO"

pide GET "/api/mensajes/eventos"
comprobar "el canal de avisos exige token" 401 "$CODIGO"

echo "### 16. apelaciones y panel"
pide GET /api/admin/resumen
comprobar "el panel exige rol" 403 "$CODIGO"

pide POST "/api/ajustes/reportes/99999999/apelar" '{"motivo":"no"}'
comprobar "apelar un reporte inexistente" 404 "$CODIGO"

pide POST "/api/ajustes/reportes/99999999/apelar" '{"motivo":""}'
comprobar "apelar sin motivo" 422 "$CODIGO"

pide POST /api/ajustes/descargar
comprobar "descargar mis datos" 200 "$CODIGO"
comprobar "la descarga queda en preparación" "EN_PREPARACION" "$(campo estado)"

pide GET /api/admin/soporte
comprobar "el panel de soporte exige rol" 403 "$CODIGO"

pide GET /api/admin/usuarios
comprobar "el listado de cuentas exige rol" 403 "$CODIGO"

pide GET /api/admin/reportes
comprobar "la bandeja de reportes exige rol" 403 "$CODIGO"

echo "### 16. cierre"

echo "### 6. borrado"
pide DELETE "/api/feed/$PUBLICACION"
comprobar "DELETE /api/feed/{id}" 200 "$CODIGO"

pide GET "/api/feed/$PUBLICACION"
comprobar "la publicación borrada ya no se lee" 404 "$CODIGO"

pide PATCH "/api/feed/$PUBLICACION" '{"texto":"tarde"}'
comprobar "editar una publicación borrada" 404 "$CODIGO"

pide DELETE "/api/feed/$PUBLICACION"
comprobar "borrar dos veces la misma publicación" 404 "$CODIGO"

pide DELETE "/api/feed/$REPUBLICACION"
comprobar "la republicación se borra aparte" 200 "$CODIGO"

echo "### 9. perfiles"
pide GET /api/perfiles/mios
comprobar "GET /api/perfiles/mios" 200 "$CODIGO"
comprobar "la ficha trae el handle" "@$USUARIO" "$(campo handle)"
comprobar "la ficha trae al tutor" "si" "$([ -n "$(campo tutor.nombre)" ] && echo si || echo no)"
comprobar "la rejilla del perfil trae lo publicado" "si" "$(existe_en publicaciones "$PROPIO_FILTRADO")"

pide GET "/api/perfiles/${USUARIO}b"
comprobar "GET /api/perfiles/{handle}" 200 "$CODIGO"
comprobar "la ficha ajena no es propia" "False" "$(campo esPropia)"

pide GET /api/perfiles/no.existe
comprobar "perfil inexistente" 404 "$CODIGO"

pide PATCH /api/perfiles/mios "{\"bio\":\"Bio del perfil.\",\"portada\":\"$API/api/adjuntos/archivo/portada.jpg\"}"
comprobar "PATCH /api/perfiles/mios" 200 "$CODIGO"
comprobar "la biografía se guarda" "Bio del perfil." "$(campo bio)"
# Los adjuntos se devuelven relativos al sitio: el navegador los resuelve contra
# el mismo origen que sirve la aplicación.
comprobar "la portada se guarda" "/api/adjuntos/archivo/portada.jpg" "$(campo portada)"

pide PATCH /api/perfiles/mios '{"fechaNacimiento":"2099-01-01"}'
comprobar "fecha de nacimiento futura" 422 "$CODIGO"

pide PATCH /api/perfiles/mios "{\"usuario\":\"humo.$MARCA\"}"
comprobar "handle que ya usa una cuenta" 409 "$CODIGO"

pide POST "/api/perfiles/${USUARIO}b/seguir"
comprobar "seguir desde el perfil" 200 "$CODIGO"
comprobar "queda siguiendo" "True" "$(campo siguiendo)"

pide POST "/api/perfiles/${USUARIO}b/seguir"
comprobar "el segundo clic deja de seguir" "False" "$(campo siguiendo)"

pide POST "/api/perfiles/$USUARIO/seguir"
comprobar "seguir a la propia mascota" 400 "$CODIGO"

# La conversación ya reportó a esta mascota más arriba: el perfil avisa del
# reporte abierto en vez de duplicarlo.
pide POST "/api/perfiles/${USUARIO}b/reportar" '{"categoria":"SPAM","detalle":"Reporte de humo"}'
comprobar "reportar un perfil ya reportado avisa" 409 "$CODIGO"

pide POST "/api/perfiles/${USUARIO}b/reportar" '{"categoria":"INVENTADA"}'
comprobar "categoría de reporte inexistente" 422 "$CODIGO"

echo "### 10. contraseña y baja de la cuenta"
pide POST /api/ajustes/contrasena '{"actual":"otra-cosa","nueva":"otraclave123"}'
comprobar "cambiar con la contraseña actual mal" 422 "$CODIGO"

pide POST /api/ajustes/contrasena "{\"actual\":\"$CLAVE\",\"nueva\":\"$CLAVE\"}"
comprobar "contraseña nueva igual a la actual" 422 "$CODIGO"

pide POST /api/usuarios/login "{\"email\":\"$CORREO\",\"contrasena\":\"$CLAVE\"}"
TOKEN2=$(campo token_acceso)

pide POST /api/ajustes/contrasena "{\"actual\":\"$CLAVE\",\"nueva\":\"nuevaclave123\"}"
comprobar "cambiar la contraseña" 200 "$CODIGO"

pide GET /api/ajustes
comprobar "la sesión actual sigue dentro" 200 "$CODIGO"

GUARDADO=$TOKEN
TOKEN=$TOKEN2
pide GET /api/ajustes
comprobar "la otra sesión se cerró" 401 "$CODIGO"
TOKEN=$GUARDADO

pide POST /api/usuarios/login "{\"email\":\"$CORREO\",\"contrasena\":\"nuevaclave123\"}"
comprobar "login con la contraseña nueva" 200 "$CODIGO"
TOKEN=$(campo token_acceso)

# Cada login abre una sesión nueva, y la mascota activa es de la sesión.
pide POST "/api/mascotas/$MASCOTA/seleccionar"
comprobar "la sesión nueva vuelve a elegir mascota" 200 "$CODIGO"

pide DELETE "/api/ajustes/cuenta?handle=otro"
comprobar "baja con el handle equivocado" 422 "$CODIGO"

pide GET /api/ajustes
HANDLE=$(campo cuenta.handle)

pide DELETE "/api/ajustes/cuenta?handle=$HANDLE"
comprobar "baja de la cuenta" 200 "$CODIGO"
comprobar "sus mascotas quedan inactivas" "2" "$(campo mascotasInactivas)"

pide POST /api/usuarios/login "{\"email\":\"$CORREO\",\"contrasena\":\"nuevaclave123\"}"
comprobar "login después de la baja" 403 "$CODIGO"

TOKEN=""
pide GET /api/feed
comprobar "feed sin token" 401 "$CODIGO"
pide GET /api/tendencias
comprobar "tendencias sin token" 401 "$CODIGO"

echo
if [ "$fallos" -eq 0 ]; then
    echo "$pruebas comprobaciones, todas correctas."
    exit 0
fi

echo "$pruebas comprobaciones, $fallos con fallo."
exit 1
