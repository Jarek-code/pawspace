"""Centro de ayuda: lectura del contenido editorial.

Los artículos viven en **PostgreSQL** (`ayuda_categoria`, `ayuda_articulo`,
`ayuda_articulo_util`), no en MariaDB: el `FULLTEXT` de MariaDB no cruza el
envoltorio de Spider y la búsqueda obligaba a saltarse la distribución. Allí la
búsqueda es `tsvector` + GIN.

`AYUDA_URL` es la cadena de conexión. Sin ella el servicio responde 503 con un
mensaje claro en vez de romper: la rama de seguridad trae el esquema y el
contenido (`database/postgres/`).
"""

from __future__ import annotations

import re
from typing import Optional

from fastapi import HTTPException, status
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine

from src.config.config import settings

_motor: Optional[Engine] = None


def motor() -> Engine:
    """Motor perezoso: no se conecta hasta la primera consulta."""

    global _motor

    if not settings.AYUDA_URL:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="El centro de ayuda todavía no está configurado (AYUDA_URL).",
        )

    if _motor is None:
        _motor = create_engine(settings.AYUDA_URL, pool_pre_ping=True)

    return _motor


def _filas(consulta: str, **parametros) -> list[dict]:
    with motor().connect() as conexion:
        return [dict(fila._mapping) for fila in conexion.execute(text(consulta), parametros)]


def _sin_tildes(texto: str) -> str:
    return (texto or "").translate(str.maketrans("áéíóúüñÁÉÍÓÚÜÑ", "aeiouunAEIOUUN"))


def _palabras(texto: str) -> list[str]:
    """Palabras sueltas para el buscador de la propia categoría."""

    limpias = []

    for palabra in _sin_tildes(texto or "").lower().replace(",", " ").replace(".", " ").split():
        if len(palabra) > 3 and palabra not in limpias:
            limpias.append(palabra)

    return limpias


def _plano(texto: str) -> str:
    """Quita el marcado de los enlaces: la pantalla pinta texto, no Markdown."""

    return re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r"\1", texto or "")


def _id(texto: str) -> str:
    """Ancla de sección: minúsculas, sin tildes y con guiones."""

    limpio = _sin_tildes(texto or "").lower()
    minusculas = "".join(c if c.isalnum() else "-" for c in limpio)

    while "--" in minusculas:
        minusculas = minusculas.replace("--", "-")

    return minusculas.strip("-") or "seccion"


# El icono lo pinta la interfaz con su propio registro; aquí sólo se elige cuál.
ICONOS_CATEGORIA = {
    "cuenta": "user",
    "privacidad": "lock",
    "mensajeria": "message-circle",
    "reportes": "flag",
    "historias": "image",
}


def _categoria(fila: dict) -> dict:
    """La categoría como la pinta la rejilla del centro de ayuda."""

    descripcion = fila.get("descripcion") or ""
    nombre = fila.get("nombre") or fila.get("slug") or ""

    return {
        "id": fila.get("slug"),
        "title": nombre,
        "description": descripcion,
        # El nombre corto es el que cabe en un chip: «Cuenta y acceso» → «Cuenta».
        "shortDescription": descripcion.split(".")[0],
        "icon": ICONOS_CATEGORIA.get(fila.get("slug"), "circle-help"),
        "keywords": _palabras(f"{nombre} {descripcion}"),
        "count": int(fila.get("articulos") or 0),
    }


def _resumen_articulo(fila: dict) -> dict:
    """La fila de un artículo en los listados de resultados y de categoría."""

    return {
        "slug": fila["slug"],
        "title": fila["titulo"],
        "summary": fila.get("resumen") or "",
        "category": fila.get("categoria"),
        "categoryTitle": fila.get("categoria_nombre"),
        "readingTime": int(fila.get("minutos_lectura") or 1),
    }


def _pregunta(fila: dict) -> dict:
    """Una pregunta frecuente: el título del artículo y su resumen."""

    return {
        "id": fila["slug"],
        "question": fila["titulo"],
        "answer": fila.get("resumen") or "",
        "slug": fila["slug"],
    }


