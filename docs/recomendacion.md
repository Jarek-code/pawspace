# Recomendación con lógica difusa

Cómo se decide qué mascotas sugerir y en qué orden mostrar las publicaciones. El motor vive en
`backend/src/services/difuso.py` y las señales en `backend/src/services/recomendacion_servicio.py`.

## Por qué lógica difusa

Los criterios no son independientes ni lineales. Una mascota de la misma especie que publica poco
interesa más que una de otra especie con mucha actividad, pero menos que una de la misma raza que además
está activa. Con una suma ponderada hay que inventar pesos exactos para cada caso; con reglas difusas se
expresa la frontera sin fijarla: «misma especie **y** activa» es una regla, no un peso de 0,3.

## Las cuatro señales

| Señal | Qué mide | Cómo se obtiene |
|---|---|---|
| Afinidad | Misma raza (1,0), misma especie (0,7), nada (0,0) | `MASCOTA.especie_id` y `raza_id` de las dos mascotas |
| Actividad | Cuánto publica en 30 días, o cuán fresca es la publicación | `PUBLICACION` de la ventana, normalizado en el lote |
| Popularidad | Seguidores (mascotas) o conversación (publicaciones) | `SEGUIMIENTO`; reacciones + 2 × comentarios |
| Cercanía | Trato previo: reacciones y comentarios cruzados | `ME_GUSTA_*` y `COMENTARIO`, en los dos sentidos |

La afinidad **no** se normaliza: su escala es del dominio y no una comparación entre candidatas. Las
otras tres se normalizan dentro del lote, así que «mucha actividad» significa mucha **frente a las
demás**.

## Cómo funciona el motor

Es un **Takagi-Sugeno de orden uno**: los antecedentes son conjuntos difusos con trapecios y el
consecuente de cada regla es numérico (una constante por nivel más un término lineal sobre la afinidad).
No hay conjuntos en la salida ni desdifusión por centroide, que es lo que haría un Mamdani.

1. **Difuminar**: cada señal se convierte en su grado de pertenencia a tres conjuntos (bajo, medio, alto)
   con funciones trapezoidales. Un valor de 0,6 pertenece a «media» y a «alta» a la vez.
2. **Ponderar**: cada regla combina sus antecedentes con el mínimo y aporta su consecuente, ponderado por
   esa fuerza. La salida es el promedio ponderado.

Cuatro niveles de salida: baja (0,15), media (0,45), alta (0,75) y muy alta (0,95), más `0,12 × afinidad`
en todas. El techo se reserva para lo que se parece **y** ya generó conversación; parecerse y estar activo
es bueno, pero no lo mejor. Al ser un promedio y no un centroide, la salida es continua: dos candidatas con
las mismas reglas y distinta fuerza no empatan.

### Las reglas

| Regla | Concluye |
|---|---|
| Misma familia y conversación | muy alta |
| Ya interactuamos | alta |
| Misma especie y popular | alta |
| Misma especie y activa | alta |
| Misma especie con conversación | alta |
| Misma familia | media |
| Popular de otra especie | media |
| Algo de trato | media |
| Activa aunque sea de otra especie | media |
| Inactiva y sin trato | baja |
| Sin nada en común | baja |
| Ni trato ni especie | baja |

Cuando ninguna regla se enciende, el motor devuelve 0,5: no hay evidencia, y dejar la candidata en medio
es más honesto que inventar un orden.

## Dónde se aplica

| Sitio | Efecto |
|---|---|
| `GET /api/sugerencias` | Ordena las candidatas por relevancia y añade `relevancia` a cada ficha |
| `GET /api/feed?orden=relevancia` | Reordena las publicaciones de los últimos 7 días por relevancia |

El feed cronológico no cambia: el orden por relevancia es un modo, no el comportamiento por defecto, y
en ese modo no se devuelve cursor (`next_cursor` llega en nulo) porque el cursor es de fecha.

## Comprobarlo

```bash
# Pruebas del motor, sin dependencias
docker exec pawspace-backend python -m unittest discover -s tests -v

# Contrato: puntuaciones en rango, lista ordenada y feed sin cursor
CONTRATO_EMAIL=… CONTRATO_CLAVE=… ./devops/scripts/probar-contrato.py
```

Ejemplo de la pila local, con la mascota activa en «Perro»:

```
sugerencias   Toby Contrato  relevancia 0,75  (misma especie, activo)
              Rocky          relevancia 0,50  (misma especie, sin actividad)
              Humo           relevancia 0,27  (otra especie, con seguidores)

feed          publicación con un me gusta  0,66
              publicaciones sin reacciones  0,59
```

## Límites

- **No se ha medido la calidad** de las recomendaciones: no hay prueba de que acierte más que ordenar
  por seguidores. Las puntuaciones se validan por su coherencia con las reglas, no por su efecto.
- **Datos de demostración escasos**: con pocas mascotas y publicaciones, las señales se saturan y muchas
  candidatas empatan.
- **El lote manda**: al normalizar dentro del lote, la misma candidata puede puntuar distinto si
  entran otras. Es el precio de no fijar umbrales absolutos.
- **Coste**: se puntúa en memoria sobre un máximo de 80 candidatas. Con más volumen hay que prefiltrar en
  SQL antes de puntuar.
