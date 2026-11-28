-- PAWSPACE - MIGRACION 04 - DISTRIBUCION DE LAS TABLAS NUEVAS
--
-- Completa la distribucion para una base que ya existe: fragmento del lado de
-- dn_b, envoltorios del nodo Spider, vistas y procedimientos.
--
--   PARTE 1, en dn_b:
--     docker exec -i pawspace-dn-b mariadb -uroot -p"$DB_ROOT_PASSWORD" \
--         < database/migraciones/04-distribucion.sql
--
--   PARTE 2, en el nodo Spider: el mismo archivo a partir de la marca.
--
-- Los envoltorios llevan solo columnas y clave primaria, igual que el resto: los
-- indices y las claves ajenas viven en dn_a. Se generan con generar_sql.py; este
-- archivo es su equivalente aplicable sobre una base con datos.

-- ============================ PARTE 1 · dn_b ============================

USE pawspace;

CREATE TABLE IF NOT EXISTS MENSAJE_LECTURA (
    mensaje_id BIGINT UNSIGNED NOT NULL,
    mascota_id BIGINT UNSIGNED NOT NULL,
    leido_en DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT pk_mensaje_lectura
        PRIMARY KEY (mensaje_id, mascota_id),
    CONSTRAINT fk_ml_mensaje
        FOREIGN KEY (mensaje_id)
        REFERENCES MENSAJE(id)
        ON UPDATE CASCADE
        ON DELETE CASCADE,
    CONSTRAINT fk_ml_mascota
        FOREIGN KEY (mascota_id)
        REFERENCES MASCOTA(id)
        ON UPDATE CASCADE
        ON DELETE CASCADE,
    INDEX idx_ml_mascota
        (mascota_id),
    INDEX idx_ml_mensaje_leido
        (mensaje_id, leido_en)
) ENGINE=InnoDB;

DELIMITER //
CREATE TRIGGER trg_mensaje_lectura_impar_insert
BEFORE INSERT ON MENSAJE_LECTURA
FOR EACH ROW
BEGIN
    DECLARE msg VARCHAR(255);

    IF MOD(NEW.mascota_id, 2) <> 1 THEN
        SET msg = CONCAT(
            'fragmento incorrecto: MENSAJE_LECTURA.mascota_id=', NEW.mascota_id,
            ': este nodo (dn_b) solo acepta duenos IMPAR; los ',
            IF(MOD(NEW.mascota_id, 2) = 0, 'PAR', 'IMPAR'), ' van a dn_a');
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = msg;
    END IF;
END//
CREATE TRIGGER trg_mensaje_lectura_impar_update
BEFORE UPDATE ON MENSAJE_LECTURA
FOR EACH ROW
BEGIN
    DECLARE msg VARCHAR(255);

    IF MOD(NEW.mascota_id, 2) <> 1 THEN
        SET msg = CONCAT(
            'fragmento incorrecto: MENSAJE_LECTURA.mascota_id=', NEW.mascota_id,
            ': este nodo (dn_b) solo acepta duenos IMPAR; los ',
            IF(MOD(NEW.mascota_id, 2) = 0, 'PAR', 'IMPAR'), ' van a dn_a');
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = msg;
    END IF;
END//
DELIMITER ;



-- ========================= PARTE 2 · nodo Spider ========================
-- A partir de aqui, ejecutar en el nodo de acceso.

USE pawspace;

-- Columnas nuevas en los envoltorios que ya existian. Sin esto las vistas de
-- conveniencia no pueden reconstruir la tabla logica.
ALTER TABLE USUARIO
    ADD COLUMN IF NOT EXISTS contrasena_actualizada_en DATETIME NOT NULL
        DEFAULT CURRENT_TIMESTAMP,
    ADD COLUMN IF NOT EXISTS plan ENUM('GRATUITO','PREMIUM') NOT NULL DEFAULT 'GRATUITO',
    ADD COLUMN IF NOT EXISTS eliminada_en DATETIME NULL;

ALTER TABLE MASCOTA
    ADD COLUMN IF NOT EXISTS verificada BOOLEAN NOT NULL DEFAULT FALSE,
    ADD COLUMN IF NOT EXISTS verificada_en DATETIME NULL,
    ADD COLUMN IF NOT EXISTS eliminada_en DATETIME NULL;

