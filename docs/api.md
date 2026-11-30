# API

Contrato que consume el frontend de `origin/ui-ux`. El frontend está terminado y solo habla con
`frontend/src/services/*.js`; esas llamadas son el contrato, y este documento dice, ruta por ruta,
**con qué código del backend se resuelve**.

Base: `http://localhost:8000/api`. Documentación interactiva: `/docs`.

## Estado

| | Rutas |
|---|---|
| Del contrato | 84 |
| Funcionando hoy | **todas** |
| Existentes con otra ruta o forma | 21 (24 con `/`, `/health` y `/Usuarios`) |
| Por implementar | 0 (salvo el envío de correo y la captura de soporte, ya con OODB) |

Las 21 rutas actuales **no se tiran**: buena parte de cada ruta nueva es llamar a lo que ya existe
(`Publicacion_Servicio`, `Mascota_Servicio`, `Sesion_Servicio`, `ClienteOodb`) y a los
procedimientos que ya genera la distribución (`sp_publicacion_crear`, `sp_me_gusta_publicacion`,
`sp_historia_vista`, `sp_mensaje_lectura`, `sp_notificacion`, `sp_mascota_crear`). Ver §11.

## Convenciones

| Tema | Decisión | Por qué |
|---|---|---|
| Prefijo | Todo cuelga de `/api` | nginx y el proxy de Vite solo reenvían `/api` |
| Auth | `Authorization: Bearer <token>`; el token lleva `sub` (cuenta) y `sid` (sesión) | ya lo emite `Auten_Token.crea_token` |
| Actores | La cuenta administra; **la mascota actúa**. Las rutas que publican, comentan o mensajean usan la mascota activa de `SESION.mascota_id` | es la regla del producto |
| Mascota activa | Se elige con `POST /mascotas/{id}/seleccionar` y queda en `SESION`; no se reemite token | ya funciona así en `MascotaSeleccion` |
| Errores | `{"detail": "texto"}` con 400/401/403/404/409/422 | `http.js` ya lee `detail` y traduce 401/403/404/5xx |
| Identificadores | Enteros del esquema, serializados tal cual | los componentes solo los interpolan en URLs |
| Fechas | ISO 8601 en `creadoEn` **y** `tiempo` ya formateado (“2 h”, “hace 2 días”) | los componentes pintan `tiempo` directamente; cambiarlo obliga a tocar veinte pantallas |
| Fechas en historias | `creadoEn` y `fecha` ya vienen en palabras (“hace 3 h”); el instante exacto va en `creado` | `story-card.js` y el visor imprimen esos dos campos tal cual |
| Paginación de feed e historias | cursor opaco: `next_cursor` + `has_more` | `Publicacion_Servicio.codificar_cursor` ya lo hace |
| Paginación de panel y listados | `pagina`, `paginaSize`, `total`, `conteos` | forma que ya esperan las páginas de `features/admin/*` |
| Medios | `media: [{tipo: "IMAGEN"\|"VIDEO", url, alt, posicion, duracion}] \| null`, con `url` relativa (`/api/adjuntos/archivo/...`) | los archivos viven en la OODB, anclados por `(tabla, id)`; la URL es relativa para que la resuelva el mismo origen que sirve la aplicación |

## 1. Cuenta y sesión

| Método | Ruta | Cuerpo | Respuesta | Estado |
|---|---|---|---|---|
| POST | `/usuarios/login` | `{email, contrasena}` | `{token_acceso, token_tipo, access_token, token_type, sesion_id, rol, es_admin}` | **hay** |
| POST | `/usuarios/registro` | `{nombre, email, contrasena}` | 201 `{mensaje}` | **hay** |
| GET | `/usuarios/yo` | — | `{id, nombre, email, handle, avatar, rol, es_admin}` | **hay** |

`es_admin` decide qué shell muestra el frontend (`app/guards.js`), pero la autoridad es el backend:
`dame_rol("ADMIN", "MODERADOR", "SOPORTE", "EDITOR")` ya existe en `middleware/autorizacion.py`.

El **handle de la persona** (`USUARIO.nombre_usuario`) y su **avatar** (`USUARIO_PERFIL.foto_perfil_url`,
en el satélite) ya existen en el esquema; el alta deriva un handle del correo cuando la persona no
elige uno, y se cambia con `PATCH /ajustes/cuenta`. El handle comparte espacio con
`MASCOTA.nombre_usuario`: la unicidad entre las dos tablas la comprueba el backend, porque un `UNIQUE`
no cruza tablas.

## 2. Mascotas y perfiles

Reutiliza `Mascota_Servicio`, `MascotaSeleccion`, los modelos `Mascota`, `MascotaPerfil`,
`UsuarioMascota`, `MascotaPreferencias` y el procedimiento `sp_mascota_crear`.

La especie y la raza se pueden mandar por **nombre** (`especie`, `raza`): si no están en el catálogo,
`catalogo_servicio` las crea al vuelo, así que nadie tiene que esperar a que moderación agregue
«ajolote» o «gallo bantam» para registrar a su mascota.

