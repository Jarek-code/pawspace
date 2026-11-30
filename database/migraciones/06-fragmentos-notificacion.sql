-- PAWSPACE - MIGRACION 06 - EL FRAGMENTO DE NOTIFICACION DEL NODO B
--
-- Una base construida antes de que NOTIFICACION ganara `conversacion_id` y
-- `mensaje_id` dejo el fragmento de dn_b sin esas columnas: el envoltorio de
-- Spider las declara y cualquier INSERT que las nombre falla con
-- «Unknown column 'conversacion_id' in 'SELECT'», aunque la notificacion no
-- lleve conversacion.
--
-- Se aplica en el nodo que se quedo atras (y la replica que copia de el):
--
--     docker exec -i pawspace-dn-b mariadb -uroot -p"$DB_ROOT_PASSWORD" \
--         < database/migraciones/06-fragmentos-notificacion.sql
--
-- Una base construida desde cero no lo necesita: `generar_sql.py` emite los dos
-- fragmentos con las mismas columnas.

USE pawspace;

ALTER TABLE NOTIFICACION
    ADD COLUMN IF NOT EXISTS conversacion_id BIGINT UNSIGNED NULL
        AFTER historia_id,
    ADD COLUMN IF NOT EXISTS mensaje_id BIGINT UNSIGNED NULL
        AFTER conversacion_id;


-- COMPROBACION: las dos columnas tienen que estar.

SELECT COUNT(*) AS columnas_nuevas
  FROM information_schema.columns
 WHERE table_schema = DATABASE()
   AND table_name = 'NOTIFICACION'
   AND column_name IN ('conversacion_id', 'mensaje_id');
