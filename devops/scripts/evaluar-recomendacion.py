#!/usr/bin/env python3
"""Evaluación comparativa del recomendador difuso frente al orden por seguidores.

No toca la base ni la API: genera lotes de candidatas con una relevancia latente
conocida, ordena con los dos criterios y mide con las métricas de siempre.

    ./devops/scripts/evaluar-recomendacion.py            # 500 lotes
    ./devops/scripts/evaluar-recomendacion.py --lotes 50

La relevancia de una candidata es la probabilidad de que el usuario la siga:
depende de la afinidad de especie y raza, de su actividad y de si ya hubo trato,
más ruido. El «usuario» sigue a las cinco mejores de cada lote. Así hay una
verdad de referencia contra la que comparar los dos órdenes sin depender de
datos reales, que hoy no alcanzan para medir.
"""

from __future__ import annotations

import argparse
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "backend" / "src"))

from services import difuso  # noqa: E402

ESPECIES = ["Gato", "Perro", "Conejo", "Ave"]
RAZAS = {"Gato": ["Común", "Siamés"], "Perro": ["Mestizo", "Golden"], "Conejo": ["Enano"], "Ave": ["Periquito"]}


def lote(azar: random.Random, tamano: int = 40) -> list[dict]:
    """Un lote de candidatas con su relevancia latente."""

    especie_mia = azar.choice(ESPECIES)
    raza_mia = azar.choice(RAZAS[especie_mia])
    candidatas = []

    for indice in range(tamano):
        especie = especie_mia if azar.random() < 0.35 else azar.choice(ESPECIES)
        raza = azar.choice(RAZAS[especie])
        actividad = azar.random()
        popularidad = azar.random() ** 2  # pocas muy seguidas
        trato = azar.random() if azar.random() < 0.25 else 0.0

        afinidad = 1.0 if raza == raza_mia else (0.7 if especie == especie_mia else 0.0)

        # Probabilidad de que la persona la siga: lo que el motor debería captar.
        latente = 0.55 * afinidad + 0.25 * actividad + 0.35 * trato + 0.10 * popularidad
        ruido = azar.gauss(0, 0.18)

        candidatas.append(
            {
                "id": indice,
                "especie": especie,
                "relevancia_real": latente + ruido,
                "senales": {
                    "afinidad": afinidad,
                    "actividad": actividad,
                    "popularidad": popularidad,
                    "cercania": trato,
                },
                "seguidores": popularidad,
            }
        )

    return candidatas


def etiquetar(candidatas: list[dict], cuantas: int = 5) -> set[int]:
    """Lo que el usuario habría seguido: las mejores de su lote."""

    mejores = sorted(candidatas, key=lambda c: -c["relevancia_real"])[:cuantas]

    return {c["id"] for c in mejores}


def orden_difuso(candidatas: list[dict]) -> list[int]:
    """Ordena con el motor, normalizando las señales dentro del lote."""

    claves = [c["id"] for c in candidatas]
    populares = dict(zip(claves, difuso.normalizar([c["senales"]["popularidad"] for c in candidatas])))
    activas = dict(zip(claves, difuso.normalizar([c["senales"]["actividad"] for c in candidatas])))
    tratos = dict(zip(claves, difuso.normalizar([c["senales"]["cercania"] for c in candidatas])))

    puntuadas = [
        (
            difuso.relevancia(
                afinidad=c["senales"]["afinidad"],
                actividad=activas[c["id"]],
                popularidad=populares[c["id"]],
                cercania=tratos[c["id"]],
            ),
            c["id"],
        )
        for c in candidatas
    ]
    puntuadas.sort(key=lambda par: -par[0])

    return [clave for _, clave in puntuadas]


def orden_seguidores(candidatas: list[dict]) -> list[int]:
    return [c["id"] for c in sorted(candidatas, key=lambda c: -c["seguidores"])]


def precision(orden: list[int], relevantes: set[int], k: int) -> float:
    return len(set(orden[:k]) & relevantes) / k


def recall(orden: list[int], relevantes: set[int], k: int) -> float:
    return len(set(orden[:k]) & relevantes) / len(relevantes) if relevantes else 0.0


def ndcg(orden: list[int], candidatas: list[dict], relevantes: set[int], k: int) -> float:
    """Ganancia descontada con la relevancia graduada, normalizada por el ideal."""

    valor = {c["id"]: max(0.0, c["relevancia_real"]) for c in candidatas}
    import math

    dcg = sum(valor[clave] / math.log2(posicion + 2) for posicion, clave in enumerate(orden[:k]))
    ideal = sorted(valor.values(), reverse=True)[:k]
    idcg = sum(g / math.log2(posicion + 2) for posicion, g in enumerate(ideal))

    return dcg / idcg if idcg else 0.0


def diversidad(orden: list[int], candidatas: list[dict], k: int) -> float:
    """Proporción de especies distintas entre las k primeras."""

    especies = {c["especie"] for c in candidatas if c["id"] in set(orden[:k])}

    return len(especies) / len(ESPECIES)


def evaluar(lotes: int, azar: random.Random) -> dict:
    totales = {"difuso": [], "seguidores": []}
    diversion = {"difuso": [], "seguidores": []}

    for _ in range(lotes):
        candidatas = lote(azar)
        relevantes = etiquetar(candidatas)

        for nombre, orden in (("difuso", orden_difuso(candidatas)), ("seguidores", orden_seguidores(candidatas))):
            totales[nombre].append(
                (
                    precision(orden, relevantes, 5),
                    recall(orden, relevantes, 10),
                    ndcg(orden, candidatas, relevantes, 10),
                )
            )
            diversion[nombre].append(diversidad(orden, candidatas, 10))

    resumen = {}

    for nombre, filas in totales.items():
        resumen[nombre] = {
            "P@5": sum(f[0] for f in filas) / len(filas),
            "R@10": sum(f[1] for f in filas) / len(filas),
            "NDCG@10": sum(f[2] for f in filas) / len(filas),
            "especies@10": sum(diversion[nombre]) / len(diversion[nombre]),
        }

    return resumen


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--lotes", type=int, default=500)
    ap.add_argument("--semilla", type=int, default=2026)
    args = ap.parse_args()

    resumen = evaluar(args.lotes, random.Random(args.semilla))

    print(f"Evaluación con {args.lotes} lotes de 40 candidatas, semilla {args.semilla}\n")
    print(f"{'Orden':14s} {'P@5':>7s} {'R@10':>7s} {'NDCG@10':>9s} {'especies@10':>12s}")
    for nombre in ("seguidores", "difuso"):
        fila = resumen[nombre]
        print(
            f"{nombre:14s} {fila['P@5']:7.3f} {fila['R@10']:7.3f} "
            f"{fila['NDCG@10']:9.3f} {fila['especies@10']:12.3f}"
        )

    mejora = (resumen["difuso"]["NDCG@10"] / resumen["seguidores"]["NDCG@10"] - 1) * 100
    print(f"\nEl motor mejora el NDCG@10 un {mejora:.1f} % frente a ordenar por seguidores.")

    return 0


if __name__ == "__main__":
    sys.exit(main())
