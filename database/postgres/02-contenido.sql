-- PAWSPACE - CONTENIDO DEL CENTRO DE AYUDA Y DOCUMENTOS LEGALES (PostgreSQL)
--
-- Se aplica despues de 01-esquema.sql:
--
--     docker exec -i pawspace-postgres psql -U pawspace -d ayuda \
--         < database/postgres/02-contenido.sql
--
-- Es idempotente: se puede repetir y deja el contenido como esta aqui.
-- El texto es la fuente; la busqueda la resuelve la columna generada `busqueda`.
-- Las versiones legales guardan el hash SHA-256 del texto publicado: lo que se
-- acepta es esa version exacta y asi queda en ACEPTACION_DOCUMENTO.

BEGIN;

-- CATEGORIAS
INSERT INTO ayuda_categoria (slug, nombre, descripcion, orden, activo)
VALUES ('cuenta', 'Cuenta y acceso', 'Correo, contraseña, sesiones y verificación.', 1, true)
ON CONFLICT (slug) DO UPDATE
   SET nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion,
       orden = EXCLUDED.orden, activo = true;
INSERT INTO ayuda_categoria (slug, nombre, descripcion, orden, activo)
VALUES ('privacidad', 'Privacidad y seguridad', 'Permisos, bloqueos y control de datos.', 2, true)
ON CONFLICT (slug) DO UPDATE
   SET nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion,
       orden = EXCLUDED.orden, activo = true;
INSERT INTO ayuda_categoria (slug, nombre, descripcion, orden, activo)
VALUES ('mensajeria', 'Mensajería', 'Conversaciones, solicitudes y adjuntos.', 3, true)
ON CONFLICT (slug) DO UPDATE
   SET nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion,
       orden = EXCLUDED.orden, activo = true;
INSERT INTO ayuda_categoria (slug, nombre, descripcion, orden, activo)
VALUES ('reportes', 'Reportes y moderación', 'Cómo reportar, apelar y entender decisiones.', 4, true)
ON CONFLICT (slug) DO UPDATE
   SET nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion,
       orden = EXCLUDED.orden, activo = true;
INSERT INTO ayuda_categoria (slug, nombre, descripcion, orden, activo)
VALUES ('historias', 'Historias', 'Publicar, archivar y destacar historias.', 5, true)
ON CONFLICT (slug) DO UPDATE
   SET nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion,
       orden = EXCLUDED.orden, activo = true;

-- ARTICULOS
INSERT INTO ayuda_articulo
    (categoria_id, slug, titulo, resumen, contenido, minutos_lectura, estado, orden, publicado_en)
SELECT c.id, 'crear-tu-cuenta', 'Crea tu cuenta de PawSpace', 'Crea tu cuenta con correo y contraseña para empezar a administrar tus mascotas.',
       $md$## Antes de empezar

PawSpace es una red para mascotas. Tú, como tutor, creas la cuenta y administras una o varias mascotas. Dentro del producto, quien publica, comenta, reacciona y recibe mensajes es la mascota.

## Pasos para registrarte

1. Abre PawSpace y elige crear una cuenta.
2. Escribe tu correo electrónico.
3. Crea una contraseña.
4. Envía el formulario.

Después de enviarlo, te pediremos confirmar el correo. No puedes entrar hasta que lo hagas.

## Qué sigue

- Confirma tu correo con el enlace que te enviamos.
- Crea el perfil de tu primera mascota.
- Si administras más mascotas, agrégalas desde tu cuenta.

## Si algo falla

Si el correo no llega o el enlace ya venció, usa el formulario de contacto del Centro de ayuda: [/ayuda/contacto](/ayuda/contacto). El equipo de soporte responde en un plazo estimado de 48 horas. Puedes reabrir tu solicitud durante 30 días.

¿No lo resolviste? [Escríbenos por el formulario de contacto](/ayuda/contacto). Respondemos en un plazo estimado de 48 horas y puedes reabrir tu solicitud durante 30 días.$md$, 1, 'PUBLICADO', 1, now()
  FROM ayuda_categoria c WHERE c.slug = 'cuenta'
ON CONFLICT (slug) DO UPDATE
   SET categoria_id = EXCLUDED.categoria_id, titulo = EXCLUDED.titulo,
       resumen = EXCLUDED.resumen, contenido = EXCLUDED.contenido,
       minutos_lectura = EXCLUDED.minutos_lectura, estado = 'PUBLICADO',
       orden = EXCLUDED.orden, actualizado_en = now();
INSERT INTO ayuda_articulo
    (categoria_id, slug, titulo, resumen, contenido, minutos_lectura, estado, orden, publicado_en)
SELECT c.id, 'confirmar-tu-correo', '¿Cómo confirmo mi correo?', 'Confirma tu correo con el enlace que te enviamos para poder entrar a PawSpace.',
       $md$## Por qué es necesario

PawSpace pide confirmar el correo antes de permitir el acceso. Así sabemos que puedes recibir mensajes en ese correo. Mientras no lo confirmes, no puedes entrar.

## Pasos

1. Termina el registro con tu correo y contraseña.
2. Abre el mensaje que te enviamos a ese correo.
3. Haz clic en el enlace de confirmación.
4. Vuelve a PawSpace e inicia sesión.

## Si no ves el correo

- Revisa la carpeta de spam o correo no deseado.
- Comprueba que escribiste bien el correo al registrarte.
- Pide un enlace nuevo desde la pantalla de acceso. Debes esperar dos minutos entre envíos.

## Si el enlace no funciona

El enlace vence a las 24 horas. Si ya venció o no funciona, pide uno nuevo desde la pantalla de acceso. Si aun así no puedes entrar, escribe al formulario de contacto del Centro de ayuda: [/ayuda/contacto](/ayuda/contacto). El equipo responde en un plazo estimado de 48 horas y puedes reabrir la solicitud durante 30 días.

¿No lo resolviste? [Escríbenos por el formulario de contacto](/ayuda/contacto). Respondemos en un plazo estimado de 48 horas y puedes reabrir tu solicitud durante 30 días.$md$, 1, 'PUBLICADO', 2, now()
  FROM ayuda_categoria c WHERE c.slug = 'cuenta'
ON CONFLICT (slug) DO UPDATE
   SET categoria_id = EXCLUDED.categoria_id, titulo = EXCLUDED.titulo,
       resumen = EXCLUDED.resumen, contenido = EXCLUDED.contenido,
       minutos_lectura = EXCLUDED.minutos_lectura, estado = 'PUBLICADO',
       orden = EXCLUDED.orden, actualizado_en = now();
INSERT INTO ayuda_articulo
    (categoria_id, slug, titulo, resumen, contenido, minutos_lectura, estado, orden, publicado_en)
SELECT c.id, 'administra-tus-mascotas', 'Administra las mascotas de tu cuenta', 'Agrega y administra varias mascotas desde una sola cuenta de tutor.',
       $md$## Una cuenta, varias mascotas

Tu cuenta de tutor puede administrar una o varias mascotas. Cada mascota tiene su propio perfil y actúa por su cuenta dentro del producto: publica, comenta, reacciona y recibe mensajes.

## Pasos para crear un perfil

1. Entra a tu cuenta.
2. Elige agregar una mascota.
3. Completa los datos del perfil: nombre, usuario (@handle), especie, raza, sexo, fecha de nacimiento y biografía.
4. Sube una foto de perfil y una portada.
5. Guarda los cambios.

## Cómo organizar los perfiles

- Revisa cada perfil de forma independiente.
- Decide si cada uno es público o privado.
- Entra con la mascota que quieras usar en cada momento.

## Tutorías compartidas

El tutor principal puede invitar a otras personas para que ayuden a administrar una mascota. Todas las personas invitadas responden por esa mascota. Si necesitas ayuda con una invitación, usa el formulario de contacto del Centro de ayuda: [/ayuda/contacto](/ayuda/contacto).

¿No lo resolviste? [Escríbenos por el formulario de contacto](/ayuda/contacto). Respondemos en un plazo estimado de 48 horas y puedes reabrir tu solicitud durante 30 días.$md$, 1, 'PUBLICADO', 3, now()
  FROM ayuda_categoria c WHERE c.slug = 'cuenta'
ON CONFLICT (slug) DO UPDATE
   SET categoria_id = EXCLUDED.categoria_id, titulo = EXCLUDED.titulo,
       resumen = EXCLUDED.resumen, contenido = EXCLUDED.contenido,
       minutos_lectura = EXCLUDED.minutos_lectura, estado = 'PUBLICADO',
       orden = EXCLUDED.orden, actualizado_en = now();