def estado() -> dict:
    """Estado del propio centro de ayuda.

    No hay tabla de incidentes ni sonda de disponibilidad: si esta respuesta se
    sirve, el contenido está en pie. Sin historial inventado.
    """

    return {
        "estado": "operativo",
        "title": "Centro de ayuda operativo",
        "checked": "hace unos segundos",
        "historial": [],
    }


def centro(q: Optional[str] = None, categoria: Optional[str] = None) -> dict:
    """El centro de ayuda entero en una llamada.

    Sin `q` ni `categoria` llegan las categorías, los temas populares, las guías
    y las preguntas frecuentes. Con `q` llega además `resultados`; con
    `categoria`, la categoría abierta y sus artículos.
    """

    filas_categorias = _filas(
        """
        SELECT c.slug, c.nombre, c.descripcion,
               (SELECT COUNT(*) FROM ayuda_articulo a
                 WHERE a.categoria_id = c.id AND a.estado = 'PUBLICADO') AS articulos
          FROM ayuda_categoria c
         WHERE c.activo
         ORDER BY c.orden, c.slug
        """
    )

    categorias = [_categoria(fila) for fila in filas_categorias]

    publicados = _filas(
        """
        SELECT a.slug, a.titulo, a.resumen, a.minutos_lectura,
               c.slug AS categoria, c.nombre AS categoria_nombre,
               (SELECT COUNT(*) FROM ayuda_articulo_util u
                 WHERE u.articulo_id = a.id AND u.util) AS utiles
          FROM ayuda_articulo a
          JOIN ayuda_categoria c ON c.id = a.categoria_id
         WHERE a.estado = 'PUBLICADO'
         ORDER BY utiles DESC, c.orden, a.orden, a.slug
        """
    )

    # Los temas populares son las categorías con su nombre corto: es lo que
    # cabe en un chip y lo que la búsqueda entiende.
    populares = [
        {"label": fila["nombre"].split(" y ")[0], "query": fila["nombre"]}
        for fila in filas_categorias[:5]
    ]

    respuesta = {
        "categorias": categorias,
        "populares": populares,
        "preguntasFrecuentes": [_pregunta(fila) for fila in publicados[:4]],
        "guias": [
            {
                "slug": fila["slug"],
                "title": fila["titulo"],
                "readingTime": int(fila["minutos_lectura"] or 1),
            }
            for fila in publicados[:4]
        ],
        "estado": estado(),
        "sugerencias": [fila["nombre"].lower() for fila in filas_categorias[:3]],
    }

    consulta = (q or "").strip()

    if len(consulta) >= 2:
        # `tsvector` cubre las palabras completas y sus familias; el `LIKE` de
        # respaldo deja encontrar mientras se escribe («contrase» → contraseña).
        articulos = [
            _resumen_articulo(fila)
            for fila in _filas(
                """
                SELECT a.slug, a.titulo, a.resumen, a.minutos_lectura,
                       c.slug AS categoria, c.nombre AS categoria_nombre,
                       ts_rank(a.busqueda, plainto_tsquery('spanish', :q)) AS relevancia
                  FROM ayuda_articulo a
                  JOIN ayuda_categoria c ON c.id = a.categoria_id
                 WHERE a.estado = 'PUBLICADO'
                   AND (a.busqueda @@ plainto_tsquery('spanish', :q)
                        OR translate(a.titulo, 'áéíóúüñÁÉÍÓÚÜÑ', 'aeiouunAEIOUUN') ILIKE :aguja
                        OR translate(coalesce(a.resumen, ''), 'áéíóúüñÁÉÍÓÚÜÑ',
                                     'aeiouunAEIOUUN') ILIKE :aguja)
                 ORDER BY relevancia DESC, a.orden
                 LIMIT 20
                """,
                q=consulta,
                aguja=f"%{_sin_tildes(consulta).lower()}%",
            )
        ]
        encontradas = [
            item
            for item in categorias
            if any(
                trozo in _sin_tildes(item["title"]).lower()
                or trozo in _sin_tildes(item["description"]).lower()
                for trozo in [_sin_tildes(consulta).lower()]
            )
        ]
        respuesta["resultados"] = {
            "query": consulta,
            "articulos": articulos,
            "categorias": encontradas,
            # Las preguntas frecuentes salen de los artículos, así que aquí
            # repetirían lo mismo: el listado de artículos ya las incluye.
            "preguntas": [],
            "total": len(articulos) + len(encontradas),
        }
        return respuesta

    if categoria:
        abierta = next((item for item in categorias if item["id"] == categoria.strip()), None)

        if abierta is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="No encontramos esa categoría.",
            )

        respuesta["categoriaActiva"] = abierta
        respuesta["articulos"] = [
            _resumen_articulo(fila)
            for fila in publicados
            if fila["categoria"] == abierta["id"]
        ]
        return respuesta

    return respuesta


