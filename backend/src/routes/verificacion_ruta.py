"""Verificación de correo (`docs/api.md` §8bis). Rutas sin sesión: la cuenta
todavía no la tiene hasta que confirma el enlace."""

from typing import Optional

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session

from src.config.database import get_db, get_logs
from src.models.scheme_verificacion import CambiarCorreo, ReenviarVerificacion
from src.services import verificacion_servicio

router = APIRouter(prefix="/api/verificacion", tags=["Verificacion"])


@router.post("/reenviar")
def reenviar(
    datos: ReenviarVerificacion,
    db: Session = Depends(get_db),
) -> dict:
    """Manda un enlace nuevo. La respuesta no dice si el correo existe."""

    return verificacion_servicio.solicitar(db=db, correo=datos.email)


@router.post("/cambiar-correo")
def cambiar_correo(
    datos: CambiarCorreo,
    db: Session = Depends(get_db),
) -> dict:
    """Corrige el correo de una cuenta sin verificar y manda el enlace al nuevo."""

    return verificacion_servicio.cambiar_correo(
        db=db, correo_actual=datos.email_actual, correo_nuevo=datos.email_nuevo
    )


@router.get("/confirmar")
async def confirmar(
    request: Request,
    token: str = Query(..., min_length=8, max_length=200),
    db: Session = Depends(get_db),
    logs=Depends(get_logs),
) -> dict:
    """Confirma la cuenta y devuelve la sesión que el registro no abrió."""

    origen = None

    try:
        origen = logs.origen(request)
    except Exception:
        origen = None

    return await verificacion_servicio.confirmar(
        db=db, token=token, logs=logs, origen=origen
    )