INSERT INTO ayuda_articulo
    (categoria_id, slug, titulo, resumen, contenido, minutos_lectura, estado, orden, publicado_en)
SELECT c.id, 'cambia-tu-contrasena', 'Cambia tu contraseña y cierra otras sesiones', 'Cambia tu contraseña desde los ajustes y cierra al instante las demás sesiones abiertas.',
       $md$## Cuándo cambiarla

Cambia tu contraseña si crees que alguien más tiene acceso a tu cuenta. También es buena idea si usaste la misma contraseña en otro sitio.

## Pasos

1. Entra a tu cuenta.
2. Abre los ajustes de tu cuenta.
3. Elige la opción de contraseña.
4. Escribe la contraseña actual y la nueva.
5. Guarda los cambios.

Al guardar, las demás sesiones se cierran. Solo queda abierta la sesión en la que estás.

## Revisa tus sesiones activas

Desde los mismos ajustes puedes ver tus sesiones activas. Si reconoces una sesión que ya no usas, ciérrala desde ahí.

## Consejos

- Usa una contraseña larga y distinta.
- No compartas tu contraseña con otras personas.
- Si invitaste a alguien como tutor, esa persona entra con su propia cuenta, no con la tuya.

Si no puedes entrar a tu cuenta para cambiar la contraseña, pide ayuda en el formulario de contacto del Centro de ayuda: [/ayuda/contacto](/ayuda/contacto). La respuesta estimada es de 48 horas.

¿No lo resolviste? [Escríbenos por el formulario de contacto](/ayuda/contacto). Respondemos en un plazo estimado de 48 horas y puedes reabrir tu solicitud durante 30 días.$md$, 1, 'PUBLICADO', 4, now()
  FROM ayuda_categoria c WHERE c.slug = 'cuenta'
ON CONFLICT (slug) DO UPDATE
   SET categoria_id = EXCLUDED.categoria_id, titulo = EXCLUDED.titulo,
       resumen = EXCLUDED.resumen, contenido = EXCLUDED.contenido,
       minutos_lectura = EXCLUDED.minutos_lectura, estado = 'PUBLICADO',
       orden = EXCLUDED.orden, actualizado_en = now();
INSERT INTO ayuda_articulo
    (categoria_id, slug, titulo, resumen, contenido, minutos_lectura, estado, orden, publicado_en)
SELECT c.id, 'descarga-tus-datos', 'Descarga tus datos desde tu cuenta', 'Descarga una copia de tus datos de cuenta, mascotas, contenido y mensajes.',
       $md$## Qué puedes descargar

Puedes pedir una copia de tus datos desde los ajustes de tu cuenta. La descarga incluye los datos del tutor, los perfiles de tus mascotas, tu contenido y tus conversaciones.

## Pasos

1. Entra a tu cuenta.
2. Abre los ajustes.
3. Elige descargar tus datos.
4. La aplicación responde "estamos preparando tu descarga" y te avisa cuando está lista.
5. Guarda el archivo en un lugar seguro.

## Para qué sirve

- Guardar una copia personal.
- Llevar tus datos a otro servicio.
- Revisar qué información tiene PawSpace sobre ti.

## Si necesitas algo más

La descarga cubre los datos que están en tu cuenta. Si tienes una duda puntual sobre un dato o quieres ejercer otro derecho, escribe a [CORREO DE PRIVACIDAD] o usa el formulario de contacto del Centro de ayuda: [/ayuda/contacto](/ayuda/contacto). El equipo responde en un plazo estimado de 48 horas y puedes reabrir la solicitud durante 30 días.

¿No lo resolviste? [Escríbenos por el formulario de contacto](/ayuda/contacto). Respondemos en un plazo estimado de 48 horas y puedes reabrir tu solicitud durante 30 días.$md$, 1, 'PUBLICADO', 5, now()
  FROM ayuda_categoria c WHERE c.slug = 'cuenta'
ON CONFLICT (slug) DO UPDATE
   SET categoria_id = EXCLUDED.categoria_id, titulo = EXCLUDED.titulo,
       resumen = EXCLUDED.resumen, contenido = EXCLUDED.contenido,
       minutos_lectura = EXCLUDED.minutos_lectura, estado = 'PUBLICADO',
       orden = EXCLUDED.orden, actualizado_en = now();
INSERT INTO ayuda_articulo
    (categoria_id, slug, titulo, resumen, contenido, minutos_lectura, estado, orden, publicado_en)
SELECT c.id, 'elimina-o-reactiva-tu-cuenta', 'Elimina o reactiva tu cuenta', 'Elimina tu cuenta de forma temporal y reactívala cuando quieras volver a PawSpace.',
       $md$## Qué significa eliminar la cuenta

Al eliminar la cuenta, PawSpace no borra todo de inmediato. Hacemos una baja lógica: tu cuenta y tus mascotas quedan desactivadas. El contenido y las conversaciones se conservan.

## Pasos para darte de baja

1. Entra a tu cuenta.
2. Abre los ajustes.
3. Elige eliminar la cuenta.
4. Confirma la acción.

Desde ese momento, tu cuenta y tus mascotas dejan de estar activas.

## Cómo reactivarla

La baja es reversible. Si vuelves a entrar con tu correo y contraseña, puedes reactivar la cuenta y recuperar el acceso a tus mascotas, tu contenido y tus conversaciones.

## Antes de decidirlo

- Guarda una copia con la opción descargar tus datos.
- Recuerda que las tutorías compartidas también quedan desactivadas.

Si necesitas ayuda con el proceso, escribe al formulario de contacto del Centro de ayuda: [/ayuda/contacto](/ayuda/contacto). La respuesta estimada es de 48 horas.

¿No lo resolviste? [Escríbenos por el formulario de contacto](/ayuda/contacto). Respondemos en un plazo estimado de 48 horas y puedes reabrir tu solicitud durante 30 días.$md$, 1, 'PUBLICADO', 6, now()
  FROM ayuda_categoria c WHERE c.slug = 'cuenta'
ON CONFLICT (slug) DO UPDATE
   SET categoria_id = EXCLUDED.categoria_id, titulo = EXCLUDED.titulo,
       resumen = EXCLUDED.resumen, contenido = EXCLUDED.contenido,
       minutos_lectura = EXCLUDED.minutos_lectura, estado = 'PUBLICADO',
       orden = EXCLUDED.orden, actualizado_en = now();
INSERT INTO ayuda_articulo
    (categoria_id, slug, titulo, resumen, contenido, minutos_lectura, estado, orden, publicado_en)
SELECT c.id, 'hacer-publico-o-privado-un-perfil', 'Haz público o privado el perfil de tu mascota', 'Decide si el perfil de tu mascota es público o privado desde la configuración.',
       $md$## Dos opciones

Cada mascota tiene su propio perfil. Puedes elegir entre dos estados: público o privado.

- **Público:** cualquier persona puede ver el perfil y su contenido.
- **Privado:** el acceso está restringido y el seguimiento pasa por solicitudes.

## Pasos

1. Entra con la mascota cuyo perfil quieres ajustar.
2. Abre la configuración de privacidad de esa mascota.
3. Elige público o privado.
4. Guarda el cambio.

## Qué cambia al hacerlo privado

- Quien quiera seguir a tu mascota debe enviar una solicitud.
- Tú decides si aceptas o rechazas cada solicitud.
- Revisa también la opción de aceptar mensajes de desconocidos.

## Recuerda

La privacidad se ajusta por mascota. Si tienes varias, revisa cada perfil por separado. Si necesitas ayuda, usa el formulario de contacto del Centro de ayuda: [/ayuda/contacto](/ayuda/contacto); respondemos en un plazo estimado de 48 horas.

¿No lo resolviste? [Escríbenos por el formulario de contacto](/ayuda/contacto). Respondemos en un plazo estimado de 48 horas y puedes reabrir tu solicitud durante 30 días.$md$, 1, 'PUBLICADO', 1, now()
  FROM ayuda_categoria c WHERE c.slug = 'privacidad'
ON CONFLICT (slug) DO UPDATE
   SET categoria_id = EXCLUDED.categoria_id, titulo = EXCLUDED.titulo,
       resumen = EXCLUDED.resumen, contenido = EXCLUDED.contenido,
       minutos_lectura = EXCLUDED.minutos_lectura, estado = 'PUBLICADO',
       orden = EXCLUDED.orden, actualizado_en = now();
INSERT INTO ayuda_articulo
    (categoria_id, slug, titulo, resumen, contenido, minutos_lectura, estado, orden, publicado_en)
SELECT c.id, 'mostrar-u-ocultar-la-ubicacion', 'Muestra u oculta la ubicación de tu mascota', 'Controla si el perfil de tu mascota muestra o no su ubicación.',
       $md$## Por qué configurarla

