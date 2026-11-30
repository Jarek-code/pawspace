-- PAWSPACE - MIGRACION 07 - VERIFICACION DE CORREO
--
--     docker exec -i pawspace-dn-a mariadb -uroot -p"$DB_ROOT_PASSWORD" \
--         < database/migraciones/07-mariadb-verificacion.sql
--
-- Despues, en el nodo de acceso, 07b-spider-verificacion.sql.
--
-- Las cuentas que ya existian se dan por verificadas: nacieron cuando no habia
-- verificacion y bloquearlas ahora dejaria a todo el mundo fuera.

USE pawspace;

ALTER TABLE USUARIO
    ADD COLUMN IF NOT EXISTS email_verificado_en DATETIME NULL AFTER activo;

CREATE INDEX IF NOT EXISTS idx_usuario_verificado
    ON USUARIO (email_verificado_en);

UPDATE USUARIO
   SET email_verificado_en = COALESCE(creado_en, NOW())
 WHERE email_verificado_en IS NULL
   AND eliminada_en IS NULL;

CREATE TABLE IF NOT EXISTS CORREO_VERIFICACION (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    usuario_id BIGINT UNSIGNED NOT NULL,
    correo VARCHAR(320) NOT NULL,
    token_hash CHAR(64) NOT NULL,
    creado_en DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    expira_en DATETIME NOT NULL,
    usado_en DATETIME NULL,

    CONSTRAINT pk_correo_verificacion
        PRIMARY KEY (id),

    CONSTRAINT uq_cv_token
        UNIQUE (token_hash),

    INDEX idx_cv_usuario (usuario_id, creado_en),

    INDEX idx_cv_expira (expira_en)
) ENGINE=InnoDB;

DROP PROCEDURE IF EXISTS sp_migracion_fk;

DELIMITER //

CREATE PROCEDURE sp_migracion_fk
(
    IN p_tabla VARCHAR(64),
    IN p_nombre VARCHAR(64),
    IN p_definicion TEXT
)
BEGIN
    IF (SELECT COUNT(*) FROM information_schema.table_constraints
         WHERE constraint_schema = DATABASE()
           AND table_name = p_tabla
           AND constraint_name = p_nombre) = 0 THEN
        SET @ddl = CONCAT('ALTER TABLE ', p_tabla,
                          ' ADD CONSTRAINT ', p_nombre, ' ', p_definicion);
        PREPARE stmt FROM @ddl;
        EXECUTE stmt;
        DEALLOCATE PREPARE stmt;
    END IF;
END//

DELIMITER ;

CALL sp_migracion_fk('CORREO_VERIFICACION', 'fk_cv_usuario',
    'FOREIGN KEY (usuario_id) REFERENCES USUARIO(id)
     ON UPDATE CASCADE ON DELETE CASCADE');

DROP PROCEDURE IF EXISTS sp_migracion_fk;

INSERT INTO MIGRACION (version, archivo, checksum, aplicada_por)
SELECT '07', '07-mariadb-verificacion.sql', SHA2('07-mariadb-verificacion.sql', 256), 'migracion'
 WHERE NOT EXISTS (SELECT 1 FROM MIGRACION WHERE version = '07');

SELECT COUNT(*) AS cuentas_verificadas FROM USUARIO WHERE email_verificado_en IS NOT NULL;
SELECT COUNT(*) AS tabla_nueva FROM information_schema.tables
 WHERE table_schema = DATABASE() AND table_name = 'CORREO_VERIFICACION';
