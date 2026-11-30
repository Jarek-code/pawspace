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

La descarga cubre los datos que están en tu cuenta. Si tienes una duda puntual sobre un dato o quieres ejercer otro derecho, escribe a privacidad@pawspace.space o usa el formulario de contacto del Centro de ayuda: [/ayuda/contacto](/ayuda/contacto). El equipo responde en un plazo estimado de 48 horas y puedes reabrir la solicitud durante 30 días.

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

-- terminos v1 · sha256 3fe1598a4b700754…
INSERT INTO documento_legal_version
    (documento_id, version, contenido, hash, estado, vigente_desde)
SELECT d.id, 1, $md$Última actualización: 29 de noviembre de 2026

> Nota: este documento resume las reglas de uso de PawSpace. No sustituye al aviso legal completo cuando exista. En caso de duda, prevalece el aviso legal completo.

## 1. Quiénes somos y qué es el servicio

### Quién opera el servicio

PawSpace es una red social de mascotas en español. PawSpace Social, S.A. de C.V., con RFC PSS261130KQ7 y domicilio en Av. ITR Tepic #3320, Col. Otay Sección Tecnológico, CP 22454, Tijuana, opera el servicio y responde por él ante ti.

Estos términos se rigen por la Ley Federal de Protección al Consumidor (LFPC) mexicana y por las demás normas aplicables.

El servicio tiene una finalidad concreta. Tú, como persona tutora, administras perfiles de mascotas. Esas mascotas publican, comentan, reaccionan y reciben mensajes y avisos.

### Cómo entras

Te registras con correo y contraseña. Nosotros enviamos un enlace de verificación que vence a las 24 horas.

Para pedir otro, debes esperar 2 minutos entre envíos. Sin correo confirmado no hay acceso. El enlace llega al correo que diste al registrarte: confirma antes de intentar entrar.

### Dónde están las reglas

Al crear tu cuenta te entregamos el aviso de privacidad integral. Ahí están las finalidades, las bases legales y los plazos del tratamiento.

Estos términos son el resumen operativo. El aviso integral y la ley prevalecen si hay contradicción.

Toda la documentación legal está en el Centro de ayuda, que tiene búsqueda. Cada versión lleva fecha y huella SHA-256. Cuando aceptas, guardamos la versión y la huella aceptadas. Así puedes comprobar qué reglas aceptaste y cuándo.

## 2. Requisitos para usar PawSpace

### Quién puede usar PawSpace

Para usar PawSpace debes ser mayor de 18 años. Debes tener una sola cuenta por persona y dar datos verdaderos. Debes mantenerlos al día en todo momento.

No puedes prestar tu cuenta ni abrir otra para evadir una suspensión o una baja. Estas reglas de acceso son obligaciones tuyas desde el registro. Su incumplimiento se atiene a la tabla de la sección 7.

### Confirma tu correo

El acceso funciona así. Te registras con correo y contraseña y recibes un enlace de verificación. El enlace dura 24 horas.

Si no llegó o venció, puedes pedir otro, con 2 minutos de espera entre envíos. Mientras no confirmes, la cuenta no permite entrada. Revisa el correo y espera el enlace antes de seguir.

### Cómo proteger tu sesión

Guardamos tu contraseña con argon2. No conservamos el texto plano. Al entrar, el servicio emite un token de sesión. Ese token caduca a los 7 días y se invalida en el momento en que cierras la sesión. Puedes ver tus sesiones activas en ajustes y cerrar una desde ahí.

Si cambias tu contraseña desde ajustes, las demás sesiones se cierran al guardar. Solo sigue abierta la sesión en la que estás. Si crees que otra persona tiene tu contraseña, cámbiala de inmediato y revisa la lista de sesiones activas.

## 3. La cuenta y la mascota

### Quién responde por la mascota

La cuenta es del tutor. La mascota es el actor dentro del producto: publica, comenta, reacciona y recibe mensajes y avisos.

Tú respondes por todo lo que hacen tus mascotas, incluidos textos, comentarios, historias y adjuntos. La responsabilidad cubre lo que publique cada mascota que administras.

### Privacidad por mascota

Cada mascota tiene su propio perfil. La privacidad se configura por mascota, no por cuenta. En los ajustes de cada perfil decides tres cosas:

- Mostrar u ocultar su ubicación.
- Aceptar o rechazar mensajes de desconocidos.
- Compartir o no sus historias con seguidores.

También defines ahí los filtros de contenido de esa mascota. Si administras varias, revisa cada perfil por separado.

### Adjuntos y duración de historias

Los adjuntos son imágenes o vídeos. Se guardan en una base de objetos propia de PawSpace y quedan anclados a la fila que los originó: el mensaje, el comentario o la historia que los envió. No se suben a un servicio externo.

Si retiras esa fila, el adjunto deja de exhibirse con ella, sin perjuicio de los plazos de conservación de la sección 9.

Las historias viven 24 horas como historia activa. Al cumplir ese plazo pasan al archivo de la mascota y ahí permanecen 30 días. Antes de publicar, revisa la opción de compartir historias con seguidores.

## 4. Tutorías compartidas

### Cómo invitar a otras personas

El tutor principal de una mascota puede invitar a otras personas para ayudar a administrarla. El límite es de 5 personas por mascota. La invitación dura 7 días. Si no se acepta en ese plazo, deja de ser válida y hay que enviar una nueva.