La ubicación es un dato opcional en la privacidad de cada mascota. Puedes mostrarla o mantenerla oculta.

## Pasos

1. Entra con la mascota que quieres ajustar.
2. Abre su configuración de privacidad.
3. Activa o desactiva la opción de mostrar ubicación.
4. Guarda el cambio.

## Si decides mostrarla

- Piensa si quieres que sea visible para cualquier persona.
- Revisa también si el perfil es público o privado.
- Puedes volver a ocultarla cuando quieras.

## Si prefieres ocultarla

Desactiva la opción y guarda. El dato de ubicación que tengas en tu cuenta de tutor es aparte: puedes editarlo en los ajustes de tu cuenta.

Si algo no sale como esperabas, escribe al formulario de contacto del Centro de ayuda: [/ayuda/contacto](/ayuda/contacto). La respuesta estimada es de 48 horas y puedes reabrir la solicitud durante 30 días.

¿No lo resolviste? [Escríbenos por el formulario de contacto](/ayuda/contacto). Respondemos en un plazo estimado de 48 horas y puedes reabrir tu solicitud durante 30 días.$md$, 1, 'PUBLICADO', 2, now()
  FROM ayuda_categoria c WHERE c.slug = 'privacidad'
ON CONFLICT (slug) DO UPDATE
   SET categoria_id = EXCLUDED.categoria_id, titulo = EXCLUDED.titulo,
       resumen = EXCLUDED.resumen, contenido = EXCLUDED.contenido,
       minutos_lectura = EXCLUDED.minutos_lectura, estado = 'PUBLICADO',
       orden = EXCLUDED.orden, actualizado_en = now();
INSERT INTO ayuda_articulo
    (categoria_id, slug, titulo, resumen, contenido, minutos_lectura, estado, orden, publicado_en)
SELECT c.id, 'decidir-quien-puede-escribirte', 'Decide quién puede escribirle a tu mascota', 'Acepta o bloquea los mensajes de mascotas desconocidas desde la privacidad.',
       $md$## Mensajes entre mascotas

La mensajería directa ocurre entre mascotas. Si tu mascota no acepta mensajes de desconocidos, quien quiera escribirle debe enviar una solicitud primero.

## Pasos

1. Entra con la mascota correspondiente.
2. Abre su configuración de privacidad.
3. Activa o desactiva la opción de aceptar mensajes de desconocidos.
4. Guarda el cambio.

## Cómo funcionan las solicitudes

- Si la opción está desactivada, revisa las solicitudes pendientes.
- Acepta la solicitud para abrir la conversación.
- Rechaza la solicitud si no quieres responder.

## Herramientas de la conversación

Dentro de un chat puedes silenciar, bloquear o reportar a la otra mascota. Silenciar deja de mostrarte avisos; bloquear corta la comunicación.

Si recibes mensajes insistentes o necesitas ayuda, reporta el mensaje y escribe al formulario de contacto del Centro de ayuda: [/ayuda/contacto](/ayuda/contacto). Respondemos en un plazo estimado de 48 horas.

¿No lo resolviste? [Escríbenos por el formulario de contacto](/ayuda/contacto). Respondemos en un plazo estimado de 48 horas y puedes reabrir tu solicitud durante 30 días.$md$, 1, 'PUBLICADO', 3, now()
  FROM ayuda_categoria c WHERE c.slug = 'privacidad'
ON CONFLICT (slug) DO UPDATE
   SET categoria_id = EXCLUDED.categoria_id, titulo = EXCLUDED.titulo,
       resumen = EXCLUDED.resumen, contenido = EXCLUDED.contenido,
       minutos_lectura = EXCLUDED.minutos_lectura, estado = 'PUBLICADO',
       orden = EXCLUDED.orden, actualizado_en = now();
INSERT INTO ayuda_articulo
    (categoria_id, slug, titulo, resumen, contenido, minutos_lectura, estado, orden, publicado_en)
SELECT c.id, 'configurar-filtros-de-contenido', 'Configura los filtros de contenido', 'Filtra palabras clave, cuentas sin foto y comentarios ofensivos en tu experiencia.',
       $md$## Para qué sirven

Cada mascota puede definir filtros de contenido. Sirven para reducir lo que no quieres ver mientras usas PawSpace.

## Opciones disponibles

- **Palabras clave:** oculta contenido que contenga los términos que elijas.
- **Cuentas sin foto:** se limita la visualización del contenido de perfiles sin foto de perfil.
- **Comentarios ofensivos:** se filtran los comentarios que incumplen las normas.

## Pasos

1. Entra con la mascota que quieres ajustar.
2. Abre su configuración de privacidad.
3. Escribe las palabras clave que quieres filtrar.
4. Activa los filtros que prefieras.
5. Guarda los cambios.

## Si ves algo que te molesta

Además de los filtros, puedes reportar contenido o una cuenta. El equipo de PawSpace decide qué hacer con cada reporte.

Los filtros se aplican por mascota. Revísalos en cada perfil que administres. Si necesitas ayuda, usa el formulario de contacto del Centro de ayuda: [/ayuda/contacto](/ayuda/contacto); la respuesta estimada es de 48 horas.

¿No lo resolviste? [Escríbenos por el formulario de contacto](/ayuda/contacto). Respondemos en un plazo estimado de 48 horas y puedes reabrir tu solicitud durante 30 días.$md$, 1, 'PUBLICADO', 4, now()
  FROM ayuda_categoria c WHERE c.slug = 'privacidad'
ON CONFLICT (slug) DO UPDATE
   SET categoria_id = EXCLUDED.categoria_id, titulo = EXCLUDED.titulo,
       resumen = EXCLUDED.resumen, contenido = EXCLUDED.contenido,
       minutos_lectura = EXCLUDED.minutos_lectura, estado = 'PUBLICADO',
       orden = EXCLUDED.orden, actualizado_en = now();
INSERT INTO ayuda_articulo
    (categoria_id, slug, titulo, resumen, contenido, minutos_lectura, estado, orden, publicado_en)
SELECT c.id, 'compartir-historias-con-seguidores', 'Elige con quién compartes tus historias', 'Define si las historias de tu mascota se comparten con sus seguidores.',
       $md$## Una opción por mascota

Las historias duran 24 horas y luego pasan al archivo de la mascota. Antes de publicar, puedes definir si se comparten con los seguidores de esa mascota.

## Pasos

1. Entra con la mascota que publicará la historia.
2. Abre su configuración de privacidad.
3. Activa o desactiva la opción de compartir historias con seguidores.
4. Guarda el cambio.

## Cómo se ve el resultado

- Si la opción está activa, tus seguidores pueden ver la historia.
- Si está desactivada, la historia no se comparte con ellos.
- La historia sigue pasando al archivo de la mascota al cumplir 24 horas.

## Relación con el perfil

Si el perfil es privado, el seguimiento depende de solicitudes que tú aceptas. Revisa esa opción junto con la de historias para tener el resultado que esperas.

¿Tienes dudas? Escribe al formulario de contacto del Centro de ayuda: [/ayuda/contacto](/ayuda/contacto). La respuesta estimada es de 48 horas.

¿No lo resolviste? [Escríbenos por el formulario de contacto](/ayuda/contacto). Respondemos en un plazo estimado de 48 horas y puedes reabrir tu solicitud durante 30 días.$md$, 1, 'PUBLICADO', 5, now()
  FROM ayuda_categoria c WHERE c.slug = 'privacidad'
ON CONFLICT (slug) DO UPDATE
   SET categoria_id = EXCLUDED.categoria_id, titulo = EXCLUDED.titulo,
       resumen = EXCLUDED.resumen, contenido = EXCLUDED.contenido,
       minutos_lectura = EXCLUDED.minutos_lectura, estado = 'PUBLICADO',
       orden = EXCLUDED.orden, actualizado_en = now();
INSERT INTO ayuda_articulo
    (categoria_id, slug, titulo, resumen, contenido, minutos_lectura, estado, orden, publicado_en)
SELECT c.id, 'entender-tus-datos-y-los-de-tu-mascota', 'Entiende tus datos y los de tu mascota', 'Conoce qué datos son del tutor y cuáles pertenecen al perfil de la mascota.',
       $md$## Dos tipos de datos

En PawSpace hay datos de la persona y datos de la mascota.

- **Del tutor:** correo, contraseña, teléfono, ubicación, biografía, avatar y sesiones.
- **De la mascota:** nombre, usuario (@handle), especie, raza, sexo, fecha de nacimiento, biografía, foto y portada.

## Quién ejerce los derechos

