"""Mensajería directa: bandeja, hilo, solicitudes y adjuntos.

La conversación es de dos mascotas: `CONVERSACION_ESTADO` dice si sigue siendo
una solicitud, y cada participante guarda su puntero de lectura, su silencio y su
nota en `CONVERSACION_PARTICIPANTE`.

Dos decisiones que se ven en el código:

* **Caché con Redis** (`cache.py`): la bandeja y el hilo se leen de memoria y se
  invalidan al escribir. La fuente de verdad sigue siendo MariaDB.
* **Avisos en vivo**: al escribir se publica un aviso con los identificadores de
  los participantes; las sesiones conectadas por SSE lo reciben y piden lo que
  les falta. El aviso no lleva el texto del mensaje.

Los adjuntos viven en la OODB anclados como `MENSAJE`, después de guardar la
fila (el ancla es `(tabla, id)`).
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta
from typing import Optional

from fastapi import HTTPException, status
from sqlalchemy import func, or_, text
from sqlalchemy.orm import Session

from src.models.CONVERSACION import Conversacion, ConversacionParticipante, Mensaje
from src.models.MASCOTA import Mascota, MascotaPerfil, MascotaPreferencias
from src.models.SEGUIMIENTO import Bloqueo, Seguimiento
from src.services import cache as cache_mod
from src.services import feed_servicio
from src.services.cache import Cache
from src.services.oodb import ClienteOodb, OodbError, ruta_publica


def _ahora() -> datetime:
    return datetime.now()


def _handle(mascota: Mascota) -> str:
    return f"@{mascota.nombre_usuario}"


def _reloj(fecha: Optional[datetime]) -> str:
    if fecha is None:
        return ""

    segundos = int((_ahora() - fecha).total_seconds())

    if segundos < 60:
        return "ahora"

    if segundos < 3600:
        return f"hace {segundos // 60} min"

    if segundos < 86400:
        return fecha.strftime("%H:%M")

    if segundos < 172800:
        return "ayer"

    return fecha.strftime("%d/%m")


def _dia(fecha: Optional[datetime]) -> str:
    if fecha is None:
        return ""

    hoy = _ahora().date()

    if fecha.date() == hoy:
        return "Hoy"

    if fecha.date() == hoy - timedelta(days=1):
        return "Ayer"

    return fecha.strftime("%d/%m/%Y")


def dame_mascota(db: Session, handle: str) -> Mascota:
    limpio = (handle or "").strip().lstrip("@").lower()

    mascota = (
        db.query(Mascota)
        .filter(
            func.lower(Mascota.nombre_usuario) == limpio,
            Mascota.eliminada_en.is_(None),
        )
        .first()
    )

    if not mascota:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No encontramos esa mascota.",
        )

    return mascota


def _bloqueo_entre(db: Session, a: int, b: int) -> bool:
    return bool(
        db.query(Bloqueo.bloqueador_id)
        .filter(
            or_(
                (Bloqueo.bloqueador_id == a) & (Bloqueo.bloqueado_id == b),
                (Bloqueo.bloqueador_id == b) & (Bloqueo.bloqueado_id == a),
            )
        )
        .first()
    )


def _preferencias(db: Session, mascota_id: int) -> Optional[MascotaPreferencias]:
    return (
        db.query(MascotaPreferencias)
        .filter(MascotaPreferencias.mascota_id == mascota_id)
        .first()
    )


def _participantes(db: Session, conversacion_id: int) -> list[ConversacionParticipante]:
    return (
        db.query(ConversacionParticipante)
        .filter(ConversacionParticipante.conversacion_id == conversacion_id)
        .all()
    )


def dame_conversacion(db: Session, mascota_id: int, otro_id: int) -> Optional[Conversacion]:
    """La conversación entre dos mascotas, si existe."""

    return (
        db.query(Conversacion)
        .join(
            ConversacionParticipante,
            ConversacionParticipante.conversacion_id == Conversacion.id,
        )
        .filter(ConversacionParticipante.mascota_id == mascota_id)
        .filter(
            Conversacion.id.in_(
                db.query(ConversacionParticipante.conversacion_id).filter(
                    ConversacionParticipante.mascota_id == otro_id
                )
            )
        )
        .first()
    )


def _ficha_mascota(db: Session, mascota: Mascota) -> dict:
    """La otra mascota con lo que pinta la conversación (especie y raza)."""

    from src.models.MASCOTA import Especie, Raza

    fila = (
        db.query(MascotaPerfil.foto_perfil_url, Especie.nombre, Raza.nombre)
        .select_from(Mascota)
        .outerjoin(MascotaPerfil, MascotaPerfil.mascota_id == Mascota.id)
        .outerjoin(Especie, Especie.id == Mascota.especie_id)
        .outerjoin(Raza, Raza.id == Mascota.raza_id)
        .filter(Mascota.id == mascota.id)
        .first()
    )

    avatar, especie, raza = fila if fila else (None, None, None)

    return {
        "id": mascota.id,
        "nombre": mascota.nombre,
        "handle": _handle(mascota),
        "especie": especie,
        "raza": raza,
        "avatar": avatar,
    }


def _no_leidos(db: Session, conversacion_id: int, mascota_id: int) -> int:
    participante = (
        db.query(ConversacionParticipante)
        .filter(
            ConversacionParticipante.conversacion_id == conversacion_id,
            ConversacionParticipante.mascota_id == mascota_id,
        )
        .first()
    )

    consulta = db.query(func.count()).select_from(Mensaje).filter(
        Mensaje.conversacion_id == conversacion_id,
        Mensaje.eliminado_en.is_(None),
        Mensaje.remitente_id != mascota_id,
    )

    if participante and participante.leido_hasta_mensaje_id:
        consulta = consulta.filter(Mensaje.id > participante.leido_hasta_mensaje_id)

    return int(consulta.scalar() or 0)


def _como_mensaje(mensaje: Mensaje, viewer: int) -> dict:
    return {
        "id": mensaje.id,
        "propia": mensaje.remitente_id == viewer,
        "texto": mensaje.texto or "",
        "hora": mensaje.creado_en.strftime("%H:%M") if mensaje.creado_en else "",
        "fecha": _dia(mensaje.creado_en),
        "creadoEn": mensaje.creado_en.isoformat() if mensaje.creado_en else None,
        "estado": "enviado",
        "adjunto": None,
    }


def _adjunto_desde(adjuntos: list[dict]) -> Optional[dict]:
    if not adjuntos:
        return None

    primero = adjuntos[0]

    return {
        "tipo": "image" if str(primero.get("tipo", "")).upper() == "IMAGEN" else "video",
        "url": ruta_publica(primero.get("url")),
        "nombre": "Foto" if str(primero.get("tipo", "")).upper() == "IMAGEN" else "Vídeo",
        "duracion": primero.get("duracion"),
    }


async def con_adjuntos(oodb: ClienteOodb, mensajes: list[dict]) -> bool:
    """Cuelga el adjunto de cada mensaje del hilo. Devuelve si hubo degradación.

    El archivo no vive en MariaDB: se ancló a `MENSAJE` en la OODB al enviar.
    Sin esta lectura el hilo pintaba la foto recién enviada y la perdía al
    recargar, porque la fila sólo guarda el texto.

    La OODB responde 404 cuando el mensaje no lleva nada anclado, y eso no es un
    error: la mayoría de los mensajes son sólo texto.
    """

    if not mensajes:
        return False

    if not oodb.disponible:
        return True

    resultados = await asyncio.gather(
        *(oodb.adjuntos("MENSAJE", mensaje["id"]) for mensaje in mensajes),
        return_exceptions=True,
    )

    degradado = False

    for mensaje, resultado in zip(mensajes, resultados):
        if isinstance(resultado, Exception):
            if isinstance(resultado, OodbError) and resultado.codigo == status.HTTP_404_NOT_FOUND:
                continue
            degradado = True
            continue

        mensaje["adjunto"] = _adjunto_desde(resultado)

    return degradado


# LECTURA

async def bandeja(db: Session, mascota_id: int, cache: Cache, oodb: ClienteOodb) -> dict:
    """Conversaciones, solicitudes y totales de la mascota activa."""

    clave = cache_mod.clave_bandeja(mascota_id)
    guardado = await cache.leer(clave)

    if guardado is not None:
        return guardado

    participaciones = (
        db.query(ConversacionParticipante, Conversacion)
        .join(Conversacion, Conversacion.id == ConversacionParticipante.conversacion_id)
        .filter(ConversacionParticipante.mascota_id == mascota_id)
        .order_by(
            # MariaDB no tiene NULLS LAST: se ordena por la fecha efectiva.
            func.coalesce(
                Conversacion.ultimo_mensaje_en, Conversacion.creado_en
            ).desc(),
            Conversacion.id.desc(),
        )
        .all()
    )

    conversaciones, solicitudes = [], []
    # Último mensaje de cada conversación, para poder decir «te compartió una
    # foto» cuando el mensaje no lleva texto.
    ultimos: dict[int, dict] = {}

    for participante, conversacion in participaciones:
        otro_id = next(
            (
                fila.mascota_id
                for fila in _participantes(db, conversacion.id)
                if fila.mascota_id != mascota_id
            ),
            None,
        )

        if otro_id is None:
            continue

        otro = (
            db.query(Mascota, MascotaPerfil.foto_perfil_url, Mascota.es_privada)
            .outerjoin(MascotaPerfil, MascotaPerfil.mascota_id == Mascota.id)
            .filter(Mascota.id == otro_id)
            .first()
        )

        if not otro or otro[0].eliminada_en is not None:
            continue

        mascota, avatar, _ = otro
        ultimo = (
            db.query(Mensaje)
            .filter(
                Mensaje.conversacion_id == conversacion.id,
                Mensaje.eliminado_en.is_(None),
            )
            .order_by(Mensaje.id.desc())
            .first()
        )

        item = {
            "id": conversacion.id,
            "mascota": {
                **_ficha_mascota(db, mascota),
                "avatar": avatar,
            },
            "enLinea": False,
            "ultimoMensaje": (ultimo.texto if ultimo else "") or "",
            "tiempo": _reloj(ultimo.creado_en if ultimo else conversacion.creado_en),
            "noLeidos": _no_leidos(db, conversacion.id, mascota_id),
            "silenciada": bool(participante.silenciada_en),
            "bloqueada": _bloqueo_entre(db, mascota_id, otro_id),
            "archivos": [],
        }

        if conversacion.estado == "SOLICITUD" and conversacion.solicitante_id != mascota_id:
            solicitudes.append(item)
        else:
            conversaciones.append(item)

        if ultimo is not None:
            ultimos[conversacion.id] = {"id": ultimo.id, "item": item}

    # La bandeja dice qué llegó al final aunque el último mensaje fuera una foto
    # sin texto; sin esto la conversación aparecía con el renglón en blanco.
    if ultimos:
        fichas = [{"id": fila["id"], "adjunto": None} for fila in ultimos.values()]
        await con_adjuntos(oodb, fichas)
        por_mensaje = {ficha["id"]: ficha["adjunto"] for ficha in fichas}

        for fila in ultimos.values():
            adjunto = por_mensaje.get(fila["id"])
            item = fila["item"]

            if adjunto and not item["ultimoMensaje"]:
                item["ultimoMensaje"] = (
                    "Te compartió una foto"
                    if adjunto["tipo"] == "image"
                    else "Te compartió un vídeo"
                )

            if adjunto:
                item["archivos"] = [
                    {
                        "id": f"a{fila['id']}",
                        "tipo": adjunto["tipo"],
                        "nombre": adjunto["nombre"],
                        "fecha": item["tiempo"],
                    }
                ]

    bloqueados = {
        fila[0]
        for fila in db.query(Bloqueo.bloqueado_id)
        .filter(Bloqueo.bloqueador_id == mascota_id)
        .all()
    }
    conversaciones = [item for item in conversaciones if item["mascota"]["id"] not in bloqueados]

    # A quién sigue la mascota activa: es la lista con la que se empieza una
    # conversación sin tener que buscarla en el directorio.
    seguidos = [
        _ficha_mascota(db, mascota)
        for mascota in (
            db.query(Mascota)
            .join(Seguimiento, Seguimiento.seguido_id == Mascota.id)
            .filter(
                Seguimiento.seguidor_id == mascota_id,
                Seguimiento.estado == "ACEPTADO",
                Mascota.eliminada_en.is_(None),
            )
            .order_by(Mascota.nombre.asc())
            .limit(50)
            .all()
        )
    ]

    datos = {
        "conversaciones": conversaciones,
        "solicitudes": solicitudes,
        "seguidos": seguidos,
        "totales": {
            "conversaciones": len(conversaciones),
            "sinLeer": sum(item["noLeidos"] for item in conversaciones),
            "solicitudes": len(solicitudes),
        },
        # Es la lista de «Nuevo mensaje» y del riel: las mismas mascotas
        # sugeridas del feed, con su ficha.
        "sugerencias": feed_servicio.sugerencias(db, mascota_id, limite=6)["sugerencias"],
    }

    await cache.guardar(clave, datos, cache_mod.VIDA_BANDEJA)

    return datos


async def hilo(
    db: Session, mascota_id: int, handle: str, cache: Cache, oodb: ClienteOodb
) -> dict:
    """Los mensajes con una mascota; abrir el hilo lo marca leído."""

    otro = dame_mascota(db, handle)

    if otro.id == mascota_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No puedes abrir una conversación contigo misma.",
        )

    conversacion = dame_conversacion(db, mascota_id, otro.id)

    if not conversacion:
        solicitud = _solicitud_pendiente(db, mascota_id, otro.id)

        if solicitud:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Acepta la solicitud antes de abrir la conversación.",
            )

        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No encontramos esta conversación.",
        )

    # La solicitud se acepta desde la bandeja: hasta entonces el hilo no se abre
    # a quien la recibe.
    if conversacion.estado == "SOLICITUD" and conversacion.solicitante_id != mascota_id:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Acepta la solicitud antes de abrir la conversación.",
        )

    clave = cache_mod.clave_hilo(mascota_id, otro.id)
    guardado = await cache.leer(clave)

    if guardado is not None:
        _marcar_leido(db, conversacion.id, mascota_id)
        return guardado

    filas = (
        db.query(Mensaje)
        .filter(
            Mensaje.conversacion_id == conversacion.id,
            Mensaje.eliminado_en.is_(None),
        )
        .order_by(Mensaje.creado_en.asc(), Mensaje.id.asc())
        .limit(200)
        .all()
    )

    participante = (
        db.query(ConversacionParticipante)
        .filter(
            ConversacionParticipante.conversacion_id == conversacion.id,
            ConversacionParticipante.mascota_id == mascota_id,
        )
        .first()
    )

    ultimo = filas[-1] if filas else None

    datos = {
        "conversacion": {
            "id": conversacion.id,
            "estado": conversacion.estado,
            "mascota": _ficha_mascota(db, otro),
            "enLinea": False,
            "ultimoMensaje": (ultimo.texto if ultimo else "") or "",
            "tiempo": _reloj(ultimo.creado_en if ultimo else conversacion.creado_en),
            "noLeidos": 0,
            "silenciada": bool(participante and participante.silenciada_en),
            "bloqueada": _bloqueo_entre(db, mascota_id, otro.id),
            "archivos": [],
            "nota": participante.nota if participante else None,
        },
        "mensajes": [_como_mensaje(fila, mascota_id) for fila in filas],
    }

    # Las fotos no están en la fila: se leen de la OODB, donde quedaron ancladas
    # al enviar. Si el servicio no responde, el hilo se lee igual, sin adjuntos.
    degradado = await con_adjuntos(oodb, datos["mensajes"])

    if degradado:
        datos["aviso"] = "No pudimos leer los archivos adjuntos del hilo."

    await cache.guardar(clave, datos, cache_mod.VIDA_HILO)
    _marcar_leido(db, conversacion.id, mascota_id)

    return datos


def _solicitud_pendiente(db: Session, mascota_id: int, otro_id: int) -> Optional[Conversacion]:
    return (
        db.query(Conversacion)
        .filter(
            Conversacion.estado == "SOLICITUD",
            Conversacion.solicitante_id == otro_id,
        )
        .filter(
            Conversacion.id.in_(
                db.query(ConversacionParticipante.conversacion_id).filter(
                    ConversacionParticipante.mascota_id == mascota_id
                )
            )
        )
        .first()
    )


def _marcar_leido(db: Session, conversacion_id: int, mascota_id: int) -> None:
    """Mueve el puntero y anota cada mensaje leído con su procedimiento."""

    ultimo = (
        db.query(func.max(Mensaje.id))
        .filter(
            Mensaje.conversacion_id == conversacion_id,
            Mensaje.remitente_id != mascota_id,
        )
        .scalar()
    )

    if not ultimo:
        return

    participante = (
        db.query(ConversacionParticipante)
        .filter(
            ConversacionParticipante.conversacion_id == conversacion_id,
            ConversacionParticipante.mascota_id == mascota_id,
        )
        .first()
    )

    if participante and participante.leido_hasta_mensaje_id == ultimo:
        return

    pendientes = (
        db.query(Mensaje.id)
        .filter(
            Mensaje.conversacion_id == conversacion_id,
            Mensaje.remitente_id != mascota_id,
            Mensaje.id > (participante.leido_hasta_mensaje_id if participante and participante.leido_hasta_mensaje_id else 0),
        )
        .all()
    )

    for (mensaje_id,) in pendientes:
        db.execute(
            text("CALL sp_mensaje_lectura(:mascota, :mensaje)"),
            {"mascota": mascota_id, "mensaje": mensaje_id},
        )

    if participante:
        participante.leido_hasta_mensaje_id = ultimo
        participante.leido_en = _ahora()

    db.commit()


# ESCRITURA

async def enviar(
    db: Session,
    mascota_id: int,
    handle: str,
    texto: Optional[str],
    adjuntos: list,
    clave_cliente: Optional[str],
    cache: Cache,
    oodb: ClienteOodb,
) -> dict:
    """Guarda el mensaje, ancla sus adjuntos y avisa a la otra mascota."""

    otro = dame_mascota(db, handle)

    if otro.id == mascota_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No puedes escribirte a ti misma.",
        )

    if _bloqueo_entre(db, mascota_id, otro.id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No es posible escribir debido a un bloqueo entre perfiles.",
        )

    limpio = (texto or "").strip() or None

    if not limpio and not adjuntos:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Escribe algo o adjunta un archivo.",
        )

    if limpio and len(limpio) > 2000:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="El mensaje supera los 2000 caracteres.",
        )

    conversacion = dame_conversacion(db, mascota_id, otro.id)
    creada = False

    if conversacion is None:
        preferencias = _preferencias(db, otro.id)
        permite = bool(preferencias and preferencias.permitir_mensajes_desconocidos)
        nos_siguen = (
            db.query(Seguimiento.seguidor_id)
            .filter(
                Seguimiento.seguidor_id == otro.id,
                Seguimiento.seguido_id == mascota_id,
                Seguimiento.estado == "ACEPTADO",
            )
            .first()
        )

        conversacion = Conversacion(
            solicitante_id=mascota_id,
            estado="ACTIVA" if (permite or nos_siguen) else "SOLICITUD",
            ultimo_mensaje_en=_ahora(),
        )
        db.add(conversacion)
        db.flush()
        creada = True

        for participante_id in (mascota_id, otro.id):
            db.add(
                ConversacionParticipante(
                    conversacion_id=conversacion.id,
                    mascota_id=participante_id,
                )
            )
            db.flush()

    if clave_cliente:
        repetido = (
            db.query(Mensaje)
            .filter(
                Mensaje.conversacion_id == conversacion.id,
                Mensaje.remitente_id == mascota_id,
                Mensaje.clave_cliente == clave_cliente,
            )
            .first()
        )

        if repetido:
            return {
                "mensaje": _como_mensaje(repetido, mascota_id),
                "conversacion": {"id": conversacion.id},
                "repetido": True,
            }

    mensaje = Mensaje(
        conversacion_id=conversacion.id,
        remitente_id=mascota_id,
        texto=limpio or "",
        clave_cliente=clave_cliente,
        creado_en=_ahora(),
    )
    db.add(mensaje)
    conversacion.ultimo_mensaje_en = mensaje.creado_en
    db.flush()

    participante = (
        db.query(ConversacionParticipante)
        .filter(
            ConversacionParticipante.conversacion_id == conversacion.id,
            ConversacionParticipante.mascota_id == mascota_id,
        )
        .first()
    )

    if participante:
        participante.leido_hasta_mensaje_id = mensaje.id
        participante.leido_en = mensaje.creado_en

    db.commit()
    db.refresh(mensaje)

    aviso = None

    if adjuntos:
        try:
            await oodb.anclar("MENSAJE", mensaje.id, limpio)

            for adjunto in adjuntos:
                await oodb.adjuntar(
                    "MENSAJE",
                    mensaje.id,
                    adjunto.tipo,
                    adjunto.url,
                    adjunto.posicion,
                    adjunto.duracion,
                )
        except OodbError as error:
            aviso = f"El mensaje se envió, pero el archivo no: {error}"

    tarjeta = _como_mensaje(mensaje, mascota_id)

    if adjuntos and aviso is None:
        tarjeta["adjunto"] = {
            "tipo": "image" if adjuntos[0].tipo == "IMAGEN" else "video",
            "url": adjuntos[0].url,
            "nombre": "Foto" if adjuntos[0].tipo == "IMAGEN" else "Vídeo",
        }

    await cache.olvidar(
        cache_mod.clave_bandeja(mascota_id),
        cache_mod.clave_bandeja(otro.id),
        cache_mod.clave_hilo(mascota_id, otro.id),
        cache_mod.clave_hilo(otro.id, mascota_id),
    )
    await cache.publicar(
        {
            "tipo": "mensaje.nuevo",
            "conversacion": conversacion.id,
            "de": mascota_id,
            "para": otro.id,
            "mensaje": mensaje.id,
            "creada": creada,
            "solicitud": conversacion.estado == "SOLICITUD",
        }
    )

    return {
        "mensaje": tarjeta,
        "conversacion": {"id": conversacion.id, "estado": conversacion.estado},
        "repetido": False,
        "aviso": aviso,
    }


async def aceptar_solicitud(
    db: Session, mascota_id: int, handle: str, cache: Cache
) -> dict:
    otro = dame_mascota(db, handle)
    conversacion = _solicitud_pendiente(db, mascota_id, otro.id)

    if not conversacion:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No hay una solicitud de esa mascota.",
        )

    conversacion.estado = "ACTIVA"
    db.commit()

    await cache.olvidar(
        cache_mod.clave_bandeja(mascota_id),
        cache_mod.clave_bandeja(otro.id),
        cache_mod.clave_hilo(mascota_id, otro.id),
        cache_mod.clave_hilo(otro.id, mascota_id),
    )
    await cache.publicar(
        {
            "tipo": "conversacion.actualizada",
            "conversacion": conversacion.id,
            "de": mascota_id,
            "para": otro.id,
        }
    )

    return {"handle": _handle(otro), "conversacion": {"id": conversacion.id, "estado": "ACTIVA"}}


async def ignorar_solicitud(
    db: Session, mascota_id: int, handle: str, cache: Cache
) -> dict:
    otro = dame_mascota(db, handle)
    conversacion = _solicitud_pendiente(db, mascota_id, otro.id)

    if not conversacion:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No hay una solicitud de esa mascota.",
        )

    conversacion.estado = "IGNORADA"
    db.commit()

    await cache.olvidar(
        cache_mod.clave_bandeja(mascota_id),
        cache_mod.clave_bandeja(otro.id),
    )
    await cache.publicar(
        {
            "tipo": "conversacion.actualizada",
            "conversacion": conversacion.id,
            "de": mascota_id,
            "para": otro.id,
        }
    )

    return {"handle": _handle(otro), "ignorada": True}


async def alternar_silencio(
    db: Session, mascota_id: int, handle: str, cache: Cache
) -> dict:
    otro = dame_mascota(db, handle)
    conversacion = dame_conversacion(db, mascota_id, otro.id)

    if not conversacion:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No encontramos esta conversación.",
        )

    participante = (
        db.query(ConversacionParticipante)
        .filter(
            ConversacionParticipante.conversacion_id == conversacion.id,
            ConversacionParticipante.mascota_id == mascota_id,
        )
        .first()
    )

    participante.silenciada_en = None if participante.silenciada_en else _ahora()
    db.commit()

    await cache.olvidar(
        cache_mod.clave_bandeja(mascota_id),
        cache_mod.clave_hilo(mascota_id, otro.id),
    )

    return {
        "handle": _handle(otro),
        "silenciada": bool(participante.silenciada_en),
    }


async def alternar_bloqueo(
    db: Session, contexto: dict, handle: str, cache: Cache
) -> dict:
    """Bloquea o desbloquea a la otra mascota desde la conversación.

    Se apoya en el servicio de seguimiento: bloquear corta el seguimiento y el
    envío, y desbloquear no devuelve lo que ya estaba cortado.
    """

    from src.controllers.seguimiento_controlador import Seguimiento_Controlador

    otro = dame_mascota(db, handle)
    bloqueado = _bloqueo_entre(db, contexto["mascota_id"], otro.id)

    if bloqueado:
        Seguimiento_Controlador.desbloquear_mascota(
            mascota_id=otro.id, contexto=contexto, db=db
        )
    else:
        Seguimiento_Controlador.bloquear_mascota(
            mascota_id=otro.id, contexto=contexto, db=db
        )

    await cache.olvidar(
        cache_mod.clave_bandeja(contexto["mascota_id"]),
        cache_mod.clave_bandeja(otro.id),
        cache_mod.clave_hilo(contexto["mascota_id"], otro.id),
        cache_mod.clave_hilo(otro.id, contexto["mascota_id"]),
    )
    await cache.publicar(
        {
            "tipo": "conversacion.actualizada",
            "de": contexto["mascota_id"],
            "para": otro.id,
        }
    )

    return {"handle": _handle(otro), "bloqueada": not bloqueado}


async def borrar_mensaje(
    db: Session,
    mascota_id: int,
    mensaje_id: int,
    cache: Cache,
    oodb: Optional[ClienteOodb] = None,
) -> dict:
    """Borra el mensaje propio: sólo quien lo escribió, y sin rastro en el hilo.

    Es un borrado lógico (`eliminado_en`): las lecturas ya filtran por esa
    columna, así que desaparece del hilo de las dos mascotas. El adjunto se
    desancla de la OODB para que no quede huérfano.
    """

    mensaje = db.query(Mensaje).filter(Mensaje.id == mensaje_id).first()

    if not mensaje or mensaje.eliminado_en is not None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No encontramos ese mensaje.",
        )

    if mensaje.remitente_id != mascota_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Sólo puedes borrar tus propios mensajes.",
        )

    participantes = _participantes(db, mensaje.conversacion_id)
    otro_id = next(
        (fila.mascota_id for fila in participantes if fila.mascota_id != mascota_id),
        None,
    )

    mensaje.eliminado_en = _ahora()
    db.commit()

    if oodb is not None and oodb.disponible:
        try:
            await oodb.borrar("MENSAJE", mensaje.id)
        except OodbError:
            # El mensaje ya no se ve; el archivo huérfano lo limpia la revisión
            # periódica de la OODB.
            pass

    await cache.olvidar(
        cache_mod.clave_bandeja(mascota_id),
        *(
            [
                cache_mod.clave_bandeja(otro_id),
                cache_mod.clave_hilo(mascota_id, otro_id),
                cache_mod.clave_hilo(otro_id, mascota_id),
            ]
            if otro_id
            else []
        ),
    )

    if otro_id:
        await cache.publicar(
            {
                "tipo": "conversacion.actualizada",
                "conversacion": mensaje.conversacion_id,
                "de": mascota_id,
                "para": otro_id,
            }
        )

    return {"id": mensaje.id, "eliminado": True}


async def reportar(
    db: Session,
    mascota_id: int,
    handle: str,
    categoria: str,
    detalle: Optional[str],
) -> dict:
    """Reporta a la otra mascota; el reporte entra en `REPORTE` como cualquier otro."""

    from src.services import perfil_servicio

    otro = dame_mascota(db, handle)

    return perfil_servicio.reportar(
        db=db,
        mascota=otro,
        reportante_id=mascota_id,
        categoria=categoria,
        detalle=detalle,
    )