def _secciones(contenido: str) -> tuple[str, list[dict]]:
    """Markdown sencillo a las secciones que pinta el artículo.

    El contenido editorial usa `## Título`, listas numeradas y viñetas. Cada
    bloque se convierte en un paso con su título y su detalle: la primera frase
    va en negrita y lo que sigue, en gris. Un párrafo suelto entra igual, para
    no perder nada de lo escrito.
    """

    intro: list[str] = []
    secciones: list[dict] = []
    actual: Optional[dict] = None

    for linea in (contenido or "").splitlines():
        limpia = linea.strip()

        if not limpia:
            continue

        if limpia.startswith("## "):
            actual = {"id": _id(limpia[3:]), "title": limpia[3:].strip(), "steps": []}
            secciones.append(actual)
            continue

        texto = limpia

        if texto[:1].isdigit():
            # «1. Abre PawSpace» → el número no se guarda: la lista ya numera.
            punto = texto.find(". ")

            if 0 < punto < 4:
                texto = texto[punto + 2 :].strip()

        elif texto.startswith(("- ", "* ")):
            texto = texto[2:].strip()

        texto = _plano(texto)

        if actual is None:
            intro.append(texto)
        else:
            actual["steps"].append(_paso(texto))

    return " ".join(intro), secciones


def _paso(texto: str) -> dict:
    """Título y detalle de un paso: la primera frase manda."""

    corte = texto.find(". ")

    if 0 < corte <= 90:
        return {"title": texto[: corte + 1], "body": texto[corte + 2 :].strip()}

    return {"title": texto, "body": ""}


def articulo(db, slug: str, mascota_id: Optional[int]) -> dict:
    """Un artículo con sus relacionados y el feedback que ya dio esta mascota."""

    filas = _filas(
        """
        SELECT a.id, a.slug, a.titulo, a.resumen, a.contenido, a.minutos_lectura,
               a.actualizado_en, c.slug AS categoria, c.nombre AS categoria_nombre,
               c.descripcion AS categoria_descripcion
          FROM ayuda_articulo a
          JOIN ayuda_categoria c ON c.id = a.categoria_id
         WHERE a.slug = :slug AND a.estado = 'PUBLICADO'
        """,
        slug=slug,
    )

    if not filas:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Ese artículo no existe o se retiró.",
        )

    dato = filas[0]

    relacionados = [
        _resumen_articulo(fila)
        for fila in _filas(
            """
            SELECT a.slug, a.titulo, a.resumen, a.minutos_lectura,
                   c.slug AS categoria, c.nombre AS categoria_nombre
              FROM ayuda_articulo a
              JOIN ayuda_categoria c ON c.id = a.categoria_id
             WHERE a.estado = 'PUBLICADO' AND c.slug = :categoria AND a.slug <> :slug
             ORDER BY a.orden, a.slug LIMIT 4
            """,
            categoria=dato["categoria"],
            slug=slug,
        )
    ]

    feedback = None

    if mascota_id is not None:
        util = _filas(
            "SELECT util FROM ayuda_articulo_util WHERE articulo_id = :id AND mascota_id = :mascota",
            id=dato["id"],
            mascota=mascota_id,
        )
        feedback = ("si" if util[0]["util"] else "no") if util else None

    from src.services.feed_servicio import hace_texto

    intro, secciones = _secciones(dato["contenido"] or "")
    actualizado = dato["actualizado_en"]

    return {
        "articulo": {
            "slug": dato["slug"],
            "category": dato["categoria"],
            "title": dato["titulo"],
            "summary": dato["resumen"] or "",
            "updated": hace_texto(actualizado.replace(tzinfo=None) if actualizado else None),
            "readingTime": int(dato["minutos_lectura"] or 1),
            "keywords": _palabras(f"{dato['titulo']} {dato['resumen'] or ''}"),
            # Lo que va antes del primer `##`; si no hay, el resumen del artículo.
            "intro": intro or (dato["resumen"] or ""),
            "sections": secciones,
            "related": [item["slug"] for item in relacionados],
        },
        "categoria": _categoria(
            {
                "slug": dato["categoria"],
                "nombre": dato["categoria_nombre"],
                "descripcion": dato["categoria_descripcion"],
                "articulos": len(relacionados) + 1,
            }
        ),
        "relacionados": relacionados,
        "feedback": feedback,
        "estado": estado(),
    }


