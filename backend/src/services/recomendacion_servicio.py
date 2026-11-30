"""Señales de la recomendación y su traducción a puntuaciones difusas.

Este servicio responde a dos preguntas:

* **A quién seguir**: qué mascotas se parecen a la mía, cuánto se mueven, cuánto
  las sigue la gente y si ya hemos tenido trato.
* **Qué leer**: qué publicaciones de la ventana reciente merecen subir en el
  feed, según su autor, su frescura y la conversación que ya generaron.

Las cuatro señales se calculan para todo el lote y después se normalizan dentro
del lote: el motor difuso sólo entiende de 0 a 1, así que «muchos seguidores»
significa muchos **frente a las demás candidatas**, no un número absoluto. Esa
decisión evita tener que fijar umbrales que envejecen con el tiempo.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Iterable, Optional

from sqlalchemy import func
from sqlalchemy.orm import Session

from src.models.COMENTARIO import Comentario
from src.models.MASCOTA import Especie, Mascota, Raza
from src.models.ME_GUSTA import Me_gusta_publicacion
from src.models.PUBLICACION import Publicacion
from src.models.SEGUIMIENTO import Seguimiento
from src.services import difuso

# Ventana de actividad y de frescura.
DIAS_ACTIVIDAD = 30
HORAS_FRESCURA = 72

# Tope de publicaciones que se puntúan por petición. Puntuar es barato, pero la
# consulta que las trae no debe crecer sin límite.
MAXIMO_CANDIDATAS = 80


def _mi_mascota(db: Session, mascota_id: int) -> Optional[dict]:
    fila = (
        db.query(Mascota.id, Mascota.especie_id, Mascota.raza_id)
        .filter(Mascota.id == mascota_id)
        .first()
    )

    if not fila:
        return None

    return {"id": fila[0], "especie_id": fila[1], "raza_id": fila[2]}


def _afinidad(especie_a, raza_a, especie_b, raza_b) -> float:
    """Cuánto se parecen dos mascotas por su especie y su raza.

    Misma raza vale el máximo; misma especie, menos; nada en común, cero. La
    afinidad no se normaliza en el lote porque su escala ya está definida: es una
    respuesta del dominio y no una comparación entre candidatas.
    """

    if raza_a is not None and raza_a == raza_b:
        return 1.0

    if especie_a is not None and especie_a == especie_b:
        return 0.7

    return 0.0


def _interacciones(db: Session, mascota_id: int) -> dict[int, int]:
    """Trato previo con cada mascota: reacciones y comentarios, en los dos sentidos.

    Se cuentan las cuatro direcciones en dos consultas: lo que yo hice en
    publicaciones ajenas y lo que otros hicieron en las mías. El resultado es una
    sola cifra por mascota, que después se normaliza en el lote.
    """

    trato: dict[int, int] = {}

    emitidas = (
        db.query(Publicacion.mascota_id, func.count())
        .join(Me_gusta_publicacion, Me_gusta_publicacion.publicacion_id == Publicacion.id)
        .filter(Me_gusta_publicacion.mascota_id == mascota_id)
        .group_by(Publicacion.mascota_id)
        .all()
    )

    recibidas = (
        db.query(Me_gusta_publicacion.mascota_id, func.count())
        .join(Publicacion, Publicacion.id == Me_gusta_publicacion.publicacion_id)
        .filter(Publicacion.mascota_id == mascota_id)
        .group_by(Me_gusta_publicacion.mascota_id)
        .all()
    )

    comentarios_mios = (
        db.query(Publicacion.mascota_id, func.count())
        .join(Comentario, Comentario.publicacion_id == Publicacion.id)
        .filter(Comentario.mascota_id == mascota_id, Comentario.eliminado_en.is_(None))
        .group_by(Publicacion.mascota_id)
        .all()
    )

    comentarios_suyos = (
        db.query(Comentario.mascota_id, func.count())
        .join(Publicacion, Publicacion.id == Comentario.publicacion_id)
        .filter(Publicacion.mascota_id == mascota_id, Comentario.eliminado_en.is_(None))
        .group_by(Comentario.mascota_id)
        .all()
    )

    for lista in (emitidas, recibidas, comentarios_mios, comentarios_suyos):
        for destino, total in lista:
            trato[destino] = trato.get(destino, 0) + int(total)

    return trato


def senales_mascotas(db: Session, mascota_activa: int) -> dict[int, dict]:
    """Las cuatro señales de cada mascota candidata, sin normalizar."""

    mia = _mi_mascota(db, mascota_activa)

    if not mia:
        return {}

    limite = datetime.now() - timedelta(days=DIAS_ACTIVIDAD)

    seguidores = dict(
        db.query(Seguimiento.seguido_id, func.count())
        .filter(Seguimiento.estado == "ACEPTADO")
        .group_by(Seguimiento.seguido_id)
        .all()
    )

    actividad = dict(
        db.query(Publicacion.mascota_id, func.count())
        .filter(Publicacion.eliminado_en.is_(None), Publicacion.creado_en >= limite)
        .group_by(Publicacion.mascota_id)
        .all()
    )

    trato = _interacciones(db, mascota_activa)

    filas = (
        db.query(Mascota.id, Mascota.especie_id, Mascota.raza_id)
        .filter(Mascota.eliminada_en.is_(None))
        .all()
    )

    return {
        fila[0]: {
            "afinidad": _afinidad(mia["especie_id"], mia["raza_id"], fila[0 + 1], fila[0 + 2]),
            "actividad": float(actividad.get(fila[0], 0)),
            "popularidad": float(seguidores.get(fila[0], 0)),
            "cercania": float(trato.get(fila[0], 0)),
        }
        for fila in filas
    }


def _repartir(claves: list, valores: list[float]) -> dict:
    """Normaliza una señal y la reparte por clave."""

    normalizados = difuso.normalizar(valores)

    return dict(zip(claves, normalizados))


def puntuar_mascotas(candidatas: Iterable[dict], senales: dict[int, dict]) -> list[dict]:
    """Añade `relevancia` a cada ficha y ordena de más a menos relevante.

    `candidatas` son las fichas que ya arma el feed (con `id`, `seguidores` y
    `publicaciones`). Las señales que dependen del lote se normalizan aquí; la
    afinidad se usa tal cual, porque su escala es del dominio.
    """

    lista = list(candidatas)

    if not lista:
        return []

    claves = [ficha["id"] for ficha in lista]
    populares = _repartir(claves, [float(senales.get(clave, {}).get("popularidad", 0)) for clave in claves])
    activas = _repartir(claves, [float(senales.get(clave, {}).get("actividad", 0)) for clave in claves])
    tratos = _repartir(claves, [float(senales.get(clave, {}).get("cercania", 0)) for clave in claves])

    for ficha in lista:
        clave = ficha["id"]
        ficha["relevancia"] = difuso.relevancia(
            afinidad=float(senales.get(clave, {}).get("afinidad", 0.0)),
            actividad=activas.get(clave, 0.0),
            popularidad=populares.get(clave, 0.0),
            cercania=tratos.get(clave, 0.0),
        )

    lista.sort(key=lambda ficha: (-ficha["relevancia"], -ficha.get("seguidores", 0), ficha["nombre"].lower()))

    return lista


def _frescura(creado_en: Optional[datetime], ahora: Optional[datetime] = None) -> float:
    """1 para lo recién publicado, 0 para lo que pasa de la ventana."""

    if not isinstance(creado_en, datetime):
        return 0.0

    ahora = ahora or datetime.now()
    horas = max(0.0, (ahora - creado_en).total_seconds() / 3600)

    return max(0.0, 1.0 - horas / HORAS_FRESCURA)


def puntuar_publicaciones(
    db: Session,
    tarjetas: Iterable[dict],
    mascota_activa: int,
    *,
    limite: Optional[int] = None,
) -> list[dict]:
    """Ordena por relevancia las tarjetas del feed y les añade la puntuación.

    Se apoya en lo que la tarjeta ya trae (autor, fecha, reacciones y
    comentarios) y añade dos señales: la afinidad con el autor y el trato previo
    con él. La conversación que generó la publicación pesa porque es la mejor
    señal de que a alguien le interesó.
    """

    lista = list(tarjetas)

    if not lista:
        return []

    mia = _mi_mascota(db, mascota_activa)
    trato = _interacciones(db, mascota_activa)

    autores = {tarjeta["mascota"]["id"] for tarjeta in lista}
    especies = {
        fila[0]: (fila[1], fila[2])
        for fila in db.query(Mascota.id, Mascota.especie_id, Mascota.raza_id)
        .filter(Mascota.id.in_(autores))
        .all()
    }

    claves = [tarjeta["id"] for tarjeta in lista]
    conversacion = _repartir(
        claves,
        [float(tarjeta.get("likes", 0)) + 2.0 * float(tarjeta.get("comentarios", 0)) for tarjeta in lista],
    )

    for tarjeta in lista:
        autor = tarjeta["mascota"]["id"]
        especie_autor, raza_autor = especies.get(autor, (None, None))

        tarjeta["relevancia"] = difuso.relevancia(
            afinidad=(
                _afinidad(mia["especie_id"], mia["raza_id"], especie_autor, raza_autor)
                if mia
                else 0.0
            ),
            # La frescura ocupa el lugar de la actividad: en una publicación, lo
            # que importa no es cuánto publica su autor sino cuándo salió esta.
            actividad=_frescura(
                datetime.fromisoformat(tarjeta["creadoEn"]) if tarjeta.get("creadoEn") else None
            ),
            popularidad=conversacion.get(tarjeta["id"], 0.0),
            cercania=min(1.0, trato.get(autor, 0) / 5.0),
        )

    lista.sort(key=lambda tarjeta: -tarjeta["relevancia"])

    return lista[:limite] if limite else lista
