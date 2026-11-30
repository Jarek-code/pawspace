-- NODO DN_B - DISPARADORES DE PARIDAD
-- GENERADO por devops/scripts/generar_sql.py -- no editar a mano

USE pawspace;

DELIMITER //

CREATE TRIGGER IF NOT EXISTS trg_me_gusta_publicacion_impar_insert
BEFORE INSERT ON ME_GUSTA_PUBLICACION
FOR EACH ROW
BEGIN
    DECLARE msg VARCHAR(255);

    IF MOD(NEW.mascota_id, 2) <> 1 THEN
        SET msg = CONCAT(
            'fragmento incorrecto: ME_GUSTA_PUBLICACION.mascota_id=', NEW.mascota_id,
            ': este nodo (dn_b) solo acepta duenos IMPAR; los ',
            IF(MOD(NEW.mascota_id, 2) = 0, 'PAR', 'IMPAR'), ' van a dn_a');
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = msg;
    END IF;
END//

CREATE TRIGGER IF NOT EXISTS trg_me_gusta_publicacion_impar_update
BEFORE UPDATE ON ME_GUSTA_PUBLICACION
FOR EACH ROW
BEGIN
    DECLARE msg VARCHAR(255);

    IF MOD(NEW.mascota_id, 2) <> 1 THEN
        SET msg = CONCAT(
            'fragmento incorrecto: ME_GUSTA_PUBLICACION.mascota_id=', NEW.mascota_id,
            ': este nodo (dn_b) solo acepta duenos IMPAR; los ',
            IF(MOD(NEW.mascota_id, 2) = 0, 'PAR', 'IMPAR'), ' van a dn_a');
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = msg;
    END IF;
END//

CREATE TRIGGER IF NOT EXISTS trg_me_gusta_comentario_impar_insert
BEFORE INSERT ON ME_GUSTA_COMENTARIO
FOR EACH ROW
BEGIN
    DECLARE msg VARCHAR(255);

    IF MOD(NEW.mascota_id, 2) <> 1 THEN
        SET msg = CONCAT(
            'fragmento incorrecto: ME_GUSTA_COMENTARIO.mascota_id=', NEW.mascota_id,
            ': este nodo (dn_b) solo acepta duenos IMPAR; los ',
            IF(MOD(NEW.mascota_id, 2) = 0, 'PAR', 'IMPAR'), ' van a dn_a');
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = msg;
    END IF;
END//

CREATE TRIGGER IF NOT EXISTS trg_me_gusta_comentario_impar_update
BEFORE UPDATE ON ME_GUSTA_COMENTARIO
FOR EACH ROW
BEGIN
    DECLARE msg VARCHAR(255);

    IF MOD(NEW.mascota_id, 2) <> 1 THEN
        SET msg = CONCAT(
            'fragmento incorrecto: ME_GUSTA_COMENTARIO.mascota_id=', NEW.mascota_id,
            ': este nodo (dn_b) solo acepta duenos IMPAR; los ',
            IF(MOD(NEW.mascota_id, 2) = 0, 'PAR', 'IMPAR'), ' van a dn_a');
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = msg;
    END IF;
END//

CREATE TRIGGER IF NOT EXISTS trg_me_gusta_historia_impar_insert
BEFORE INSERT ON ME_GUSTA_HISTORIA
FOR EACH ROW
BEGIN
    DECLARE msg VARCHAR(255);

    IF MOD(NEW.mascota_id, 2) <> 1 THEN
        SET msg = CONCAT(
            'fragmento incorrecto: ME_GUSTA_HISTORIA.mascota_id=', NEW.mascota_id,
            ': este nodo (dn_b) solo acepta duenos IMPAR; los ',
            IF(MOD(NEW.mascota_id, 2) = 0, 'PAR', 'IMPAR'), ' van a dn_a');
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = msg;
    END IF;
END//

CREATE TRIGGER IF NOT EXISTS trg_me_gusta_historia_impar_update
BEFORE UPDATE ON ME_GUSTA_HISTORIA
FOR EACH ROW
BEGIN
    DECLARE msg VARCHAR(255);

    IF MOD(NEW.mascota_id, 2) <> 1 THEN
        SET msg = CONCAT(
            'fragmento incorrecto: ME_GUSTA_HISTORIA.mascota_id=', NEW.mascota_id,
            ': este nodo (dn_b) solo acepta duenos IMPAR; los ',
            IF(MOD(NEW.mascota_id, 2) = 0, 'PAR', 'IMPAR'), ' van a dn_a');
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = msg;
    END IF;
END//

CREATE TRIGGER IF NOT EXISTS trg_historia_vista_impar_insert
BEFORE INSERT ON HISTORIA_VISTA
FOR EACH ROW
BEGIN
    DECLARE msg VARCHAR(255);

    IF MOD(NEW.mascota_id, 2) <> 1 THEN
        SET msg = CONCAT(
            'fragmento incorrecto: HISTORIA_VISTA.mascota_id=', NEW.mascota_id,
            ': este nodo (dn_b) solo acepta duenos IMPAR; los ',
            IF(MOD(NEW.mascota_id, 2) = 0, 'PAR', 'IMPAR'), ' van a dn_a');
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = msg;
    END IF;
END//

CREATE TRIGGER IF NOT EXISTS trg_historia_vista_impar_update
BEFORE UPDATE ON HISTORIA_VISTA
FOR EACH ROW
BEGIN
    DECLARE msg VARCHAR(255);

    IF MOD(NEW.mascota_id, 2) <> 1 THEN
        SET msg = CONCAT(
            'fragmento incorrecto: HISTORIA_VISTA.mascota_id=', NEW.mascota_id,
            ': este nodo (dn_b) solo acepta duenos IMPAR; los ',
            IF(MOD(NEW.mascota_id, 2) = 0, 'PAR', 'IMPAR'), ' van a dn_a');
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = msg;
    END IF;
END//

CREATE TRIGGER IF NOT EXISTS trg_mensaje_lectura_impar_insert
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

CREATE TRIGGER IF NOT EXISTS trg_mensaje_lectura_impar_update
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

CREATE TRIGGER IF NOT EXISTS trg_notificacion_impar_insert
BEFORE INSERT ON NOTIFICACION
FOR EACH ROW
BEGIN
    DECLARE msg VARCHAR(255);

    IF MOD(NEW.destinatario_id, 2) <> 1 THEN
        SET msg = CONCAT(
            'fragmento incorrecto: NOTIFICACION.destinatario_id=', NEW.destinatario_id,
            ': este nodo (dn_b) solo acepta duenos IMPAR; los ',
            IF(MOD(NEW.destinatario_id, 2) = 0, 'PAR', 'IMPAR'), ' van a dn_a');
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = msg;
    END IF;
END//

CREATE TRIGGER IF NOT EXISTS trg_notificacion_impar_update
BEFORE UPDATE ON NOTIFICACION
FOR EACH ROW
BEGIN
    DECLARE msg VARCHAR(255);

    IF MOD(NEW.destinatario_id, 2) <> 1 THEN
        SET msg = CONCAT(
            'fragmento incorrecto: NOTIFICACION.destinatario_id=', NEW.destinatario_id,
            ': este nodo (dn_b) solo acepta duenos IMPAR; los ',
            IF(MOD(NEW.destinatario_id, 2) = 0, 'PAR', 'IMPAR'), ' van a dn_a');
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = msg;
    END IF;
END//

DELIMITER ;
