-- PAWSPACE - MIGRACION 05 - CUENTAS, SANCIONES E INVITACIONES
--
-- Se aplica sobre el nodo maestro (dn_a), despues de 02-mariadb-admin.sql. El 03 y
-- el 04 los ocupa la rama de seguridad (centro de ayuda y distribucion de las
-- tablas nuevas), asi que esta toma el siguiente numero libre.
--
--     docker exec -i pawspace-dn-a mariadb -uroot -p"$DB_ROOT_PASSWORD" \
--         < database/migraciones/05-mariadb-cuentas.sql
--
-- Y despues, en el nodo de acceso, 05b-spider-cuentas.sql: el envoltorio declara
-- sus propias columnas y el procedimiento de alta cambia de firma.

USE pawspace;


-- USUARIO: el handle de la persona

ALTER TABLE USUARIO
    ADD COLUMN IF NOT EXISTS nombre_usuario VARCHAR(50) NULL AFTER nombre;

-- UNIQUE no admite IF NOT EXISTS en esta version: se comprueba antes.
SET @existe = (
    SELECT COUNT(*) FROM information_schema.statistics
     WHERE table_schema = DATABASE()
       AND table_name = 'USUARIO'
       AND index_name = 'uq_usuario_nombre_usuario'
);

SET @ddl = IF(
    @existe = 0,
    'ALTER TABLE USUARIO ADD CONSTRAINT uq_usuario_nombre_usuario UNIQUE (nombre_usuario)',
    'DO 0'
);

PREPARE stmt FROM @ddl;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

-- Las cuentas que ya existen no tienen handle. Se deriva del correo y se le
-- pega el id para que no choque con otro: el id es unico, asi que el resultado
-- tambien. Las cuentas nuevas lo eligen al editar el perfil.
UPDATE USUARIO
   SET nombre_usuario = CONCAT(
        COALESCE(
            NULLIF(LEFT(REGEXP_REPLACE(LOWER(SUBSTRING_INDEX(email, '@', 1)),
                                       '[^a-z0-9._]', ''), 40), ''),
            'tutor'
        ),
        '.', id)
 WHERE nombre_usuario IS NULL
    OR nombre_usuario = '';


-- USUARIO_PERFIL: avatar de la persona

ALTER TABLE USUARIO_PERFIL
    ADD COLUMN IF NOT EXISTS foto_perfil_url VARCHAR(2048) NULL AFTER biografia;


-- SANCION

CREATE TABLE IF NOT EXISTS SANCION (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    usuario_id BIGINT UNSIGNED NOT NULL,
    tipo ENUM(
        'SUSPENSION',
        'ADVERTENCIA',
        'LIMITACION'
    ) NOT NULL DEFAULT 'SUSPENSION',
    motivo VARCHAR(500) NOT NULL,
    aplicada_por_usuario_id BIGINT UNSIGNED NULL,
    desde DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    hasta DATETIME NULL,
    revocada_en DATETIME NULL,
    creado_en DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT pk_sancion
        PRIMARY KEY (id),

    INDEX idx_sancion_usuario (usuario_id, creado_en),

    INDEX idx_sancion_vigente (usuario_id, hasta),

    INDEX idx_sancion_aplicada_por (aplicada_por_usuario_id)
) ENGINE=InnoDB;


-- INVITACION_TUTOR

CREATE TABLE IF NOT EXISTS INVITACION_TUTOR (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    mascota_id BIGINT UNSIGNED NOT NULL,
    invitador_usuario_id BIGINT UNSIGNED NOT NULL,
    correo VARCHAR(320) NOT NULL,
    token_hash CHAR(64) NOT NULL,
    estado ENUM(
        'PENDIENTE',
        'ACEPTADA',
        'RECHAZADA',
        'CANCELADA',
        'EXPIRADA'
    ) NOT NULL DEFAULT 'PENDIENTE',
    creado_en DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    expira_en DATETIME NOT NULL,
    respondido_en DATETIME NULL,

    CONSTRAINT pk_invitacion_tutor
        PRIMARY KEY (id),

    CONSTRAINT uq_invitacion_token
        UNIQUE (token_hash),

    INDEX idx_it_correo_estado (correo, estado),

    INDEX idx_it_mascota_estado (mascota_id, estado),

    INDEX idx_it_expira (expira_en)
) ENGINE=InnoDB;


-- Claves ajenas: se envuelven porque ADD CONSTRAINT no admite IF NOT EXISTS.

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

CALL sp_migracion_fk('SANCION', 'fk_sancion_usuario',
    'FOREIGN KEY (usuario_id) REFERENCES USUARIO(id)
     ON UPDATE CASCADE ON DELETE CASCADE');

CALL sp_migracion_fk('SANCION', 'fk_sancion_aplicada_por',
    'FOREIGN KEY (aplicada_por_usuario_id) REFERENCES USUARIO(id)
     ON UPDATE CASCADE ON DELETE SET NULL');

CALL sp_migracion_fk('INVITACION_TUTOR', 'fk_it_mascota',
    'FOREIGN KEY (mascota_id) REFERENCES MASCOTA(id)
     ON UPDATE CASCADE ON DELETE CASCADE');

CALL sp_migracion_fk('INVITACION_TUTOR', 'fk_it_invitador',
    'FOREIGN KEY (invitador_usuario_id) REFERENCES USUARIO(id)
     ON UPDATE CASCADE ON DELETE CASCADE');

DROP PROCEDURE IF EXISTS sp_migracion_fk;


-- REGISTRO

INSERT INTO MIGRACION (version, archivo, checksum, aplicada_por)
SELECT '05', '05-mariadb-cuentas.sql', SHA2('05-mariadb-cuentas.sql', 256), 'migracion'
 WHERE NOT EXISTS (SELECT 1 FROM MIGRACION WHERE version = '05');


-- COMPROBACION

SELECT COUNT(*) AS cuentas_sin_handle FROM USUARIO WHERE nombre_usuario IS NULL;
SELECT COUNT(*) AS tablas_nuevas FROM information_schema.tables
 WHERE table_schema = DATABASE() AND table_name IN ('SANCION', 'INVITACION_TUTOR');
SELECT COUNT(*) AS columnas_nuevas FROM information_schema.columns
 WHERE table_schema = DATABASE()
   AND ((table_name = 'USUARIO' AND column_name = 'nombre_usuario')
     OR (table_name = 'USUARIO_PERFIL' AND column_name = 'foto_perfil_url'));
SELECT version, archivo, LEFT(checksum, 12) AS huella, aplicada_en
  FROM MIGRACION ORDER BY version;
