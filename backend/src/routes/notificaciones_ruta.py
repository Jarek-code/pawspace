"""Avisos (`docs/api.md` §6): la campana y su contador."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from src.config.database import get_db
from src.middleware.chequea_medio import dame_mascota_ahorita
from src.services import notificacion_servicio

router = APIRouter(prefix="/api/notificaciones", tags=["Notificaciones"])


@router.get("")
def ver_bandeja(
    limite: int = Query(30, ge=1, le=50),
    db: Session = Depends(get_db),
    contexto: dict = Depends(dame_mascota_ahorita),
) -> dict:
    return notificacion_servicio.bandeja(db, contexto["mascota_id"], limite)


@router.post("/leer-todas")
def marcar_todas(
    db: Session = Depends(get_db),
    contexto: dict = Depends(dame_mascota_ahorita),
) -> dict:
    return notificacion_servicio.marcar_todas(db, contexto["mascota_id"])


@router.post("/{notificacion_id}/leer")
def marcar_leida(
    notificacion_id: int,
    db: Session = Depends(get_db),
    contexto: dict = Depends(dame_mascota_ahorita),
) -> dict:
    return notificacion_servicio.marcar_leida(
        db, notificacion_id, contexto["mascota_id"]
    )