ALTER TABLE HISTORIA
    ADD COLUMN IF NOT EXISTS texto VARCHAR(500) NULL,
    ADD COLUMN IF NOT EXISTS audiencia ENUM('PUBLICO','SEGUIDORES','SOLO_YO') NOT NULL DEFAULT 'PUBLICO',
    ADD COLUMN IF NOT EXISTS permite_respuestas BOOLEAN NOT NULL DEFAULT TRUE,
    ADD COLUMN IF NOT EXISTS eliminada_en DATETIME NULL;

ALTER TABLE CONVERSACION
    ADD COLUMN IF NOT EXISTS solicitante_id BIGINT UNSIGNED NULL,
    ADD COLUMN IF NOT EXISTS estado ENUM('SOLICITUD','ACTIVA','IGNORADA') NOT NULL DEFAULT 'ACTIVA',
    ADD COLUMN IF NOT EXISTS ultimo_mensaje_en DATETIME NULL;

ALTER TABLE CONVERSACION_PARTICIPANTE
    ADD COLUMN IF NOT EXISTS leido_hasta_mensaje_id BIGINT UNSIGNED NULL,
    ADD COLUMN IF NOT EXISTS leido_en DATETIME NULL,
    ADD COLUMN IF NOT EXISTS silenciada_hasta DATETIME NULL,
    ADD COLUMN IF NOT EXISTS silenciada_en DATETIME NULL,
    ADD COLUMN IF NOT EXISTS nota VARCHAR(500) NULL;

ALTER TABLE MENSAJE
    ADD COLUMN IF NOT EXISTS historia_id BIGINT UNSIGNED NULL,
    ADD COLUMN IF NOT EXISTS clave_cliente CHAR(36) NULL;

ALTER TABLE REPORTE
    ADD COLUMN IF NOT EXISTS resolucion VARCHAR(1000) NULL,
    ADD COLUMN IF NOT EXISTS archivado_en DATETIME NULL;

ALTER TABLE MASCOTA_PERFIL
    ADD COLUMN IF NOT EXISTS foto_portada_url VARCHAR(2048) NULL,
    ADD COLUMN IF NOT EXISTS sitio_web VARCHAR(255) NULL,
    ADD COLUMN IF NOT EXISTS ubicacion_ciudad VARCHAR(100) NULL,
    ADD COLUMN IF NOT EXISTS ubicacion_pais VARCHAR(100) NULL,
    ADD COLUMN IF NOT EXISTS latitud DECIMAL(9, 6) NULL,
    ADD COLUMN IF NOT EXISTS longitud DECIMAL(9, 6) NULL;

ALTER TABLE NOTIFICACION
    ADD COLUMN IF NOT EXISTS conversacion_id BIGINT UNSIGNED NULL,
    ADD COLUMN IF NOT EXISTS mensaje_id BIGINT UNSIGNED NULL;

-- Envoltorios de las tablas replicadas.
CREATE TABLE IF NOT EXISTS USUARIO_PREFERENCIAS (
    usuario_id BIGINT UNSIGNED NOT NULL,
    avisos_correo BOOLEAN NOT NULL DEFAULT TRUE,
    avisos_push BOOLEAN NOT NULL DEFAULT TRUE,
    avisos_tipos JSON NULL,
    actualizado_en DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
        ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT pk_usuario_preferencias
        PRIMARY KEY (usuario_id)
) ENGINE=SPIDER
  COMMENT='wrapper "mysql", srv "dn_a"';

CREATE TABLE IF NOT EXISTS MASCOTA_PREFERENCIAS (
    mascota_id BIGINT UNSIGNED NOT NULL,
    mostrar_ubicacion BOOLEAN NOT NULL DEFAULT FALSE,
    permitir_mensajes_desconocidos BOOLEAN NOT NULL DEFAULT FALSE,
    compartir_historias_seguidores BOOLEAN NOT NULL DEFAULT TRUE,
    permitir_descarga_historias BOOLEAN NOT NULL DEFAULT FALSE,
    filtro_comentarios_ofensivos BOOLEAN NOT NULL DEFAULT FALSE,
    filtro_cuentas_sin_foto BOOLEAN NOT NULL DEFAULT FALSE,
    filtro_palabras JSON NULL,
    actualizado_en DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
        ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT pk_mascota_preferencias
        PRIMARY KEY (mascota_id)
) ENGINE=SPIDER
  COMMENT='wrapper "mysql", srv "dn_a"';

