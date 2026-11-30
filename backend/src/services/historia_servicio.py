"""Historias: el carrusel, el visor, el archivo y los contadores.

La fila vive en `HISTORIA` y el medio en la OODB, anclado como `HISTORIA`. Las
vistas y los me gusta van por sus procedimientos (`sp_historia_vista`,
`sp_me_gusta_historia`), que resuelven la paridad del dueño sin que el backend
sepa en qué nodo cae. El archivo de más de 24 h usa `HISTORIA_DESTACADA`, que es
la pareja destacada + elementos del esquema.
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta
from typing import Optional

from fastapi import HTTPException, status
from sqlalchemy import func, text
from sqlalchemy.orm import Session

from src.models.HISTORIA import Historia, HistoriaVista
from src.models.MASCOTA import Mascota, MascotaPerfil, MascotaPreferencias
from src.models.ME_GUSTA import Me_gusta_historia
from src.models.SEGUIMIENTO import Bloqueo, Seguimiento
from src.services.oodb import ClienteOodb, OodbError, ruta_publica

HORAS_DE_VIDA = 24
MAXIMO_MEDIA = 1


# HELPERS

def _ahora() -> datetime:
    return datetime.now()


def _handle(mascota: Mascota) -> str:
    return f"@{mascota.nombre_usuario}"


def _reloj(fecha: Optional[datetime]) -> str:
    if fecha is None:
        return "ahora"

    segundos = int((_ahora() - fecha).total_seconds())

    if segundos < 60:
        return "ahora"

    if segundos < 3600:
        return f"hace {segundos // 60} min"

    if segundos < 86400:
        return f"hace {segundos // 3600} h"

    return f"hace {segundos // 86400} d"


def _vigente(historia: Historia) -> bool:
    return (
        historia.eliminada_en is None
        and historia.vence_en is not None
        and historia.vence_en > _ahora()
    )


def _puede_ver(db: Session, historia: Historia, viewer: Optional[int]) -> bool:
    """Audiencia, bloqueo y vigencia. Lo propio se ve siempre."""

    if not _vigente(historia):
        return False

    if viewer is not None and historia.mascota_id == viewer:
        return True

    if historia.audiencia == "SOLO_YO":
        return False

    if historia.audiencia == "SEGUIDORES":
        if viewer is None:
            return False

        sigue = (
            db.query(Seguimiento.seguidor_id)
            .filter(
                Seguimiento.seguidor_id == viewer,
                Seguimiento.seguido_id == historia.mascota_id,
                Seguimiento.estado == "ACEPTADO",
            )
            .first()
        )

        if not sigue:
            return False

    if viewer is None:
        return True

    bloqueo = (
        db.query(Bloqueo.bloqueador_id)
        .filter(
            Bloqueo.bloqueador_id.in_((viewer, historia.mascota_id)),
            Bloqueo.bloqueado_id.in_((viewer, historia.mascota_id)),
        )
        .first()
    )

    return not bloqueo


def _cuenta(db: Session, historia_ids: list[int], viewer: Optional[int]) -> dict:
    """Vistas, me gusta y si el visor ya reaccionó, en tres consultas."""

    if not historia_ids:
        return {"vistas": {}, "gusta": {}, "mios": set()}

    vistas = dict(
        db.query(HistoriaVista.historia_id, func.count())
        .filter(HistoriaVista.historia_id.in_(historia_ids))
        .group_by(HistoriaVista.historia_id)
        .all()
    )
    gusta = dict(
        db.query(Me_gusta_historia.historia_id, func.count())
        .filter(Me_gusta_historia.historia_id.in_(historia_ids))
        .group_by(Me_gusta_historia.historia_id)
        .all()
    )
    mios = set()

    if viewer is not None:
        mios = {
            fila[0]
            for fila in db.query(Me_gusta_historia.historia_id)
            .filter(
                Me_gusta_historia.mascota_id == viewer,
                Me_gusta_historia.historia_id.in_(historia_ids),
            )
            .all()
        }

    return {"vistas": vistas, "gusta": gusta, "mios": mios}


def _como_historia(historia: Historia, mascota: Mascota, cuenta: dict, viewer: Optional[int]) -> dict:
    return {
        "id": historia.id,
        "texto": historia.texto,
        "audiencia": historia.audiencia,
        "permiteRespuestas": bool(historia.permite_respuestas),
        "vistas": cuenta["vistas"].get(historia.id, 0),
        "likes": cuenta["gusta"].get(historia.id, 0),
        "meGusta": historia.id in cuenta["mios"],
        "propia": viewer == historia.mascota_id,
        # `creadoEn` y `fecha` son lo que se lee («hace 3 h»); el instante exacto
        # va en `creado`.
        "creadoEn": _reloj(historia.creado_en),
        "fecha": _reloj(historia.creado_en),
        "tiempo": _reloj(historia.creado_en),
        "creado": historia.creado_en.isoformat() if historia.creado_en else None,
        "venceEn": historia.vence_en.isoformat() if historia.vence_en else None,
        "mascota": {
            "id": mascota.id,
            "nombre": mascota.nombre,
            "handle": _handle(mascota),
        },
        "media": None,
    }


# LECTURA

def carrusel(db: Session, viewer: int) -> dict:
    """El riel del feed: una entrada por mascota, con su estado."""

    desde = _ahora() - timedelta(hours=HORAS_DE_VIDA)
    filas = (
        db.query(Historia, Mascota)
        .join(Mascota, Historia.mascota_id == Mascota.id)
        .filter(
            Historia.eliminada_en.is_(None),
            Historia.vence_en > desde,
            Mascota.eliminada_en.is_(None),
        )
        .order_by(Historia.creado_en.desc(), Historia.id.desc())
        .all()
    )

    vistos = {
        fila[0]
        for fila in db.query(HistoriaVista.historia_id)
        .filter(HistoriaVista.mascota_id == viewer)
        .all()
    }

    grupos: dict[int, dict] = {}

    for historia, mascota in filas:
        if not _puede_ver(db, historia, viewer):
            continue

        grupo = grupos.setdefault(
            mascota.id,
            {"mascota": {"id": mascota.id, "nombre": mascota.nombre, "handle": _handle(mascota)}, "ids": []},
        )
        grupo["ids"].append(historia.id)

    orden = {"propia": 0, "no-vista": 1, "vista": 2}
    salida = []

    for grupo in grupos.values():
        if grupo["mascota"]["id"] == viewer:
            estado = "propia"
        elif any(ident not in vistos for ident in grupo["ids"]):
            estado = "no-vista"
        else:
            estado = "vista"

        salida.append({"mascota": grupo["mascota"], "estado": estado, "cantidad": len(grupo["ids"])})

    salida.sort(key=lambda item: orden[item["estado"]])

    return {"historias": salida}


def visor(db: Session, handle: str, viewer: Optional[int]) -> dict:
    """Los grupos del visor, empezando por la mascota pedida."""

    limpio = (handle or "").strip().lstrip("@").lower()
    autor = (
        db.query(Mascota)
        .filter(
            func.lower(Mascota.nombre_usuario) == limpio,
            Mascota.eliminada_en.is_(None),
        )
        .first()
    )

    if not autor:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Esta historia ya no está disponible.",
        )

    limite = _ahora()
    estados = (
        db.query(Historia, Mascota, MascotaPerfil.foto_perfil_url)
        .join(Mascota, Historia.mascota_id == Mascota.id)
        .outerjoin(MascotaPerfil, MascotaPerfil.mascota_id == Mascota.id)
        .filter(
            Historia.eliminada_en.is_(None),
            Historia.vence_en > limite,
            Mascota.eliminada_en.is_(None),
        )
        .order_by(Mascota.id.asc(), Historia.creado_en.asc(), Historia.id.asc())
        .all()
    )

    visibles = [
        (historia, mascota, avatar)
        for historia, mascota, avatar in estados
        if _puede_ver(db, historia, viewer)
    ]

    if not any(mascota.id == autor.id for _, mascota, _ in visibles):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Esta historia ya no está disponible.",
        )

    cuenta = _cuenta(db, [historia.id for historia, _, _ in visibles], viewer)
    grupos: dict[int, dict] = {}

    for historia, mascota, avatar in visibles:
        grupo = grupos.setdefault(
            mascota.id,
            {
                "handle": _handle(mascota),
                "nombre": mascota.nombre,
                "avatar": avatar,
                "propia": viewer == mascota.id,
                "stories": [],
            },
        )
        grupo["stories"].append(_como_historia(historia, mascota, cuenta, viewer))

    ordenados = list(grupos.values())
    inicio = next(
        (indice for indice, grupo in enumerate(ordenados) if grupo["handle"] == _handle(autor)),
        0,
    )

    return {"inicio": inicio, "grupos": ordenados}


def archivo(db: Session, mascota_id: int, viewer: Optional[int]) -> dict:
    """Activas y archivadas de una mascota; las vencidas se leen del destacado."""

    limite = _ahora()
    activas = (
        db.query(Historia, Mascota)
        .join(Mascota, Historia.mascota_id == Mascota.id)
        .filter(
            Historia.mascota_id == mascota_id,
            Historia.eliminada_en.is_(None),
            Historia.vence_en > limite,
        )
        .order_by(Historia.creado_en.desc(), Historia.id.desc())
        .all()
    )

    cuenta = _cuenta(db, [historia.id for historia, _ in activas], viewer)

    guardadas = [
        _como_historia(historia, mascota, cuenta, viewer)
        for historia, mascota in activas
        if _puede_ver(db, historia, viewer)
    ]

    archivadas = (
        db.query(Historia, Mascota)
        .join(Mascota, Historia.mascota_id == Mascota.id)
        .filter(
            Historia.mascota_id == mascota_id,
            Historia.eliminada_en.is_(None),
            Historia.vence_en <= limite,
        )
        .order_by(Historia.vence_en.desc(), Historia.id.desc())
        .limit(60)
        .all()
    )

    cuenta_archivo = _cuenta(db, [historia.id for historia, _ in archivadas], viewer)

    return {
        "activas": guardadas,
        "archivadas": [
            _como_historia(historia, mascota, cuenta_archivo, viewer)
            for historia, mascota in archivadas
        ],
        "diasArchivo": 30,
    }


# ESCRITURA

def crear(
    db: Session,
    mascota_id: int,
    texto: Optional[str],
    audiencia: str,
    permite_respuestas: bool,
) -> Historia:
    limpio = (texto or "").strip() or None

    if limpio and len(limpio) > 500:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="El texto de la historia supera los 500 caracteres.",
        )

    if audiencia not in ("PUBLICO", "SEGUIDORES", "SOLO_YO"):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Esa audiencia no existe.",
        )

    historia = Historia(
        mascota_id=mascota_id,
        texto=limpio,
        audiencia=audiencia,
        permite_respuestas=permite_respuestas,
        creado_en=_ahora(),
        vence_en=_ahora() + timedelta(hours=HORAS_DE_VIDA),
    )
    db.add(historia)
    db.commit()
    db.refresh(historia)

    return historia


def ficha(db: Session, historia: Historia, viewer: Optional[int]) -> dict:
    mascota = db.query(Mascota).filter(Mascota.id == historia.mascota_id).first()
    cuenta = _cuenta(db, [historia.id], viewer)

    return _como_historia(historia, mascota, cuenta, viewer)


def dame_viva(db: Session, historia_id: int) -> Historia:
    historia = db.query(Historia).filter(Historia.id == historia_id).first()

    if not historia or historia.eliminada_en is not None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Esta historia ya no está disponible.",
        )

    return historia


def marcar_vista(db: Session, historia: Historia, viewer: Optional[int]) -> dict:
    if viewer is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Inicia sesión para ver historias.",
        )

    db.execute(
        text("CALL sp_historia_vista(:mascota, :historia)"),
        {"mascota": viewer, "historia": historia.id},
    )
    db.commit()

    total = (
        db.query(func.count())
        .select_from(HistoriaVista)
        .filter(HistoriaVista.historia_id == historia.id)
        .scalar()
    )

    return {"id": historia.id, "vistas": int(total or 0)}


def alternar_me_gusta(db: Session, historia: Historia, viewer: int) -> dict:
    existente = (
        db.query(Me_gusta_historia)
        .filter(
            Me_gusta_historia.historia_id == historia.id,
            Me_gusta_historia.mascota_id == viewer,
        )
        .first()
    )

    if existente:
        db.delete(existente)
        me_gusta = False
    else:
        db.execute(
            text("CALL sp_me_gusta_historia(:mascota, :historia, @nuevo_me_gusta)"),
            {"mascota": viewer, "historia": historia.id},
        )
        me_gusta = True

    db.flush()

    likes = (
        db.query(func.count())
        .select_from(Me_gusta_historia)
        .filter(Me_gusta_historia.historia_id == historia.id)
        .scalar()
    )
    db.commit()

    return {"id": historia.id, "meGusta": me_gusta, "likes": int(likes or 0)}


def borrar(db: Session, historia: Historia, viewer: int) -> dict:
    if historia.mascota_id != viewer:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Sólo la mascota que la publicó puede borrar su historia.",
        )

    historia.eliminada_en = _ahora()
    db.commit()

    return {"eliminada": True, "id": historia.id}


# MEDIOS

async def con_medios(oodb: ClienteOodb, historias: list[dict]) -> bool:
    """Cuelga la imagen o el vídeo de cada historia. Devuelve si hubo degradación."""

    if not historias or not oodb.disponible:
        return False

    resultados = await asyncio.gather(
        *(oodb.contenido("HISTORIA", historia["id"]) for historia in historias),
        return_exceptions=True,
    )

    degradado = False

    for historia, resultado in zip(historias, resultados):
        if isinstance(resultado, Exception):
            if (
                isinstance(resultado, OodbError)
                and resultado.codigo == status.HTTP_404_NOT_FOUND
            ):
                continue
            degradado = True
            continue

        adjuntos = resultado.get("adjuntos") or []

        if adjuntos:
            # La pantalla distingue `image` de `video` por `type`.
            tipo = str(adjuntos[0].get("tipo") or "").lower()
            historia["media"] = {
                "type": "video" if tipo == "video" else "image",
                "url": ruta_publica(adjuntos[0].get("url")),
                "alt": historia.get("texto") or "Historia",
                "duracion": adjuntos[0].get("duracion"),
            }

    return degradado