Cada persona entra con su propia cuenta y su propia contraseña. Nadie comparte credenciales. Quien acepta la invitación pasa a ser tutora de esa mascota y responde por sus acciones.

### Responsabilidad y ayuda

La responsabilidad es solidaria. Si una mascota comete una infracción, responden todas las personas tutoras de esa mascota, sin importar quién publicó o escribió el mensaje. El tutor principal puede retirar una invitación cuando lo considere necesario. Al retirarla, esa persona deja de administrar la mascota.

Las medidas de moderación se aplican a las cuentas de tutor. No se suspende a una cuenta administradora del servicio. Si una tutora es sancionada, la suspensión queda registrada con motivo, autor y fecha en el historial de esa cuenta.

Si necesitas ayuda con una invitación, escribe a soporte@pawspace.space o usa el formulario de contacto del Centro de ayuda: [/ayuda/contacto](/ayuda/contacto). La respuesta estimada es de 48 horas.

## 5. Contenido del usuario

### Tu contenido sigue siendo tuyo

El contenido que publicas desde tus mascotas sigue siendo tuyo: textos, imágenes, vídeos y comentarios.

Al publicarlo nos otorgas una licencia limitada y no exclusiva. Esa licencia solo nos permite alojar, mostrar, transmitir entre mascotas y moderar el contenido mientras esté en el servicio.

La licencia termina cuando retiras el contenido o cuando das de baja tu cuenta. Termina la exhibición pública. No borra de inmediato los registros sujetos a los plazos de la sección 9, ni los usos que la ley exija.

### Publica con cuidado

Garantizas que tienes derecho a publicar lo que subes. No publiques imágenes o vídeos de terceros sin permiso. No publiques datos personales de otras personas sin autorización. Si alguien te pide retirar un dato, atiende la solicitud y reporta el contenido si hace falta.

Los adjuntos se guardan en nuestra base de objetos y quedan anclados a la fila que los originó. Si reportas contenido, puedes adjuntar una captura para que el equipo vea el estado original. Esa captura se usa solo para revisar el reporte.

No vendemos tu contenido ni lo entregamos a anunciantes. El tratamiento de datos se rige por el aviso de privacidad integral que te entregamos al crear la cuenta.

## 6. Conductas prohibidas

### Qué no se permite

No permitimos las conductas que se enumeran en las Normas de la comunidad. Ese documento forma parte de estos términos y se aplica con la misma fuerza desde el registro y hasta la baja lógica.

- Acoso: hostigar, amenazar o insultar a otra mascota o a su tutora.
- Spam: enviar mensajes repetidos o no solicitados con fines comerciales.
- Suplantación: hacerse pasar por otra mascota, persona o marca.
- Contenido sexual o violento con animales, venta de animales, publicación de datos personales de terceros sin autorización y contenido de menores de 18 años.

### Evasión y reporte

Está prohibido evadir una suspensión creando otra cuenta. También está prohibido usar una tutoría compartida para ocultar la autoría de una conducta. La responsabilidad es solidaria, según la sección 4.

Si ves una conducta prohibida, repórtala desde la publicación, el comentario, el mensaje o el perfil. El equipo revisa el reporte con los estados PENDIENTE, EN_REVISION, RESUELTO y RECHAZADO de la sección 7. Tus filtros de contenido reducen lo que ves, pero no sustituyen al reporte.

## 7. Moderación, reportes y apelación

### Cómo se revisa un reporte

Cualquier persona puede reportar contenido o una cuenta. El equipo revisa cada caso y decide con criterios de gravedad, daño y reincidencia. El reporte pasa de PENDIENTE a EN_REVISION y termina en RESUELTO o RECHAZADO. Toda decisión indica su motivo.

El estado se actualiza en cada paso del proceso. Así puedes seguir el reporte desde que se recibe hasta que se cierra.

### Medidas según el incumplimiento

La tabla muestra el incumplimiento, la medida y el plazo de la medida. Las medidas van del aviso y la retirada del contenido hasta la suspensión y la baja lógica. La suspensión queda registrada con motivo, autor y fecha; nunca se aplica a una cuenta administradora. La baja no implica borrado inmediato, según la sección 9. La reincidencia se evalúa dentro de los 30 días posteriores a la decisión anterior.

| Incumplimiento | Medida | Plazo de la medida |
|---|---|---|
| Acoso, amenaza o insulto | Aviso a la cuenta de tutor y retirada del contenido | Aviso con respuesta estimada de 48 h; retirada al resolver el reporte |
| Spam o mensajes repetidos | Retirada de los mensajes y aviso | Al resolver el reporte, con respuesta estimada de 48 h |
| Suplantación o venta de animales | Suspensión de la cuenta de tutor, con motivo, autor y fecha en el historial | Desde la decisión; duración indicada en la decisión; nunca en cuenta administradora |
| Contenido sexual o violento con animales, menores o datos de terceros | Retirada del contenido y baja lógica de la cuenta | Desde la decisión; sin borrado inmediato, según la sección 9 |
| Reincidencia después de un aviso | Suspensión o baja lógica | Desde la nueva decisión, dentro de los 30 días posteriores a la anterior |

### Cómo apelar

Tanto quien reporta como quien fue sancionado puede pedir revisión. Tienes 30 días para apelar, contados desde la decisión. Presenta la apelación en el formulario de contacto del Centro de ayuda: [/ayuda/contacto](/ayuda/contacto). Adjunta una captura si el contenido ya no está visible.