def registrar_feedback(articulo_slug: str, mascota_id: int, valor: str) -> dict:
    """Guarda si el artículo sirvió; una respuesta por mascota y artículo."""

    limpio = (valor or "").strip().upper()

    if limpio not in ("SI", "NO"):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="El valor tiene que ser SI o NO.",
        )

    filas = _filas(
        "SELECT id FROM ayuda_articulo WHERE slug = :slug AND estado = 'PUBLICADO'",
        slug=articulo_slug,
    )

    if not filas:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Ese artículo no existe o se retiró.",
        )

    articulo_id = filas[0]["id"]

    previo = _filas(
        "SELECT util FROM ayuda_articulo_util WHERE articulo_id = :id AND mascota_id = :mascota",
        id=articulo_id,
        mascota=mascota_id,
    )

    with motor().begin() as conexion:
        conexion.execute(
            text(
                """
                INSERT INTO ayuda_articulo_util (articulo_id, mascota_id, util)
                VALUES (:articulo, :mascota, :util)
                ON CONFLICT (articulo_id, mascota_id) DO UPDATE SET util = EXCLUDED.util
                """
            ),
            {"articulo": articulo_id, "mascota": mascota_id, "util": limpio == "SI"},
        )

    # La pantalla compara contra «si» y «no» en minúsculas: es como lo pinta.
    return {"feedback": limpio.lower(), "yaEnviado": bool(previo)}


# PANEL EDITORIAL

def _paginar(total: int, pagina: int, por_pagina: int, clave: str, filas: list) -> dict:
    return {
        clave: filas,
        "total": total,
        "pagina": pagina,
        "paginaSize": por_pagina,
    }


