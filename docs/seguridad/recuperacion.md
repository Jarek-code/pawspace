# Recuperación

Procedimiento para volver de un incidente con una pérdida declarada y verificable.
Se escribe como guion porque el éxito no depende de recordar comandos, sino de
seguir un orden y validar cada paso.

## Quién decide

| Rol | Decide | Ejecuta |
|---|---|---|
| Responsable de BD | Declara el incidente y la cota de recuperación | Elige el respaldo y la hora de corte |
| DevOps | Autoriza detener y reemplazar el volumen | Corre `recuperar-a-instante.sh` |
| Auditor | Verifica que el incidente y la recuperación quedaron registrados | Revisa traza y bitácora |

Sin autorización de los dos primeros no se toca un volumen: restaurar de más es
tan grave como no restaurar.

## Qué se pierde

El cota se elige antes de restaurar y se declara después. Todo lo confirmado al
cliente por encima de la cota se pierde; esa pérdida va en el reporte del
incidente, no se descubre después.

- Con promoción de réplica (`rep_a` al día): RPO ≈ 0.
- Con restauración desde respaldo y binlog: RPO = lo que haya entre la cota y el
  último cambio.

## Procedimiento

**1. Diagnosticar y congelar.** Detener las escrituras de la aplicación para que
la cota no se mueva mientras se elige el respaldo.

**2. Elegir el respaldo y la cota.** El físico más reciente y los incrementales
posteriores; la cota es el instante anterior a la sentencia destructiva.

**3. Restaurar.**

```bash
./devops/scripts/recuperar-a-instante.sh --cota "2026-11-27 14:36:59" --si
```

El script detiene el nodo, prepara el respaldo sobre una copia de trabajo,
reemplaza el volumen de datos, arranca, reaplica el registro binario hasta la cota
y valida. Con `--solo-comando` imprime la reaplicación sin tocar nada, útil para
ensayar.

**4. Validar.** `mariadb-check` sobre la base y conteos de las tablas de negocio y
de los fragmentos. Si la validación falla, no se reabre el servicio.

**5. Reposicionar las réplicas.** Quedaron por delante del maestro restaurado:
hay que reconstruirlas desde el respaldo, no desde su posición actual.

**6. Registrar.** Cota, respaldo usado, tiempo total, filas recuperadas, pérdida
declarada y acción correctiva.

## Ensayo (evidencia)

El respaldo no se da por bueno hasta que se restaura. `verificar-respaldo.sh`
prepara el respaldo físico, arranca una instancia desechable con esos datos y
valida. Resultado del último ensayo:

| Comprobación | Resultado |
|---|---|
| `mariabackup --prepare` del completo | sin errores |
| Arranque de la instancia de prueba | lista en 2 s |
| `mariadb-check --databases pawspace` | sin errores |
| Tablas restauradas | 29 |
| Conteos: usuarios, mascotas, publicaciones, comentarios | 7 / 6 / 9 / 10 |
| Fragmentos conservados: me gusta, vistas, notificaciones | 9 / 7 / 8 |

Un respaldo se considera válido solo si se cumplen las cuatro condiciones:
consistencia, integridad con huellas, cadena completa y **restaurabilidad
demostrada**. La cuarta es la que suele omitirse.

## Tiempos

| Escenario | RPO | RTO objetivo | Cómo se logra |
|---|---|---|---|
| Pérdida de la instancia `dn_a` | ≈ 0 | 15 min | Promoción de `rep_a` y redirección de conexiones |
| Pérdida del volumen de `dn_a` | hasta la cota | 30 min | Restauración física + binlog |
| Pérdida del sitio completo | 24 h | 2 h | Respaldo del día anterior y reconstrucción del clúster |
| Pérdida de la OODB | 24 h | 4 h | Volcado del volumen y revisión de anclas |

El RTO real suma detección, decisión, restauración, reaplicación y validación; se
mide en el ensayo y se anota la desviación, porque es lo que dispara la acción
correctiva.

## Errores que este guion evita

- Restaurar sin haber cerrado el registro binario: la cadena queda partida.
- Reaplicar binlog sin cota: se repite la sentencia destructiva.
- Reabrir el servicio antes de validar: se propaga el daño a las réplicas.
- Olvidar las réplicas: vuelven a escribir datos que ya no existen en el maestro.