La respuesta estimada de soporte es de 48 horas. Puedes reabrir tu solicitud durante 30 días después del cierre. Esa reapertura no amplía el plazo de apelación.

## 8. Servicio "tal cual" y cambios

### Disponibilidad y fallas

El servicio se ofrece tal cual. No garantizamos disponibilidad continua. Si hay una falla, repórtala por el formulario de contacto del Centro de ayuda: [/ayuda/contacto](/ayuda/contacto) o a soporte@pawspace.space. La respuesta estimada es de 48 horas y puedes reabrir la solicitud durante 30 días después del cierre. Repórtala aunque la falla parezca momentánea.

### Cambios y versiones

Podemos cambiar funcionalidades del producto. Los cambios relevantes en estos términos se publican como una versión nueva con fecha de actualización. Cada versión lleva una huella SHA-256. La versión anterior sigue disponible para consulta en el Centro de ayuda, que tiene búsqueda.

Cuando aceptas estos términos, registramos la versión y la huella SHA-256 aceptadas, junto con la fecha. Ese registro permite verificar qué texto aceptaste. Si no estás de acuerdo con una versión nueva, puedes dejar de usar el servicio y dar de baja tu cuenta desde ajustes. La baja es lógica, según la sección 9.

Ningún cambio se aplica de forma retroactiva a una decisión de moderación ya notificada. Esa decisión se rige por la versión y la huella vigentes al momento en que se tomó.

## 9. Baja de la cuenta y conservación de datos

### Cómo darte de baja

Puedes eliminar tu cuenta desde ajustes. La acción pide confirmación. Al confirmar, hacemos una baja lógica: tu cuenta y tus mascotas quedan desactivadas. El contenido y las conversaciones se conservan. Las tutorías compartidas también quedan desactivadas.

La baja es reversible. Si vuelves a entrar con tu correo y contraseña, puedes reactivar la cuenta y recuperar el acceso a tus mascotas, tu contenido y tus conversaciones. Antes de darte de baja, usa descargar tus datos en ajustes para guardar una copia.

### Cuánto tiempo se conserva

Los plazos son concretos. Los diarios de acceso se conservan 180 días. Los documentos de sesión se conservan 400 días. Los reportes archivados se conservan 90 días después de resolverse, ya sea RESUELTO o RECHAZADO. Las historias están activas 24 horas y luego pasan al archivo de la mascota, donde se conservan 30 días.

El contenido y las conversaciones no tienen borrado inmediato. Permanecen mientras la cuenta esté en baja lógica, para permitir la reactivación. Los adjuntos siguen anclados a la fila que los originó. El detalle de finalidades y bases legales está en el aviso de privacidad integral que recibiste al crear la cuenta.

## 10. Responsabilidad, ley aplicable y conflictos

### Responsabilidad y ley aplicable

PawSpace responde por el servicio en los términos que permite la ley. No respondemos por daños derivados del contenido que publican las personas usuarias ni por un uso indebido del servicio fuera de las reglas de estos términos.

Estos términos se rigen por la legislación de México. Se aplica la Ley Federal de Protección al Consumidor (LFPC) y, además, las normas de protección al consumidor que sean obligatorias en el país de residencia de la persona usuaria. Nada de lo aquí escrito limita un derecho irrenunciable que la ley te otorgue.

### Cómo resolver un conflicto

Ante un conflicto, busca primero una solución amistosa. Escribe a soporte@pawspace.space o usa el formulario de contacto del Centro de ayuda: [/ayuda/contacto](/ayuda/contacto). La respuesta estimada es de 48 horas y puedes reabrir la solicitud durante 30 días después del cierre. Adjunta una captura si el conflicto viene de un contenido o de una decisión.

Si no hay acuerdo, las partes se someten a los tribunales competentes de la Ciudad de México. Renunciamos a cualquier otro fuero, salvo disposición legal irrenunciable en contrario. El domicilio para notificaciones es Av. ITR Tepic #3320, Col. Otay Sección Tecnológico, CP 22454, Tijuana.

## 11. Contacto

### Dónde preguntar

Para dudas sobre estos términos, escribe a soporte@pawspace.space. También puedes usar el formulario de contacto del Centro de ayuda: [/ayuda/contacto](/ayuda/contacto). El Centro de ayuda tiene búsqueda. Empieza por ahí si tu duda es sobre registro, verificación, sesiones, tutorías, reportes, historias o baja de cuenta.

La respuesta estimada de soporte es de 48 horas. Si el cierre de tu solicitud no resolvió el caso, puedes reabrirla durante 30 días. Al reabrir, conserva el número de la solicitud original y adjunta una captura del problema. Eso permite seguir el mismo expediente.

### Privacidad, apelación e identificación

Si tu duda es sobre datos personales, finalidades, bases legales o plazos, escribe a privacidad@pawspace.space. El aviso de privacidad integral te fue entregado al crear la cuenta y es el documento que define ese tratamiento.

Para apelar una decisión de moderación, sigue la sección 7. El plazo es de 30 días contados desde la decisión. La reapertura de una solicitud de soporte no amplía ese plazo.

Nuestros datos de identificación son PawSpace Social, S.A. de C.V., RFC PSS261130KQ7 y domicilio en Av. ITR Tepic #3320, Col. Otay Sección Tecnológico, CP 22454, Tijuana.$md$, '3fe1598a4b700754e83feddcdf70b5fd6007092036973d080620b13ae044aa3c', 'VIGENTE', now()
  FROM documento_legal d WHERE d.slug = 'terminos'
