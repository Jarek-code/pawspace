// Cuenta de la aplicacion para el registro de accesos.
//
// Se ejecuta en el primer arranque del contenedor (docker-entrypoint-initdb.d)
// con el usuario root ya creado por las variables MONGO_INITDB_ROOT_*. La cuenta
// solo puede leer y escribir la base del registro: no administra la instancia y
// no ve otras bases.
//
// Es idempotente: si la cuenta ya existe, no la vuelve a crear.

const base = process.env.MONGO_INITDB_DATABASE || process.env.MONGO_BD || 'pawspace_logs';
const usuario = process.env.MONGO_APP_USER || 'pawlogs';
const clave = process.env.MONGO_APP_PASSWORD || 'logspass';

const db = db.getSiblingDB(base);

if (db.getUser(usuario) === null) {
  db.createUser({
    user: usuario,
    pwd: clave,
    roles: [{ role: 'readWrite', db: base }],
  });
  print(`usuario de la aplicacion creado: ${usuario} en ${base}`);
} else {
  print(`usuario de la aplicacion ya existe: ${usuario}`);
}

print(`cuentas en ${base}: ${db.getUsers().users.map((u) => u.user).join(', ') || 'ninguna'}`);