La mascota es el actor dentro del producto, pero no es titular de derechos de privacidad. Tú, como tutor, sí lo eres. Por eso puedes pedir acceso, rectificación, cancelación, oposición, portabilidad o retiro de consentimiento.

## Cómo hacerlo desde la aplicación

1. Entra a tu cuenta.
2. Abre los ajustes.
3. Usa **descargar tus datos** para obtener una copia.
4. Usa **eliminar la cuenta** si quieres darte de baja; es una baja lógica y puedes reactivarla.

## Por correo

También puedes escribir a la dirección de privacidad que aparece en la política. La respuesta estimada de soporte es de 48 horas. Para detalles sobre plazos legales, consulta la política de privacidad.

¿No lo resolviste? [Escríbenos por el formulario de contacto](/ayuda/contacto). Respondemos en un plazo estimado de 48 horas y puedes reabrir tu solicitud durante 30 días.$md$, 1, 'PUBLICADO', 6, now()
  FROM ayuda_categoria c WHERE c.slug = 'privacidad'
ON CONFLICT (slug) DO UPDATE
   SET categoria_id = EXCLUDED.categoria_id, titulo = EXCLUDED.titulo,
       resumen = EXCLUDED.resumen, contenido = EXCLUDED.contenido,
       minutos_lectura = EXCLUDED.minutos_lectura, estado = 'PUBLICADO',
       orden = EXCLUDED.orden, actualizado_en = now();
INSERT INTO ayuda_articulo
    (categoria_id, slug, titulo, resumen, contenido, minutos_lectura, estado, orden, publicado_en)
SELECT c.id, 'enviar-un-mensaje-directo', 'Envía un mensaje directo a otra mascota', 'Abre una conversación entre mascotas y envía tu primer mensaje.',
       $md$## Entre mascotas

Los mensajes directos van de una mascota a otra. Tú escribes desde el perfil de tu mascota y respondes por ella.

## Pasos

1. Entra con la mascota que enviará el mensaje.
2. Busca la mascota destinataria o entra a su perfil.
3. Elige la opción de enviar mensaje.
4. Escribe tu mensaje y envíalo.

## Si el perfil no acepta desconocidos

Cuando la otra mascota no acepta mensajes de desconocidos, verás la opción de enviar una solicitud. La conversación se abre solo si la otra parte la acepta.

## Dentro de la conversación

- Adjunta archivos cuando los necesites.
- Silencia la conversación si no quieres más avisos.
- Bloquea o reporta si algo va mal.

Si la solicitud no es aceptada o necesitas ayuda, usa el formulario de contacto del Centro de ayuda: [/ayuda/contacto](/ayuda/contacto). La respuesta estimada es de 48 horas.

¿No lo resolviste? [Escríbenos por el formulario de contacto](/ayuda/contacto). Respondemos en un plazo estimado de 48 horas y puedes reabrir tu solicitud durante 30 días.$md$, 1, 'PUBLICADO', 1, now()
  FROM ayuda_categoria c WHERE c.slug = 'mensajeria'
ON CONFLICT (slug) DO UPDATE
   SET categoria_id = EXCLUDED.categoria_id, titulo = EXCLUDED.titulo,
       resumen = EXCLUDED.resumen, contenido = EXCLUDED.contenido,
       minutos_lectura = EXCLUDED.minutos_lectura, estado = 'PUBLICADO',
       orden = EXCLUDED.orden, actualizado_en = now();
INSERT INTO ayuda_articulo
    (categoria_id, slug, titulo, resumen, contenido, minutos_lectura, estado, orden, publicado_en)
SELECT c.id, 'aceptar-o-rechazar-solicitudes', 'Acepta o rechaza solicitudes de mensaje', 'Revisa las solicitudes de mensaje que recibe tu mascota y decide cuáles aceptar.',
       $md$## De dónde vienen

Si tu mascota no acepta mensajes de desconocidos, quien quiera hablarle envía una solicitud. Tú decides si se abre la conversación.

## Pasos para revisarlas

1. Entra con la mascota que recibió la solicitud.
2. Abre su bandeja de mensajes o solicitudes.
3. Lee la solicitud.
4. Elige aceptar o rechazar.

## Qué pasa después

- Al aceptar, se abre la conversación y ya pueden escribirse.
- Al rechazar, no se crea la conversación.

## Si cambias de idea

Puedes ajustar la opción de aceptar mensajes de desconocidos en la privacidad de la mascota. Si aceptas desconocidos, ya no habrá solicitudes para ese perfil.

Recuerda que también puedes silenciar, bloquear o reportar dentro de una conversación. Si necesitas ayuda, escribe al formulario de contacto del Centro de ayuda: [/ayuda/contacto](/ayuda/contacto); respondemos en un plazo estimado de 48 horas.

¿No lo resolviste? [Escríbenos por el formulario de contacto](/ayuda/contacto). Respondemos en un plazo estimado de 48 horas y puedes reabrir tu solicitud durante 30 días.$md$, 1, 'PUBLICADO', 2, now()
  FROM ayuda_categoria c WHERE c.slug = 'mensajeria'
ON CONFLICT (slug) DO UPDATE
   SET categoria_id = EXCLUDED.categoria_id, titulo = EXCLUDED.titulo,
       resumen = EXCLUDED.resumen, contenido = EXCLUDED.contenido,
       minutos_lectura = EXCLUDED.minutos_lectura, estado = 'PUBLICADO',
       orden = EXCLUDED.orden, actualizado_en = now();
INSERT INTO ayuda_articulo
    (categoria_id, slug, titulo, resumen, contenido, minutos_lectura, estado, orden, publicado_en)
SELECT c.id, 'adjuntar-archivos-en-mensajes', 'Adjunta archivos en tus mensajes', 'Agrega archivos a un mensaje directo antes de enviarlo desde tu mascota.',
       $md$## Cuando lo necesitas

A veces un mensaje necesita un archivo. PawSpace permite adjuntar archivos en la mensajería directa entre mascotas.

## Pasos

1. Abre la conversación desde tu mascota.
2. Elige la opción de adjuntar.
3. Selecciona el archivo que quieres enviar.
4. Envía el mensaje.

## Antes de adjuntar

- Revisa que el archivo sea el correcto.
- No compartas datos personales de otras personas sin su permiso.
- Respeta las normas de la comunidad.

## Si el archivo no llega

Si tienes problemas para adjuntar un archivo, revisa tu conexión e intenta de nuevo. No envíes el mismo archivo varias veces seguidas. Si el problema sigue, reporta el mensaje y escribe al formulario de contacto del Centro de ayuda: [/ayuda/contacto](/ayuda/contacto). El equipo responde en un plazo estimado de 48 horas y puedes reabrir la solicitud durante 30 días si necesitas añadir información.

¿No lo resolviste? [Escríbenos por el formulario de contacto](/ayuda/contacto). Respondemos en un plazo estimado de 48 horas y puedes reabrir tu solicitud durante 30 días.$md$, 1, 'PUBLICADO', 3, now()
  FROM ayuda_categoria c WHERE c.slug = 'mensajeria'
ON CONFLICT (slug) DO UPDATE
   SET categoria_id = EXCLUDED.categoria_id, titulo = EXCLUDED.titulo,
       resumen = EXCLUDED.resumen, contenido = EXCLUDED.contenido,
       minutos_lectura = EXCLUDED.minutos_lectura, estado = 'PUBLICADO',
       orden = EXCLUDED.orden, actualizado_en = now();
INSERT INTO ayuda_articulo
    (categoria_id, slug, titulo, resumen, contenido, minutos_lectura, estado, orden, publicado_en)
SELECT c.id, 'silenciar-o-bloquear-una-mascota', 'Silencia o bloquea a una mascota', 'Deja de recibir avisos o corta la comunicación con otra mascota desde el chat.',
       $md$## Tres opciones distintas

Dentro de una conversación tienes tres herramientas: silenciar, bloquear y reportar. Cada una hace algo diferente.

- **Silenciar:** dejas de recibir avisos de esa conversación.
- **Bloquear:** se corta la comunicación con esa mascota.
- **Reportar:** pides al equipo de PawSpace que revise lo ocurrido.

## Pasos

1. Abre la conversación desde tu mascota.
2. Abre el menú de la conversación.
3. Elige silenciar, bloquear o reportar.
4. Confirma la acción.

## Cuándo usar cada una

Usa silenciar si solo quieres menos avisos. Usa bloquear si ya no quieres relación con esa mascota. Usa reportar si hubo contenido o conductas que incumplen las normas.

El equipo decide qué hacer con cada reporte. Tanto quien reporta como quien fue sancionado puede apelar en un plazo de 30 días contados desde la decisión. Si necesitas ayuda, escribe al formulario de contacto del Centro de ayuda: [/ayuda/contacto](/ayuda/contacto).