| Método | Ruta | Cuerpo | Respuesta | Estado |
|---|---|---|---|---|
| GET | `/mascotas` | — | `{mascotas:[{id, nombre, usuario, handle, especie, raza, sexo, fechaNacimiento, bio, avatar, privacidad}]}` | **hay** |
| POST | `/mascotas` | `{nombre, nombre_usuario, especie_id o especie, raza o raza_id?, sexo?, fecha_nacimiento?, biografia?, foto_perfil_url?, foto_portada_url?}` | `{mascota}` | **hay** |
| POST | `/mascotas/{id}/seleccionar` | — | `{mascota_activa:{id, nombre, nombre_usuario, handle}}` | **hay** |
| GET | `/especies` | — | `{especies:[{id, nombre, razas:[nombre]}]}`; sin sesión | **hay** |
| POST | `/especies` | `{nombre, raza?}` | `{especie:{id, nombre, raza, raza_id, creada}}`; crea la especie y su primera raza | **hay** |
| GET | `/perfiles/mios` | — | `Perfil` propio + `sugerencias` | **hay** |
| PATCH | `/perfiles/mios` | `{nombre?, usuario?, bio?, especie_id? o especie?, raza_id? o raza?, sexo?, fechaNacimiento?, privacidad?, avatar?, portada?, sitio_web?}` | `Perfil` | **hay** |
| GET | `/perfiles/{handle}` | — | `Perfil` + `sugerencias`; privado sin seguir ⇒ `contenidoBloqueado` | **hay** |
| POST | `/perfiles/{handle}/seguir` | — | `{handle, siguiendo, pendiente}`; interruptor | **hay** |
| POST | `/perfiles/{handle}/reportar` | `{categoria, detalle}` | `{id, categoria, reportado}`; 409 si ya hay uno abierto | **hay** |
| POST | `/perfiles/{handle}/bloquear` | — | `{bloqueado}`; interruptor | **hay** |

La ficha la arma `perfil_servicio`: especie y raza del catálogo, el **tutor principal** por
`USUARIO_MASCOTA.creado_en` (el primero que registró a la mascota), `stats` contados en la base y la
rejilla con la misma tarjeta del feed. La ubicación sólo se publica si la mascota activó
`mostrar_ubicacion`; quien la administra siempre la ve. Seguir, bloquear y desbloquear delegan en
`Seguimiento_Controlador`, así que respetan bloqueos, perfiles privados y notificaciones.

```jsonc
// Perfil
{
  "id": 10, "nombre": "Luna", "handle": "@luna",
  "especie": "Gato", "raza": "Siamés", "sexo": "H", "fechaNacimiento": "2022-05-12",
  "bio": "…", "avatar": "…", "portada": null,
  "ubicacion": "Madrid, España",        // null si mostrar_ubicacion = 0
  "privacidad": "publico",               // publico | privado
  "tutor": {"nombre": "Ana Ruiz", "handle": "@ana"},
  "stats": {"publicaciones": 48, "seguidores": 1200, "siguiendo": 348},
  "esPropia": false, "siguiendo": true, "pendiente": false,
  "bloqueado": false, "contenidoBloqueado": false,
  "publicaciones": [Publicacion], "similares": [PerfilResumen]
}
```

## 3. Feed, publicaciones y comentarios

Reutiliza `Publicacion_Servicio` (`crear_publicacion_db`, `obtener_muro_mascota`,
`verificar_acceso_muro`, `codificar_cursor`), los procedimientos `sp_publicacion_crear`,
`sp_me_gusta_publicacion` y `sp_me_gusta_comentario`, y cuelga los medios con `ClienteOodb.anclar`
+ `ClienteOodb.adjuntar`.

| Método | Ruta | Cuerpo | Respuesta | Estado |
|---|---|---|---|---|
| GET | `/feed?cursor&limite&solo_seguidos&orden` | — | `{publicaciones:[Publicacion], next_cursor, has_more, degradado, aviso}` | **hay** |
| POST | `/feed` | `{texto?, media?}` (al menos uno) | `{publicacion, aviso}` | **hay** |
| PATCH | `/feed/{id}` | `{texto}` | `{publicacion}` | **hay** |
| DELETE | `/feed/{id}` | — | `{id, mensaje}`; borrado lógico, los medios se conservan | **hay** |
| GET | `/feed/{id}` | — | `{publicacion, comentarios:[Comentario]}` | **hay** |
| POST | `/feed/{id}/comentarios` | `{texto?, media?, comentario_padre_id?}` (texto o imagen) | `{comentario, comentarios, aviso}`; el comentario viene con la forma de la lista (`mascota`, `tiempo`) | **hay** |
| POST | `/feed/{id}/me-gusta` | — | `{id, meGusta, likes}` | **hay** (`sp_me_gusta_publicacion`) |
| POST | `/feed/{id}/guardar` | — | `{guardado, publicacion_id}`; alterna | **hay** (`PUBLICACION_GUARDADA`) |
| GET | `/feed/guardados` | — | `{publicaciones:[Publicacion]}` de la cuenta, de la más reciente a la más vieja | **hay** |
| POST | `/feed/{id}/reportar` | `{categoria?, detalle?}` | `{reporte, categoria, mensaje}`; 409 si ya hay uno abierto | **hay** (`REPORTE`) |
| POST | `/feed/{id}/republicar` | `{texto?}` | `{publicacion, origen}` | **hay** |
| GET | `/sugerencias?limite` | — | `{sugerencias:[{id, nombre, handle, especie, avatar, seguidores, relevancia}]}`; el orden lo pone el motor difuso | **hay** |
| GET | `/tendencias?limite&dias` | — | `{tendencias:[{tag, total, count}]}` | **hay** (`HASHTAG` + `PUBLICACION_HASHTAG`) |

```jsonc
// Publicacion
{
  "id": 35,
  "mascota": {"id": 10, "nombre": "Luna", "handle": "@luna", "avatar": null},
  "tiempo": "2 h", "creadoEn": "2026-11-30T01:28:57",
  "texto": "Hoy encontré el rayo de sol perfecto para una siesta.",
  "media": [{"tipo": "IMAGEN", "url": "/api/adjuntos/archivo/…", "alt": "Foto de Luna", "posicion": 1}],
  "likes": 24, "comentarios": 3, "meGusta": false, "guardado": false, "editada": false,
  "republicacion": null   // en una republicación: {"id": 12, "texto": "…", "mascota": {…}}
}
```