def listar_articulos(
    q: Optional[str] = None,
    categoria: Optional[str] = None,
    estado: Optional[str] = None,
    pagina: int = 1,
    por_pagina: int = 8,
) -> dict:
    pagina = max(1, pagina)
    condiciones = []
    parametros: dict = {}

    if q:
        condiciones.append("(a.titulo ILIKE :q OR a.slug ILIKE :q)")
        parametros["q"] = f"%{q}%"

    if categoria:
        condiciones.append("c.slug = :categoria")
        parametros["categoria"] = categoria

    if estado:
        condiciones.append("a.estado = CAST(:estado AS ayuda_estado)")
        parametros["estado"] = estado.upper()

    where = f" WHERE {' AND '.join(condiciones)}" if condiciones else ""

    total = int(
        _filas(
            f"""SELECT COUNT(*) AS n FROM ayuda_articulo a
                  JOIN ayuda_categoria c ON c.id = a.categoria_id{where}""",
            **parametros,
        )[0]["n"]
        or 0
    )

    filas = _filas(
        f"""
        SELECT a.id, a.slug, a.titulo, a.resumen, a.estado, a.orden,
               a.minutos_lectura, a.actualizado_en, c.slug AS categoria,
               c.nombre AS categoria_nombre, a.contenido, a.publicado_en,
               c.id AS categoria_pk
          FROM ayuda_articulo a
          JOIN ayuda_categoria c ON c.id = a.categoria_id
          {where}
         ORDER BY c.orden, a.orden, a.slug
         LIMIT :limite OFFSET :salto
        """,
        **parametros,
        limite=por_pagina,
        salto=(pagina - 1) * por_pagina,
    )

    conteos = {
        "publicados": int(
            _filas("SELECT COUNT(*) AS n FROM ayuda_articulo WHERE estado = 'PUBLICADO'")[0]["n"]
        ),
        "borradores": int(
            _filas("SELECT COUNT(*) AS n FROM ayuda_articulo WHERE estado = 'BORRADOR'")[0]["n"]
        ),
        "retirados": int(
            _filas("SELECT COUNT(*) AS n FROM ayuda_articulo WHERE estado = 'RETIRADO'")[0]["n"]
        ),
    }

    return {
        "articulos": [
            {
                "id": str(fila["id"]),
                "slug": fila["slug"],
                "titulo": fila["titulo"],
                "categoriaId": str(fila["categoria_pk"]),
                "categoriaSlug": fila["categoria"],
                "categoriaNombre": fila["categoria_nombre"],
                "resumen": fila["resumen"],
                "contenido": fila["contenido"] or "",
                "minutos": int(fila["minutos_lectura"] or 1),
                "estado": fila["estado"],
                "orden": fila["orden"],
                "actualizado": fila["actualizado_en"].strftime("%d %b %Y")
                if fila["actualizado_en"]
                else None,
                "creado": fila["publicado_en"].strftime("%d %b %Y")
                if fila["publicado_en"]
                else None,
            }
            for fila in filas
        ],
        "total": total,
        "pagina": pagina,
        "paginaSize": por_pagina,
        "conteos": conteos,
        "categorias": listar_categorias()["categorias"],
    }


def dame_articulo(articulo_id: int) -> dict:
    filas = _filas(
        """
        SELECT a.id, a.slug, a.titulo, a.resumen, a.contenido, a.estado, a.orden,
               a.minutos_lectura, a.actualizado_en, c.slug AS categoria,
               c.nombre AS categoria_nombre, a.publicado_en, c.id AS categoria_pk
          FROM ayuda_articulo a
          JOIN ayuda_categoria c ON c.id = a.categoria_id
         WHERE a.id = :id
        """,
        id=articulo_id,
    )

    if not filas:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Ese artículo no existe.",
        )

    fila = filas[0]

    return {
        "id": str(fila["id"]),
        "slug": fila["slug"],
        "titulo": fila["titulo"],
        "categoriaId": str(fila["categoria_pk"]),
        "categoriaSlug": fila["categoria"],
        "categoriaNombre": fila["categoria_nombre"],
        "resumen": fila["resumen"],
        "contenido": fila["contenido"],
        "minutos": int(fila["minutos_lectura"] or 1),
        "orden": fila["orden"],
        "estado": fila["estado"],
        "actualizado": fila["actualizado_en"].strftime("%d %b %Y")
        if fila["actualizado_en"]
        else None,
        "creado": fila["publicado_en"].strftime("%d %b %Y") if fila["publicado_en"] else None,
        # Claves anteriores: hay quien ya las lee.
        "minutosLectura": int(fila["minutos_lectura"] or 1),
        "actualizadoEn": (
            fila["actualizado_en"].isoformat() if fila["actualizado_en"] else None
        ),
        "categoria": fila["categoria"],
        "categoriaNombre": fila["categoria_nombre"],
    }