ON CONFLICT (documento_id, version) DO UPDATE
   SET contenido = EXCLUDED.contenido, hash = EXCLUDED.hash,
       estado = 'VIGENTE', vigente_desde = now();
INSERT INTO documento_legal (slug, titulo, obligatorio)
VALUES ('privacidad', 'Política de privacidad', true)
ON CONFLICT (slug) DO UPDATE SET titulo = EXCLUDED.titulo;

-- privacidad v1 · sha256 19b6ac3e83b19584…
INSERT INTO documento_legal_version
    (documento_id, version, contenido, hash, estado, vigente_desde)
SELECT d.id, 1, $md$Última actualización: 29 de noviembre de 2026

> Nota: este documento resume cómo tratamos tus datos. No sustituye al aviso legal completo cuando exista. En caso de duda, prevalece el aviso legal completo.

## 1. Responsable del tratamiento y contacto

### Quién es el responsable

PawSpace Social, S.A. de C.V., con RFC PSS261130KQ7 y domicilio en Av. ITR Tepic #3320, Col. Otay Sección Tecnológico, CP 22454, Tijuana, es el responsable del tratamiento de tus datos. Para cualquier duda o para ejercer tus derechos, escribe a privacidad@pawspace.space. Si el asunto es de soporte, escribe a soporte@pawspace.space o usa el formulario de contacto del Centro de ayuda: [/ayuda/contacto](/ayuda/contacto).

Tratamos tus datos conforme al Reglamento General de Protección de Datos de la Unión Europea, RGPD (UE) 2016/679, y a la Ley Federal de Protección de Datos Personales en Posesión de los Particulares, LFPDPPP (México), según corresponda a tu lugar de residencia.

### Dónde consultar el aviso

Al crear tu cuenta te entregamos el aviso de privacidad integral. Ese documento es la fuente completa. Ahí están las finalidades, las bases legales, los destinatarios y los plazos. Esta política es el resumen verificable de ese aviso.

El Centro de ayuda tiene búsqueda. Si buscas "descargar tus datos" o "eliminar la cuenta", encontrarás los pasos para ejercer tus derechos desde los ajustes. La respuesta estimada de soporte es de 48 horas y puedes reabrir tu solicitud durante 30 días después del cierre.

## 2. Qué datos tratamos y con qué base legal

### Mapa de datos y bases legales

La tabla reúne los datos que tratamos, su finalidad, su base legal y su plazo. Hay nueve grupos: cuenta, datos del tutor, perfil de la mascota, contenido, mensajes y adjuntos, sesiones, diarios de acceso, reportes y preferencias por mascota. Las bases son contrato, interés legítimo y consentimiento retirable. Cada plazo aparece en la última columna.

| Dato | Finalidad | Base legal | Plazo |
|---|---|---|---|
| Correo y contraseña (argon2) | Crear cuenta; verificar correo con enlace de 24 h | Contrato | Activa o en baja lógica |
| Teléfono, ubicación, biografía y avatar del tutor | Completar perfil y permitir contacto | Contrato | Hasta rectificación o baja lógica |
| Perfil de mascota: nombre, @handle, especie, raza, sexo, fecha de nacimiento, biografía, foto y portada | Mostrar mascota y su actividad | Contrato | Hasta retiro o baja lógica |
| Publicaciones, comentarios, reacciones e historias | Mostrar contenido e interactuar | Contrato | Historias: 24 h y 30 días en archivo; resto, en baja lógica |
| Mensajes y adjuntos (imágenes y vídeos en base de objetos propia, anclados a la fila de origen) | Comunicación entre mascotas | Contrato | En baja lógica |
| Token de sesión y documentos de sesión | Mantener sesión de 7 días y revocar accesos | Contrato e interés legítimo | Token: 7 días; documentos: 400 días |
| Diarios de acceso: IP, fecha, hora, dispositivo | Registrar accesos y atender incidentes | Interés legítimo | 180 días |
| Reportes y apelaciones, con captura adjunta | Resolver reportes y apelaciones | Contrato e interés legítimo | 90 días tras resolverse |
| Preferencias por mascota: ubicación, desconocidos, historias, filtros | Aplicar tus decisiones | Consentimiento retirable | Hasta cambio o baja |

### Cómo se protege la contraseña

La contraseña se transforma con argon2. PawSpace no la conoce en texto plano. El aviso de privacidad integral entregado al crear la cuenta desarrolla cada finalidad. Si quieres revisar una finalidad o un plazo, consulta ese aviso: es la fuente completa del tratamiento. Ahí están también los destinatarios y las bases legales de cada dato.

## 3. Datos de la mascota y datos de la persona

### Dos grupos de datos

Hay dos grupos de datos. Los del tutor son correo, contraseña transformada con argon2, teléfono, ubicación, biografía, avatar y sesiones. Los de la mascota son nombre, @handle, especie, raza, sexo, fecha de nacimiento, biografía, foto de perfil y portada.

La mascota es el actor dentro del producto, pero no es titular de derechos de privacidad. Tú, como tutor, sí lo eres. Por eso ejerces tus derechos sobre los datos de las mascotas que administras.

Si dejas de administrar una mascota, tus datos de tutor siguen en tu cuenta. El aviso de privacidad integral que recibiste al crear la cuenta describe ambos grupos con sus finalidades.