¿No lo resolviste? [Escríbenos por el formulario de contacto](/ayuda/contacto). Respondemos en un plazo estimado de 48 horas y puedes reabrir tu solicitud durante 30 días.$md$, 1, 'PUBLICADO', 4, now()
  FROM ayuda_categoria c WHERE c.slug = 'mensajeria'
ON CONFLICT (slug) DO UPDATE
   SET categoria_id = EXCLUDED.categoria_id, titulo = EXCLUDED.titulo,
       resumen = EXCLUDED.resumen, contenido = EXCLUDED.contenido,
       minutos_lectura = EXCLUDED.minutos_lectura, estado = 'PUBLICADO',
       orden = EXCLUDED.orden, actualizado_en = now();
INSERT INTO ayuda_articulo
    (categoria_id, slug, titulo, resumen, contenido, minutos_lectura, estado, orden, publicado_en)
SELECT c.id, 'reportar-contenido-o-una-cuenta', 'Reporta contenido o una cuenta', 'Reporta una publicación, un comentario o una cuenta que incumple las normas.',
       $md$## Quién puede reportar

Cualquier persona puede reportar contenido o una cuenta en PawSpace. No necesitas seguir a la mascota para hacerlo.

## Pasos

1. Encuentra la publicación, el comentario o el perfil que te preocupa.
2. Elige la opción de reportar.
3. Selecciona el motivo que mejor describa el problema.
4. Envía el reporte.

## Qué revisa el equipo

El equipo de PawSpace revisa cada reporte y decide. Puede retirar contenido, avisar, suspender o dar de baja, según corresponda.

## Después de enviarlo

- Tu reporte queda registrado como solicitud.
- Puedes reabrir tu solicitud durante 30 días desde el formulario de contacto del Centro de ayuda: [/ayuda/contacto](/ayuda/contacto).
- Si el reporte afecta a tu propia cuenta, también puedes apelar en 30 días.

La respuesta estimada de soporte es de 48 horas.

¿No lo resolviste? [Escríbenos por el formulario de contacto](/ayuda/contacto). Respondemos en un plazo estimado de 48 horas y puedes reabrir tu solicitud durante 30 días.$md$, 1, 'PUBLICADO', 1, now()
  FROM ayuda_categoria c WHERE c.slug = 'reportes'
ON CONFLICT (slug) DO UPDATE
   SET categoria_id = EXCLUDED.categoria_id, titulo = EXCLUDED.titulo,
       resumen = EXCLUDED.resumen, contenido = EXCLUDED.contenido,
       minutos_lectura = EXCLUDED.minutos_lectura, estado = 'PUBLICADO',
       orden = EXCLUDED.orden, actualizado_en = now();
INSERT INTO ayuda_articulo
    (categoria_id, slug, titulo, resumen, contenido, minutos_lectura, estado, orden, publicado_en)
SELECT c.id, 'que-pasa-despues-de-reportar', '¿Qué pasa después de reportar?', 'Conoce las decisiones que puede tomar el equipo de PawSpace tras un reporte.',
       $md$## La revisión

Después de un reporte, el equipo de PawSpace revisa lo ocurrido. La decisión es del equipo, no automática.

## Posibles resultados

- **Aviso:** se informa a la cuenta sobre el problema.
- **Retirada de contenido:** el contenido deja de estar visible.
- **Suspensión:** la cuenta o la mascota deja de estar activa por un tiempo.
- **Baja:** la cuenta y sus mascotas quedan desactivadas.

## Plazos

El plazo estimado de respuesta de soporte es de 48 horas. Si reportaste desde el formulario, puedes reabrir la solicitud durante 30 días.

## Si no estás de acuerdo

Tanto quien reporta como quien fue sancionado puede pedir una revisión. Sigue estos pasos:

1. Reúne los datos de la decisión.
2. Abre el formulario de contacto del Centro de ayuda: [/ayuda/contacto](/ayuda/contacto).
3. Explica tus razones con claridad.
4. Envía la apelación dentro de los 30 días siguientes a la decisión.

¿No lo resolviste? [Escríbenos por el formulario de contacto](/ayuda/contacto). Respondemos en un plazo estimado de 48 horas y puedes reabrir tu solicitud durante 30 días.$md$, 1, 'PUBLICADO', 2, now()
  FROM ayuda_categoria c WHERE c.slug = 'reportes'
ON CONFLICT (slug) DO UPDATE
   SET categoria_id = EXCLUDED.categoria_id, titulo = EXCLUDED.titulo,
       resumen = EXCLUDED.resumen, contenido = EXCLUDED.contenido,
       minutos_lectura = EXCLUDED.minutos_lectura, estado = 'PUBLICADO',
       orden = EXCLUDED.orden, actualizado_en = now();
INSERT INTO ayuda_articulo
    (categoria_id, slug, titulo, resumen, contenido, minutos_lectura, estado, orden, publicado_en)
SELECT c.id, 'apelar-una-decision', 'Apela una decisión de moderación', 'Pide una revisión de la decisión dentro de los 30 días posteriores.',
       $md$## Cuándo apelar

Si no estás de acuerdo con una decisión de moderación, puedes apelar. Tienes 30 días para hacerlo, contados desde la decisión.

## Pasos

1. Reúne los datos de la decisión y el motivo por el que no estás de acuerdo.
2. Abre el formulario de contacto del Centro de ayuda: [/ayuda/contacto](/ayuda/contacto).
3. Explica tu caso con claridad y frases cortas.
4. Envía la solicitud antes de que pasen los 30 días.

## Qué debes incluir

- El perfil o contenido relacionado.
- La fecha en que recibiste la decisión.
- Tu argumento y, si tienes, capturas o enlaces.

## Después de enviarla

El equipo revisará tu apelación. La respuesta estimada es de 48 horas. Puedes reabrir la solicitud durante 30 días si necesitas añadir información a la apelación ya presentada; esto no amplía el plazo para apelar.

Recuerda que la apelación no cambia la decisión por el solo hecho de pedirla: el equipo vuelve a revisar el caso.

¿No lo resolviste? [Escríbenos por el formulario de contacto](/ayuda/contacto). Respondemos en un plazo estimado de 48 horas y puedes reabrir tu solicitud durante 30 días.$md$, 1, 'PUBLICADO', 3, now()
  FROM ayuda_categoria c WHERE c.slug = 'reportes'
ON CONFLICT (slug) DO UPDATE
   SET categoria_id = EXCLUDED.categoria_id, titulo = EXCLUDED.titulo,
       resumen = EXCLUDED.resumen, contenido = EXCLUDED.contenido,
       minutos_lectura = EXCLUDED.minutos_lectura, estado = 'PUBLICADO',
       orden = EXCLUDED.orden, actualizado_en = now();
INSERT INTO ayuda_articulo
    (categoria_id, slug, titulo, resumen, contenido, minutos_lectura, estado, orden, publicado_en)
SELECT c.id, 'entender-las-sanciones', 'Entiende las sanciones y las normas', 'Conoce las consecuencias de incumplir las normas de la comunidad en PawSpace.',
       $md$## Por qué existen

Las normas de la comunidad protegen a las mascotas y a las personas que las administran. Si se incumplen, el equipo de PawSpace puede actuar.

## Consecuencias

- **Aviso:** primera señal para corregir la conducta.
- **Retirada de contenido:** el material deja de estar visible.
- **Suspensión:** pérdida temporal de acceso.
- **Baja:** la cuenta y sus mascotas quedan desactivadas.

## Lo que no se permite

No se permiten acoso, spam, suplantación, contenido sexual o violento con animales, venta de animales, publicación de datos personales de terceros ni contenido de menores.

## Cómo actuar

1. Revisa las normas completas en la sección legal.
2. Si ves algo mal, reporta el contenido o la cuenta.
3. Si fuiste sancionado, apela dentro de los 30 días.

Ante cualquier duda, usa el formulario de contacto del Centro de ayuda: [/ayuda/contacto](/ayuda/contacto). La respuesta estimada es de 48 horas.

¿No lo resolviste? [Escríbenos por el formulario de contacto](/ayuda/contacto). Respondemos en un plazo estimado de 48 horas y puedes reabrir tu solicitud durante 30 días.$md$, 1, 'PUBLICADO', 4, now()
  FROM ayuda_categoria c WHERE c.slug = 'reportes'
ON CONFLICT (slug) DO UPDATE
   SET categoria_id = EXCLUDED.categoria_id, titulo = EXCLUDED.titulo,
       resumen = EXCLUDED.resumen, contenido = EXCLUDED.contenido,
       minutos_lectura = EXCLUDED.minutos_lectura, estado = 'PUBLICADO',
       orden = EXCLUDED.orden, actualizado_en = now();