CREATE TABLE IF NOT EXISTS SESION (
    id VARCHAR(64) NOT NULL,
    usuario_id BIGINT UNSIGNED NOT NULL,
    mascota_id BIGINT UNSIGNED NULL,
    dispositivo VARCHAR(120) NULL,
    plataforma VARCHAR(60) NULL,
    ubicacion_ciudad VARCHAR(100) NULL,
    ubicacion_pais VARCHAR(100) NULL,
    iniciada_en DATETIME NOT NULL,
    ultima_actividad_en DATETIME NOT NULL,
    expira_en DATETIME NOT NULL,
    cerrada_en DATETIME NULL,
    cerrada_por ENUM(
        'USUARIO',
        'TODAS',
        'CONTRASENA',
        'EXPIRADA',
        'CUENTA_ELIMINADA'
    ) NULL,
    CONSTRAINT pk_sesion
        PRIMARY KEY (id)
) ENGINE=SPIDER
  COMMENT='wrapper "mysql", srv "dn_a"';

CREATE TABLE IF NOT EXISTS HISTORIA_DESTACADA (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    mascota_id BIGINT UNSIGNED NOT NULL,
    titulo VARCHAR(60) NOT NULL,
    portada_historia_id BIGINT UNSIGNED NULL,
    orden SMALLINT NOT NULL DEFAULT 0,
    creado_en DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    actualizado_en DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
        ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT pk_historia_destacada
        PRIMARY KEY (id)
) ENGINE=SPIDER
  COMMENT='wrapper "mysql", srv "dn_a"';

CREATE TABLE IF NOT EXISTS HISTORIA_DESTACADA_ELEMENTO (
    destacada_id BIGINT UNSIGNED NOT NULL,
    historia_id BIGINT UNSIGNED NOT NULL,
    posicion SMALLINT NOT NULL DEFAULT 0,
    agregada_en DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT pk_historia_destacada_elemento
        PRIMARY KEY (destacada_id, historia_id)
) ENGINE=SPIDER
  COMMENT='wrapper "mysql", srv "dn_a"';

CREATE TABLE IF NOT EXISTS REPORTE_APELACION (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    reporte_id BIGINT UNSIGNED NOT NULL,
    mascota_id BIGINT UNSIGNED NOT NULL,
    motivo VARCHAR(2000) NOT NULL,
    estado ENUM(
        'PENDIENTE',
        'ACEPTADA',
        'RECHAZADA'
    ) NOT NULL DEFAULT 'PENDIENTE',
    resolucion VARCHAR(1000) NULL,
    creado_en DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    resuelto_en DATETIME NULL,
    CONSTRAINT pk_reporte_apelacion
        PRIMARY KEY (id)
) ENGINE=SPIDER
  COMMENT='wrapper "mysql", srv "dn_a"';

CREATE TABLE IF NOT EXISTS TICKET_SOPORTE (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    usuario_id BIGINT UNSIGNED NOT NULL,
    mascota_id BIGINT UNSIGNED NULL,
    tema ENUM(
        'CUENTA',
        'PRIVACIDAD',
        'MENSAJES',
        'REPORTES',
        'HISTORIAS',
        'OTRO'
    ) NOT NULL,
    correo_contacto VARCHAR(320) NOT NULL,
    asunto VARCHAR(200) NOT NULL,
    descripcion TEXT NOT NULL,
    estado ENUM(
        'ABIERTA',
        'EN_REVISION',
        'ESPERANDO_USUARIO',
        'RESUELTA',
        'CERRADA'
    ) NOT NULL DEFAULT 'ABIERTA',
    privacidad_aceptada_en DATETIME NOT NULL,
    creado_en DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    actualizado_en DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
        ON UPDATE CURRENT_TIMESTAMP,
    cerrada_en DATETIME NULL,
    CONSTRAINT pk_ticket_soporte
        PRIMARY KEY (id)
) ENGINE=SPIDER
  COMMENT='wrapper "mysql", srv "dn_a"';

