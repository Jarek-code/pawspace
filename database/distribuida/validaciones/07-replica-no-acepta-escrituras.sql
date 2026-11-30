-- VALIDACION 7 - el nodo de respaldo NO acepta escrituras
--
-- Tiene dos partes porque MariaDB no frena a las cuentas con SUPER: `read_only`
-- protege del cliente normal, no de root. Por eso el intento se hace con la
-- cuenta de la aplicacion y desde otro contenedor.
--
--   1. En la replica, con root: la instancia declara solo lectura.
--
--      docker exec -i pawspace-rep-a mariadb -uroot -p"$DB_ROOT_PASSWORD" pawspace \
--          < database/distribuida/validaciones/07-replica-no-acepta-escrituras.sql
--
--   2. Desde el nodo de acceso, con la cuenta de la aplicacion (sin SUPER), el
--      intento de escritura DEBE fallar con ERROR 1290:
--
--      docker exec pawspace-spider mariadb -h rep_a -uspider -pspiderpw pawspace \
--          -e "INSERT INTO MASCOTA (id, nombre, nombre_usuario, especie_id) \
--              VALUES (0, 'No debe quedar', 'no-debe-quedar', 1)"
--
-- El intento de abajo va en una transaccion que se revierte: si se ejecuta por
-- error en un nodo que si escribe, no deja filas.

USE pawspace;

SELECT @@server_id AS server_id, @@read_only AS solo_lectura,
       @@hostname AS nodo, CURRENT_USER() AS cuenta;

SELECT '--- en una replica, solo_lectura DEBE ser 1 ---' AS nota;

SELECT CASE WHEN @@read_only = 1 THEN 'ok' ELSE 'FALLA: la replica acepta escrituras' END AS resultado;

SELECT '--- intento con root (puede escribir: para eso esta la cuenta de la aplicacion) ---' AS nota;

START TRANSACTION;

INSERT INTO MASCOTA (id, nombre, nombre_usuario, especie_id)
SELECT COALESCE(MAX(id), 0) + 1,
       'No debe quedar',
       CONCAT('no-debe-quedar-', COALESCE(MAX(id), 0) + 1),
       1
  FROM MASCOTA;

ROLLBACK;

SELECT '--- y no quedo ninguna fila de la prueba ---' AS nota;

SELECT COUNT(*) AS filas_de_prueba
  FROM MASCOTA
 WHERE nombre = 'No debe quedar';