`guardado` dice si la cuenta que mira tiene la publicación en guardados; la tarjeta lo pinta con
`aria-pressed` y el menú de la publicación ofrece guardar, compartir, copiar el enlace, editar,
eliminar (las dos últimas sólo en lo propio) y reportar.

Con `orden=relevancia` el feed devuelve las publicaciones de los últimos siete días ordenadas por el
motor difuso (`docs/recomendacion.md`), cada una con su `relevancia` entre 0 y 1, y sin cursor: en ese
modo `next_cursor` llega en nulo porque el orden no es cronológico.

`media` es una lista. `post-card.js` pinta el primer adjunto con su `url`
(`Array.isArray(post.media) ? post.media[0] : post.media`), y usa `alt` como pie; ya no depende de
`media.caption`.

**Comentarios**: además del texto admiten hasta cuatro imágenes, que se anclan en la OODB como
`COMENTARIO` (nunca vídeo: la OODB no lo admite en esa tabla). El hilo tiene dos niveles: responder
a una respuesta devuelve 422 y se pide contestar al comentario original. Un comentario con imagen y
sin texto se guarda con `texto = ''` y se devuelve como nulo. Las etiquetas `#…` se enlazan en `HASHTAG` y
`PUBLICACION_HASHTAG` al crear y al editar, así que las tendencias salen de datos reales.

## 4. Historias

Reutiliza el modelo `HISTORIA`, los procedimientos `sp_historia_vista` y `sp_me_gusta_historia`, y
`HISTORIA_DESTACADA` para el archivo de más de 24 h.

| Método | Ruta | Cuerpo | Respuesta | Estado |
|---|---|---|---|---|
| GET | `/historias` | — | `{historias:[{mascota, estado, cantidad}]}`, estado `propia\|no-vista\|vista` | **hay** |
| POST | `/historias` | `{media, texto?, audiencia?, permite_respuestas?}` | `{historia, aviso}` | **hay** |
| GET | `/historias/{handle}` | — | `{inicio, grupos:[{handle, nombre, propia, stories:[Historia]}]}` | **hay** |
| GET | `/historias/archivo` | — | `{activas, archivadas, diasArchivo}` | **hay** |
| POST | `/historias/{id}/vista` | — | `{id, vistas}`; repetir no duplica | **hay** |
| POST | `/historias/{id}/me-gusta` | — | `{id, meGusta, likes}`; interruptor | **hay** |
| DELETE | `/historias/{id}` | — | `{eliminada, id}`; 403 si no es tuya | **hay** |

La audiencia manda: `SOLO_YO` no se muestra a nadie más, `SEGUIDORES` exige seguimiento aceptado y
`PUBLICO` se ve sin sesión. Una historia vencida sale del visor y del carrusel pero **no se borra**:
aparece en el archivo. Borrar es lógico y sólo lo puede hacer la mascota que la publicó.

```jsonc
// Historia (visor: {inicio, grupos:[{handle, nombre, avatar, propia, stories}]})
{"id": 7,
 "media": {"type": "image" | "video", "url": "…", "alt": "Luna al sol"},
 "vistas": 34, "likes": 12, "meGusta": false, "propia": true,
 "creadoEn": "hace 3 h", "fecha": "hace 3 h", "creado": "2026-11-30T07:10:55",
 "venceEn": "2026-12-01T07:10:55"}
```

## 5. Explorar y búsqueda

| Método | Ruta | Cuerpo | Respuesta | Estado |
|---|---|---|---|---|
| GET | `/explorar` | — | `{tendencias, categorias, sugerencias, busquedasRecientes}` | **hay** |
| GET | `/buscar?q&especie&raza&orden` | — | `{consulta, totales, mascotas, publicaciones, etiquetas}` | **hay** |

La tarjeta de mascota (`pet-card.js`) es la misma en explorar, en el buscador, en las sugerencias y en
el riel del perfil, así que la arma un solo sitio (`feed_servicio.ficha_resumida`):

```jsonc
// categoria (explorar): `value` es lo que viaja en ?especie= y `icon` el nombre del registro de iconos
{"value": "Gato", "label": "Gatos", "icon": "cat", "count": "41"}

// mascota
{"id": 10, "nombre": "Luna", "handle": "@luna", "especie": "Gato", "raza": null,
 "bio": "Amante de las siestas.", "avatar": null, "seguidores": 3, "publicaciones": 12,
 "siguiendo": false, "pendiente": false, "esPropia": false}
```

Las categorías salen de `ESPECIE` con las mascotas públicas que tiene cada una; no hay una entrada
«todas», porque el buscador espera una especie de verdad.

`FULLTEXT` no cruza el envoltorio de Spider, así que la búsqueda se resuelve en el backend con `LIKE`
sobre `MASCOTA` y `PUBLICACION_TEXTO` y sobre `HASHTAG`, comparando **sin tildes ni mayúsculas**
(`cafe` encuentra `café`). El centro de ayuda sí usa `tsvector`, porque vive en PostgreSQL.

## 6. Notificaciones

Reutiliza `NOTIFICACION` (fragmentada por `destinatario_id`) y el procedimiento `sp_notificacion`.

| Método | Ruta | Cuerpo | Respuesta | Estado |
|---|---|---|---|---|
| GET | `/notificaciones?limite` | — | `{notificaciones, sinLeer}` | **hay** |
| POST | `/notificaciones/{id}/leer` | — | `{id, leida, sinLeer}`; 404 si el aviso no es tuyo | **hay** |
| POST | `/notificaciones/leer-todas` | — | `{sinLeer: 0}` | **hay** |