def guardar_articulo(datos: dict, autor_usuario_id: Optional[int] = None) -> dict:
    """Crea o actualiza por `slug`; publicar sella la fecha de publicación."""

    slug = (datos.get("slug") or "").strip().lower()
    titulo = (datos.get("titulo") or "").strip()
    # El editor del panel manda `categoriaId`; la API también acepta el slug.
    categoria = str(datos.get("categoriaId") or datos.get("categoria") or "").strip()
    estado = (datos.get("estado") or "BORRADOR").strip().upper()
    minutos = datos.get("minutos") or datos.get("minutos_lectura") or 2

    if len(slug) < 3:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="El slug necesita al menos tres caracteres.",
        )

    if not titulo:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Escribe el título del artículo.",
        )

    if estado not in ("BORRADOR", "PUBLICADO", "RETIRADO"):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Ese estado de artículo no existe.",
        )

    categorias = _filas(
        "SELECT id FROM ayuda_categoria WHERE CAST(id AS text) = :clave OR slug = :clave",
        clave=categoria,
    )

    if not categorias:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Esa categoría no existe.",
        )

    with motor().begin() as conexion:
        conexion.execute(
            text(
                """
                INSERT INTO ayuda_articulo
                    (categoria_id, slug, titulo, resumen, contenido, minutos_lectura,
                     estado, orden, autor_usuario_id, publicado_en, actualizado_en)
                VALUES (:categoria, :slug, :titulo, :resumen, :contenido, :minutos,
                        CAST(:estado AS ayuda_estado), :orden, :autor,
                        CASE WHEN CAST(:estado AS text) = 'PUBLICADO' THEN now() ELSE NULL END,
                        now())
                ON CONFLICT (slug) DO UPDATE
                   SET categoria_id = EXCLUDED.categoria_id, titulo = EXCLUDED.titulo,
                       resumen = EXCLUDED.resumen, contenido = EXCLUDED.contenido,
                       minutos_lectura = EXCLUDED.minutos_lectura, estado = EXCLUDED.estado,
                       orden = EXCLUDED.orden, autor_usuario_id = EXCLUDED.autor_usuario_id,
                       publicado_en = COALESCE(ayuda_articulo.publicado_en, EXCLUDED.publicado_en),
                       actualizado_en = now()
                """
            ),
            {
                "categoria": categorias[0]["id"],
                "slug": slug,
                "titulo": titulo[:200],
                "resumen": (datos.get("resumen") or "").strip()[:500] or None,
                "contenido": (datos.get("contenido") or "").strip(),
                "minutos": max(1, int(minutos)),
                "estado": estado,
                "orden": int(datos.get("orden") or 0),
                "autor": autor_usuario_id,
            },
        )

    filas = _filas("SELECT id FROM ayuda_articulo WHERE slug = :slug", slug=slug)

    return dame_articulo(int(filas[0]["id"]))


def cambiar_estado_articulo(articulo_id: int, estado: str) -> dict:
    limpio = (estado or "").strip().upper()

    if limpio not in ("BORRADOR", "PUBLICADO", "RETIRADO"):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Ese estado de artículo no existe.",
        )

    with motor().begin() as conexion:
        resultado = conexion.execute(
            text(
                """
                UPDATE ayuda_articulo
                   SET estado = CAST(:estado AS ayuda_estado),
                       publicado_en = CASE WHEN CAST(:estado AS text) = 'PUBLICADO'
                                           THEN COALESCE(publicado_en, now()) ELSE publicado_en END,
                       actualizado_en = now()
                 WHERE id = :id
                """
            ),
            {"estado": limpio, "id": articulo_id},
        )

        if resultado.rowcount == 0:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Ese artículo no existe.",
            )

    return dame_articulo(articulo_id)