CREATE TABLE IF NOT EXISTS TICKET_MENSAJE (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    ticket_id BIGINT UNSIGNED NOT NULL,
    autor_tipo ENUM(
        'USUARIO',
        'SOPORTE'
    ) NOT NULL,
    autor_usuario_id BIGINT UNSIGNED NULL,
    texto TEXT NOT NULL,
    creado_en DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT pk_ticket_mensaje
        PRIMARY KEY (id)
) ENGINE=SPIDER
  COMMENT='wrapper "mysql", srv "dn_a"';

CREATE TABLE IF NOT EXISTS MIGRACION (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    version VARCHAR(20) NOT NULL,
    archivo VARCHAR(120) NOT NULL,
    aplicada_en DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    aplicada_por VARCHAR(100) NOT NULL,
    CONSTRAINT pk_migracion
        PRIMARY KEY (id)
) ENGINE=SPIDER
  COMMENT='wrapper "mysql", srv "dn_a"';

CREATE TABLE IF NOT EXISTS ACEPTACION_DOCUMENTO (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    usuario_id BIGINT UNSIGNED NOT NULL,
    documento_slug VARCHAR(60) NOT NULL,
    documento_version SMALLINT UNSIGNED NOT NULL,
    documento_hash CHAR(64) NOT NULL,
    aceptado_en DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    ip_hash CHAR(64) NULL,
    CONSTRAINT pk_aceptacion_documento
        PRIMARY KEY (id)
) ENGINE=SPIDER
  COMMENT='wrapper "mysql", srv "dn_a"';


-- Satelites verticales.
CREATE TABLE IF NOT EXISTS USUARIO_PERFIL (
    usuario_id BIGINT UNSIGNED NOT NULL,
    telefono VARCHAR(32) NULL,
    ubicacion_ciudad VARCHAR(100) NULL,
    ubicacion_pais VARCHAR(100) NULL,
    biografia VARCHAR(500) NULL,
    CONSTRAINT pk_usuario_perfil
        PRIMARY KEY (usuario_id)
) ENGINE=SPIDER
  COMMENT='wrapper "mysql", srv "dn_a"';

CREATE TABLE IF NOT EXISTS MASCOTA_PERFIL (
    mascota_id BIGINT UNSIGNED NOT NULL,
    biografia VARCHAR(1000) NULL,
    foto_perfil_url VARCHAR(2048) NULL,
    foto_portada_url VARCHAR(2048) NULL,
    sitio_web VARCHAR(255) NULL,
    ubicacion_ciudad VARCHAR(100) NULL,
    ubicacion_pais VARCHAR(100) NULL,
    latitud DECIMAL(9, 6) NULL,
    longitud DECIMAL(9, 6) NULL,
    CONSTRAINT pk_mascota_perfil
        PRIMARY KEY (mascota_id)
) ENGINE=SPIDER
  COMMENT='wrapper "mysql", srv "dn_a"';


-- Fragmento particionado por la duena del mensaje leido.
-- MENSAJE_LECTURA   (dueno = mascota_id)

-- 1) La tabla de uso normal: particionada por la paridad del dueno.
--    p0 = MOD(mascota_id,2)=0 -> dn_a    p1 = MOD(mascota_id,2)=1 -> dn_b
CREATE TABLE IF NOT EXISTS MENSAJE_LECTURA (
    mensaje_id BIGINT UNSIGNED NOT NULL,
    mascota_id BIGINT UNSIGNED NOT NULL,
    leido_en DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT pk_mensaje_lectura
        PRIMARY KEY (mensaje_id, mascota_id),
    INDEX idx_ml_mascota
        (mascota_id),
    INDEX idx_ml_mensaje_leido
        (mensaje_id, leido_en)
) ENGINE=SPIDER
  COMMENT='wrapper "mysql", table "MENSAJE_LECTURA"'
PARTITION BY HASH (mascota_id)
(
    PARTITION p0 COMMENT = 'srv "dn_a", table "MENSAJE_LECTURA"',
    PARTITION p1 COMMENT = 'srv "dn_b", table "MENSAJE_LECTURA"'
);

