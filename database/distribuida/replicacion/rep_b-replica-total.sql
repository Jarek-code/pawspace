-- REPLICACION ASINCRONA TOTAL:  dn_b  ->  rep_b
-- GENERADO por devops/scripts/generar_sql.py -- no editar a mano

-- OJO: rep_b NO sigue a dn_a directamente, sigue a dn_b.

-- Posicion por GTID: la conmutacion no depende de archivo ni posicion.

CHANGE MASTER TO
  MASTER_HOST='172.30.0.12',
  MASTER_PORT=3306,
  MASTER_USER='repl',
  MASTER_PASSWORD='replpw',
  MASTER_USE_GTID=slave_pos,
  MASTER_CONNECT_RETRY=5;

START SLAVE;

SELECT @@server_id AS server_id, @@read_only AS solo_lectura;
SHOW SLAVE STATUS\G
