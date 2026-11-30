# Espejeo y réplica

La réplica de la primera unidad responde a un problema de distribución: cada nodo
tiene la mitad que le toca. Esta capa responde a uno de continuidad: qué pasa si un
nodo deja de responder y cuánto dato se acepta perder.

## Qué está configurado

| Pieza | Valor | Nodo |
|---|---|---|
| GTID estricto | `gtid_strict_mode=ON` | `dn_a`, `rep_a`, `rep_b` (ver nota) |
| Semisíncrono maestro | `rpl_semi_sync_master_enabled=ON` | `dn_a`, `dn_b` |
| Semisíncrono esclavo | `rpl_semi_sync_slave_enabled=ON` | los cinco |
| Punto de espera | `AFTER_SYNC` (por omisión sería `AFTER_COMMIT`) | `dn_a`, `dn_b` |
| Espera máxima | 10 s antes de degradar a asíncrono | `dn_a`, `dn_b` |
| Posición | `MASTER_USE_GTID=slave_pos` | `dn_b`, `rep_a`, `rep_b` |
| Cascada | `log_slave_updates=ON` en `dn_b` | `dn_b` |

El semisíncrono **viene integrado** en MariaDB 11.4: no hizo falta instalar
plugins ni cambiar la imagen. Con `AFTER_SYNC` el commit espera el acuse del
espejo antes de confirmar al cliente; si el espejo no responde en 10 s, la sesión
degrada a asíncrona y se registra el evento.

**Por qué `dn_b` queda fuera del modo estricto.** `dn_b` es a la vez esclavo de
`dn_a` y maestro de `rep_b`, y además escribe su propio fragmento: al intercalarse
dos dominios de GTID, el modo estricto rechaza la secuencia
(`0-11-1145` llegaría después de `0-12-1162`) y detiene el hilo SQL. Se deja
apagado solo ahí, con el comentario correspondiente en `database/conf/dn_b.cnf`;
el resto de los nodos lo lleva encendido.

## Verificación

```bash
# En el maestro
docker exec pawspace-dn-a mariadb -uroot -p"$DB_ROOT_PASSWORD" -e "
  SHOW GLOBAL STATUS LIKE 'Rpl_semi_sync_master_status';   -- ON
  SHOW GLOBAL STATUS LIKE 'Rpl_semi_sync_master_clients';  -- 2
  SHOW GLOBAL STATUS LIKE 'Rpl_semi_sync_master_yes_tx';"
```

Resultado medido tras una escritura de prueba: `status=ON`, `clients=2`,
`yes_tx=2`, `no_tx=0`. Es decir: las dos transacciones fueron confirmadas por el
espejo, ninguna quedó solo en asíncrono.

```bash
# En cada réplica
docker exec pawspace-rep-a mariadb -uroot -p"$DB_ROOT_PASSWORD" -e "SHOW SLAVE STATUS\G" |
  grep -E "Slave_IO_Running|Slave_SQL_Running|Using_Gtid"
```

Resultado: `IO=Yes`, `SQL=Yes`, `Using_Gtid=Slave_Pos` en `dn_b`, `rep_a` y `rep_b`.

## Conmutación

`./devops/scripts/promover-replica.sh --nodo rep_a` comprueba que la réplica esté
al día y use GTID, espera la posición con `MASTER_GTID_WAIT`, y con `--si`:

```
STOP SLAVE;  RESET SLAVE ALL;  SET GLOBAL read_only=OFF;
```

**Tiempo medido en el ensayo: 171 ms** desde el `STOP SLAVE` hasta la primera
escritura aceptada como maestro, incluyendo una tabla creada y descartada para
comprobarlo. Después se devolvió a su papel de réplica con `read_only=ON` y
`CHANGE MASTER TO … MASTER_USE_GTID=slave_pos`, y volvió a sincronizar
(`IO=Yes`, `SQL=Yes`) sin recalcular posiciones.

Ese número es el que va al reporte del incidente: el RTO real suma detección,
decisión y redirección de la aplicación, no solo el cambio de rol.

## Por qué GTID

Con archivo y posición, una conmutación obliga a leer `MASTER_LOG_FILE` y
`MASTER_LOG_POS` del nodo caído —que es justo lo que no está disponible— y a
reposicionar cada réplica a mano. Con GTID el nodo que vuelve pide lo que le falta
y el maestro se lo entrega: la conmutación y la reincorporación son la misma
instrucción.

## Límites

- El semisíncrono garantiza que al menos un espejo **recibió** la transacción, no
  que la aplicó.
- Ninguna réplica protege del borrado lógico: la sentencia se replica con la misma
  fidelidad que el dato correcto. Para eso está `respaldar.sh` y el punto de
  recuperación a un instante.
- `rep_a` y `rep_b` arrancan con `skip-log-bin`: si se promueven hay que quitarlo,
  o el nuevo maestro no podrá alimentar a nadie.
- La promoción es manual; automatizarla exige un testigo o un monitor externo, que
  queda fuera del alcance actual.