### Tutorías y preferencias

Una mascota puede tener hasta 5 personas tutoras. La invitación que envíes dura 7 días. Si la persona la acepta, pasa a administrar la misma mascota y también responde por su contenido. Si la retiras, deja de administrarla.

Los datos de cada mascota se tratan según sus propias preferencias. Mostrar ubicación, aceptar mensajes de desconocidos, compartir historias con seguidores y filtros de contenido se configuran por mascota. El cambio aplica desde que guardas y no modifica lo ya publicado en el archivo.

## 4. Finalidades y no venta

### Para qué usamos tus datos

Usamos tus datos para finalidades determinadas. No los usamos para una finalidad distinta sin informarte.

Creamos y mantenemos tu cuenta con tu correo y contraseña. Enviamos el enlace de verificación a ese correo; el enlace vence a las 24 horas y el reenvío exige 2 minutos de espera. Base: ejecución del contrato.

Mostramos los perfiles, el contenido y las conversaciones entre mascotas para que el servicio funcione. Los adjuntos se sirven desde nuestra base de objetos y quedan anclados a la fila que los originó. Base: ejecución del contrato.

### Seguridad, preferencias y no venta

Atendemos reportes y apelaciones. Cada reporte pasa por PENDIENTE, EN_REVISION y termina en RESUELTO o RECHAZADO. Si adjuntas una captura, la usamos para revisar el caso. Base: ejecución del contrato y seguridad del servicio.

Registramos accesos y sesiones para detectar usos indebidos. Las sesiones duran 7 días y el token se invalida al cerrar. Base: interés legítimo de seguridad.

Aplicamos tus preferencias de privacidad cuando las guardas. Base: consentimiento, que puedes retirar desde ajustes.

No vendemos tus datos. No los entregamos a anunciantes ni los usamos para publicidad de terceros.

## 5. Cookies y almacenamiento local

### Para qué usamos almacenamiento local

Usamos almacenamiento local para dos fines. El primero es conservar el token de sesión mientras la sesión está abierta. Ese token tiene una vida de 7 días y se invalida al cerrar la sesión. Si cierras, el dato deja de servir para entrar.

El segundo es recordar tus preferencias de privacidad entre visitas: mostrar ubicación, aceptar mensajes de desconocidos, compartir historias y filtros de contenido. Estas preferencias se guardan por mascota. Puedes cambiarlas en ajustes en cualquier momento.

No usamos cookies de publicidad. No usamos cookies de terceros. No usamos almacenamiento para medición ni para mercadotecnia.

### Cómo borrarlo y revisar sesiones

Puedes borrar el almacenamiento local desde tu navegador. Si lo haces, es posible que tengas que iniciar sesión de nuevo con tu correo y contraseña. Ese borrado no cambia los documentos de sesión que conservamos 400 días para revisión y revocación de accesos.

Al cambiar tu contraseña desde ajustes, las demás sesiones se cierran al guardar. Revisa tus sesiones activas en ajustes si notas una que no reconoces.

## 6. Con quién se comparte

### Tres destinatarios

Compartimos datos solo en tres casos. Ninguno autoriza a un tercero a usar tus datos para su propio fin.

- Proveedores de infraestructura alojan el servicio y la base de objetos donde están las imágenes y los vídeos adjuntos. Actúan como encargados del tratamiento. Siguen nuestras instrucciones documentadas y aplican medidas de seguridad adecuadas.
- Proveedores de correo transaccional envían el enlace de verificación y los avisos del servicio. El enlace dura 24 horas. El reenvío requiere 2 minutos de espera. Estos proveedores también son encargados del tratamiento.
- Autoridades, cuando una ley o una orden válida lo exige. En ese caso entregamos solo lo que se pide y dejamos constancia de la solicitud.

### Lo que nunca compartimos

No entregamos datos a anunciantes. No compartimos tus conversaciones con otras mascotas fuera de los destinatarios de cada mensaje. Las tutorías compartidas permiten que hasta 5 personas administren la misma mascota. Eso no es una cesión de datos a terceros.

Puedes pedir la lista de encargados y el detalle de su función a privacidad@pawspace.space. La respuesta estimada de soporte es de 48 horas y puedes reabrir la solicitud durante 30 días.

## 7. Transferencias internacionales

### Cuándo se transfiere

Algunos proveedores de infraestructura y correo transaccional pueden tratar tus datos fuera de México o de la Unión Europea. Antes de transferirlos, identificamos el país de destino y la finalidad.

La transferencia se limita a los datos necesarios para alojar el servicio o enviar correos. Los adjuntos se guardan en nuestra base de objetos y viajan solo a los destinatarios de cada mensaje.

### Qué garantías aplican

En transferencias desde la Unión Europea aplicamos el RGPD (UE) 2016/679. Verificamos una decisión de adecuación o firmamos cláusulas contractuales tipo con el encargado. Si no hay ninguna de las dos, no transferimos.

En transferencias desde México aplicamos la LFPDPPP (México). Informamos el destino en el aviso de privacidad integral que te entregamos al crear la cuenta y obtenemos tu consentimiento informado, salvo que la ley prevea una excepción.

Puedes pedir a privacidad@pawspace.space una copia de las garantías y el detalle de los países. Si retiras tu consentimiento desde ajustes, dejamos de transferir por esa base. El retiro no afecta las transferencias ya realizadas.

## 8. Plazos de conservación

### Registros de acceso y sesión

