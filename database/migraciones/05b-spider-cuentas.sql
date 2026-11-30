-- PAWSPACE - MIGRACION 05b - EL NODO DE ACCESO VE LAS COLUMNAS NUEVAS
--
-- Despues de 05-mariadb-cuentas.sql en dn_a.
--
--     docker exec -i pawspace-spider mariadb -uroot -p"$DB_ROOT_PASSWORD" \
--         < database/migraciones/05b-spider-cuentas.sql
--
-- El envoltorio de Spider declara sus propias columnas y el procedimiento de
-- alta cambia de firma al mover una columna mas al satelite del tutor: sin esto
-- la aplicacion no ve `nombre_usuario`, no ve el avatar y el registro falla.

USE pawspace;


-- USUARIO: el handle

ALTER TABLE USUARIO
    ADD COLUMN IF NOT EXISTS nombre_usuario VARCHAR(50) NULL AFTER nombre;


-- USUARIO_PERFIL: el avatar

ALTER TABLE USUARIO_PERFIL
    ADD COLUMN IF NOT EXISTS foto_perfil_url VARCHAR(2048) NULL AFTER biografia;


-- SANCION

CREATE TABLE SANCION (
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
        PRIMARY KEY (id)
) ENGINE=SPIDER
  COMMENT='wrapper "mysql", srv "dn_a"';


-- INVITACION_TUTOR

CREATE TABLE INVITACION_TUTOR (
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
        PRIMARY KEY (id)
) ENGINE=SPIDER
  COMMENT='wrapper "mysql", srv "dn_a"';


-- sp_usuario_crear: una columna mas en la firma

DROP PROCEDURE IF EXISTS sp_usuario_crear;

DELIMITER //

CREATE PROCEDURE sp_usuario_crear
(
    IN p_nombre VARCHAR(255),
    IN p_email VARCHAR(320),
    IN p_contrasena_hash VARCHAR(255),
    IN p_telefono VARCHAR(32),
    IN p_ubicacion_ciudad VARCHAR(100),
    IN p_ubicacion_pais VARCHAR(100),
    IN p_biografia VARCHAR(500),
    IN p_foto_perfil_url VARCHAR(2048),
    OUT p_id BIGINT UNSIGNED
)
BEGIN
    -- Corte vertical: la fila vive en varias tablas y todas las
    -- escrituras van juntas.
    INSERT INTO USUARIO (nombre, email)
    VALUES (p_nombre, p_email);
    SET p_id = LAST_INSERT_ID();
    INSERT INTO USUARIO_CREDENCIALES (usuario_id, contrasena_hash)
    VALUES (p_id, p_contrasena_hash);
    INSERT INTO USUARIO_PERFIL (usuario_id, telefono, ubicacion_ciudad, ubicacion_pais, biografia, foto_perfil_url)
    VALUES (p_id, p_telefono, p_ubicacion_ciudad, p_ubicacion_pais, p_biografia, p_foto_perfil_url);
END;//

DELIMITER ;


-- COMPROBACION

SELECT COUNT(*) AS columnas_visibles FROM information_schema.columns
 WHERE table_schema = DATABASE()
   AND ((table_name = 'USUARIO' AND column_name = 'nombre_usuario')
     OR (table_name = 'USUARIO_PERFIL' AND column_name = 'foto_perfil_url'));

SELECT COUNT(*) AS envoltorios FROM information_schema.tables
 WHERE table_schema = DATABASE() AND table_name IN ('SANCION', 'INVITACION_TUTOR');

SELECT COUNT(*) AS parametros_alta FROM information_schema.parameters
 WHERE specific_schema = DATABASE()
   AND specific_name = 'sp_usuario_crear'
   AND parameter_mode = 'IN';
