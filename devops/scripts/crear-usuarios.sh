#!/usr/bin/env bash
# Crea las cuentas de base de datos con los secretos del .env y les asigna su rol.
# Idempotente: se puede correr las veces que haga falta.
#
#     ./devops/scripts/crear-usuarios.sh
#
# Requiere haber aplicado antes database/seguridad/01-roles.sql en el nodo que
# corresponda. Las contrasenas no aparecen en ningun archivo del repositorio.

set -uo pipefail

RAIZ="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$RAIZ"
[ -f .env ] && set -a && . ./.env && set +a

PW="${DB_ROOT_PASSWORD:-rootpass}"
# Cada cuenta solo puede conectarse desde la red donde vive su consumidor:
# la aplicacion llega por pawspace-net y la operacion por red_bd.
HOST_APP="${HOST_APP:-172.19.%}"
HOST_BD="${HOST_BD:-172.30.0.%}"

# Si falta un secreto se genera uno y se escribe en .env.local, que no se versiona.
SECRETOS="$RAIZ/.env.local"
[ -f "$SECRETOS" ] && set -a && . "$SECRETOS" && set +a

generar() {
    local variable="$1"
    if [ -z "$(eval "printf '%s' \"\${$variable:-}\"")" ]; then
        local clave
        clave="$(openssl rand -base64 24 | tr -d '/+=' | cut -c1-24)"
        printf '%s=%s\n' "$variable" "$clave" >> "$SECRETOS"
        export "$variable=$clave"
        printf '  %-26s generada en .env.local\n' "$variable"
    fi
}

generar DB_ADMIN_PASSWORD
generar DB_OPERADOR_PASSWORD
generar DB_AUDITOR_PASSWORD
generar DB_RESPALDO_PASSWORD
generar DB_LECTOR_PASSWORD
generar MONGO_APP_PASSWORD
generar MONGO_ROOT_PASSWORD

paso() {
    local nodo="$1" nombre="$2" sql="$3"
    printf '  %-34s en %-7s ' "$nombre" "$nodo"
    if docker exec -i "pawspace-${nodo//_/-}" mariadb -uroot -p"$PW" -e "$sql" 2>/tmp/usuarios.err; then
        echo "OK"
    else
        echo "FALLO"; sed 's/^/    /' /tmp/usuarios.err
    fi
}

# Un usuario por funcion. CREATE USER ... IF NOT EXISTS no cambia la clave de una
# cuenta que ya existe: para rotarla hay que hacer ALTER USER.
usuario() {
    local nodo="$1" cuenta="$2" clave="$3" host="$4" rol="$5"
    paso "$nodo" "cuenta $cuenta" "
        CREATE USER IF NOT EXISTS '$cuenta'@'$host' IDENTIFIED BY '$clave';
        ALTER USER '$cuenta'@'$host' IDENTIFIED BY '$clave';
        $(for r in ${rol//,/ }; do echo "GRANT $r TO '$cuenta'@'$host';"; done)
        $(for r in ${rol//,/ }; do echo "SET DEFAULT ROLE $r FOR '$cuenta'@'$host';"; done)"
}

echo "### roles"
for nodo in spider dn_a dn_b rep_a rep_b; do
    printf '  %-34s en %-7s ' "01-roles.sql" "$nodo"
    if docker exec -i "pawspace-${nodo//_/-}" mariadb -uroot -p"$PW" \
        < database/seguridad/01-roles.sql 2>/tmp/roles.err; then echo "OK"
    else echo "FALLO"; sed 's/^/    /' /tmp/roles.err; fi
done

echo "### cuentas del nodo de acceso (spider)"
usuario spider "${DB_USER:-pawuser}" "${DB_PASSWORD:-pawpass}" "$HOST_APP" 'rol_lectura, rol_escritura'
usuario spider pawlector "$DB_LECTOR_PASSWORD" "$HOST_APP" 'rol_lectura'
usuario spider operador "$DB_OPERADOR_PASSWORD" "$HOST_BD" 'rol_operacion'
usuario spider auditor "$DB_AUDITOR_PASSWORD" "$HOST_BD" 'rol_auditor'

echo "### cuentas del nodo maestro (dn_a)"
usuario dn_a dbadmin "$DB_ADMIN_PASSWORD" "$HOST_BD" 'rol_administracion'
usuario dn_a respaldo "$DB_RESPALDO_PASSWORD" "$HOST_BD" 'rol_respaldo'
# mariabackup corre dentro del nodo y entra por el socket local.
usuario dn_a respaldo "$DB_RESPALDO_PASSWORD" 'localhost' 'rol_respaldo'
usuario dn_a operador "$DB_OPERADOR_PASSWORD" "$HOST_BD" 'rol_operacion'
usuario dn_a auditor "$DB_AUDITOR_PASSWORD" "$HOST_BD" 'rol_auditor'

# Las réplicas también se monitorean: el exportador entra como operador.
for nodo in dn_b rep_a rep_b; do
    usuario "$nodo" operador "$DB_OPERADOR_PASSWORD" 'localhost' 'rol_operacion'
    usuario "$nodo" operador "$DB_OPERADOR_PASSWORD" "$HOST_BD" 'rol_operacion'
done

# Cuentas antiguas con host comodin o en la red equivocada: se retiran para que
# no quede una puerta abierta desde cualquier origen.
paso spider "retirar pawuser@'%'" "DROP USER IF EXISTS 'pawuser'@'%';"
paso spider "retirar pawlector en red_bd" "DROP USER IF EXISTS 'pawlector'@'172.30.0.%';"

# El administrador del esquema deja de tener ALL PRIVILEGES: pasa a rol.
paso dn_a "admin sin privilegios globales" "
    CREATE USER IF NOT EXISTS 'admin'@'localhost' IDENTIFIED BY '$DB_ADMIN_PASSWORD';
    ALTER USER 'admin'@'localhost' IDENTIFIED BY '$DB_ADMIN_PASSWORD';
    REVOKE ALL PRIVILEGES, GRANT OPTION FROM 'admin'@'localhost';
    GRANT rol_administracion TO 'admin'@'localhost';
    SET DEFAULT ROLE rol_administracion FOR 'admin'@'localhost';"

echo
echo "### comprobacion"
for nodo in spider dn_a; do
    echo "--- $nodo"
    docker exec -i "pawspace-${nodo//_/-}" mariadb -uroot -p"$PW" -e "
        SELECT u.User, u.Host,
               IFNULL(GROUP_CONCAT(DISTINCT r.Role ORDER BY r.Role), 'SIN ROL') AS roles
          FROM mysql.user u
          LEFT JOIN mysql.roles_mapping r ON r.User = u.User AND r.Host = u.Host
         WHERE u.User IN ('pawuser','pawlector','operador','auditor','respaldo',
                          'dbadmin','admin','spider','repl')
         GROUP BY u.User, u.Host ORDER BY u.User;" 2>/dev/null
done
echo
echo "  Secretos nuevos en .env.local (no se versiona)."
