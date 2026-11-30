-- PAWSPACE - MIGRACION 03 - AYUDA, LEGAL Y CONTROL DE MIGRACIONES
--
--     docker exec -i pawspace-dn-a mariadb -uroot -p"$DB_ROOT_PASSWORD" \
--         < database/migraciones/03-mariadb-ayuda-legal.sql
--
-- El contenido del centro de ayuda y los documentos legales viven en PostgreSQL
-- (database/postgres/01-esquema.sql). Aqui queda el consentimiento, que es dato
-- de usuario, y el registro de migraciones aplicadas.

USE pawspace;

-- MIGRACION

-- Registro de que migracion se aplico y con que contenido: sin esto, dos bases
-- con el mismo nombre de archivo pueden tener esquemas distintos.
CREATE TABLE MIGRACION (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    version VARCHAR(20) NOT NULL,
    archivo VARCHAR(120) NOT NULL,
    checksum CHAR(64) NOT NULL,
    aplicada_en DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    aplicada_por VARCHAR(100) NOT NULL,

    CONSTRAINT pk_migracion
        PRIMARY KEY (id),

    CONSTRAINT uq_migracion_version
        UNIQUE (version),

    INDEX idx_migracion_archivo (archivo)
) ENGINE=InnoDB;


-- ACEPTACION_DOCUMENTO

-- El consentimiento se queda en MariaDB aunque el texto viva en PostgreSQL: es
-- dato de usuario con clave ajena. Se guarda la huella de la version aceptada,
-- no solo el numero, para probar que texto se acepto.
CREATE TABLE ACEPTACION_DOCUMENTO (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    usuario_id BIGINT UNSIGNED NOT NULL,
    documento_slug VARCHAR(60) NOT NULL,
    documento_version SMALLINT UNSIGNED NOT NULL,
    documento_hash CHAR(64) NOT NULL,
    aceptado_en DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    ip_hash CHAR(64) NULL,

    CONSTRAINT pk_aceptacion_documento
        PRIMARY KEY (id),

    CONSTRAINT uq_ad_usuario_version
        UNIQUE (usuario_id, documento_slug, documento_version),

    CONSTRAINT fk_ad_usuario
        FOREIGN KEY (usuario_id)
        REFERENCES USUARIO(id)
        ON UPDATE CASCADE
        ON DELETE CASCADE,

    INDEX idx_ad_documento (documento_slug, documento_version),
    INDEX idx_ad_usuario (usuario_id, aceptado_en)
) ENGINE=InnoDB;


INSERT INTO MIGRACION (version, archivo, checksum, aplicada_por)
SELECT '03', '03-mariadb-ayuda-legal.sql', SHA2('03-mariadb-ayuda-legal.sql', 256), 'migracion'
 WHERE NOT EXISTS (SELECT 1 FROM MIGRACION WHERE version = '03');

SELECT version, archivo, LEFT(checksum, 12) AS huella, aplicada_en FROM MIGRACION ORDER BY version;
SELECT table_name FROM information_schema.tables
 WHERE table_schema = DATABASE() AND table_name IN ('MIGRACION', 'ACEPTACION_DOCUMENTO');
