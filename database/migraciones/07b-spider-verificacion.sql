-- PAWSPACE - MIGRACION 07b - EL NODO DE ACCESO VE LA VERIFICACION
--
-- Despues de 07-mariadb-verificacion.sql en dn_a.
--
--     docker exec -i pawspace-spider mariadb -uroot -p"$DB_ROOT_PASSWORD" \
--         < database/migraciones/07b-spider-verificacion.sql

USE pawspace;

ALTER TABLE USUARIO
    ADD COLUMN IF NOT EXISTS email_verificado_en DATETIME NULL AFTER activo;

CREATE TABLE IF NOT EXISTS CORREO_VERIFICACION (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    usuario_id BIGINT UNSIGNED NOT NULL,
    correo VARCHAR(320) NOT NULL,
    token_hash CHAR(64) NOT NULL,
    creado_en DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    expira_en DATETIME NOT NULL,
    usado_en DATETIME NULL,
    CONSTRAINT pk_correo_verificacion
        PRIMARY KEY (id)
) ENGINE=SPIDER
  COMMENT='wrapper "mysql", srv "dn_a"';

SELECT COUNT(*) AS columnas FROM information_schema.columns
 WHERE table_schema = DATABASE()
   AND table_name = 'USUARIO'
   AND column_name = 'email_verificado_en';

SELECT COUNT(*) AS envoltorios FROM information_schema.tables
 WHERE table_schema = DATABASE() AND table_name = 'CORREO_VERIFICACION';
