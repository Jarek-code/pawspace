"""Ajustes de la cuenta (`docs/api.md` §8).

El bloque completo de la pantalla se arma con lo que ya existe: la cuenta, el
satélite del tutor, las sesiones de `Sesion_Servicio`, las preferencias de la
mascota activa y los bloqueos. Sólo la edición de la cuenta necesita escritura.
"""

from typing import Optional

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from src.config.database import get_db, get_logs
from src.controllers.seguimiento_controlador import Seguimiento_Controlador
from src.controllers.sesion_controlador import Sesion_Controlador
from src.middleware.chequea_medio import (
    dame_mascota_ahorita,
    dame_sesion_ahorita,
    dame_usuario_ahorita,
)
from src.models.USUARIO import Usuario
from src.models.scheme_ajustes import (
    Apelacion,
    ContrasenaCambiar,
    CuentaActualizar,
    FiltrosActualizar,
    PrivacidadActualizar,
)
from src.models.scheme_sesion import CerrarSesion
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


@router.patch("/privacidad")
def editar_privacidad(
    datos: PrivacidadActualizar,
    db: Session = Depends(get_db),
    contexto: dict = Depends(dame_mascota_ahorita),
) -> dict:
    """Los permisos son de la mascota activa y se guardan al instante."""

    return {
        "privacidad": ajustes_servicio.actualizar_privacidad(
            db=db, mascota_id=contexto["mascota_id"], datos=datos
        )
    }


@router.patch("/seguridad")
def editar_filtros(
    datos: FiltrosActualizar,
    db: Session = Depends(get_db),
    contexto: dict = Depends(dame_mascota_ahorita),
) -> dict:
    """Filtros de contenido que se aplican al armar el feed."""

    return {
        "filtros": ajustes_servicio.actualizar_filtros(
            db=db, mascota_id=contexto["mascota_id"], datos=datos
        )
    }


@router.delete("/sesiones/{sesion_id}")
async def cerrar_sesion(
    sesion_id: str,
    request: Request,
    db: Session = Depends(get_db),
    usuario_id: int = Depends(dame_usuario_ahorita),
    sesion_actual: str = Depends(dame_sesion_ahorita),
    logs=Depends(get_logs),
) -> dict:
    """Cierra una sesión concreta de la cuenta; aquí no se puede cerrar la propia."""

    if sesion_id == sesion_actual:
        from fastapi import HTTPException, status as _status

        raise HTTPException(
            status_code=_status.HTTP_409_CONFLICT,
            detail="Para cerrar la sesión actual usa el botón de salir.",
        )

    await Sesion_Controlador.cerrar(
        db, logs, request, sesion_id, usuario_id, CerrarSesion().motivo
    )

    return {
        "sesiones": ajustes_servicio.sesiones(db, usuario_id, sesion_actual),
        "cerradaActual": False,
    }


@router.delete("/sesiones")
async def cerrar_demas_sesiones(
    db: Session = Depends(get_db),
    usuario_id: int = Depends(dame_usuario_ahorita),
    sesion_actual: str = Depends(dame_sesion_ahorita),
    logs=Depends(get_logs),
) -> dict:
    """Cierra todas menos la actual: la persona sigue dentro."""

    await Sesion_Controlador.cerrar_todas(db, logs, sesion_actual, usuario_id)

    return {"sesiones": ajustes_servicio.sesiones(db, usuario_id, sesion_actual)}


@router.delete("/bloqueos/{handle}")
def desbloquear(
    handle: str,
    db: Session = Depends(get_db),
    contexto: dict = Depends(dame_mascota_ahorita),
) -> dict:
    """Desbloquea una mascota por su handle; el desbloqueo real es el del servicio."""

    from fastapi import HTTPException, status as _status

    mascota = ajustes_servicio.mascota_por_handle(db, handle)

    if not mascota:
        raise HTTPException(
            status_code=_status.HTTP_404_NOT_FOUND,
            detail="No encontramos esa mascota.",
        )

    Seguimiento_Controlador.desbloquear_mascota(
        mascota_id=mascota.id, contexto=contexto, db=db
    )

    return {
        "bloqueados": ajustes_servicio.bloqueados(db, contexto["mascota_id"]),
    }


@router.post("/contrasena")
async def cambiar_contrasena(
    datos: ContrasenaCambiar,
    request: Request,
    db: Session = Depends(get_db),
    usuario_id: int = Depends(dame_usuario_ahorita),
    sesion_actual: str = Depends(dame_sesion_ahorita),
    logs=Depends(get_logs),
) -> dict:
    """Cambia la contraseña y cierra las demás sesiones, como pide el flujo."""

    usuario = _cuenta_del_token(db, usuario_id)

    ajustes_servicio.cambiar_contrasena(
        db=db, usuario=usuario, actual=datos.actual, nueva=datos.nueva
    )

    await Sesion_Controlador.cerrar_todas(db, logs, sesion_actual, usuario_id)

    return {"mensaje": "Contraseña actualizada. Cerramos las demás sesiones."}


@router.delete("/cuenta")
async def eliminar_cuenta(
    handle: str,
    request: Request,
    db: Session = Depends(get_db),
    usuario_id: int = Depends(dame_usuario_ahorita),
    sesion_actual: str = Depends(dame_sesion_ahorita),
    logs=Depends(get_logs),
) -> dict:
    """Baja lógica: la cuenta y sus mascotas se marcan, nada se borra."""

    usuario = _cuenta_del_token(db, usuario_id)

    resultado = ajustes_servicio.dar_de_baja(db=db, usuario=usuario, handle=handle)

    try:
        await logs.cerrar_sesion(sesion_actual, "revocada")
    except Exception:
        # El rastro en MongoDB no puede impedir la baja; la fila ya está marcada.
        pass

    return {
        "mensaje": "Tu cuenta fue eliminada.",
        **resultado,
    }


@router.post("/reportes/{reporte_id}/apelar")
def apelar_reporte(
    reporte_id: int,
    datos: Apelacion,
    db: Session = Depends(get_db),
    contexto: dict = Depends(dame_mascota_ahorita),
) -> dict:
    """Apela una decisión de moderación; una sola por reporte y dentro de 30 días."""

    from src.services import panel_servicio

    return panel_servicio.apelar_reporte(
        db=db,
        mascota_id=contexto["mascota_id"],
        reporte_id=reporte_id,
        motivo=datos.motivo,
    )


@router.post("/descargar")
def descargar_datos(
    db: Session = Depends(get_db),
    usuario_id: int = Depends(dame_usuario_ahorita),
) -> dict:
    """Deja anotada la exportación; el paquete se arma fuera de la petición.

    La marca vive en MongoDB (`exportaciones`), que es donde ya viven las cosas
    que no son de negocio. Si Mongo no responde la petición no falla: se dice que
    queda en preparación, que es lo mismo que ve la persona.
    """

    from datetime import datetime

    from src.config.config import settings

    estado = "EN_PREPARACION"

    try:
        from pymongo import MongoClient

        cliente = MongoClient(settings.MONGO_URL, serverSelectionTimeoutMS=1500)
        cliente[settings.MONGO_BD]["exportaciones"].insert_one(
            {
                "usuario_id": usuario_id,
                "estado": estado,
                "creado_en": datetime.now(),
            }
        )
        cliente.close()
    except Exception:  # noqa: BLE001
        estado = "EN_PREPARACION"

    return {
        "mensaje": "Estamos preparando tu descarga. Te avisaremos cuando esté.",
        "estado": estado,
    }
