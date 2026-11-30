"""Mensajería directa (`docs/api.md` §7) con caché y avisos en vivo.

Las ocho rutas del contrato más `GET /eventos`, que es el canal SSE con el que
la bandeja y el hilo se enteran de un mensaje nuevo sin recargar.
"""

import asyncio
import json
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from src.config.config import COOKIE_EVENTOS
from src.config.database import get_db
from src.middleware.chequea_medio import dame_mascota_ahorita
from src.models.scheme_mensaje import MensajeNuevo
from src.models.scheme_perfil import ReportarPerfil as ReporteConversacion
from src.routes.adjuntos import cliente_oodb
from src.services import mensaje_servicio
from src.services.cache import CACHE
from src.services.oodb import ClienteOodb

router = APIRouter(prefix="/api/mensajes", tags=["Mensajes"])

SEGUNDOS_LATIDO = 20


def _limpia(handle: str) -> str:
    return (handle or "").strip().lstrip("@")


def mascota_del_evento(
    request: Request,
    db: Session = Depends(get_db),
) -> dict:
    """Identifica la mascota del flujo SSE.

    `EventSource` no permite cabeceras, pero tampoco hace falta: el login deja
    una cookie HttpOnly que el navegador envía sola y que sólo vale para esta
    ruta. Antes el token viajaba en la URL y quedaba escrito en los registros
    del proxy, en el historial y en las cabeceras `Referer`.
    """

    token = request.cookies.get(COOKIE_EVENTOS)

    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token invalido o expirado",
        )

    return dame_mascota_ahorita(token=token, db=db)


@router.get("/eventos")
async def eventos(
    request: Request,
    contexto: dict = Depends(mascota_del_evento),
) -> StreamingResponse:
    """Canal de avisos de la mascota activa.

    Manda un latido cada 20 s para que el proxy no cierre la conexión, y avisa de
    `mensaje.nuevo` y `conversacion.actualizada`. El aviso lleva identificadores,
    nunca el texto: el cliente pide el hilo y ahí lo recibe.
    """

    mascota_id = contexto["mascota_id"]

    async def flujo():
        yield "retry: 3000\n\n"

        if not CACHE.disponible:
            yield "event: sin-cache\ndata: {}\n\n"
            return

        suscripcion = CACHE.escuchar()

        try:
            while True:
                if await request.is_disconnected():
                    break

                try:
                    aviso = await asyncio.wait_for(
                        suscripcion.__anext__(), timeout=SEGUNDOS_LATIDO
                    )
                except asyncio.TimeoutError:
                    yield ": latido\n\n"
                    continue
                except StopAsyncIteration:
                    break

                if mascota_id not in (aviso.get("para"), aviso.get("de")):
                    continue

                yield (
                    f"event: {aviso.get('tipo', 'aviso')}\n"
                    f"data: {json.dumps(aviso, default=str)}\n\n"
                )
        finally:
            try:
                await suscripcion.aclose()
            except Exception:  # noqa: BLE001
                pass

    return StreamingResponse(
        flujo(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache, no-transform",
            "Connection": "keep-alive",
            # nginx no debe bufferizar el flujo.
            "X-Accel-Buffering": "no",
        },
    )


@router.get("")
async def ver_bandeja(
    db: Session = Depends(get_db),
    contexto: dict = Depends(dame_mascota_ahorita),
    oodb: ClienteOodb = Depends(cliente_oodb),
) -> dict:
    """Conversaciones, solicitudes y totales. Cacheado por mascota."""

    return await mensaje_servicio.bandeja(db, contexto["mascota_id"], CACHE, oodb)


@router.get("/{handle}")
async def ver_hilo(
    handle: str,
    db: Session = Depends(get_db),
    contexto: dict = Depends(dame_mascota_ahorita),
    oodb: ClienteOodb = Depends(cliente_oodb),
) -> dict:
    """El hilo completo; abrirlo marca leído."""

    return await mensaje_servicio.hilo(
        db, contexto["mascota_id"], _limpia(handle), CACHE, oodb
    )


@router.post("/{handle}", status_code=status.HTTP_201_CREATED)
async def enviar(
    handle: str,
    datos: MensajeNuevo,
    db: Session = Depends(get_db),
    contexto: dict = Depends(dame_mascota_ahorita),
    oodb: ClienteOodb = Depends(cliente_oodb),
) -> dict:
    """Manda el mensaje, ancla sus archivos y avisa a la otra mascota."""

    return await mensaje_servicio.enviar(
        db=db,
        mascota_id=contexto["mascota_id"],
        handle=_limpia(handle),
        texto=datos.texto,
        adjuntos=datos.adjuntos,
        clave_cliente=datos.clave_cliente,
        cache=CACHE,
        oodb=oodb,
    )


@router.delete("/{mensaje_id}")
async def borrar(
    mensaje_id: int,
    db: Session = Depends(get_db),
    contexto: dict = Depends(dame_mascota_ahorita),
    oodb: ClienteOodb = Depends(cliente_oodb),
) -> dict:
    """Borra un mensaje propio. Los ajenos devuelven 403."""

    return await mensaje_servicio.borrar_mensaje(
        db=db,
        mascota_id=contexto["mascota_id"],
        mensaje_id=mensaje_id,
        cache=CACHE,
        oodb=oodb,
    )


@router.post("/solicitudes/{handle}/aceptar")
async def aceptar(
    handle: str,
    db: Session = Depends(get_db),
    contexto: dict = Depends(dame_mascota_ahorita),
) -> dict:
    return await mensaje_servicio.aceptar_solicitud(
        db, contexto["mascota_id"], _limpia(handle), CACHE
    )


@router.post("/solicitudes/{handle}/ignorar")
async def ignorar(
    handle: str,
    db: Session = Depends(get_db),
    contexto: dict = Depends(dame_mascota_ahorita),
) -> dict:
    return await mensaje_servicio.ignorar_solicitud(
        db, contexto["mascota_id"], _limpia(handle), CACHE
    )


@router.post("/{handle}/silenciar")
async def silenciar(
    handle: str,
    db: Session = Depends(get_db),
    contexto: dict = Depends(dame_mascota_ahorita),
) -> dict:
    return await mensaje_servicio.alternar_silencio(
        db, contexto["mascota_id"], _limpia(handle), CACHE
    )


@router.post("/{handle}/bloquear")
async def bloquear(
    handle: str,
    db: Session = Depends(get_db),
    contexto: dict = Depends(dame_mascota_ahorita),
) -> dict:
    """Interruptor de bloqueo desde la conversación."""

    return await mensaje_servicio.alternar_bloqueo(
        db, contexto, _limpia(handle), CACHE
    )


@router.post("/{handle}/reportar", status_code=status.HTTP_201_CREATED)
async def reportar(
    handle: str,
    datos: ReporteConversacion,
    db: Session = Depends(get_db),
    contexto: dict = Depends(dame_mascota_ahorita),
) -> dict:
    """Reporta la conversación; queda en `REPORTE` para el panel."""

    return await mensaje_servicio.reportar(
        db=db,
        mascota_id=contexto["mascota_id"],
        handle=_limpia(handle),
        categoria=datos.categoria,
        detalle=datos.detalle,
    )