```jsonc
// Notificacion
{"id": 3, "tipo": "ME_GUSTA", "texto": "A Milo le gustó tu publicación",
 "mascota": {"nombre": "Milo", "handle": "@milo", "avatar": null},
 "publicacionId": 35, "tiempo": "5 min", "leida": false}
```

## 7. Mensajería

Reutiliza `CONVERSACION`, `CONVERSACION_PARTICIPANTE`, `MENSAJE`, `MENSAJE_LECTURA` (procedimiento
`sp_mensaje_lectura`) y, para los adjuntos, `ClienteOodb` con `Tabla::Mensaje` (§12).

| Método | Ruta | Cuerpo | Respuesta | Estado |
|---|---|---|---|---|
| GET | `/mensajes` | — | `{conversaciones, solicitudes, totales, sugerencias}`; cacheado 30 s en Redis | **hay** |
| GET | `/mensajes/{handle}` | — | `{conversacion, mensajes:[Mensaje]}`; 409 si la solicitud sigue pendiente; abrir marca leído | **hay** |
| POST | `/mensajes/{handle}` | `{texto?, adjuntos:[{tipo, url, posicion, duracion?}], clave_cliente?}` | `{mensaje, conversacion, repetido, aviso}` | **hay** |
| DELETE | `/mensajes/{id}` | — | `{id, eliminado: true}`; sólo el mensaje propio (403 si es ajeno) | **hay** |
| POST | `/mensajes/solicitudes/{handle}/aceptar` | — | `{handle, conversacion}` | **hay** |
| POST | `/mensajes/solicitudes/{handle}/ignorar` | — | `{handle, ignorada}` | **hay** |
| POST | `/mensajes/{handle}/silenciar` | — | `{handle, silenciada}`; interruptor | **hay** |
| POST | `/mensajes/{handle}/bloquear` | — | `{handle, bloqueada}` | falta (`BLOQUEO`) |
| POST | `/mensajes/{handle}/reportar` | `{categoria, detalle}` | `{handle, reportado: true}` | falta (`REPORTE`) |

```jsonc
// Conversacion (la misma forma en la bandeja y en el hilo)
{"id": 9, "mascota": {"nombre": "Milo", "handle": "@milo", "especie": "Gato", "raza": null, "avatar": null},
 "enLinea": true, "ultimoMensaje": "…", "tiempo": "10:42", "noLeidos": 2,
 "silenciada": false, "bloqueada": false,
 "archivos": [{"id": "a1", "tipo": "image", "nombre": "Foto", "fecha": "Hace 2 días"}]}
// Mensaje
{"id": 41, "propia": true, "texto": "…", "hora": "10:42", "fecha": "Hoy",
 "estado": "enviado", "adjunto": null}
```

`sugerencias` son las mismas mascotas del riel del feed, con su ficha (`feed_servicio.ficha_resumida`):
es la lista del botón «Nuevo mensaje» y de la tarjeta de sugerencias de la bandeja. La pestaña del feed
viaja como `solo_seguidos`: deja fuera lo que publica la propia mascota activa. La bandeja y el hilo se
cachean 30 s en Redis, así que un cambio de forma tarda medio minuto en verse.

Abrir el hilo marca leído: inserta en `MENSAJE_LECTURA` (con `sp_mensaje_lectura`) y mueve el
puntero `leido_hasta` del participante.

### 7bis. Mensajes en vivo (SSE)

| Método | Ruta | Respuesta |
|---|---|---|
| GET | `/mensajes/eventos` | flujo `text/event-stream` con `event: mensaje.nuevo` y `event: conversacion.actualizada` |

`EventSource` no puede mandar cabeceras. El login deja una cookie **HttpOnly** (`pawspace_eventos`)
con el token, limitada a esta ruta (`Path=/api/mensajes/eventos`), y el navegador la envía sola: el
token no aparece en la URL, ni en los registros del proxy, ni en el historial. El resto de la API
sigue exigiendo `Authorization: Bearer`. El aviso lleva identificadores (`conversacion`, `de`,
`para`, `mensaje`), nunca el texto: el cliente lo pide al hilo. Se manda un latido cada 20 s para que
nginx no cierre la conexión (`X-Accel-Buffering: no`).

Lado cliente, sin recargar ni cambiar el diseño: se abre `EventSource` una vez por sesión y, al llegar
un aviso, se repite la lectura que ya hace la pantalla (`loadInbox()` en la bandeja,
`loadConversation(handle)` en el hilo). Con eso los mensajes nuevos y el contador de no leídos
aparecen solos.

**Caché**: `pawspace:bandeja:{mascota}` (30 s) y `pawspace:hilo:{mascota}:{otro}` (20 s) en Redis. Se
invalida al escribir y al aceptar o silenciar.

## 8. Ajustes, privacidad y seguridad

Reutiliza `Sesion_Servicio` (`listar_actividades`, `cerrar_una`, `cerrada_todas`) y las tablas
`USUARIO`, `USUARIO_PERFIL`, `USUARIO_PREFERENCIAS`, `MASCOTA_PREFERENCIAS`, `BLOQUEO`, `REPORTE`,
`REPORTE_APELACION`.

