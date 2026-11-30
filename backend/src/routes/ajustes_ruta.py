"""Ajustes de la cuenta (`docs/api.md` §8).

El bloque completo de la pantalla se arma con lo que ya existe: la cuenta, el
satélite del tutor, las sesiones de `Sesion_Servicio`, las preferencias de la
mascota activa y los bloqueos. Sólo la edición de la cuenta necesita escritura.
"""

from typing import Optional

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from src.config.database import get_db
from src.middleware.chequea_medio import dame_mascota_ahorita, dame_usuario_ahorita
from src.models.USUARIO import Usuario
from src.models.scheme_ajustes import CuentaActualizar
from src.services import ajustes_servicio

router = APIRouter(prefix="/api/ajustes", tags=["Ajustes"])


def _cuenta_del_token(db: Session, usuario_id: int) -> Usuario:
    usuario = db.query(Usuario).filter(Usuario.id == usuario_id).first()

    return usuario


@router.get("")
def ver_ajustes(
    request: Request,
    db: Session = Depends(get_db),
    usuario_id: int = Depends(dame_usuario_ahorita),
    contexto: dict = Depends(dame_mascota_ahorita),
) -> dict:
    """Cuenta, sesiones, privacidad, filtros, reportes y bloqueos de una vez."""

    usuario = _cuenta_del_token(db, usuario_id)

    return ajustes_servicio.todos(
        db=db,
        usuario=usuario,
        mascota_id=contexto["mascota_id"],
        sesion_actual=contexto.get("sesion_id"),
    )


@router.patch("/cuenta")
def editar_cuenta(
    datos: CuentaActualizar,
    db: Session = Depends(get_db),
    usuario_id: int = Depends(dame_usuario_ahorita),
) -> dict:
    """Guarda los datos del tutor, su handle y su avatar."""

    usuario = _cuenta_del_token(db, usuario_id)

    return {"cuenta": ajustes_servicio.actualizar_cuenta(db, usuario, datos)}