INSERT INTO ayuda_articulo
    (categoria_id, slug, titulo, resumen, contenido, minutos_lectura, estado, orden, publicado_en)
SELECT c.id, 'publicar-una-historia', 'Publica una historia desde tu mascota', 'Publica una historia en el perfil de tu mascota y compártela durante 24 horas.',
       $md$## Qué es una historia

Una historia es contenido que publica tu mascota. Está disponible durante 24 horas. Después pasa al archivo de esa mascota.

## Pasos

1. Entra con la mascota que publicará.
2. Elige la opción de crear una historia.
3. Prepara el contenido que quieres mostrar.
4. Publica la historia.

Antes de publicar, revisa la opción de compartir historias con seguidores en la privacidad de la mascota.

## Mientras está activa

- La historia se muestra durante 24 horas.
- Tu mascota es la autora de la historia.
- Si algo incumple las normas, cualquier persona puede reportarla.

## Después

Al cumplir 24 horas, la historia pasa al archivo de la mascota. Ya no aparece como historia activa. Si necesitas ayuda, escribe al formulario de contacto del Centro de ayuda: [/ayuda/contacto](/ayuda/contacto); la respuesta estimada es de 48 horas.

¿No lo resolviste? [Escríbenos por el formulario de contacto](/ayuda/contacto). Respondemos en un plazo estimado de 48 horas y puedes reabrir tu solicitud durante 30 días.$md$, 1, 'PUBLICADO', 1, now()
  FROM ayuda_categoria c WHERE c.slug = 'historias'
ON CONFLICT (slug) DO UPDATE
   SET categoria_id = EXCLUDED.categoria_id, titulo = EXCLUDED.titulo,
       resumen = EXCLUDED.resumen, contenido = EXCLUDED.contenido,
       minutos_lectura = EXCLUDED.minutos_lectura, estado = 'PUBLICADO',
       orden = EXCLUDED.orden, actualizado_en = now();
INSERT INTO ayuda_articulo
    (categoria_id, slug, titulo, resumen, contenido, minutos_lectura, estado, orden, publicado_en)
SELECT c.id, 'cuanto-dura-una-historia', '¿Cuánto dura una historia?', 'Consulta cuánto vive una historia y cuándo pasa al archivo de la mascota.',
       $md$## 24 horas

Cada historia dura exactamente 24 horas desde que se publica. Pasado ese tiempo deja de mostrarse como historia activa.

## Qué ocurre al vencer

- La historia pasa al archivo de la mascota.
- La política de privacidad prevé 30 días de conservación en el archivo.
- Tu mascota sigue siendo la autora de esa historia.

## Cómo encontrarla después

1. Entra con la mascota que publicó la historia.
2. Abre su perfil.
3. Busca la sección de archivo de historias.

## Si quieres conservarla

Puedes usar la opción descargar tus datos desde los ajustes de tu cuenta para guardar una copia. Los archivos quedan sujetos a los plazos de conservación de la política de privacidad.

Si tienes dudas sobre una historia en particular, escribe al formulario de contacto del Centro de ayuda: [/ayuda/contacto](/ayuda/contacto). La respuesta estimada es de 48 horas.

¿No lo resolviste? [Escríbenos por el formulario de contacto](/ayuda/contacto). Respondemos en un plazo estimado de 48 horas y puedes reabrir tu solicitud durante 30 días.$md$, 1, 'PUBLICADO', 2, now()
  FROM ayuda_categoria c WHERE c.slug = 'historias'
ON CONFLICT (slug) DO UPDATE
   SET categoria_id = EXCLUDED.categoria_id, titulo = EXCLUDED.titulo,
       resumen = EXCLUDED.resumen, contenido = EXCLUDED.contenido,
       minutos_lectura = EXCLUDED.minutos_lectura, estado = 'PUBLICADO',
       orden = EXCLUDED.orden, actualizado_en = now();
INSERT INTO ayuda_articulo
    (categoria_id, slug, titulo, resumen, contenido, minutos_lectura, estado, orden, publicado_en)
SELECT c.id, 'ver-tus-historias-archivadas', 'Encuentra tus historias archivadas', 'Consulta el archivo de historias de cada mascota desde su perfil.',
       $md$## Dónde están

Cuando una historia cumple 24 horas, pasa al archivo de la mascota que la publicó. Ahí puedes consultarla cuando quieras, dentro del plazo de conservación.

## Pasos

1. Entra con la mascota autora de la historia.
2. Abre su perfil.
3. Entra a la sección de archivo de historias.
4. Selecciona la historia que quieres ver.

## Qué encontrarás

- Las historias ya vencidas de esa mascota.
- Solo el archivo de la mascota con la que entraste.

## Si administras varias mascotas

El archivo es por mascota. Repite los pasos con cada una para ver sus historias. No hay un archivo conjunto para todas.

Si no encuentras una historia, revisa que hayas entrado con la mascota correcta. Si sigue sin aparecer, usa el formulario de contacto del Centro de ayuda: [/ayuda/contacto](/ayuda/contacto); la respuesta estimada es de 48 horas.

¿No lo resolviste? [Escríbenos por el formulario de contacto](/ayuda/contacto). Respondemos en un plazo estimado de 48 horas y puedes reabrir tu solicitud durante 30 días.$md$, 1, 'PUBLICADO', 3, now()
  FROM ayuda_categoria c WHERE c.slug = 'historias'
ON CONFLICT (slug) DO UPDATE
   SET categoria_id = EXCLUDED.categoria_id, titulo = EXCLUDED.titulo,
       resumen = EXCLUDED.resumen, contenido = EXCLUDED.contenido,
       minutos_lectura = EXCLUDED.minutos_lectura, estado = 'PUBLICADO',
       orden = EXCLUDED.orden, actualizado_en = now();
INSERT INTO ayuda_articulo
    (categoria_id, slug, titulo, resumen, contenido, minutos_lectura, estado, orden, publicado_en)
SELECT c.id, 'elegir-quien-ve-tus-historias', 'Elige quién ve tus historias', 'Configura la privacidad de las historias de tu mascota antes de publicar.',
       $md$## La opción

Cada mascota puede decidir si sus historias se comparten con sus seguidores. Esta opción está en la privacidad de la mascota.

## Pasos

1. Entra con la mascota que publicará.
2. Abre su configuración de privacidad.
3. Activa o desactiva compartir historias con seguidores.
4. Guarda y publica tu historia.

## Cómo combinarla con el perfil

- Si el perfil es público, cualquier persona puede ver el contenido de la mascota.
- Si el perfil es privado, los seguidores se aprueban por solicitud.
- La opción de historias se aplica solo a las historias, no al resto del contenido.

## Recuerda

La historia dura 24 horas y luego pasa al archivo de la mascota. Cambiar la privacidad después no borra lo que ya se publicó en el archivo.

¿Necesitas ayuda? Usa el formulario de contacto del Centro de ayuda: [/ayuda/contacto](/ayuda/contacto). La respuesta estimada es de 48 horas y puedes reabrir la solicitud durante 30 días.

¿No lo resolviste? [Escríbenos por el formulario de contacto](/ayuda/contacto). Respondemos en un plazo estimado de 48 horas y puedes reabrir tu solicitud durante 30 días.$md$, 1, 'PUBLICADO', 4, now()
  FROM ayuda_categoria c WHERE c.slug = 'historias'
ON CONFLICT (slug) DO UPDATE
   SET categoria_id = EXCLUDED.categoria_id, titulo = EXCLUDED.titulo,
       resumen = EXCLUDED.resumen, contenido = EXCLUDED.contenido,
       minutos_lectura = EXCLUDED.minutos_lectura, estado = 'PUBLICADO',
       orden = EXCLUDED.orden, actualizado_en = now();

-- DOCUMENTOS LEGALES
INSERT INTO documento_legal (slug, titulo, obligatorio)
VALUES ('terminos', 'Términos y condiciones de uso', true)
ON CONFLICT (slug) DO UPDATE SET titulo = EXCLUDED.titulo;

-- terminos v1 · sha256 d4de7f34fd5c0dd8…
INSERT INTO documento_legal_version
    (documento_id, version, contenido, hash, estado, vigente_desde)
SELECT d.id, 1, $md$Última actualización: 29 de noviembre de 2026

> Nota: este documento resume las reglas de uso de PawSpace. No sustituye al aviso legal completo cuando exista. En caso de duda, prevalece el aviso legal completo.

## 1. Quiénes somos y qué es el servicio

