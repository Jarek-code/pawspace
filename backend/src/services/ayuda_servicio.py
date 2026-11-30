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
        "preguntas": populares,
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