| Método | Ruta | Cuerpo | Respuesta | Estado |
|---|---|---|---|---|
| GET | `/ajustes` | — | `{cuenta, sesiones, privacidad, filtros, reportes, bloqueados}` | **hay** |
| PATCH | `/ajustes/cuenta` | `{nombre?, email?, telefono?, ubicacion?, bio?, usuario?, avatar?}` | `{cuenta}` | **hay** |
| PATCH | `/ajustes/privacidad` | `{perfilPublico?, mostrarUbicacion?, mensajesDesconocidos?, compartirHistorias?}` | `{privacidad}` | **hay** |
| PATCH | `/ajustes/seguridad` | `{ocultarComentariosOfensivos?, filtrarPalabrasClave?, ocultarCuentasSinFoto?, palabras?}` | `{filtros}` | **hay** |
| POST | `/ajustes/contrasena` | `{actual, nueva}` | `{mensaje}`; cierra las demás sesiones y la actual sigue dentro | **hay** |
| POST | `/ajustes/descargar` | — | `{mensaje, estado}`; anota la exportación en Mongo | **hay** |
| POST | `/ajustes/reportes/{id}/apelar` | `{motivo}` | `{reporte}` | falta (`REPORTE_APELACION`) |
| DELETE | `/ajustes/sesiones/{id}` | — | `{sesiones, cerradaActual}`; 409 si es la actual | **hay** |
| DELETE | `/ajustes/sesiones` | — | `{sesiones}` (cierra todas menos la actual) | **hay** |
| DELETE | `/ajustes/bloqueos/{handle}` | — | `{bloqueados}`; 404 si no hay bloqueo | **hay** |
| DELETE | `/ajustes/cuenta?handle=` | — | `{mensaje, mascotasInactivas}`; baja lógica en cascada | **hay** |

La privacidad y los filtros son **por mascota** y se guardan al instante: `perfilPublico` mueve
`MASCOTA.es_privada` y el resto vive en `MASCOTA_PREFERENCIAS`. Las palabras se normalizan a
minúsculas y se deduplican.

El feed y los comentarios **ya aplican** dos de esos filtros al leer: las palabras clave (sin
distinguir tildes ni mayúsculas) y «ocultar cuentas sin foto». Lo propio nunca se oculta a quien lo
escribió, y la respuesta del feed trae `filtradas` para saber cuántas quedaron fuera de la página.
`ocultarComentariosOfensivos` se aplica al **escribir** (el comentario con esas palabras se rechaza),
no al leer. Cerrar la sesión desde la que se pide devuelve 409: para eso está el
botón de salir.

**Contraseña y baja**: el cambio de contraseña cierra las demás sesiones y la actual sigue dentro
(lo que invalida un token es su fila de `SESION`, no la fecha del token). La baja es lógica en
cascada: `USUARIO.eliminada_en` + `activo = 0`, las mascotas de la cuenta quedan con
`MASCOTA.eliminada_en`, las sesiones se cierran con `CUENTA_ELIMINADA` y `USUARIO_MASCOTA` se
conserva; después el login responde 403. Se confirma escribiendo el handle.

```jsonc
{"cuenta": {"nombre": "…", "email": "…", "telefono": "…", "ubicacion": "…", "bio": "…",
            "handle": "@sofia", "miembroDesde": "marzo 2025", "avatar": null},
 "sesiones": [{"id": "ses_…", "dispositivo": "MacBook Pro", "ubicacion": "Madrid",
               "tiempo": "ahora", "actual": true}],
 "privacidad": {"perfilPublico": true, "mostrarUbicacion": false,
                "mensajesDesconocidos": false, "compartirHistorias": true},
 "filtros": {"ocultarComentariosOfensivos": true, "filtrarPalabrasClave": true,
             "ocultarCuentasSinFoto": false},
 "reportes": [{"id": "1", "titulo": "…", "objetivo": "…", "categoria": "ACOSO",
               "estado": "EN_REVISION", "fecha": "…", "detalle": "…", "cronologia": []}],
 "bloqueados": [{"id": 3, "nombre": "Toby", "handle": "@toby", "avatar": null}]}
```

## 8bis. Verificación de correo y legal

Rutas nuevas del frontend (`aba2c00`). El registro ya no abre sesión: la cuenta nace sin verificar y
el token de verdad lo emite la confirmación.

| Método | Ruta | Cuerpo | Respuesta | Estado |
|---|---|---|---|---|
| POST | `/verificacion/reenviar` | `{email}` (sin auth) | `{mensaje, reenviado_en}`; 429 si se pide dos veces en dos minutos | **hay** |
| POST | `/verificacion/cambiar-correo` | `{email_actual, email_nuevo}` (sin auth) | `{mensaje, email}`; 400 sin verificación pendiente, 409 correo ocupado, 422 mismo correo | **hay** |
| GET | `/verificacion/confirmar?token=` | — (sin auth) | `{nombre, email, verificado, token_acceso, token_tipo, sesion_id}`; 400 inválido o ya usado, 410 vencido | **hay** |
| GET | `/legal/{documento}` | — (sin auth) | `{documento, temas[]}` con tres niveles: tema (`##`), subtema (`###`) y apartados | **hay** (PostgreSQL) |

Ya funciona con `CORREO_VERIFICACION` (huella del token, 24 h de vida, un solo enlace vivo por cuenta) y
`USUARIO.email_verificado_en`. **Mientras no haya servidor de correo**, el enlace se escribe en el
registro del servicio (`docker logs pawspace-backend`) para poder cerrar el flujo a mano; el día que
exista el emisor se sustituye esa línea por el envío real. El alta **no** manda el enlace: lo pide la
pantalla `/verificar-correo`, que es lo que hace el frontend al terminar el registro, y el login de una
cuenta sin confirmar responde 403 con el motivo `sin_verificar` en el registro de auditoría.

El documento legal se arma desde el Markdown de `documento_legal_version`: cada `##` es un tema, cada
`###` un subtema. **El `slug` del subtema sale de su propio título y es único dentro del tema**: si
todos compartieran uno, el índice marcaría varios a la vez y sólo se podría abrir el primero de la
sección. El cuerpo del subtema va en un apartado sin título (su nombre ya es el `h1` de la página), y
`lead` lleva la primera frase como entradilla.

