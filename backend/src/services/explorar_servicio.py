"""Explorar y búsqueda.

`FULLTEXT` no cruza el envoltorio de Spider, así que la búsqueda se resuelve en
el backend con `LIKE` sobre los campos que importan y sobre `PUBLICACION_TEXTO`,
que es la tabla donde vive el texto del post.

Se compara sin tildes ni mayúsculas: `cafe` encuentra `café`.
"""

from __future__ import annotations

from typing import Optional

from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from src.models.HASHTAG import Hashtag, PublicacionHashtag
from src.models.MASCOTA import Especie, Mascota, MascotaPerfil, Raza
from src.models.PUBLICACION import Publicacion, Publicacion_texto
from src.models.SEGUIMIENTO import Bloqueo, Seguimiento
from src.services import feed_servicio

SIN_TILDES = str.maketrans("áéíóúüñÁÉÍÓÚÜÑ", "aeiouunAEIOUUN")

# El icono lo pinta la interfaz con su propio registro; la API sólo dice cuál.
ICONOS = {
    "perro": "dog",
    "gato": "cat",
    "ave": "bird",
    "conejo": "rabbit",
    "pez": "fish",
    "tortuga": "turtle",
}

# El nombre visible de la categoría va en plural, como en el diseño.
PLURALES = {
    "perro": "Perros",
    "gato": "Gatos",
    "ave": "Aves",
    "conejo": "Conejos",
    "pez": "Peces",
    "tortuga": "Tortugas",
}


def _normal(texto: str) -> str:
    return (texto or "").translate(SIN_TILDES).lower()


def _cantidad(total: int) -> str:
    """El contador de la tarjeta de categoría, como lo lee una persona."""

    if total >= 1000:
        return f"{total / 1000:.1f} mil"

    return str(total)


def explorar(db: Session, mascota_id: int) -> dict:
    """Tendencias, categorías y sugerencias: lo que pinta la pantalla."""

    tendencias = feed_servicio.tendencias(db, limite=8)["tendencias"]
    sugerencias = feed_servicio.sugerencias(db, mascota_id, limite=8)["sugerencias"]

    categorias = []

    for nombre, total in (
        db.query(Especie.nombre, func.count(Mascota.id))
        .join(Mascota, Mascota.especie_id == Especie.id)
        .filter(Mascota.eliminada_en.is_(None), Mascota.es_privada.is_(False))
        .group_by(Especie.nombre)
        .order_by(func.count(Mascota.id).desc(), Especie.nombre.asc())
        .all()
    ):
        clave = _normal(nombre)

        categorias.append(
            {
                # `value` es lo que viaja en `?especie=` del buscador.
                "value": nombre,
                "label": PLURALES.get(clave, nombre),
                "icon": ICONOS.get(clave, "paw-print"),
                "count": _cantidad(int(total)),
            }
        )

    return {
        "tendencias": tendencias,
        "categorias": categorias,
        "sugerencias": sugerencias,
        "busquedasRecientes": [],
    }