def listar_categorias() -> dict:
    filas = _filas(
        """
        SELECT c.id, c.slug, c.nombre, c.descripcion, c.orden, c.activo,
               (SELECT COUNT(*) FROM ayuda_articulo a WHERE a.categoria_id = c.id) AS articulos
          FROM ayuda_categoria c
         ORDER BY c.orden, c.slug
        """
    )

    return {
        "categorias": [
            {
                "id": str(fila["id"]),
                "slug": fila["slug"],
                "nombre": fila["nombre"],
                "descripcion": fila["descripcion"],
                "orden": fila["orden"],
                "activa": bool(fila["activo"]),
                "articulos": int(fila["articulos"]),
                "activo": bool(fila["activo"]),
            }
            for fila in filas
        ]
    }


def guardar_categoria(datos: dict) -> dict:
    """Crea o edita una categoría; el panel manda `activa` y el `id` al editar."""

    slug = (datos.get("slug") or "").strip().lower()
    nombre = (datos.get("nombre") or "").strip()
    categoria_id = datos.get("id")
    activa = datos.get("activa", datos.get("activo", True))

    if len(slug) < 3 or not nombre:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="La categoría necesita slug y nombre.",
        )

    with motor().begin() as conexion:
        if categoria_id:
            resultado = conexion.execute(
                text(
                    """
                    UPDATE ayuda_categoria
                       SET slug = :slug, nombre = :nombre, descripcion = :descripcion,
                           orden = :orden, activo = :activo
                     WHERE id = :id
                    """
                ),
                {
                    "id": int(categoria_id),
                    "slug": slug,
                    "nombre": nombre[:120],
                    "descripcion": (datos.get("descripcion") or "").strip()[:255] or None,
                    "orden": int(datos.get("orden") or 0),
                    "activo": bool(activa),
                },
            )

            if resultado.rowcount == 0:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Esa categoría no existe.",
                )
        else:
            conexion.execute(
                text(
                    """
                    INSERT INTO ayuda_categoria (slug, nombre, descripcion, orden, activo)
                    VALUES (:slug, :nombre, :descripcion, :orden, :activo)
                    ON CONFLICT (slug) DO UPDATE
                       SET nombre = EXCLUDED.nombre, descripcion = EXCLUDED.descripcion,
                           orden = EXCLUDED.orden, activo = EXCLUDED.activo
                    """
                ),
                {
                    "slug": slug,
                    "nombre": nombre[:120],
                    "descripcion": (datos.get("descripcion") or "").strip()[:255] or None,
                    "orden": int(datos.get("orden") or 0),
                    "activo": bool(activa),
                },
            )

    return listar_categorias()


def alternar_categoria(categoria_id: int) -> dict:
    with motor().begin() as conexion:
        resultado = conexion.execute(
            text("UPDATE ayuda_categoria SET activo = NOT activo WHERE id = :id"),
            {"id": categoria_id},
        )

        if resultado.rowcount == 0:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Esa categoría no existe.",
            )

    return listar_categorias()


def mover_categoria(categoria_id: int, direccion: str) -> dict:
    """Intercambia el orden con la categoría vecina."""

    sentido = (direccion or "").strip().lower()

    if sentido not in ("up", "down"):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="La dirección tiene que ser up o down.",
        )

    actual = _filas("SELECT id, orden FROM ayuda_categoria WHERE id = :id", id=categoria_id)

    if not actual:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Esa categoría no existe.",
        )

    comparador = "<" if sentido == "up" else ">"
    ordenamiento = "DESC" if sentido == "up" else "ASC"

    vecina = _filas(
        f"""SELECT id, orden FROM ayuda_categoria
             WHERE orden {comparador} :orden
             ORDER BY orden {ordenamiento} LIMIT 1""",
        orden=actual[0]["orden"],
    )

    if not vecina:
        return listar_categorias()

    with motor().begin() as conexion:
        conexion.execute(
            text("UPDATE ayuda_categoria SET orden = :orden WHERE id = :id"),
            {"orden": vecina[0]["orden"], "id": actual[0]["id"]},
        )
        conexion.execute(
            text("UPDATE ayuda_categoria SET orden = :orden WHERE id = :id"),
            {"orden": actual[0]["orden"], "id": vecina[0]["id"]},
        )

    return listar_categorias()