```jsonc
{"documento": {"slug": "terminos", "titulo": "…", "version": 1, "huella": "…"},
 "temas": [{"slug": "1-quienes-somos-y-que-es-el-servicio", "titulo": "…", "intro": "…",
            "apartados": [{"slug": "…", "titulo": "", "parrafos": [], "lista": [], "tablas": []}],
            "subtemas": [{"slug": "quien-opera-el-servicio", "titulo": "Quién opera el servicio",
                          "lead": "…", "apartados": [{"slug": "quien-opera-el-servicio", "titulo": "",
                                                      "parrafos": [], "lista": [], "tablas": []}]}]}]}
```

## 9. Centro de ayuda y soporte

Los artículos viven en **PostgreSQL** (`database/postgres/01-esquema.sql`); en MariaDB queda solo
`ACEPTACION_DOCUMENTO`. Las solicitudes son `TICKET_SOPORTE` + `TICKET_MENSAJE` en MariaDB, con la
captura anclada en la OODB (`Tabla::TicketSoporte`).

| Método | Ruta | Cuerpo | Respuesta | Estado |
|---|---|---|---|---|
| GET | `/ayuda?q&categoria` | — | `{categorias, populares, preguntasFrecuentes, guias, estado, sugerencias}` + `resultados` (con `q`) o `categoriaActiva`+`articulos` (con `categoria`) | **hay** |
| GET | `/ayuda/{slug}` | — | `{articulo, categoria, relacionados, feedback, estado}` | **hay** |
| POST | `/ayuda/{slug}/feedback` | `{valor: "si"\|"no"}` | `{feedback, yaEnviado}` | **hay** |
| GET | `/soporte` | — | `{topics, beforeWriting, responseTime, status, tickets}` | **hay** |
| POST | `/soporte` | `{tema, correo, asunto, descripcion, privacidad, adjunto?}` | `{ticket, correo, plazo, plazoHoras, aviso}` | **hay** |
| POST | `/soporte/{id}/reabrir` | — | `{tickets}`; 409 fuera de los 30 días | **hay** |

La forma es la de los mocks del frontend, que es lo que las pantallas leen de verdad:

```jsonc
// categoría: la rejilla pinta title/description/icon/count; `keywords` alimenta la búsqueda
{"id": "cuenta", "title": "Cuenta y acceso", "description": "…", "shortDescription": "…",
 "icon": "user", "keywords": ["cuenta", "acceso"], "count": 6}

// tema popular (chips del hero) y pregunta frecuente (acordeón)
{"label": "Cuenta", "query": "Cuenta y acceso"}
{"id": "crear-tu-cuenta", "question": "Crea tu cuenta de PawSpace", "answer": "…", "slug": "crear-tu-cuenta"}

// artículo: `sections` sale del Markdown de `AYUDA_ARTICULO.contenido`
{"slug": "crear-tu-cuenta", "category": "cuenta", "title": "…", "summary": "…",
 "updated": "hace 2 semanas", "readingTime": 1, "keywords": ["…"],
 "intro": "…", "related": ["confirmar-tu-correo"],
 "sections": [{"id": "pasos-para-registrarte", "title": "Pasos para registrarte",
               "steps": [{"title": "Abre PawSpace y elige crear una cuenta.", "body": ""}]}]}

// estado del servicio: sin historial inventado, porque no hay tabla de incidentes
{"estado": "operativo", "title": "Centro de ayuda operativo", "checked": "hace unos segundos",
 "historial": []}
```

El Markdown editorial se convierte en secciones: cada `## Título` abre una (`id` sin tildes), cada
párrafo o punto de lista es un paso con su primera frase como título y el resto como detalle, y los
enlaces `[texto](url)` se quedan en `texto` porque la pantalla pinta texto, no HTML. Las preguntas
frecuentes y los temas populares salen del contenido publicado (`AYUDA_ARTICULO`): no hay tablas de
FAQ ni de temas, así que no se inventan filas.

Los `tema` de soporte son los del ENUM de `TICKET_SOPORTE` (`cuenta`, `privacidad`, `mensajes`,
`reportes`, `historias`, `otro`); el formulario los manda de vuelta tal cual. Al abrir una solicitud
se guarda su texto como primer `TICKET_MENSAJE`, que es lo que alimenta la cronología de la persona y
el hilo del panel.

## 10. Panel de administración

Todas exigen rol con `dame_rol(...)`: reportes `ADMIN|MODERADOR`, soporte `ADMIN|SOPORTE`, ayuda
`ADMIN|EDITOR`, usuarios `ADMIN`.

