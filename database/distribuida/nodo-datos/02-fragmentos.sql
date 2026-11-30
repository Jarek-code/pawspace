-- NODOS DE DATOS (dn_a y dn_b) - FRAGMENTOS HORIZONTALES
-- GENERADO por devops/scripts/generar_sql.py -- no editar a mano

USE pawspace;

-- ME_GUSTA_PUBLICACION   dueno = mascota_id
--   PRIMARY KEY (id)  ->  PRIMARY KEY (id, mascota_id)
-- ---------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS ME_GUSTA_PUBLICACION (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    publicacion_id BIGINT UNSIGNED NOT NULL,
    mascota_id BIGINT UNSIGNED NOT NULL,
    creado_en DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT pk_me_gusta_publicacion
        PRIMARY KEY (id, mascota_id),
    CONSTRAINT uq_mgp_publicacion_mascota
        UNIQUE (publicacion_id, mascota_id),
    INDEX idx_mgp_publicacion (publicacion_id),
    INDEX idx_mgp_mascota (mascota_id),
    INDEX idx_mgp_publicacion
        (publicacion_id),
    INDEX idx_mgp_mascota
        (mascota_id)
) ENGINE=InnoDB;;

-- ME_GUSTA_COMENTARIO   dueno = mascota_id
--   PRIMARY KEY (id)  ->  PRIMARY KEY (id, mascota_id)
-- ---------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS ME_GUSTA_COMENTARIO (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    comentario_id BIGINT UNSIGNED NOT NULL,
    mascota_id BIGINT UNSIGNED NOT NULL,
    creado_en DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT pk_me_gusta_comentario
        PRIMARY KEY (id, mascota_id),
    CONSTRAINT uq_mgc_comentario_mascota
        UNIQUE (comentario_id, mascota_id),
    INDEX idx_mgc_comentario (comentario_id),
    INDEX idx_mgc_mascota (mascota_id),
    INDEX idx_mgc_comentario
        (comentario_id),
    INDEX idx_mgc_mascota
        (mascota_id)
) ENGINE=InnoDB;;

-- ME_GUSTA_HISTORIA   dueno = mascota_id
--   PRIMARY KEY (id)  ->  PRIMARY KEY (id, mascota_id)
-- ---------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS ME_GUSTA_HISTORIA (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    historia_id BIGINT UNSIGNED NOT NULL,
    mascota_id BIGINT UNSIGNED NOT NULL,
    creado_en DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT pk_me_gusta_historia
        PRIMARY KEY (id, mascota_id),
    CONSTRAINT uq_mgh_historia_mascota
        UNIQUE (historia_id, mascota_id),
    INDEX idx_mgh_historia (historia_id),
    INDEX idx_mgh_mascota (mascota_id),
    INDEX idx_mgh_historia
        (historia_id),
    INDEX idx_mgh_mascota
        (mascota_id)
) ENGINE=InnoDB;;

-- HISTORIA_VISTA   dueno = mascota_id
--   la PK original (historia_id, mascota_id) ya incluye mascota_id: no cambia
-- ---------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS HISTORIA_VISTA (
    historia_id BIGINT UNSIGNED NOT NULL,
    mascota_id BIGINT UNSIGNED NOT NULL,
    vista_en DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT pk_historia_vista
        PRIMARY KEY (historia_id, mascota_id),
    INDEX idx_hv_historia (historia_id),
    INDEX idx_hv_mascota (mascota_id),
    INDEX idx_hv_mascota
        (mascota_id),
    INDEX idx_hv_historia_vista
        (historia_id, vista_en)
) ENGINE=InnoDB;;

-- MENSAJE_LECTURA   dueno = mascota_id
--   la PK original (mensaje_id, mascota_id) ya incluye mascota_id: no cambia
-- ---------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS MENSAJE_LECTURA (
    mensaje_id BIGINT UNSIGNED NOT NULL,
    mascota_id BIGINT UNSIGNED NOT NULL,
    leido_en DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT pk_mensaje_lectura
        PRIMARY KEY (mensaje_id, mascota_id),
    INDEX idx_ml_mensaje (mensaje_id),
    INDEX idx_ml_mascota (mascota_id),
    INDEX idx_ml_mascota
        (mascota_id),
    INDEX idx_ml_mensaje_leido
        (mensaje_id, leido_en)
) ENGINE=InnoDB;;

-- NOTIFICACION   dueno = destinatario_id
--   PRIMARY KEY (id)  ->  PRIMARY KEY (id, destinatario_id)
-- ---------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS NOTIFICACION (
    id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    destinatario_id BIGINT UNSIGNED NOT NULL,
    actor_id BIGINT UNSIGNED NULL,
    tipo ENUM(
        'SEGUIMIENTO',
        'SOLICITUD_SEGUIMIENTO',
        'LIKE_PUBLICACION',
        'LIKE_COMENTARIO',
        'LIKE_HISTORIA',
        'COMENTARIO',
        'RESPUESTA',
        'MENCION',
        'REPOST',
        'MENSAJE',
        'RESPUESTA_HISTORIA',
        'APELACION',
        'SOPORTE'
    ) NOT NULL,
    publicacion_id BIGINT UNSIGNED NULL,
    comentario_id BIGINT UNSIGNED NULL,
    historia_id BIGINT UNSIGNED NULL,
    conversacion_id BIGINT UNSIGNED NULL,
    mensaje_id BIGINT UNSIGNED NULL,
    leida_en DATETIME NULL,
    creado_en DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT pk_notificacion
        PRIMARY KEY (id, destinatario_id),
    INDEX idx_notificacion_destinatario (destinatario_id),
    INDEX idx_notificacion_actor (actor_id),
    INDEX idx_notificacion_publicacion (publicacion_id),
    INDEX idx_notificacion_comentario (comentario_id),
    INDEX idx_notificacion_historia (historia_id),
    INDEX idx_notificacion_conversacion (conversacion_id),
    INDEX idx_notificacion_mensaje (mensaje_id),
    INDEX idx_notificacion_destinatario_creado
        (destinatario_id, creado_en),
    INDEX idx_notificacion_no_leida
        (destinatario_id, leida_en),
    INDEX idx_notificacion_actor
        (actor_id),
    INDEX idx_notificacion_publicacion
        (publicacion_id),
    INDEX idx_notificacion_comentario
        (comentario_id),
    INDEX idx_notificacion_historia
        (historia_id),
    INDEX idx_notificacion_conversacion
        (conversacion_id),
    INDEX idx_notificacion_mensaje
        (mensaje_id)
) ENGINE=InnoDB;;
