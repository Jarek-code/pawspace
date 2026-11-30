"""Avisos de la mascota: la campana y su contador.

Los avisos se escriben con `sp_notificacion` (los crean los servicios que
generan el hecho: seguimiento, comentario, reacción) y aquí se leen y se marcan
como leídos. `NOTIFICACION` está fragmentada por `destinatario_id`, así que el
envoltorio resuelve en qué nodo cae cada mascota.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Optional

from fastapi import HTTPException, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from src.models.MASCOTA import Mascota, MascotaPerfil
from src.models.NOTIFICACION import Notificacion
from src.services.feed_servicio import hace

TEXTOS = {
    "SEGUIMIENTO": "empezó a seguirte",
    "SOLICITUD_SEGUIMIENTO": "quiere seguirte",
    "LIKE_PUBLICACION": "le gustó tu publicación",
    "LIKE_COMENTARIO": "le gustó tu comentario",
    "LIKE_HISTORIA": "le gustó tu historia",
    "COMENTARIO": "comentó tu publicación",
    "RESPUESTA": "respondió tu comentario",
    "MENCION": "te mencionó",
    "REPOST": "republicó tu publicación",
    "MENSAJE": "te envió un mensaje",
    "RESPUESTA_HISTORIA": "respondió tu historia",
    "APELACION": "respondió tu apelación",
    "SOPORTE": "respondió tu solicitud de soporte",
}


def _grupo(fecha) -> str:
    """El bloque del día en el que la pantalla agrupa los avisos."""

    if fecha is None:
        return "Antes"

    hoy = datetime.now().date()
    dia = fecha.date()

    if dia == hoy:
        return "Hoy"

    if (hoy - dia).days == 1:
        return "Ayer"

    if (hoy - dia).days < 7:
        return "Esta semana"

    return "Antes"


def _destino(notificacion, mascota) -> Optional[str]:
    """A dónde lleva pulsar el aviso."""

    handle = f"@{mascota.nombre_usuario}" if mascota else ""

    if notificacion.tipo in ("SEGUIMIENTO", "SOLICITUD_SEGUIMIENTO"):
        return f"/mascota/{mascota.nombre_usuario}" if mascota else None

    if notificacion.tipo == "MENSAJE" and handle:
        return f"/mensajes/{mascota.nombre_usuario}"

    if notificacion.publicacion_id:
        return f"/publicacion/{notificacion.publicacion_id}"

    if notificacion.historia_id and handle:
        return f"/historias/{mascota.nombre_usuario}"

    return None


def _como_aviso(fila, mascota, avatar) -> dict:
    notificacion = fila

    actor = (
        {
            "id": mascota.id,
            "nombre": mascota.nombre,
            "handle": f"@{mascota.nombre_usuario}",
            "avatar": avatar,
        }
        if mascota
        else None
    )

    return {
        "id": notificacion.id,
        "tipo": notificacion.tipo,
        # La pantalla pinta `actor` + `accion` + `cuerpo`, y agrupa por `grupo`.
        "actor": actor,
        "accion": TEXTOS.get(notificacion.tipo, "hizo algo"),
        "cuerpo": "",
        "grupo": _grupo(notificacion.creado_en),
        "destino": _destino(notificacion, mascota),
        "texto": (
            f"{mascota.nombre} {TEXTOS.get(notificacion.tipo, 'hizo algo')}"
            if mascota
            else TEXTOS.get(notificacion.tipo, "Nuevo aviso")
        ),
        "mascota": (
            {
                "id": mascota.id,
                "nombre": mascota.nombre,
                "handle": f"@{mascota.nombre_usuario}",
                "avatar": avatar,
            }
            if mascota
            else None
        ),
        "publicacionId": notificacion.publicacion_id,
        "comentarioId": notificacion.comentario_id,
        "historiaId": notificacion.historia_id,
        "conversacionId": notificacion.conversacion_id,
        "mensajeId": notificacion.mensaje_id,
        "tiempo": hace(notificacion.creado_en),
        "creadoEn": (
            notificacion.creado_en.isoformat() if notificacion.creado_en else None
        ),
        "leida": notificacion.leida_en is not None,
    }


def bandeja(db: Session, mascota_id: int, limite: int = 30) -> dict:
    limite = max(1, min(limite, 50))

    filas = (
        db.query(Notificacion, Mascota, MascotaPerfil.foto_perfil_url)
        .outerjoin(Mascota, Mascota.id == Notificacion.actor_id)
        .outerjoin(MascotaPerfil, MascotaPerfil.mascota_id == Notificacion.actor_id)
        .filter(Notificacion.destinatario_id == mascota_id)
        .order_by(Notificacion.creado_en.desc(), Notificacion.id.desc())
        .limit(limite)
        .all()
    )

    sin_leer = (
        db.query(func.count())
        .select_from(Notificacion)
        .filter(
            Notificacion.destinatario_id == mascota_id,
            Notificacion.leida_en.is_(None),
        )
        .scalar()
    )

    avisos = _sin_repetidos(
        [_como_aviso(notificacion, mascota, avatar) for notificacion, mascota, avatar in filas]
    )

    # Los avisos de la última semana: es el segundo número del encabezado de la
    # pantalla, junto a los que están sin leer.
    hace_una_semana = datetime.now() - timedelta(days=7)
    semana = (
        db.query(func.count())
        .select_from(Notificacion)
        .filter(
            Notificacion.destinatario_id == mascota_id,
            Notificacion.creado_en >= hace_una_semana,
        )
        .scalar()
    )

    return {
        "notificaciones": avisos,
        "sinLeer": int(sin_leer or 0),
        # La pantalla pinta un resumen y sugerencias a la derecha.
        "resumen": {
            "sinLeer": int(sin_leer or 0),
            "total": len(avisos),
            "semana": int(semana or 0),
        },
        "sugerencias": [],
    }


def _sin_repetidos(avisos: list[dict]) -> list[dict]:
    """Un aviso por hecho y día.

    El mismo actor puede haber generado dos filas del mismo tipo (el
    seguimiento duplicado que ya no se escribe, o dos reacciones legítimas a la
    misma publicación). En la bandeja se muestra uno solo, el más reciente, para
    que la lista no parezca rota.
    """

    vistos = set()
    unicos = []

    for aviso in avisos:
        # El hecho se identifica por tipo, actor, destino y el bloque del día
        # en el que la pantalla lo agrupa.
        clave = (
            aviso.get("tipo"),
            (aviso.get("actor") or {}).get("id"),
            aviso.get("destino") or "",
            aviso.get("grupo") or "",
        )

        if clave in vistos:
            continue

        vistos.add(clave)
        unicos.append(aviso)

    return unicos


def _dame(db: Session, notificacion_id: int, mascota_id: int) -> Notificacion:
    fila = (
        db.query(Notificacion)
        .filter(
            Notificacion.id == notificacion_id,
            Notificacion.destinatario_id == mascota_id,
        )
        .first()
    )

    if not fila:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No encontramos ese aviso.",
        )

    return fila


def marcar_leida(db: Session, notificacion_id: int, mascota_id: int) -> dict:
    from datetime import datetime

    aviso = _dame(db, notificacion_id, mascota_id)

    if aviso.leida_en is None:
        aviso.leida_en = datetime.now()
        db.commit()

    return {
        "id": aviso.id,
        "leida": True,
        "sinLeer": bandeja(db, mascota_id)["sinLeer"],
    }


def marcar_todas(db: Session, mascota_id: int) -> dict:
    from datetime import datetime

    db.query(Notificacion).filter(
        Notificacion.destinatario_id == mascota_id,
        Notificacion.leida_en.is_(None),
    ).update({Notificacion.leida_en: datetime.now()}, synchronize_session=False)
    db.commit()

    return {"sinLeer": 0}