| Método | Ruta | Respuesta | Estado |
|---|---|---|---|
| GET | `/admin/resumen` | `{cuenta, resumen, metricas, reportesRecientes, ticketsRecientes, apelacionesRecientes, actividad, sistema}` | **hay** |
| GET | `/admin/reportes?estado&categoria&tipo&fecha&q&page` | `{reportes, total, pagina, paginaSize, abiertos, conteos}` | **hay** |
| GET | `/admin/reportes/{id}` | reporte + `denunciante`, `denunciado`, `relacionados`, `metadatos`, `contenidoNoDisponible` | **hay** |
| POST | `/admin/reportes/{id}/en-revision` | reporte | **hay** |
| POST | `/admin/reportes/{id}/resolver` | `{nota}` | **hay** (409 si ya está decidido) |
| POST | `/admin/reportes/{id}/rechazar` | `{motivo}` | **hay** |
| POST | `/admin/reportes/{id}/moderar` | `{accion, motivo}`, acción `ocultar\|eliminar\|suspender` | **hay** |
| GET | `/admin/apelaciones?estado&page` | `{apelaciones, total, pagina, paginaSize, conteos}` | **hay** |
| GET | `/admin/apelaciones/{id}` | apelación + reporte de origen | **hay** |
| POST | `/admin/apelaciones/{id}/aceptar` | `{resolucion}`; el reporte vuelve a `EN_REVISION` | **hay** |
| POST | `/admin/apelaciones/{id}/rechazar` | `{resolucion}` | **hay** |
| GET | `/admin/soporte?estado&tema&q&page` | `{tickets, total, pagina, paginaSize, conteos, temas}` | **hay** |
| GET | `/admin/soporte/{id}` | solicitud + `hilo`, `contacto`, `cronologia` | **hay** |
| POST | `/admin/soporte/{id}/responder` | `{mensaje}`; pasa a `EN_REVISION` | **hay** |
| POST | `/admin/soporte/{id}/estado` | `{estado}`; `CERRADA` anota la fecha | **hay** |
| GET | `/admin/usuarios?filtro&q&page` | `{usuarios, total, pagina, paginaSize, conteos}` | **hay** |
| GET | `/admin/usuarios/{id}` | cuenta + `mascotas`, `sanciones`, `actividad` | **hay** |
| POST | `/admin/usuarios/{id}/suspender` | `{motivo}` | **hay** (escribe en `SANCION`) |
| POST | `/admin/usuarios/{id}/reactivar` | `{usuario}` | **hay** (revoca la sanción) |
| GET | `/admin/ayuda?q&categoria&estado&page` | `{articulos, total, pagina, paginaSize, conteos, categorias}` | **hay** |
| GET | `/admin/ayuda/{id}` | artículo con `categoriaId`, `minutos`, `actualizado`, `creado` | **hay** |
| POST | `/admin/ayuda` | `{slug, titulo, categoriaId, resumen, contenido, minutos, orden, estado}` | **hay** |
| POST | `/admin/ayuda/{id}/estado` | `{estado}` | **hay** |
| GET | `/admin/ayuda/categorias` | `{categorias}` con `id`, `slug`, `activa`, `articulos` | **hay** |
| POST | `/admin/ayuda/categorias` | `{id?, slug, nombre, descripcion?, orden?, activa?}` | **hay** |
| POST | `/admin/ayuda/categorias/{id}/alternar` | `{categorias}` | **hay** |
| POST | `/admin/ayuda/categorias/{id}/mover` | `{direction}` | **hay** |

Las columnas de atribución ya existen: `REPORTE.resuelto_por_usuario_id`,
`REPORTE_APELACION.resuelto_por_usuario_id` y `AYUDA_ARTICULO.autor_usuario_id`
(`database/migraciones/02-mariadb-admin.sql`).

**Los nombres son los del panel, no los del esquema.** Los filtros llegan como los manda el
desplegable (`pendientes`, `en-revision`, `resueltos`, `rechazados`; `aceptadas`, `rechazadas`;
`activos`, `suspendidos`, `administradores`) y los conteos vuelven con esas mismas claves. Las fechas
van en palabras (`hace 3 días`) y en minutos (`minutos`) porque la cola priorizada ordena por la
segunda y pinta la primera. El `tipo` del reporte (`publicacion`, `comentario`, `historia`, `mensaje`,
`mascota`) sale de la clave ajena que venga rellena, y `contenido` es el texto de lo reportado.

```jsonc
// reporte de la bandeja
{"id": "61", "tipo": "mascota", "tipoLabel": "Cuenta", "titulo": "Cuenta de @luna",
 "nombre": "Luna", "handle": "@luna", "categoria": "ACOSO", "categoriaLabel": "Acoso",
 "estado": "PENDIENTE", "hace": "hace 25 min", "minutos": 25, "contenido": "…",
 "cronologia": [{"fecha": "hace 25 min", "texto": "Luna reportó la cuenta."}],
 "reportadoPor": "@toby"}

// métrica del resumen: el número y su nota, como los pinta el pulso por tipo
{"valor": 59, "nota": "61 nuevas hoy"}
```

El `origen` de los metadatos dice «Aplicación»: `REPORTE` no guarda el canal y el reporte sólo puede
entrar por la API. La `actividad` de una cuenta se arma con lo que la base sí sabe de ella (el alta,
sus sanciones y los reportes que envió); la cronología completa de moderación vive en los eventos de
Mongo y todavía no se lee desde aquí.

## 11. Piezas del backend que se reutilizan

| Archivo | Qué aporta | Rutas que la usan |
|---|---|---|
| `services/publicacion_servicio.py` | alta con `sp_publicacion_crear`, muro con cursor, permisos por visibilidad, borrado lógico | §3 completo |
| `services/mascota_servicio.py` | alta con `sp_mascota_crear`, vínculo tutor–mascota, selección de mascota activa | §2 |
| `services/sesion_servicio.py` | listar, cerrar una, cerrar todas, con eventos en Mongo | §8 |
| `services/catalogo_servicio.py` | resolver especie y raza por nombre, creándolas si faltan | §2 |
| `services/check_this.py` | alta de cuenta con `sp_usuario_crear`, verificación de contraseña, emisión del token | §1 |
| `services/oodb.py` | subir, anclar, colgar, borrar en la OODB | medios de §3, §4, §7 y §9 |
| `middleware/chequea_medio.py` | `dame_usuario_ahorita`, `dame_mascota_ahorita`, `pasen_contexto_opcional` | todas |
| `middleware/autorizacion.py` | `dame_rol(...)` | §10 |
| `logs/pawspace_logs` | `evento(...)`, `iniciar_sesion`, `cerrar_sesion` | auditoría de todas |

