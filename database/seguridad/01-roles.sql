-- PAWSPACE - ROLES DE BASE DE DATOS
--
-- Permisos por funcion, no por persona: quien administra el esquema no opera,
-- quien opera no audita y quien audita no modifica. Se aplica en el nodo donde
-- se conecta cada usuario (spider para la aplicacion, dn_a para respaldo y
-- administracion).
--
--     docker exec -i pawspace-spider mariadb -uroot -p"$DB_ROOT_PASSWORD" \
--         < database/seguridad/01-roles.sql
--
-- Las cuentas y sus contrasenas las crea devops/scripts/crear-usuarios.sh, que
-- lee los secretos del .env: este archivo no lleva ninguna clave.

-- LECTURA: informes y consultas de solo lectura.
CREATE ROLE IF NOT EXISTS rol_lectura;
GRANT SELECT ON pawspace.* TO rol_lectura;

-- ESCRITURA: lo que hace la API. DML y los procedimientos de escritura.
CREATE ROLE IF NOT EXISTS rol_escritura;
GRANT SELECT, INSERT, UPDATE, DELETE, EXECUTE ON pawspace.* TO rol_escritura;

-- OPERACION: diagnosticar. Ve sesiones, estado de replica y variables; no
-- escribe ni cambia el esquema.
CREATE ROLE IF NOT EXISTS rol_operacion;
GRANT PROCESS, REPLICATION CLIENT, SHOW DATABASES, RELOAD ON *.* TO rol_operacion;
GRANT SELECT ON pawspace.* TO rol_operacion;
-- Lo que necesita el exportador de métricas: digest de consultas y estado de réplica.
GRANT SELECT ON performance_schema.* TO rol_operacion;
GRANT SLAVE MONITOR ON *.* TO rol_operacion;

-- RESPALDO: lo que exige mariabackup y nada mas.
CREATE ROLE IF NOT EXISTS rol_respaldo;
-- En MariaDB 11.4 REPLICATION CLIENT se muestra como BINLOG MONITOR: es el
-- privilegio que mariabackup necesita para leer la posicion del registro.
GRANT SELECT, RELOAD, PROCESS, LOCK TABLES, REPLICATION CLIENT ON *.* TO rol_respaldo;
GRANT SELECT, TRIGGER, EVENT ON pawspace.* TO rol_respaldo;

-- AUDITOR: lee la traza y el estado. No toca datos de negocio.
CREATE ROLE IF NOT EXISTS rol_auditor;
GRANT PROCESS, REPLICATION CLIENT ON *.* TO rol_auditor;
GRANT SELECT ON pawspace.* TO rol_auditor;

-- ADMINISTRACION: construye y migra. Es la unica con DDL, y solo sobre
-- pawspace: no tiene privilegios globales.
CREATE ROLE IF NOT EXISTS rol_administracion;
GRANT ALL PRIVILEGES ON pawspace.* TO rol_administracion;

FLUSH PRIVILEGES;
