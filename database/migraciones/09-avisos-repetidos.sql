-- MIGRACION 09 - AVISOS REPETIDOS
--
-- Por que: al aceptar una solicitud de seguimiento se creaba un segundo aviso
-- SEGUIMIENTO con el mismo actor y el mismo destinatario que el que ya había
-- generado la solicitud, así que la bandeja mostraba dos veces «empezó a
-- seguirte». El alta ya no lo escribe; esta migración limpia lo que quedó.
--
-- Criterio: dos avisos son el mismo hecho si comparten destinatario, actor,
-- tipo, objeto y día. Se conserva el más antiguo (el que la persona vio
-- primero) y se borran los demás.
--
-- Se aplica en el nodo de acceso, que reparte por destinatario. Es idempotente:
-- la segunda pasada no encuentra nada que borrar.

SET @bd = DATABASE();

DELETE repetida
  FROM NOTIFICACION repetida
  JOIN NOTIFICACION original
    ON original.id < repetida.id
   AND original.destinatario_id = repetida.destinatario_id
   AND original.actor_id <=> repetida.actor_id
   AND original.tipo = repetida.tipo
   AND original.publicacion_id <=> repetida.publicacion_id
   AND original.comentario_id <=> repetida.comentario_id
   AND original.historia_id <=> repetida.historia_id
   AND original.conversacion_id <=> repetida.conversacion_id
   AND original.mensaje_id <=> repetida.mensaje_id
   AND DATE(original.creado_en) = DATE(repetida.creado_en);

SELECT 'avisos repetidos que quedan' AS nota, COUNT(*) AS n
  FROM (
    SELECT destinatario_id, actor_id, tipo, publicacion_id, comentario_id, historia_id,
           conversacion_id, mensaje_id, DATE(creado_en) AS dia, COUNT(*) AS veces
      FROM NOTIFICACION
     GROUP BY destinatario_id, actor_id, tipo, publicacion_id, comentario_id, historia_id,
              conversacion_id, mensaje_id, dia
    HAVING veces > 1
  ) AS repetidos;

-- El registro va con WHERE NOT EXISTS: el nodo de acceso no propaga bien el
-- INSERT ... ON DUPLICATE KEY sobre una tabla con clave unica remota.
INSERT INTO MIGRACION (version, archivo, checksum, aplicada_por)
SELECT '09', '09-avisos-repetidos.sql', REPEAT('0', 64), 'migracion' FROM DUAL
 WHERE NOT EXISTS (SELECT 1 FROM MIGRACION WHERE version = '09');
