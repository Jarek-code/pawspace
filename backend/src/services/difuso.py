"""Motor de lógica difusa para ordenar recomendaciones.

Este módulo no sabe de base de datos ni de HTTP: recibe números entre 0 y 1 y
devuelve una puntuación. Así se puede probar solo, con casos escritos a mano, y
cambiar las reglas sin tocar el resto del sistema.

Es un sistema **Takagi-Sugeno de primer orden**: los antecedentes son conjuntos
difusos con trapecios y el consecuente de cada regla es un número, la constante
del nivel más un término lineal sobre la afinidad (`PESO_AFINIDAD`). La salida
es la media de esas constantes ponderada por la fuerza de cada regla. No hay
conjuntos difusos en la salida ni desdifusión por centroide: eso es Mamdani.

Cómo funciona, en dos pasos:

1. **Difuminar**. Cada variable se convierte en el grado de pertenencia a tres
   conjuntos (bajo, medio, alto) con funciones trapezoidales. Un valor no
   pertenece a un solo conjunto: 0,55 puede ser «medio» en 0,75 y «alto» en 0,25.
2. **Ponderar**. Cada regla combina sus antecedentes con el mínimo y aporta su
   constante, ponderada por esa fuerza. La salida es el promedio ponderado.

Se eligió lógica difusa y no una suma ponderada porque los criterios no son
independientes ni lineales: una mascota con mucha actividad pero de otra especie
interesa menos que una con poca actividad y la misma especie, y esa frontera no
es un corte limpio. Las reglas lo expresan sin inventar pesos exactos.

Se eligió Takagi-Sugeno y no Mamdani porque la salida es continua: dos candidatas
que encienden las mismas reglas con fuerzas distintas no empatan, y no aparece la
saturación del centroide cuando varias reglas empujan al techo.
"""

from __future__ import annotations

from typing import Iterable, Mapping

# Todos los valores se normalizan antes de entrar: el motor sólo conoce [0, 1].


def pertenencia(valor: float, conjunto: tuple[float, float, float, float]) -> float:
    """Grado de pertenencia de un valor a un conjunto trapezoidal.

    El trapecio se define con cuatro puntos (a, b, c, d):

        a──b            c──d
       /    \\          /    \\
      /      \\________/      \\
     0        b        c       1

    Entre a y b sube, entre b y c vale 1 y entre c y d baja. Fuera del trapecio
    vale 0. Un triángulo es el mismo trapecio con b igual a c.
    """

    a, b, c, d = conjunto

    # Los extremos pertenecen al conjunto: una afinidad de 0 es «baja» del todo y
    # una de 1 es «alta» del todo. Con <= y >= los bordes quedaban fuera y el
    # motor devolvía el neutro en los casos más claros.
    if valor < a or valor > d:
        return 0.0

    if b <= valor <= c:
        return 1.0

    if valor < b:
        # El trapecio puede tener el lado izquierdo vertical (a == b).
        return (valor - a) / (b - a) if b > a else 1.0

    return (d - valor) / (d - c) if d > c else 1.0


def normalizar(valores: Iterable[float]) -> list[float]:
    """Lleva una lista de valores al rango [0, 1] conservando las distancias.

    Si todos los valores son iguales no hay nada que comparar: se devuelve el
    mismo valor acotado, para que el motor no invente diferencias donde no las
    hay.
    """

    lista = [float(valor) for valor in valores]

    if not lista:
        return []

    menor, mayor = min(lista), max(lista)

    if mayor - menor < 1e-9:
        return [min(1.0, max(0.0, valor)) for valor in lista]

    return [(valor - menor) / (mayor - menor) for valor in lista]


# --------------------------------------------------------------- variables
# Tres conjuntos por variable. Los cortes se solapan a propósito: es lo que
# hace que un valor intermedio pertenezca a dos conjuntos a la vez.

