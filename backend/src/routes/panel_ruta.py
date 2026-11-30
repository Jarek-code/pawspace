"""Panel de administración (`docs/api.md` §10).

Todas las rutas exigen rol: `dame_rol(...)` compara con `USUARIO.rol`, y el
frontend sólo oculta la interfaz. Aquí empiezan las que ya tienen datos detrás
(resumen y cuentas); el resto llega cuando el panel las necesite.
"""

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from src.config.database import get_db
from src.middleware.autorizacion import dame_rol
from src.services import panel_servicio

router = APIRouter(prefix="/api/admin", tags=["Panel"])

# Quién puede tocar qué. El panel muestra las tres secciones a un ADMIN; los
# demás roles ven lo suyo.
ROLES_PANEL = ("ADMIN", "MODERADOR", "SOPORTE", "EDITOR")


class Suspension(BaseModel):
    motivo: str = Field(..., min_length=1, max_length=500)


@router.get("/resumen")
def ver_resumen(
    db: Session = Depends(get_db),
    _: int = Depends(dame_rol(*ROLES_PANEL)),
) -> dict:
    """Los números del panel y el estado del servicio."""

    datos = panel_servicio.resumen(db)
    datos["sistema"] = {"estado": "operativo"}

    return datos


@router.post("/usuarios/{usuario_id}/suspender")
def suspender(
    usuario_id: int,
    datos: Suspension,
    db: Session = Depends(get_db),
    quien: int = Depends(dame_rol("ADMIN", "MODERADOR")),
) -> dict:
    """Suspende la cuenta y deja la sanción con su motivo y su autor."""

    return panel_servicio.suspender_cuenta(
        db=db, usuario_id=usuario_id, aplicada_por=quien, motivo=datos.motivo
    )


@router.post("/usuarios/{usuario_id}/reactivar")
def reactivar(
    usuario_id: int,
    db: Session = Depends(get_db),
    quien: int = Depends(dame_rol("ADMIN", "MODERADOR")),
) -> dict:
    """Reactiva la cuenta y revoca la suspensión vigente."""

    return panel_servicio.reactivar_cuenta(
        db=db, usuario_id=usuario_id, aplicada_por=quien
    )