-- 2) Solo la mitad de dn_a.
CREATE TABLE IF NOT EXISTS MENSAJE_LECTURA_NODO_A (
    mensaje_id BIGINT UNSIGNED NOT NULL,
    mascota_id BIGINT UNSIGNED NOT NULL,
    leido_en DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (mensaje_id, mascota_id)
) ENGINE=SPIDER
  COMMENT='wrapper "mysql", srv "dn_a", table "MENSAJE_LECTURA"';

-- 2) Solo la mitad de dn_b.
CREATE TABLE IF NOT EXISTS MENSAJE_LECTURA_NODO_B (
    mensaje_id BIGINT UNSIGNED NOT NULL,
    mascota_id BIGINT UNSIGNED NOT NULL,
    leido_en DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (mensaje_id, mascota_id)
) ENGINE=SPIDER
  COMMENT='wrapper "mysql", srv "dn_b", table "MENSAJE_LECTURA"';

-- 3) La tabla original reconstruida.
CREATE OR REPLACE VIEW MENSAJE_LECTURA_GLOBAL AS
SELECT mensaje_id, mascota_id, leido_en FROM MENSAJE_LECTURA_NODO_A
UNION ALL
SELECT mensaje_id, mascota_id, leido_en FROM MENSAJE_LECTURA_NODO_B;

-- Vistas de lectura: unen el padre con todos sus satelites.
CREATE OR REPLACE VIEW vUSUARIO AS
SELECT p.id, p.nombre, p.email, p.contrasena_actualizada_en, p.creado_en, p.actualizado_en, p.activo, p.plan, p.eliminada_en,
         s0.contrasena_hash,
         s1.telefono,
         s1.ubicacion_ciudad,
         s1.ubicacion_pais,
         s1.biografia
  FROM USUARIO p
  LEFT JOIN USUARIO_CREDENCIALES s0 ON s0.usuario_id = p.id
  LEFT JOIN USUARIO_PERFIL s1 ON s1.usuario_id = p.id;
CREATE OR REPLACE VIEW vMASCOTA AS
SELECT p.id, p.nombre, p.nombre_usuario, p.especie_id, p.raza_id, p.sexo, p.fecha_nacimiento, p.es_privada, p.verificada, p.verificada_en, p.eliminada_en, p.creado_en, p.actualizado_en,
         s0.biografia,
         s0.foto_perfil_url,
         s0.foto_portada_url,
         s0.sitio_web,
         s0.ubicacion_ciudad,
         s0.ubicacion_pais,
         s0.latitud,
         s0.longitud
  FROM MASCOTA p
  LEFT JOIN MASCOTA_PERFIL s0 ON s0.mascota_id = p.id;
CREATE OR REPLACE VIEW vPUBLICACION AS
SELECT p.id, p.mascota_id, p.publicacion_origen_id, p.creado_en, p.actualizado_en, p.eliminado_en,
         s0.texto
  FROM PUBLICACION p
  LEFT JOIN PUBLICACION_TEXTO s0 ON s0.publicacion_id = p.id;

-- Procedimientos de escritura.
DELIMITER //
DROP PROCEDURE IF EXISTS sp_mensaje_lectura;
CREATE PROCEDURE sp_mensaje_lectura
(
    IN p_mascota_id BIGINT UNSIGNED,
    IN p_mensaje_id BIGINT UNSIGNED
)
BEGIN
    -- No se dice a que nodo va: lo decide la particion.
    INSERT INTO MENSAJE_LECTURA (mascota_id, mensaje_id) VALUES (p_mascota_id, p_mensaje_id)
    ON DUPLICATE KEY UPDATE leido_en = NOW();