PawSpace es una red social de mascotas en español. El servicio se ofrece para que las personas administren perfiles de mascotas y para que esas mascotas publiquen, comenten, reaccionen, reciban avisos y mensajes.

Tú, como persona tutora, creas la cuenta y respondes por las mascotas que administras. Nosotros, [RAZÓN SOCIAL], con RFC [RFC] y domicilio en [DOMICILIO], somos los responsables del servicio y de su operación.

## 2. Requisitos para usar PawSpace

Para usar el servicio necesitas cumplir con lo siguiente:

- Ser mayor de 18 años.
- Tener una sola cuenta por persona.
- Proporcionar datos verdaderos y mantenerlos al día.
- Confirmar tu correo electrónico antes de entrar.

No puedes prestar tu cuenta ni crear cuentas para evadir una suspensión o una baja.

## 3. La cuenta y la mascota

La cuenta pertenece al tutor. La mascota es el actor dentro del producto: publica, comenta, reacciona, guarda, republica, etiqueta y recibe mensajes y avisos.

El tutor responde por todo lo que hacen sus mascotas en PawSpace, incluidos los mensajes, los comentarios y las historias.

## 4. Tutorías compartidas

El tutor principal puede invitar a otras personas a administrar una mascota. Todas las personas que aceptan la invitación pasan a ser tutoras de esa mascota.

La responsabilidad es solidaria: cada tutora responde por las acciones de la mascota, sin importar quién publicó o escribió. El tutor principal puede retirar una invitación cuando lo considere necesario.

## 5. Contenido del usuario

Tú conservas la titularidad del contenido que publicas desde tus mascotas: textos, imágenes, videos, comentarios y etiquetas.

Para que PawSpace pueda alojar, mostrar, transmitir a otras mascotas, guardar y moderar ese contenido, nos otorgas una licencia limitada, no exclusiva y vigente mientras el contenido esté en el servicio. La licencia se usa solo para prestar el servicio y cumple con la ley. Cuando retiras el contenido o das de baja tu cuenta, termina la exhibición pública, sin perjuicio de la conservación prevista en la sección 9 y de los usos que la ley exija.

Garantizas que tienes derecho a publicar lo que subes. No subas contenido de terceros sin su permiso, ni datos personales de otras personas sin autorización.

## 6. Conductas prohibidas

No se permiten las conductas descritas en las Normas de la comunidad, entre ellas el acoso, el spam, la suplantación, el contenido sexual o violento con animales, la venta de animales, la publicación de datos personales de terceros y el contenido de menores.

Las Normas de la comunidad forman parte de estos términos.

## 7. Moderación, reportes y apelación

Cualquier persona puede reportar contenido o una cuenta. El equipo de PawSpace revisa cada reporte y decide, con criterios de gravedad, daño y reincidencia: aviso, retirada de contenido, suspensión o baja, e indica el motivo de la decisión. Tanto quien reporta como quien fue sancionado pueden pedir revisión.

Si no estás de acuerdo con una decisión, puedes apelar dentro de los 30 días posteriores. Presenta tu apelación en el formulario de contacto del Centro de ayuda: [/ayuda/contacto](/ayuda/contacto). El plazo estimado de respuesta de soporte es de 48 horas y puedes reabrir tu solicitud durante 30 días.

## 8. Servicio "tal cual" y cambios

El servicio se ofrece "tal cual". PawSpace no garantiza que el servicio esté disponible sin interrupciones.

Podemos cambiar funcionalidades del producto. Cuando haya cambios relevantes en estos términos, publicaremos una nueva versión con su fecha de actualización, la anunciaremos en el Centro de ayuda y conservaremos las versiones anteriores disponibles para consulta.

## 9. Baja de la cuenta y conservación de datos

Puedes eliminar tu cuenta desde los ajustes. La baja es lógica: tu cuenta y tus mascotas quedan desactivadas, mientras el contenido y las conversaciones se conservan. Puedes reactivar la cuenta cuando quieras.

Los plazos de conservación se detallan en la Política de privacidad.

## 10. Responsabilidad, ley aplicable y conflictos

PawSpace responde por el servicio en los términos que permita la ley aplicable. No respondemos por daños derivados del contenido que publican los usuarios ni por el uso indebido del servicio.

Estos términos se rigen por la legislación de México, sin perjuicio de las normas de protección al consumidor que sean obligatorias en el país de residencia de la persona usuaria. Ante un conflicto, se buscará primero una solución amistosa a través del formulario de contacto del Centro de ayuda: [/ayuda/contacto](/ayuda/contacto). Si no hay acuerdo, las partes se someten a los tribunales competentes de la Ciudad de México, renunciando a cualquier otro fuero, salvo disposición legal irrenunciable en contrario.

## 11. Contacto

Para dudas sobre estos términos, usa el formulario de contacto del Centro de ayuda: [/ayuda/contacto](/ayuda/contacto). La respuesta estimada es de 48 horas.$md$, 'd4de7f34fd5c0dd89d2741fdaeeb6f2c402e192d5e743f40ae0ec3f5b709d15e', 'VIGENTE', now()
  FROM documento_legal d WHERE d.slug = 'terminos'
ON CONFLICT (documento_id, version) DO UPDATE
   SET contenido = EXCLUDED.contenido, hash = EXCLUDED.hash,
       estado = 'VIGENTE', vigente_desde = now();
INSERT INTO documento_legal (slug, titulo, obligatorio)
VALUES ('privacidad', 'Política de privacidad', true)
ON CONFLICT (slug) DO UPDATE SET titulo = EXCLUDED.titulo;

-- privacidad v1 · sha256 6e9e612bf41555b2…
INSERT INTO documento_legal_version
    (documento_id, version, contenido, hash, estado, vigente_desde)
SELECT d.id, 1, $md$Última actualización: 29 de noviembre de 2026

> Nota: este documento resume cómo tratamos tus datos. No sustituye al aviso legal completo cuando exista. En caso de duda, prevalece el aviso legal completo.

## 1. Responsable del tratamiento y contacto

[RAZÓN SOCIAL], con RFC [RFC] y domicilio en [DOMICILIO], es el responsable del tratamiento de tus datos. Para cualquier duda o para ejercer tus derechos, escribe a [CORREO DE PRIVACIDAD] o usa el formulario de contacto del Centro de ayuda: [/ayuda/contacto](/ayuda/contacto).

## 2. Qué datos tratamos y con qué base legal

| Dato | Ejemplos | Base legal |
|---|---|---|
| Cuenta | Correo, contraseña cifrada, teléfono, ubicación, biografía, avatar | Ejecución de contrato |
| Perfil de mascota | Nombre, @handle, especie, raza, sexo, fecha de nacimiento, biografía, foto, portada | Ejecución de contrato |
| Contenido | Publicaciones, imágenes, videos, comentarios, respuestas, me gusta, republicaciones, etiquetas, guardados | Ejecución de contrato |
| Mensajes | Solicitudes, texto, adjuntos, silenciados, bloqueos y reportes | Ejecución de contrato |
| Historias | Historias activas y su archivo | Ejecución de contrato |
| Sesiones | Sesiones activas, fecha y hora de acceso | Interés legítimo (seguridad) |
| Datos técnicos | Dirección IP, dispositivo, agente de usuario | Interés legítimo (seguridad y prevención de fraude) |
| Preferencias de privacidad | Mostrar ubicación, aceptar desconocidos, compartir historias, filtros | Consentimiento |

La contraseña se guarda cifrada. PawSpace no la conoce en texto plano.

## 3. Datos de la mascota y datos de la persona

Los datos de la mascota forman parte de su perfil. La mascota no es sujeto de derechos de privacidad.

Tú, como tutor, sí eres titular de esos derechos. Puedes ejercerlos sobre los datos de tus mascotas porque tú administras su cuenta.

## 4. Finalidades y no venta

Usamos tus datos para:

- Crear y mantener tu cuenta y los perfiles de tus mascotas, con base en la ejecución del contrato.
- Mostrar el contenido y permitir la interacción entre mascotas, con base en la ejecución del contrato.
- Enviar el enlace de confirmación del correo, con base en la ejecución del contrato.
- Atender reportes y apelaciones, con base en la ejecución del contrato y en nuestro interés legítimo de mantener un servicio seguro.
- Mantener la seguridad del servicio, con base en nuestro interés legítimo.
- Aplicar tus preferencias de privacidad, con base en tu consentimiento, que puedes retirar cuando quieras.

PawSpace no vende tus datos. No los usamos para publicidad de terceros.

## 5. Cookies y almacenamiento local

