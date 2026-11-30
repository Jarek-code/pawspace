"""Documentos legales desde PostgreSQL.

El contenido vive en `documento_legal_version` como Markdown (una versión
`VIGENTE` por documento, con la huella del texto que se aceptó). La pantalla
legal del frontend pinta una estructura de temas, subtemas y apartados, así que
aquí se convierte: cada `##` del Markdown es un tema y sus bloques, apartados.
"""

from __future__ import annotations

import re
from typing import Optional

from fastapi import HTTPException, status

from src.services.ayuda_servicio import _filas

CABECERA = re.compile(r"^##\s+(.*)$")


def _slug(texto: str) -> str:
    limpio = re.sub(r"[^a-z0-9]+", "-", (texto or "").lower().translate(
        str.maketrans("áéíóúüñÁÉÍÓÚÜÑ", "aeiouunAEIOUUN")
    ))

    return limpio.strip("-")[:60] or "seccion"


def _celdas(linea: str) -> list[str]:
    return [celda.strip() for celda in linea.strip().strip("|").split("|")]


def _es_separador_de_tabla(linea: str) -> bool:
    """La línea de guiones que separa el encabezado de las filas de una tabla."""

    limpia = (linea or "").strip()

    if not limpia.startswith("|"):
        return False

    return all(set(celda) <= set("-: ") for celda in _celdas(limpia))


def _apartado(titulo: str, lineas: list[str]) -> dict:
    """Separa párrafos, listas y tablas: la pantalla pinta cada uno a su modo."""

    parrafos: list[str] = []
    lista: list[str] = []
    tablas: list[dict] = []
    pendiente: list[str] = []

    for indice, linea in enumerate(lineas):
        limpia = linea.strip()

        if not limpia:
            continue

        if limpia.startswith("|"):
            # La línea de guiones del encabezado no es una fila de datos.
            if _es_separador_de_tabla(limpia):
                continue

            celdas = _celdas(limpia)
            siguiente = lineas[indice + 1] if indice + 1 < len(lineas) else ""

            if _es_separador_de_tabla(siguiente):
                # Encabezado: empieza una tabla.
                tablas.append({"cabecera": celdas, "filas": []})
            elif tablas:
                # Fila de la tabla en curso. Antes cada fila abría una tabla
                # nueva y el documento salía con una tabla por renglón.
                tablas[-1]["filas"].append(celdas)
            else:
                tablas.append({"cabecera": [], "filas": [celdas]})

            continue

        if limpia.startswith(("- ", "* ")):
            lista.append(limpia[2:].strip())
            continue

        if lista:
            pendiente.append({"lista": lista})
            lista = []

        parrafos.append(limpia)

    return {
        "slug": _slug(titulo),
        "titulo": titulo,
        "parrafos": parrafos,
        "lista": lista if lista else [],
        "tablas": tablas,
    }


def _temas(contenido: str) -> list[dict]:
    temas: list[dict] = []
    actual: Optional[dict] = None
    lineas: list[str] = []

    def cerrar():
        if actual is None:
            return

        apartados: list[dict] = []
        bloque: list[str] = []
        titulo_bloque = ""
        entrada = None

        for linea in lineas:
            if linea.startswith("### "):
                if bloque:
                    apartados.append(_apartado(titulo_bloque or actual["titulo"], bloque))
                titulo_bloque = linea[4:].strip()
                bloque = []
            else:
                bloque.append(linea)

        if bloque or not apartados:
            apartados.append(_apartado(titulo_bloque or actual["titulo"], bloque))

        # Una sección sin `###` no tiene tres niveles: si se inventara un
        # subtema con el mismo título, el índice lo repetiría. Los párrafos
        # cuelgan del tema y el índice queda en un nivel.
        # El bloque sin `###` que abre un tema no es un subtema: es la entrada.
        # Si se dejara, el índice mostraría el título del tema dos veces.
        if apartados and apartados[0]["titulo"] == actual["titulo"]:
            entrada = apartados.pop(0)

        if len(apartados) == 0 and entrada is not None:
            temas.append(
                {
                    "slug": actual["slug"],
                    "titulo": actual["titulo"],
                    "intro": (
                        entrada["parrafos"][0] if entrada["parrafos"] else ""
                    ),
                    "apartados": [
                        {
                            "slug": actual["slug"],
                            "titulo": "",
                            "parrafos": entrada["parrafos"][1:],
                            "lista": entrada["lista"],
                            "tablas": entrada.get("tablas", []),
                        }
                    ],
                    "subtemas": [],
                }
            )
        else:
            temas.append(
                {
                    "slug": actual["slug"],
                    "titulo": actual["titulo"],
                    "intro": (
                        entrada["parrafos"][0] if entrada and entrada["parrafos"] else ""
                    ),
                    "apartados": (
                        [{"slug": actual["slug"], "titulo": "", "parrafos": entrada["parrafos"][1:], "lista": entrada["lista"], "tablas": entrada.get("tablas", [])}]
                        if entrada and (entrada["parrafos"][1:] or entrada["lista"] or entrada.get("tablas"))
                        else []
                    ),
                    # Cada `###` es un subtema con su propio slug: si todos
                    # compartieran uno, el índice marcaría el mismo y sólo se
                    # podría abrir el primero de la sección.
                    "subtemas": [
                        {
                            "slug": apartado["slug"],
                            "titulo": apartado["titulo"],
                            "lead": (apartado["parrafos"][0] if apartado["parrafos"] else ""),
                            # El cuerpo va en un apartado sin título: el nombre
                            # del subtema ya es el `h1` de la página y repetirlo
                            # como `h2` duplicaba el encabezado en el índice.
                            "apartados": [
                                {
                                    "slug": apartado["slug"],
                                    "titulo": "",
                                    "parrafos": apartado["parrafos"][1:],
                                    "lista": apartado["lista"],
                                    "tablas": apartado.get("tablas", []),
                                }
                            ],
                        }
                        for apartado in apartados
                    ],
                }
            )

    for linea in contenido.split("\n"):
        encontrado = CABECERA.match(linea)

        if encontrado:
            cerrar()
            titulo = encontrado.group(1).strip()
            actual = {"slug": _slug(titulo), "titulo": titulo}
            lineas = []
            continue

        if actual is not None:
            lineas.append(linea)

    cerrar()

    return temas


def documento(slug: str) -> dict:
    """El documento vigente con la forma que pinta la pantalla legal."""

    filas = _filas(
        """
        SELECT d.slug, d.titulo, v.contenido, v.version, v.vigente_desde, v.hash
          FROM documento_legal d
          JOIN documento_legal_version v ON v.documento_id = d.id
         WHERE d.slug = :slug AND v.estado = 'VIGENTE'
         ORDER BY v.version DESC
         LIMIT 1
        """,
        slug=slug,
    )

    if not filas:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Documento legal no encontrado.",
        )

    fila = filas[0]
    temas = _temas(fila["contenido"] or "")

    return {
        "documento": {
            "slug": fila["slug"],
            "titulo": fila["titulo"],
            "descripcion": (
                temas[0]["intro"][:200] if temas and temas[0]["intro"] else ""
            ),
            "version": fila["version"],
            "vigenteDesde": (
                fila["vigente_desde"].isoformat() if fila["vigente_desde"] else None
            ),
            "huella": (fila["hash"] or "")[:16],
        },
        "temas": temas,
        "contenido": fila["contenido"],
    }