Conservamos cada dato solo durante el plazo de su finalidad. Cuando vence, lo eliminamos o lo anonimizamos.

- Diarios de acceso: 180 días. Registran IP, fecha, hora y dispositivo para atender incidentes de seguridad.
- Documentos de sesión: 400 días. Sirven para revisar y revocar accesos. El token de sesión, en cambio, vive 7 días y se invalida al cerrar.

### Reportes e historias

- Reportes archivados: 90 días después de resolverse. El estado final es RESUELTO o RECHAZADO. Si hay apelación, el plazo se cuenta desde la decisión que se recurre.
- Historias: 24 horas como historia activa. Al vencer pasan al archivo de la mascota y se conservan 30 días. Después se eliminan o anonimizan.

### Contenido y conversaciones

El contenido y las conversaciones se conservan mientras la cuenta esté en baja lógica. No hay borrado inmediato al eliminar la cuenta. Esto permite que reactives la cuenta y recuperes tu contenido al volver a entrar con tu correo y contraseña. Los adjuntos siguen anclados a la fila que los originó.

Si ejerces tu derecho de cancelación, aplicamos el plazo de respuesta legal de la sección 9. Los plazos anteriores son los que aparecen en el aviso de privacidad integral que recibiste al crear la cuenta.

## 9. Tus derechos y cómo ejercerlos

### Qué derechos tienes

Tienes derecho a acceso, rectificación, cancelación, oposición, portabilidad y retiro del consentimiento. La mascota no ejerce derechos: tú, como tutor, los ejerces por los datos que administras.

Si no estás conforme, puedes reclamar ante la autoridad de control competente de tu país.

### Cómo ejercerlos desde la app

Desde la aplicación puedes hacer dos cosas sin escribirnos. En ajustes, elige descargar tus datos para obtener una copia de tus datos de cuenta, mascotas, contenido y conversaciones. La aplicación te avisa cuando la descarga está lista. En ajustes, elige eliminar la cuenta para darte de baja lógica. Puedes reactivarla al volver a entrar.

Para cualquier otro derecho, escribe a privacidad@pawspace.space. Indica tu correo de cuenta, el derecho que ejerces y el dato o la mascota relacionada. Si adjuntas una captura, úsala para identificar el contenido.

### Plazos y seguimiento

Plazos legales de respuesta: en México, hasta 20 días hábiles, prorrogables por otros 20 conforme a la LFPDPPP (México). En la Unión Europea, hasta un mes, prorrogable por dos meses más conforme al RGPD (UE) 2016/679. Te informaremos la prórroga y su motivo dentro del primer plazo.

El plazo de 48 horas es solo una estimación de soporte. No sustituye a los plazos legales. Puedes reabrir tu solicitud durante 30 días después del cierre.

## 10. Seguridad

### Cómo protegemos tu cuenta

Protegemos la cuenta con medidas concretas. Tu contraseña se guarda con argon2. Nosotros no la conocemos en texto plano. Te pedimos una contraseña propia. No la compartas con otra persona, aunque sea tutora de la misma mascota.

Al entrar recibes un token de sesión con 7 días de vida. Al cerrar la sesión, el token se invalida. En ajustes puedes ver tus sesiones activas y cerrar la que no reconozcas. Al cambiar tu contraseña, las demás sesiones se cierran al guardar. Solo queda abierta la sesión en la que estás.

### Accesos, adjuntos y verificación

Registramos cada acceso en diarios que se conservan 180 días. Ese registro permite detectar entradas inusuales y atender incidentes. Los documentos de sesión se conservan 400 días para revisión y revocación.

Las imágenes y los vídeos adjuntos se guardan en nuestra base de objetos, no en un repositorio de terceros, y quedan anclados a la fila que los originó.

El enlace de verificación dura 24 horas y su reenvío exige 2 minutos de espera. Si ves una sesión o un acceso que no reconoces, cambia la contraseña y escribe a soporte@pawspace.space con una captura. La respuesta estimada es de 48 horas.

## 11. Menores de edad

### Cuándo reportar

PawSpace es un servicio para mayores de 18 años. No permitimos cuentas de menores. Tampoco permitimos contenido que involucre a menores ni el uso de su información.

Si ves una cuenta o un contenido de este tipo, repórtalo desde la publicación, el comentario, el mensaje o el perfil. También puedes escribir a soporte@pawspace.space o al formulario de contacto del Centro de ayuda: [/ayuda/contacto](/ayuda/contacto). Adjunta una captura si ayuda a identificar el caso.

El reporte entra en estado PENDIENTE y pasa a EN_REVISION. Termina en RESUELTO o RECHAZADO. Los datos que recibamos para atenderlo se usan solo para revisar el caso y no para otro fin.

### Qué pasa con el reporte

El reporte archivado se conserva 90 días después de resolverse. Si el caso deriva en una suspensión, el historial guarda el motivo, el autor y la fecha. Nunca se suspende a una cuenta administradora del servicio.

La respuesta estimada de soporte es de 48 horas. Si no estás de acuerdo con la decisión, puedes apelar dentro de los 30 días posteriores. El aviso de privacidad integral, entregado al crear la cuenta, describe este tratamiento con su base legal.

## 12. Cambios y última versión

### Versiones y huellas

Podemos actualizar esta política. Cada versión nueva lleva su fecha de actualización y una huella SHA-256. La fecha de esta versión es 29 de noviembre de 2026.

