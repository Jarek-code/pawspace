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


def centro(q: Optional[str] = None, categoria: Optional[str] = None) -> dict:
    """Categorías, populares y resultados de la búsqueda, en una llamada."""

    categorias = _filas(
        """
        SELECT c.slug, c.nombre, c.descripcion,
               (SELECT COUNT(*) FROM ayuda_articulo a
                 WHERE a.categoria_id = c.id AND a.estado = 'PUBLICADO') AS articulos
          FROM ayuda_categoria c
         WHERE c.activo
         ORDER BY c.orden, c.slug
        """
    )

    populares = _filas(
        """
        SELECT a.slug, a.titulo
          FROM ayuda_articulo a
         WHERE a.estado = 'PUBLICADO'
         ORDER BY a.orden, a.slug
         LIMIT 6
        """
    )

    resultados = []

    if q and len((q or "").strip()) >= 2:
        resultados = _filas(
            """
            SELECT a.slug, a.titulo, a.resumen, c.slug AS categoria,
                   ts_rank(a.busqueda, plainto_tsquery('spanish', :q)) AS relevancia
              FROM ayuda_articulo a
              JOIN ayuda_categoria c ON c.id = a.categoria_id
             WHERE a.estado = 'PUBLICADO'
               AND a.busqueda @@ plainto_tsquery('spanish', :q)
               AND (:categoria = '' OR c.slug = :categoria)
             ORDER BY relevancia DESC, a.orden
             LIMIT 20
            """,
            q=q.strip(),
            categoria=(categoria or "").strip(),
        )

    elif categoria:
        resultados = _filas(
            """
            SELECT a.slug, a.titulo, a.resumen, c.slug AS categoria, 0 AS relevancia
              FROM ayuda_articulo a
              JOIN ayuda_categoria c ON c.id = a.categoria_id
             WHERE a.estado = 'PUBLICADO' AND c.slug = :categoria
             ORDER BY a.orden, a.slug
            """,
            categoria=categoria.strip(),
        )

    return {
        "categorias": categorias,
        "populares": populares,
        # La pantalla pinta una lista de preguntas frecuentes y el estado del
        # servicio; se devuelven con el nombre que usa.
        "preguntas": populares,
        "preguntasFrecuentes": populares,
        "estado": {"servicio": "operativo"},
        "resultados": resultados,
        "total": len(resultados),
    }


def articulo(db, slug: str, mascota_id: Optional[int]) -> dict:
    """Un artículo con sus relacionados y el feedback que ya dio esta mascota."""

    filas = _filas(
        """
        SELECT a.id, a.slug, a.titulo, a.resumen, a.contenido, a.minutos_lectura,
               a.actualizado_en, c.slug AS categoria, c.nombre AS categoria_nombre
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

    relacionados = _filas(
        """
        SELECT a.slug, a.titulo
          FROM ayuda_articulo a
          JOIN ayuda_categoria c ON c.id = a.categoria_id
         WHERE a.estado = 'PUBLICADO' AND c.slug = :categoria AND a.slug <> :slug
         ORDER BY a.orden LIMIT 4
        """,
        categoria=dato["categoria"],
        slug=slug,
    )

    feedback = None

    if mascota_id is not None:
        util = _filas(
            "SELECT util FROM ayuda_articulo_util WHERE articulo_id = :id AND mascota_id = :mascota",
            id=dato["id"],
            mascota=mascota_id,
        )
        feedback = ("SI" if util[0]["util"] else "NO") if util else None

    return {
        "articulo": {
            "slug": dato["slug"],
            "titulo": dato["titulo"],
            "resumen": dato["resumen"],
            "contenido": dato["contenido"],
            "minutosLectura": dato["minutos_lectura"],
            "actualizadoEn": (
                dato["actualizado_en"].isoformat() if dato["actualizado_en"] else None
            ),
            "categoria": {"slug": dato["categoria"], "nombre": dato["categoria_nombre"]},
        },
        "relacionados": relacionados,
        "feedback": feedback,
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

    return {"feedback": limpio, "yaEnviado": False}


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
               c.nombre AS categoria_nombre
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

    return _paginar(
        total,
        pagina,
        por_pagina,
        "articulos",
        [
            {
                "id": str(fila["id"]),
                "slug": fila["slug"],
                "titulo": fila["titulo"],
                "resumen": fila["resumen"],
                "estado": fila["estado"],
                "orden": fila["orden"],
                "minutosLectura": fila["minutos_lectura"],
                "actualizadoEn": (
                    fila["actualizado_en"].isoformat() if fila["actualizado_en"] else None
                ),
                "categoria": fila["categoria"],
                "categoriaNombre": fila["categoria_nombre"],
            }
            for fila in filas
        ],
    )


def dame_articulo(articulo_id: int) -> dict:
    filas = _filas(
        """
        SELECT a.id, a.slug, a.titulo, a.resumen, a.contenido, a.estado, a.orden,
               a.minutos_lectura, a.actualizado_en, c.slug AS categoria,
               c.nombre AS categoria_nombre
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
        "resumen": fila["resumen"],
        "contenido": fila["contenido"],
        "estado": fila["estado"],
        "orden": fila["orden"],
        "minutosLectura": fila["minutos_lectura"],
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
    categoria = (datos.get("categoria") or "").strip()
    estado = (datos.get("estado") or "BORRADOR").strip().upper()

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

    categorias = _filas("SELECT id FROM ayuda_categoria WHERE slug = :slug", slug=categoria)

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
                "minutos": int(datos.get("minutos_lectura") or 2),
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
                "activo": bool(fila["activo"]),
                "articulos": int(fila["articulos"]),
            }
            for fila in filas
        ]
    }


def guardar_categoria(datos: dict) -> dict:
    slug = (datos.get("slug") or "").strip().lower()
    nombre = (datos.get("nombre") or "").strip()

    if len(slug) < 3 or not nombre:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="La categoría necesita slug y nombre.",
        )

    with motor().begin() as conexion:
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
                "activo": bool(datos.get("activo", True)),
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