Procedimientos disponibles en el nodo Spider: `sp_usuario_crear`, `sp_mascota_crear`,
`sp_publicacion_crear`, `sp_me_gusta_publicacion`, `sp_me_gusta_comentario`,
`sp_me_gusta_historia`, `sp_historia_vista`, `sp_mensaje_lectura`, `sp_notificacion`.

## 12. Lo que el contrato todavía no puede cumplir

| Falta | Efecto |
|---|---|
| `Tabla::Mensaje` en la OODB (Rust) | sin adjuntos en los mensajes directos |
| La captura de soporte se guarda en la OODB (`Tabla::TicketSoporte`) pero el panel no la pinta | la persona la adjunta y el equipo no la ve |
| Colección `exportaciones` en MongoDB | `POST /ajustes/descargar` solo puede responder “en preparación” |
| Generación de `NOTIFICACION` al seguir, reaccionar, comentar y mensajear | la campana queda vacía |
| Eventos de negocio en Mongo para publicar, comentar, reaccionar y reportar | el SIEM solo ve `peticion.leer/escribir` |
| `post-card.js` pintando `media[].url` | las fotos se ven como texto hasta ese cambio |
| Cronología de moderación desde los eventos de Mongo | la actividad de una cuenta se arma con lo que hay en MariaDB |

## 13. Rutas existentes fuera del contrato

Se conservan mientras migran las nuevas; estas son las que ya están probadas contra la base
distribuida.

| Método | Ruta | Qué hace |
|---|---|---|
| GET | `/` | Bienvenida |
| GET | `/health` | Estado del servicio |
| GET | `/Usuarios` | Lista de cuentas, sin credenciales |
| GET | `/api/usuarios/{id}/actividad` | Cuenta de MariaDB con su actividad de MongoDB |
| PATCH | `/api/usuarios/{id}/estado` | Activa o desactiva la cuenta en las dos fuentes |
| POST | `/api/usuarios/token` | Login con formulario, solo para Swagger |
| POST | `/api/mascota/Crear-Mascota` | Crea una mascota vinculada a la cuenta |
| POST | `/api/mascota/{id}/seleccionar` | Fija la mascota activa en `SESION` |
| POST | `/api/publicaciones/Crear` | Crea una publicación de texto |
| PATCH | `/api/publicaciones/{id}/editar` | Edita el texto |
| DELETE | `/api/publicaciones/{id}/borrar` | Borrado lógico |
| POST | `/api/publicaciones/{id}/compartir` | Republica |
| GET | `/api/publicaciones/mascota/{id}/muro` | Muro paginado por cursor |
| GET | `/api/sesiones` | Sesiones abiertas de la cuenta |
| DELETE | `/api/sesiones/{id}/una` | Cierra una sesión |
| DELETE | `/api/sesiones` | Cierra todas menos la actual |
| POST | `/api/sesiones/Cerrar_Sesion` | Cierra la sesión del token |
| GET | `/api/adjuntos/salud` | Estado de la OODB |
| GET | `/api/adjuntos/archivo/{nombre}` | Entrega un archivo guardado |
| POST | `/api/adjuntos/{tabla}/{id}` | Ancla un contenido a su fila |
| POST | `/api/adjuntos/{tabla}/{id}/archivos` | Cuelga un adjunto por URL |
| POST | `/api/adjuntos/{tabla}/{id}/subir` | Sube un archivo y lo cuelga |
| GET | `/api/adjuntos/{tabla}/{id}` | Lista los adjuntos de una fila |
| DELETE | `/api/adjuntos/{tabla}/{id}` | Borra el contenido y sus adjuntos |

## 14. Verificación

La prueba de humo recorre todas las rutas del contrato que ya están conectadas y comprueba códigos
y forma de la respuesta (hoy 195 comprobaciones):

```bash
./devops/scripts/probar-api.sh
```

Aparte, `probar-contrato.py` compara la respuesta real con la forma que leen las pantallas, campo por
campo. Un 200 con un campo de menos deja la vista en su estado de error sin que falle la petición, y
eso no lo ve la prueba de humo:

```bash
CONTRATO_EMAIL=… CONTRATO_CLAVE=… \
CONTRATO_ADMIN_EMAIL=… CONTRATO_ADMIN_CLAVE=… ./devops/scripts/probar-contrato.py
```

Sin las credenciales de administración omite las rutas del panel; también omite las que necesitan
datos que la base no tenga (una historia viva, por ejemplo).

A mano, ruta por ruta:

```bash
# 1. la aplicación arranca y expone las rutas
curl -s http://localhost:8000/openapi.json | python3 -c \
  "import json,sys; print(len(json.load(sys.stdin)['paths']))"

# 2. el token viaja con los dos nombres y la mascota activa queda en SESION
curl -s -X POST http://localhost:8000/api/usuarios/login \
  -H 'Content-Type: application/json' -d '{"email":"…","contrasena":"…"}'

# 3. los adjuntos se alcanzan por /api, que es lo único que reenvía el frontend
curl -s http://localhost:8000/api/adjuntos/salud
```

Prueba de extremo a extremo con lo que ya funciona:

```bash
TOKEN=$(curl -s -X POST http://localhost:8000/api/usuarios/login \
  -H 'Content-Type: application/json' \
  -d '{"email":"prueba.contrato@example.com","contrasena":"secreto12345"}' \
  | python3 -c 'import json,sys; print(json.load(sys.stdin)["token_acceso"])')

curl -s -X POST http://localhost:8000/api/mascota/Crear-Mascota -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' -d '{"nombre":"Luna","nombre_usuario":"luna","especie_id":2}'

curl -s -X POST http://localhost:8000/api/mascota/10/seleccionar -H "Authorization: Bearer $TOKEN"
curl -s -X POST http://localhost:8000/api/publicaciones/Crear -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' -d '{"texto":"Primera publicación"}'
```