def buscar(
    db: Session,
    mascota_id: int,
    q: Optional[str] = None,
    especie: Optional[str] = None,
    raza: Optional[str] = None,
    orden: str = "relevancia",
    limite: int = 18,
) -> dict:
    """Mascotas, publicaciones y etiquetas en una sola respuesta."""

    consulta = (q or "").strip()
    aguja = f"%{_normal(consulta)}%"
    hay_filtro = bool(consulta) or bool(especie) or bool(raza)

    vacio = {
        "consulta": consulta,
        "totales": {"todo": 0, "mascotas": 0, "publicaciones": 0, "etiquetas": 0},
        "mascotas": [],
        "publicaciones": [],
        "etiquetas": [],
    }

    if not hay_filtro or (len(consulta) < 2 and not especie and not raza):
        return vacio

    bloqueados = {
        fila[0]
        for fila in db.query(Bloqueo.bloqueado_id)
        .filter(Bloqueo.bloqueador_id == mascota_id)
        .all()
    }
    relaciones = {
        fila[0]: fila[1]
        for fila in db.query(Seguimiento.seguido_id, Seguimiento.estado)
        .filter(Seguimiento.seguidor_id == mascota_id)
        .all()
    }
    seguidores = dict(
        db.query(Seguimiento.seguido_id, func.count())
        .filter(Seguimiento.estado == "ACEPTADO")
        .group_by(Seguimiento.seguido_id)
        .all()
    )
    publicaciones_por_mascota = dict(
        db.query(Publicacion.mascota_id, func.count())
        .filter(Publicacion.eliminado_en.is_(None))
        .group_by(Publicacion.mascota_id)
        .all()
    )

    # MASCOTAS
    consulta_mascotas = (
        db.query(Mascota, MascotaPerfil, Especie.nombre, Raza.nombre)
        .outerjoin(MascotaPerfil, MascotaPerfil.mascota_id == Mascota.id)
        .outerjoin(Especie, Especie.id == Mascota.especie_id)
        .outerjoin(Raza, Raza.id == Mascota.raza_id)
        .filter(Mascota.eliminada_en.is_(None), Mascota.es_privada.is_(False))
    )

    if consulta:
        consulta_mascotas = consulta_mascotas.filter(
            or_(
                func.lower(Mascota.nombre).like(aguja),
                func.lower(Mascota.nombre_usuario).like(aguja),
            )
        )

    if especie:
        consulta_mascotas = consulta_mascotas.filter(func.lower(Especie.nombre) == especie.lower())

    if raza:
        consulta_mascotas = consulta_mascotas.filter(func.lower(Raza.nombre) == raza.lower())

    # La mascota activa también se encuentra a sí misma: buscarse es legítimo
    # (para revisar el handle, por ejemplo) y el bloqueo no aplica a uno mismo.
    filas_mascotas = [
        fila
        for fila in consulta_mascotas.limit(limite).all()
        if fila[0].id not in bloqueados
    ]

    mascotas = [
        feed_servicio.ficha_resumida(
            mascota,
            perfil,
            especie=especie_nombre,
            raza=raza_nombre,
            seguidores=seguidores.get(mascota.id, 0),
            publicaciones=publicaciones_por_mascota.get(mascota.id, 0),
            siguiendo=relaciones.get(mascota.id) == "ACEPTADO",
            pendiente=relaciones.get(mascota.id) == "PENDIENTE",
        )
        for mascota, perfil, especie_nombre, raza_nombre in filas_mascotas
    ]

    # PUBLICACIONES
    consulta_posts = (
        db.query(Publicacion.id)
        .join(Publicacion_texto, Publicacion_texto.publicacion_id == Publicacion.id)
        .join(Mascota, Mascota.id == Publicacion.mascota_id)
        .filter(
            Publicacion.eliminado_en.is_(None),
            Mascota.eliminada_en.is_(None),
        )
    )

    if consulta:
        consulta_posts = consulta_posts.filter(func.lower(Publicacion_texto.texto).like(aguja))

    if orden == "recientes":
        consulta_posts = consulta_posts.order_by(Publicacion.creado_en.desc(), Publicacion.id.desc())
    else:
        consulta_posts = consulta_posts.order_by(Publicacion.id.desc())

    ids_posts = [
        fila[0]
        for fila in consulta_posts.limit(limite).all()
        if fila[0]
    ]

    publicaciones = []

    if ids_posts:
        filas = (
            feed_servicio._consulta_visible(db, mascota_id)
            .filter(Publicacion.id.in_(ids_posts))
            .all()
        )
        publicaciones = feed_servicio._armar(db, filas, mascota_id)

    # ETIQUETAS
    etiquetas = []

    if consulta:
        etiquetas = [
            {"tag": f"#{texto}", "total": int(total)}
            for texto, total in (
                db.query(Hashtag.texto, func.count(PublicacionHashtag.publicacion_id))
                .join(PublicacionHashtag, PublicacionHashtag.hashtag_id == Hashtag.id)
                .filter(func.lower(Hashtag.texto).like(aguja.lstrip("%")))
                .group_by(Hashtag.texto)
                .limit(8)
                .all()
            )
        ]

    return {
        "consulta": consulta,
        "totales": {
            "todo": len(mascotas) + len(publicaciones) + len(etiquetas),
            "mascotas": len(mascotas),
            "publicaciones": len(publicaciones),
            "etiquetas": len(etiquetas),
        },
        "mascotas": mascotas,
        "publicaciones": publicaciones,
        "etiquetas": etiquetas,
    }