Cuando aceptas la política, registramos la versión y la huella SHA-256 aceptadas, junto con la fecha de aceptación. Ese registro queda asociado a tu cuenta. Sirve para comprobar qué texto aceptaste, no para crear un perfil de tus hábitos.

Las versiones anteriores se conservan para consulta en el Centro de ayuda, que tiene búsqueda. Si hay un cambio relevante en finalidades o bases legales, lo anunciamos ahí antes de aplicarlo. Los cambios no alteran los plazos de conservación ya cumplidos ni una decisión de moderación ya notificada.

### Si no estás de acuerdo

Si no estás de acuerdo con una versión nueva, puedes retirar tu consentimiento desde ajustes o dar de baja tu cuenta. La baja es lógica: cuenta y mascotas desactivadas, contenido y conversaciones conservados para reactivación.

Para comparar versiones o pedir la huella de la que aceptaste, escribe a privacidad@pawspace.space. La respuesta estimada de soporte es de 48 horas y puedes reabrir la solicitud durante 30 días.$md$, '19b6ac3e83b19584895367bc08a3d644d4f063ff27c912a7698f5b2e9e745f1a', 'VIGENTE', now()
  FROM documento_legal d WHERE d.slug = 'privacidad'
ON CONFLICT (documento_id, version) DO UPDATE
   SET contenido = EXCLUDED.contenido, hash = EXCLUDED.hash,
       estado = 'VIGENTE', vigente_desde = now();
INSERT INTO documento_legal (slug, titulo, obligatorio)
VALUES ('normas-comunidad', 'Normas de la comunidad', true)
ON CONFLICT (slug) DO UPDATE SET titulo = EXCLUDED.titulo;

-- normas-comunidad v1 · sha256 00060b8eeb8bdf92…
INSERT INTO documento_legal_version
    (documento_id, version, contenido, hash, estado, vigente_desde)
SELECT d.id, 1, $md$Última actualización: 29 de noviembre de 2026

> Nota: este documento resume las reglas de convivencia en PawSpace. No sustituye al aviso legal completo cuando exista. En caso de duda, prevalece el aviso legal completo.

## 1. Quién las cumple

### A quién aplican

Estas normas aplican a todas las mascotas y a las personas que las administran. Si tienes varias mascotas, cada una debe respetarlas. Si compartes una tutoría, todas las personas tutoras responden por esa mascota.

Una mascota puede tener hasta 5 personas tutoras. La invitación que envíes dura 7 días. Quien la acepta entra con su propia cuenta y responde por el contenido de esa mascota. El tutor principal puede retirar la invitación. La persona retirada deja de administrar la mascota al instante.

La responsabilidad es solidaria. No importa quién escribió el mensaje o publicó la historia: responden todas las tutoras de esa mascota.

### Responsabilidad y medidas

Las medidas se aplican a cuentas de tutor. No se suspende a una cuenta administradora del servicio. Si una tutora es suspendida, el historial guarda el motivo, el autor y la fecha de la suspensión.

Tú decides la privacidad de cada mascota: mostrar ubicación, mensajes de desconocidos, compartir historias con seguidores y filtros de contenido. Esas opciones no eximen el cumplimiento de estas normas.

Si ves una conducta que incumple, repórtala. No respondas con otra conducta prohibida.

## 2. Lo que no se permite

### Conductas y medidas

No se permite lo siguiente. La tabla muestra una conducta, un ejemplo concreto y la medida que aplica el equipo. La medida se gradúa por gravedad, daño y reincidencia, según la sección 4. Estas prohibiciones rigen desde el registro y durante toda la vida de la cuenta. Cada fila indica la conducta, el ejemplo y la medida. La tabla se aplica a todas las mascotas.

| Conducta | Ejemplo | Medida |
|---|---|---|
| Acoso | Insultos repetidos a otra mascota en comentarios | Retirada del comentario y aviso |
| Spam | El mismo mensaje comercial enviado a varias mascotas | Retirada de los mensajes y aviso |
| Suplantación | Usar el @handle y la foto de otra mascota | Suspensión de la cuenta de tutor |
| Contenido sexual o violento con animales | Subir un vídeo de ese tipo como adjunto | Retirada del adjunto y baja lógica |
| Venta de animales | Publicar un precio para entregar un cachorro | Retirada de la publicación y aviso |
| Datos personales de terceros | Publicar el teléfono de otra persona sin permiso | Retirada de la publicación y aviso |
| Contenido de menores | Mostrar a una persona menor de 18 años en una historia | Retirada de la historia y baja lógica |
| Evasión de una sanción | Crear otra cuenta después de una suspensión | Suspensión de la cuenta nueva |

### Cómo se retira un adjunto

Los adjuntos son imágenes o vídeos guardados en nuestra base de objetos. Quedan anclados a la fila que los originó: un mensaje, un comentario o una historia. Al retirar esa fila, el adjunto deja de exhibirse con ella. El plazo de conservación se rige por la política de privacidad. Así evitas que un archivo siga mostrarse sin el contenido que lo envió.

## 3. Cómo reportar

### Pasos para reportar

Cualquier persona puede reportar contenido o una cuenta. No necesitas seguir a la mascota.

1. Encuentra la publicación, el comentario, el mensaje o el perfil.
2. Elige reportar y selecciona el motivo.
3. Adjunta una captura si el contenido puede cambiar o desaparecer.
4. Envía el reporte.

