"""Panel de administración (`docs/api.md` §10).

Todas las rutas exigen rol: `dame_rol(...)` compara con `USUARIO.rol`, y el
frontend sólo oculta la interfaz. Aquí empiezan las que ya tienen datos detrás
(resumen y cuentas); el resto llega cuando el panel las necesite.
"""

from typing import Optional

from fastapi import APIRouter, Depends, Query, status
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
    quien: int = Depends(dame_rol(*ROLES_PANEL)),
) -> dict:
    """Los números del panel, las colas del día y el estado del servicio."""

    return panel_servicio.resumen(db, quien=quien)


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


class Respuesta(BaseModel):
    mensaje: Optional[str] = Field(None, max_length=2000)


class Estado(BaseModel):
    estado: Optional[str] = Field(None, max_length=20)


class Resolucion(BaseModel):
    nota: Optional[str] = Field(None, max_length=1000)
    motivo: Optional[str] = Field(None, max_length=1000)
    resolucion: Optional[str] = Field(None, max_length=1000)
    accion: Optional[str] = Field(None, max_length=20)


@router.get("/reportes")
def ver_reportes(
    estado: Optional[str] = Query(None),
    categoria: Optional[str] = Query(None),
    tipo: Optional[str] = Query(None),
    fecha: Optional[str] = Query(None),
    q: Optional[str] = Query(None, max_length=120),
    page: int = Query(1, ge=1),
    db: Session = Depends(get_db),
    _: int = Depends(dame_rol(*ROLES_PANEL)),
) -> dict:
    """Bandeja de reportes con sus filtros y los conteos por estado."""

    return panel_servicio.listar_reportes(
        db=db,
        estado=estado,
        categoria=categoria,
        tipo=tipo,
        fecha=fecha,
        q=q,
        pagina=page,
    )


@router.get("/reportes/{reporte_id}")
def ver_reporte(
    reporte_id: int,
    db: Session = Depends(get_db),
    _: int = Depends(dame_rol(*ROLES_PANEL)),
) -> dict:
    return panel_servicio.dame_reporte(db, reporte_id)


@router.post("/reportes/{reporte_id}/en-revision")
def marcar_revision(
    reporte_id: int,
    db: Session = Depends(get_db),
    quien: int = Depends(dame_rol(*ROLES_PANEL)),
) -> dict:
    return panel_servicio.marcar_en_revision(db, reporte_id, quien)


@router.post("/reportes/{reporte_id}/resolver")
def resolver_reporte(
    reporte_id: int,
    datos: Resolucion,
    db: Session = Depends(get_db),
    quien: int = Depends(dame_rol(*ROLES_PANEL)),
) -> dict:
    return panel_servicio.resolver_reporte(db, reporte_id, datos.nota or "", quien)


@router.post("/reportes/{reporte_id}/rechazar")
def rechazar_reporte(
    reporte_id: int,
    datos: Resolucion,
    db: Session = Depends(get_db),
    quien: int = Depends(dame_rol(*ROLES_PANEL)),
) -> dict:
    return panel_servicio.rechazar_reporte(db, reporte_id, datos.motivo or "", quien)


@router.post("/reportes/{reporte_id}/moderar")
def moderar_contenido(
    reporte_id: int,
    datos: Resolucion,
    db: Session = Depends(get_db),
    quien: int = Depends(dame_rol("ADMIN", "MODERADOR")),
) -> dict:
    """Oculta, elimina o suspende según la decisión del panel."""

    return panel_servicio.moderar_contenido(
        db=db,
        reporte_id=reporte_id,
        accion=datos.accion or "",
        motivo=datos.motivo or "",
        quien=quien,
    )


@router.get("/apelaciones")
def ver_apelaciones(
    estado: Optional[str] = Query(None),
    page: int = Query(1, ge=1),
    db: Session = Depends(get_db),
    _: int = Depends(dame_rol(*ROLES_PANEL)),
) -> dict:
    return panel_servicio.listar_apelaciones(db=db, estado=estado, pagina=page)


@router.get("/apelaciones/{apelacion_id}")
def ver_apelacion(
    apelacion_id: int,
    db: Session = Depends(get_db),
    _: int = Depends(dame_rol(*ROLES_PANEL)),
) -> dict:
    return panel_servicio.dame_apelacion(db, apelacion_id)


@router.post("/apelaciones/{apelacion_id}/aceptar")
def aceptar_apelacion(
    apelacion_id: int,
    datos: Resolucion,
    db: Session = Depends(get_db),
    quien: int = Depends(dame_rol("ADMIN", "MODERADOR")),
) -> dict:
    return panel_servicio.resolver_apelacion(
        db, apelacion_id, True, datos.resolucion or "", quien
    )


@router.post("/apelaciones/{apelacion_id}/rechazar")
def rechazar_apelacion(
    apelacion_id: int,
    datos: Resolucion,
    db: Session = Depends(get_db),
    quien: int = Depends(dame_rol("ADMIN", "MODERADOR")),
) -> dict:
    return panel_servicio.resolver_apelacion(
        db, apelacion_id, False, datos.resolucion or "", quien
    )


@router.get("/soporte")
def ver_soporte(
    estado: Optional[str] = Query(None),
    tema: Optional[str] = Query(None),
    q: Optional[str] = Query(None, max_length=120),
    page: int = Query(1, ge=1),
    db: Session = Depends(get_db),
    _: int = Depends(dame_rol(*ROLES_PANEL)),
) -> dict:
    return panel_servicio.listar_tickets(
        db=db, estado=estado, tema=tema, q=q, pagina=page
    )


@router.get("/soporte/{ticket_id}")
def ver_ticket(
    ticket_id: int,
    db: Session = Depends(get_db),
    _: int = Depends(dame_rol(*ROLES_PANEL)),
) -> dict:
    return panel_servicio.dame_ticket(db, ticket_id)


@router.post("/soporte/{ticket_id}/responder")
def responder_ticket(
    ticket_id: int,
    datos: Respuesta,
    db: Session = Depends(get_db),
    quien: int = Depends(dame_rol("ADMIN", "SOPORTE")),
) -> dict:
    return panel_servicio.responder_ticket(db, ticket_id, datos.mensaje or "", quien)


@router.post("/soporte/{ticket_id}/estado")
def cambiar_estado_ticket(
    ticket_id: int,
    datos: Estado,
    db: Session = Depends(get_db),
    _: int = Depends(dame_rol("ADMIN", "SOPORTE")),
) -> dict:
    return panel_servicio.cambiar_estado_ticket(db, ticket_id, datos.estado or "")


@router.get("/usuarios")
def ver_usuarios(
    filtro: Optional[str] = Query(None),
    q: Optional[str] = Query(None, max_length=120),
    page: int = Query(1, ge=1),
    db: Session = Depends(get_db),
    _: int = Depends(dame_rol("ADMIN", "MODERADOR")),
) -> dict:
    return panel_servicio.listar_usuarios(db=db, filtro=filtro, q=q, pagina=page)


@router.get("/usuarios/{usuario_id}")
def ver_usuario(
    usuario_id: int,
    db: Session = Depends(get_db),
    _: int = Depends(dame_rol("ADMIN", "MODERADOR")),
) -> dict:
    return panel_servicio.dame_usuario(db, usuario_id)