ENTRADAS = {
    "afinidad": {
        "baja": (0.0, 0.0, 0.25, 0.45),
        "media": (0.30, 0.50, 0.50, 0.70),
        "alta": (0.55, 0.80, 1.0, 1.0),
    },
    "actividad": {
        "poca": (0.0, 0.0, 0.20, 0.40),
        "media": (0.30, 0.50, 0.50, 0.70),
        "mucha": (0.60, 0.80, 1.0, 1.0),
    },
    "popularidad": {
        "baja": (0.0, 0.0, 0.25, 0.45),
        "media": (0.30, 0.50, 0.50, 0.70),
        "alta": (0.60, 0.85, 1.0, 1.0),
    },
    "cercania": {
        "nula": (0.0, 0.0, 0.10, 0.30),
        "alguna": (0.20, 0.45, 0.55, 0.80),
        "mucha": (0.70, 0.90, 1.0, 1.0),
    },
}

# Cuatro niveles de salida. Con tres, dos publicaciones de la misma especie pero
# con conversación muy distinta acababan empatadas: el nivel de arriba permite
# separar «buena» de «muy buena».
CONSECUENTES = {
    "baja": 0.15,
    "media": 0.45,
    "alta": 0.75,
    "muy alta": 0.95,
}

# Término lineal del consecuente: la afinidad no entra como una regla más, que
# promediaría a la baja cuando hay reglas específicas encendidas, sino que suma
# a todas. Es lo que hace que este motor sea de Takagi-Sugeno de orden uno y no
# de orden cero. Con 0,12 una candidata de la misma raza sube lo suficiente para
# separarse de una de otra especie sin adelantar a la que además tiene
# conversación.
PESO_AFINIDAD = 0.12


def consecuente(nivel: str, afinidad: float) -> float:
    """Valor que aporta una regla: la constante del nivel más el término lineal."""

    return min(1.0, CONSECUENTES[nivel] + PESO_AFINIDAD * max(0.0, min(1.0, afinidad)))


# ------------------------------------------------------------------ reglas
# Cada regla: (nombre, antecedentes, conclusión). Los antecedentes son parejas
# (variable, conjunto) que se combinan con el mínimo; la conclusión se recorta a
# ese grado. El orden no importa.
REGLAS = (
    # El nivel superior combina dos señales independientes: parecerse mucho y
    # estar vivo (o haberse comentado mucho).
    ("misma familia y conversación", (("afinidad", "alta"), ("popularidad", "alta")), "muy alta"),
    # El techo se reserva para lo que se parece **y** ya generó conversación.
    # Parecerse y estar activo es bueno, pero no lo mejor.
    ("misma especie y activa", (("afinidad", "alta"), ("actividad", "mucha")), "alta"),
    ("misma especie con conversación", (("afinidad", "alta"), ("popularidad", "media")), "alta"),
    ("misma especie y popular", (("afinidad", "alta"), ("popularidad", "alta")), "alta"),
    ("ya interactuamos", (("cercania", "mucha"),), "alta"),
    ("misma familia", (("afinidad", "media"), ("actividad", "media")), "media"),
    ("popular de otra especie", (("popularidad", "alta"), ("afinidad", "baja")), "media"),
    ("algo de trato", (("cercania", "alguna"),), "media"),
    ("activa aunque sea de otra especie", (("afinidad", "baja"), ("actividad", "mucha")), "media"),
    # Inactiva **y** sin trato: si ya hubo conversación, la falta de publicaciones
    # recientes no la descarta.
    ("inactiva y sin trato", (("actividad", "poca"), ("cercania", "nula")), "baja"),
    # Sin trato previo también: quien ya interactuó contigo no es «nada».
    ("sin nada en común", (("afinidad", "baja"), ("popularidad", "baja"), ("cercania", "nula")), "baja"),
    ("ni trato ni especie", (("cercania", "nula"), ("afinidad", "baja")), "baja"),
)