Usamos almacenamiento local para tres fines: mantener tu sesión iniciada, guardar el tema visual y recordar la mascota activa. El primero es necesario para prestar el servicio; los otros dos son preferencias que puedes cambiar. No usamos cookies de publicidad ni de terceros, ni almacenamiento con fines de medición o mercadotecnia.

Puedes borrar el almacenamiento local desde tu navegador. Si lo haces, es posible que tengas que iniciar sesión de nuevo.

## 6. Con quién se comparte

Compartimos datos solo con:

- Proveedores de infraestructura que alojan el servicio, como encargados del tratamiento.
- Proveedores de correo transaccional que envían el enlace de confirmación y los avisos, como encargados del tratamiento.
- Autoridades, cuando una ley o una orden válida lo exige.

Los encargados tratan los datos solo según nuestras instrucciones documentadas y con medidas de seguridad adecuadas. Puedes pedir información sobre ellos a [CORREO DE PRIVACIDAD]. No entregamos tus datos a anunciantes.

## 7. Transferencias internacionales

Algunos proveedores de infraestructura y correo transaccional pueden tratar tus datos fuera de México o de la Unión Europea. Antes de transferirlos, identificamos el país de destino y aplicamos la garantía que exige la ley: una decisión de adecuación o cláusulas contractuales tipo en el marco del RGPD, y el consentimiento informado o las excepciones previstas por la LFPDPPP en las transferencias desde México. Puedes pedir una copia de las garantías y el detalle de los países a [CORREO DE PRIVACIDAD].

## 8. Plazos de conservación

- Diarios de acceso: 180 días, para registrar accesos y atender incidentes de seguridad.
- Sesiones: 400 días, para permitir la revisión y revocación de accesos.
- Reportes archivados: 90 días, para dar seguimiento a apelaciones y reclamaciones.
- Historias en el archivo: 30 días, plazo durante el cual puedes consultarlas en el perfil de tu mascota.
- Contenido y conversaciones: se conservan mientras la cuenta esté dada de baja lógica, para que puedas reactivarla y recuperarlos.

Cuando termina el plazo aplicable, los datos se eliminan o se anonimizan. Si no hay plazo fijo, el criterio es la finalidad de conservación indicada en este apartado.

## 9. Tus derechos y cómo ejercerlos

Tienes derecho a acceso, rectificación, cancelación, oposición, portabilidad y retiro del consentimiento.

Desde la aplicación puedes:

- Usar **descargar tus datos** en los ajustes para obtener una copia.
- Usar **eliminar la cuenta** en los ajustes para darte de baja. Es una baja lógica y puedes reactivarla.

Por correo, escribe a [CORREO DE PRIVACIDAD] indicando qué derecho quieres ejercer.

Plazos de respuesta: en México respondemos en hasta 20 días hábiles, prorrogables por otros 20 conforme a la LFPDPPP. En la Unión Europea respondemos en un mes, prorrogable por dos meses más conforme al RGPD. El plazo estimado de respuesta de soporte es de 48 horas.

Si no estás conforme con nuestra respuesta, puedes reclamar ante la AEPD en España o ante el INAI en México.

## 10. Seguridad

Protegemos tu cuenta con contraseñas cifradas, sesiones que puedes revocar y un registro de accesos. Puedes cerrar tus sesiones activas desde los ajustes. Al cambiar tu contraseña, cerramos las demás sesiones.

## 11. Menores de edad

PawSpace es un servicio para mayores de 18 años. No permitimos cuentas de menores ni contenido que involucre a menores. Si ves una cuenta o un contenido de este tipo, repórtalo en el formulario de contacto del Centro de ayuda: [/ayuda/contacto](/ayuda/contacto). Los datos que recibamos para atender ese reporte se usarán solo para revisarlo y se conservarán únicamente durante el plazo de los reportes archivados.

## 12. Cambios y última versión

Podemos actualizar esta política. Cada versión nueva lleva su fecha de actualización, se anunciará en el Centro de ayuda y las versiones anteriores estarán disponibles para consulta. La fecha de esta versión es 29 de noviembre de 2026.$md$, '6e9e612bf41555b2b5f69b971c5858e9b89fa3da0d87e151be65a1aea7086531', 'VIGENTE', now()
  FROM documento_legal d WHERE d.slug = 'privacidad'
ON CONFLICT (documento_id, version) DO UPDATE
   SET contenido = EXCLUDED.contenido, hash = EXCLUDED.hash,
       estado = 'VIGENTE', vigente_desde = now();
INSERT INTO documento_legal (slug, titulo, obligatorio)
VALUES ('normas-comunidad', 'Normas de la comunidad', true)
ON CONFLICT (slug) DO UPDATE SET titulo = EXCLUDED.titulo;

-- normas-comunidad v1 · sha256 a24b38d445ff56e4…
INSERT INTO documento_legal_version
    (documento_id, version, contenido, hash, estado, vigente_desde)
SELECT d.id, 1, $md$Última actualización: 29 de noviembre de 2026

> Nota: este documento resume las reglas de convivencia en PawSpace. No sustituye al aviso legal completo cuando exista. En caso de duda, prevalece el aviso legal completo.

## 1. Quién las cumple

Las normas aplican a todas las mascotas y a las personas tutoras que las administran. Si tienes varias mascotas, cada una debe respetarlas. Si compartes una tutoría, todas las personas tutoras responden por esa mascota.

## 2. Lo que no se permite

No se permite:

- **Acoso:** hostigar, amenazar o insultar a otras mascotas o personas.
- **Spam:** publicar o enviar mensajes repetidos, no solicitados o con fines comerciales.
- **Suplantación:** hacerse pasar por otra mascota, persona o marca.
- **Contenido sexual o violento con animales:** cualquier material de ese tipo.
- **Venta de animales:** no se permite ofrecer animales en venta.
- **Datos personales de terceros:** publicar información de otras personas sin su permiso.
- **Contenido de menores:** no se permite mostrar a menores ni usar su información.

Tampoco se permite evadir una suspensión creando otra cuenta.

## 3. Cómo reportar

Cualquier persona puede reportar contenido o una cuenta:

1. Encuentra la publicación, el comentario, el mensaje o el perfil.
2. Elige la opción de reportar.
3. Selecciona el motivo.
4. Envía el reporte.

El equipo de PawSpace revisa cada reporte y decide. La respuesta estimada de soporte es de 48 horas.

## 4. Qué pasa cuando se incumple

El equipo gradúa la medida según la gravedad de la conducta, el daño causado y la reincidencia:

- Enviar un aviso, para conductas leves o de primera vez.
- Retirar el contenido que incumple estas normas.
- Suspender la cuenta o la mascota por un tiempo definido en la decisión, para conductas repetidas o de mayor gravedad.
- Dar de baja la cuenta en los casos más graves o ante reincidencia.

En cada decisión se indicará el motivo y la medida aplicada. La baja es lógica: la cuenta y sus mascotas quedan desactivadas y el contenido y las conversaciones se conservan.

## 5. Cómo apelar

Si no estás de acuerdo con una decisión, tienes 30 días para apelar desde que se tomó.

1. Reúne los datos del caso.
2. Abre el formulario de contacto: [/ayuda/contacto](/ayuda/contacto).
3. Explica por qué pides la revisión.
4. Envía la solicitud dentro de los 30 días.

Puedes reabrir tu solicitud durante 30 días.

## 6. Cómo cuidar tu cuenta

- Confirma tu correo con el enlace que te enviamos antes de entrar.
- Usa una contraseña propia y cámbiala si crees que alguien más la conoce. Al cambiarla se cierran las demás sesiones.
- Revisa tus sesiones activas desde los ajustes.
- Acepta tutorías compartidas solo de personas de confianza. Recuerda que la responsabilidad es solidaria.
- Ajusta la privacidad de cada mascota: perfil público o privado, ubicación, mensajes de desconocidos y filtros de contenido.
- Si ves algo que incumple estas normas, reporta en lugar de responder.$md$, 'a24b38d445ff56e400384063277a93d55d138ca6071293567358b50bb3b8de62', 'VIGENTE', now()
  FROM documento_legal d WHERE d.slug = 'normas-comunidad'
ON CONFLICT (documento_id, version) DO UPDATE
   SET contenido = EXCLUDED.contenido, hash = EXCLUDED.hash,
       estado = 'VIGENTE', vigente_desde = now();

COMMIT;

-- COMPROBACION

SELECT (SELECT COUNT(*) FROM ayuda_categoria WHERE activo) AS categorias,
       (SELECT COUNT(*) FROM ayuda_articulo WHERE estado = 'PUBLICADO') AS articulos,
       (SELECT COUNT(*) FROM documento_legal_version WHERE estado = 'VIGENTE') AS documentos;