END;
//
DROP PROCEDURE IF EXISTS sp_notificacion;
CREATE PROCEDURE sp_notificacion
(
    IN p_destinatario_id BIGINT UNSIGNED,
    IN p_actor_id BIGINT UNSIGNED,
    IN p_tipo ENUM('SEGUIMIENTO', 'SOLICITUD_SEGUIMIENTO', 'LIKE_PUBLICACION', 'LIKE_COMENTARIO', 'LIKE_HISTORIA', 'COMENTARIO', 'RESPUESTA', 'MENCION', 'REPOST', 'MENSAJE', 'RESPUESTA_HISTORIA', 'APELACION', 'SOPORTE'),
    IN p_publicacion_id BIGINT UNSIGNED,
    IN p_comentario_id BIGINT UNSIGNED,
    IN p_historia_id BIGINT UNSIGNED,
    IN p_conversacion_id BIGINT UNSIGNED,
    IN p_mensaje_id BIGINT UNSIGNED,
    OUT p_id BIGINT UNSIGNED
)
BEGIN
    -- No se dice a que nodo va: lo decide la particion.
    INSERT INTO NOTIFICACION (destinatario_id, actor_id, tipo, publicacion_id, comentario_id, historia_id, conversacion_id, mensaje_id) VALUES (p_destinatario_id, p_actor_id, p_tipo, p_publicacion_id, p_comentario_id, p_historia_id, p_conversacion_id, p_mensaje_id);
    SET p_id = LAST_INSERT_ID();
END;
//
DROP PROCEDURE IF EXISTS sp_usuario_crear;
CREATE PROCEDURE sp_usuario_crear
(
    IN p_nombre VARCHAR(255),
    IN p_email VARCHAR(320),
    IN p_contrasena_hash VARCHAR(255),
    IN p_telefono VARCHAR(32),
    IN p_ubicacion_ciudad VARCHAR(100),
    IN p_ubicacion_pais VARCHAR(100),
    IN p_biografia VARCHAR(500),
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
    INSERT INTO USUARIO_PERFIL (usuario_id, telefono, ubicacion_ciudad, ubicacion_pais, biografia)
    VALUES (p_id, p_telefono, p_ubicacion_ciudad, p_ubicacion_pais, p_biografia);
END;
//
DROP PROCEDURE IF EXISTS sp_mascota_crear;
CREATE PROCEDURE sp_mascota_crear
(
    IN p_nombre VARCHAR(100),
    IN p_nombre_usuario VARCHAR(50),
    IN p_especie_id SMALLINT UNSIGNED,
    IN p_biografia VARCHAR(1000),
    IN p_foto_perfil_url VARCHAR(2048),
    IN p_foto_portada_url VARCHAR(2048),
    IN p_sitio_web VARCHAR(255),
    IN p_ubicacion_ciudad VARCHAR(100),
    IN p_ubicacion_pais VARCHAR(100),
    IN p_latitud DECIMAL(9, 6),
    IN p_longitud DECIMAL(9, 6),
    OUT p_id BIGINT UNSIGNED
)
BEGIN
    -- Corte vertical: la fila vive en varias tablas y todas las
    -- escrituras van juntas.
    INSERT INTO MASCOTA (nombre, nombre_usuario, especie_id)
    VALUES (p_nombre, p_nombre_usuario, p_especie_id);
    SET p_id = LAST_INSERT_ID();
    INSERT INTO MASCOTA_PERFIL (mascota_id, biografia, foto_perfil_url, foto_portada_url, sitio_web, ubicacion_ciudad, ubicacion_pais, latitud, longitud)
    VALUES (p_id, p_biografia, p_foto_perfil_url, p_foto_portada_url, p_sitio_web, p_ubicacion_ciudad, p_ubicacion_pais, p_latitud, p_longitud);
END;
//
DROP PROCEDURE IF EXISTS sp_publicacion_crear;
CREATE PROCEDURE sp_publicacion_crear
(
    IN p_mascota_id BIGINT UNSIGNED,
    IN p_texto TEXT,
    OUT p_id BIGINT UNSIGNED
)
BEGIN
    -- Corte vertical: la fila vive en varias tablas y todas las
    -- escrituras van juntas.
    INSERT INTO PUBLICACION (mascota_id)
    VALUES (p_mascota_id);
    SET p_id = LAST_INSERT_ID();
    INSERT INTO PUBLICACION_TEXTO (publicacion_id, texto)
    VALUES (p_id, p_texto);
END;
//
DELIMITER ;

SELECT 'envoltorios y procedimientos aplicados' AS resultado;