# Cuando ninguna regla se enciende no hay evidencia: se devuelve el centro del
# universo, que deja la candidata en medio de la lista en vez de al azar.
NEUTRO = 0.5


def difuminar(variable: str, valor: float) -> dict[str, float]:
    """Grado de pertenencia de un valor a los tres conjuntos de su variable."""

    conjuntos = ENTRADAS[variable]
    acotado = min(1.0, max(0.0, float(valor)))

    return {nombre: pertenencia(acotado, trapecio) for nombre, trapecio in conjuntos.items()}


def evaluar(varianzas: Mapping[str, float]) -> list[tuple[str, float, float]]:
    """Fuerza de cada regla y constante que aporta.

    Devuelve una terna por regla encendida: nombre, fuerza y consecuente. La
    fuerza es el mínimo de los grados de sus antecedentes, que es la conjunción
    difusa habitual.
    """

    grados = {variable: difuminar(variable, varianzas.get(variable, 0.0)) for variable in ENTRADAS}
    encendidas = []

    for nombre, antecedentes, conclusion in REGLAS:
        fuerza = min(grados[variable][conjunto] for variable, conjunto in antecedentes)

        if fuerza > 0:
            encendidas.append(
                (nombre, fuerza, consecuente(conclusion, varianzas.get("afinidad", 0.0)))
            )

    return encendidas


def agregar(encendidas: list[tuple[str, float, float]]) -> float:
    """Promedio ponderado de Takagi-Sugeno: Σ w·z / Σ w.

    Es una media, no un centroide: la salida es continua y crece con la fuerza de
    las reglas que concluyen lo más alto. Si ninguna regla se enciende no hay
    evidencia y se devuelve el neutro.
    """

    peso = sum(fuerza for _, fuerza, _ in encendidas)

    if peso < 1e-9:
        return NEUTRO

    return sum(fuerza * consecuente for _, fuerza, consecuente in encendidas) / peso


def relevancia(
    *,
    afinidad: float,
    actividad: float,
    popularidad: float,
    cercania: float,
) -> float:
    """Puntuación de 0 a 1 para una candidata.

    Las cuatro entradas llegan ya normalizadas: quien llama se encarga de llevar
    seguidores, publicaciones e interacciones a [0, 1] dentro del lote que está
    comparando.
    """

    encendidas = evaluar(
        {
            "afinidad": afinidad,
            "actividad": actividad,
            "popularidad": popularidad,
            "cercania": cercania,
        }
    )

    return round(agregar(encendidas), 4)


def explicar(
    *,
    afinidad: float,
    actividad: float,
    popularidad: float,
    cercania: float,
) -> dict:
    """Lo mismo que `relevancia`, con el detalle de por qué.

    Se usa en las pruebas y en las respuestas de la API cuando se pide el
    motivo: qué reglas se encendieron y con qué fuerza.
    """

    entradas = {
        "afinidad": afinidad,
        "actividad": actividad,
        "popularidad": popularidad,
        "cercania": cercania,
    }
    grados = {variable: difuminar(variable, valor) for variable, valor in entradas.items()}
    encendidas = []

    for nombre, antecedentes, conclusion in REGLAS:
        fuerza = min(grados[variable][conjunto] for variable, conjunto in antecedentes)

        if fuerza > 0:
            encendidas.append(
                {
                    "regla": nombre,
                    "fuerza": round(fuerza, 4),
                    "conclusion": conclusion,
                    "antecedentes": [
                        {
                            "variable": variable,
                            "conjunto": conjunto,
                            "grado": round(grados[variable][conjunto], 4),
                        }
                        for variable, conjunto in antecedentes
                    ],
                }
            )

    encendidas.sort(key=lambda item: -item["fuerza"])

    return {
        "entradas": {clave: round(valor, 4) for clave, valor in entradas.items()},
        "relevancia": relevancia(**entradas),
        "reglas": encendidas,
    }