Elige el motivo que mejor describa el problema. Si tienes una duda sobre el motivo, deja constancia con una captura.

### Estados y plazos

El reporte queda en PENDIENTE al recibirse. Pasa a EN_REVISION cuando el equipo lo toma. Termina en RESUELTO si se aplica una medida o en RECHAZADO si no se aplica. En ambos casos se indica el motivo. Los reportes archivados se conservan 90 días después de resolverse.

La respuesta estimada de soporte es de 48 horas. Puedes reabrir tu solicitud durante 30 días después del cierre, por ejemplo para añadir una captura. La reapertura no cambia el estado del reporte por sí sola.

Si fuiste sancionado, apela dentro de los 30 días posteriores a la decisión. Usa el formulario de contacto del Centro de ayuda: [/ayuda/contacto](/ayuda/contacto) o escribe a soporte@pawspace.space.

## 4. Qué pasa cuando se incumple

### Cómo se gradúa la medida

El equipo gradúa la medida por gravedad, daño y reincidencia. La decisión es humana, no automática, y se notifica con su motivo.

Aviso: se envía a la cuenta de tutor. Es la primera medida en conductas leves. La respuesta estimada es de 48 horas desde el reporte.

Retirada de contenido: el contenido deja de exhibirse. La retirada se aplica al resolver el reporte, cuando el estado pasa a RESUELTO. Los adjuntos dejan de mostrarse con la fila que los originó.

### Suspensión, baja y revisión

Suspensión: la cuenta o la mascota deja de estar activa por el plazo que indique la decisión. La suspensión se guarda en el historial con tres datos: motivo, autor y fecha. No se suspende a una cuenta administradora del servicio.

Baja: la cuenta y sus mascotas quedan desactivadas. Es una baja lógica. El contenido y las conversaciones se conservan y puedes reactivar la cuenta si vuelves a entrar con tu correo y contraseña.

Toda decisión puede revisarse. Tienes 30 días para apelar desde que se notificó. Si adjuntas una captura, el equipo la revisa junto con el expediente. El reporte archivado se conserva 90 días después de resolverse.

## 5. Cómo apelar

### Pasos para apelar

Si no estás de acuerdo con una decisión, tienes 30 días para apelar. El plazo se cuenta desde la notificación de la decisión, no desde el reporte.

1. Reúne los datos del caso: perfil o contenido, fecha de la decisión y motivo indicado.
2. Abre el formulario de contacto del Centro de ayuda: [/ayuda/contacto](/ayuda/contacto) o escribe a soporte@pawspace.space.
3. Explica por qué pides la revisión en frases cortas.
4. Adjunta una captura si el contenido ya no está visible.
5. Envía la solicitud antes de que pasen los 30 días.

### Cómo se revisa la apelación

La apelación no cambia la medida por el solo hecho de pedirla. El equipo vuelve a revisar el expediente y confirma o modifica la decisión. El estado del reporte original no se reescribe. La apelación queda como solicitud vinculada a ese reporte.

La respuesta estimada es de 48 horas. Puedes reabrir tu solicitud durante 30 días después del cierre para añadir información. Esa reapertura no amplía el plazo de apelación. Las apelaciones se atienden con el mismo criterio de gravedad, daño y reincidencia de la sección 4.

## 6. Cómo cuidar tu cuenta

### Correo y contraseña

Cuida tu cuenta con estas acciones concretas.

Confirma tu correo con el enlace que te enviamos. El enlace vence a las 24 horas. Si pides otro, espera 2 minutos entre envíos.

Usa una contraseña propia. Guardamos contraseñas con argon2. Si crees que alguien más la conoce, cámbiala desde ajustes. Al guardar se cierran las demás sesiones. La sesión en la que estás sigue abierta.

### Sesiones y tutorías

Revisa tus sesiones activas en ajustes. Cierra la que no reconozcas. El token de sesión dura 7 días y se invalida al cerrar la sesión.

Acepta tutorías compartidas solo de personas de confianza. El límite es de 5 personas por mascota y la invitación dura 7 días. Recuerda que la responsabilidad es solidaria.

### Privacidad y baja

Ajusta la privacidad de cada mascota: perfil público o privado, mostrar ubicación, mensajes de desconocidos, compartir historias y filtros de contenido. Las historias duran 24 horas y pasan al archivo 30 días.

Usa descargar tus datos si quieres una copia. Usa eliminar la cuenta si quieres darte de baja lógica. Puedes reactivarla.

Si ves algo que incumple, reporta en lugar de responder. El Centro de ayuda tiene búsqueda: empieza ahí. La respuesta estimada de soporte es de 48 horas.$md$, '00060b8eeb8bdf9286fc4e7d7edebc8dc3199b820ba1906fbd75d3de1eb6b90d', 'VIGENTE', now()
  FROM documento_legal d WHERE d.slug = 'normas-comunidad'
ON CONFLICT (documento_id, version) DO UPDATE
   SET contenido = EXCLUDED.contenido, hash = EXCLUDED.hash,
       estado = 'VIGENTE', vigente_desde = now();

COMMIT;

-- COMPROBACION

SELECT (SELECT COUNT(*) FROM ayuda_categoria WHERE activo) AS categorias,
       (SELECT COUNT(*) FROM ayuda_articulo WHERE estado = 'PUBLICADO') AS articulos,
       (SELECT COUNT(*) FROM documento_legal_version WHERE estado = 'VIGENTE') AS documentos;
