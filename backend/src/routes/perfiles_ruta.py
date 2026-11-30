"""Perfiles de mascota (`docs/api.md` §2).

Seguir, bloquear y reportar se apoyan en lo que ya existe: el interruptor de
seguimiento delega en `Seguimiento_Controlador` (que respeta bloqueos, perfiles
privados y notificaciones) y el reporte escribe en `REPORTE`.
"""

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from src.config.database import get_db
from src.controllers.seguimiento_controlador import Seguimiento_Controlador
from src.middleware.chequea_medio import (
    dame_mascota_ahorita,
    dame_usuario_ahorita,
    pasen_contexto_opcional,
)
from src.models.scheme_perfil import PerfilActualizar, ReportarPerfil
from src.routes.adjuntos import cliente_oodb
from src.services import feed_servicio, perfil_servicio
from src.services.oodb import ClienteOodb

router = APIRouter(prefix="/api/perfiles", tags=["Perfiles"])


def _limpia(handle: str) -> str:
    return (handle or "").strip().lstrip("@")


@router.get("/mios")
async def ver_mi_perfil(
    db: Session = Depends(get_db),
    contexto: dict = Depends(dame_mascota_ahorita),
    oodb: ClienteOodb = Depends(cliente_oodb),
) -> dict:
    """La ficha de la mascota activa, con su rejilla y sus sugerencias."""

    from src.models.MASCOTA import Mascota

    mascota = db.query(Mascota).filter(Mascota.id == contexto["mascota_id"]).first()
    datos = perfil_servicio.ficha(
        db, mascota, contexto["mascota_id"], usuario_id=contexto["usuario_id"]
    )
    await feed_servicio.con_medios(oodb, datos["publicaciones"])

    return datos


@router.patch("/mios")
async def editar_mi_perfil(
    datos: PerfilActualizar,
    db: Session = Depends(get_db),
    contexto: dict = Depends(dame_mascota_ahorita),
    usuario_id: int = Depends(dame_usuario_ahorita),
    oodb: ClienteOodb = Depends(cliente_oodb),
) -> dict:
    """Guarda la ficha; devuelve el perfil completo como quedó."""

    from src.models.MASCOTA import Mascota

    mascota = db.query(Mascota).filter(Mascota.id == contexto["mascota_id"]).first()
    perfil_servicio.actualizar(db, mascota, datos, usuario_id)

    ficha = perfil_servicio.ficha(db, mascota, contexto["mascota_id"])
    await feed_servicio.con_medios(oodb, ficha["publicaciones"])

    return ficha


@router.get("/{handle}")
async def ver_perfil(
    handle: str,
    db: Session = Depends(get_db),
    contexto: Optional[dict] = Depends(pasen_contexto_opcional),
    oodb: ClienteOodb = Depends(cliente_oodb),
) -> dict:
    """Ficha de otra mascota. Un perfil privado se abre sólo a quien lo sigue."""

    mascota = perfil_servicio.por_handle(db, _limpia(handle))
    datos = perfil_servicio.ficha(
        db,
        mascota,
        (contexto or {}).get("mascota_id"),
        usuario_id=(contexto or {}).get("usuario_id"),
    )
    await feed_servicio.con_medios(oodb, datos["publicaciones"])

    return datos


@router.get("/{handle}/seguidores")
def ver_seguidores(
    handle: str,
    db: Session = Depends(get_db),
    contexto: Optional[dict] = Depends(pasen_contexto_opcional),
) -> dict:
    """Quién sigue a esa mascota."""

    if not contexto:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token invalido o expirado")

    mascota = perfil_servicio.por_handle(db, _limpia(handle))

    return perfil_servicio.lista_de_seguimiento(db, mascota, "seguidores")


@router.get("/{handle}/siguiendo")
def ver_siguiendo(
    handle: str,
    db: Session = Depends(get_db),
    contexto: Optional[dict] = Depends(pasen_contexto_opcional),
) -> dict:
    """A quiénes sigue esa mascota."""

    if not contexto:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token invalido o expirado")

    mascota = perfil_servicio.por_handle(db, _limpia(handle))

    return perfil_servicio.lista_de_seguimiento(db, mascota, "siguiendo")


@router.post("/{handle}/seguir")
def alternar_seguimiento(
    handle: str,
    db: Session = Depends(get_db),
    contexto: dict = Depends(dame_mascota_ahorita),
) -> dict:
    """Interruptor: si ya seguía, deja de seguir; si no, sigue o pide permiso."""

    mascota = perfil_servicio.por_handle(db, _limpia(handle))

    if mascota.id == contexto["mascota_id"]:
        from fastapi import HTTPException

        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No puedes seguir a tu propia mascota.",
        )

    sigue = perfil_servicio.ficha(db, mascota, contexto["mascota_id"])["siguiendo"]

    if sigue:
        Seguimiento_Controlador.dejar_de_seguir(
            mascota_id=mascota.id, contexto=contexto, db=db
        )
    else:
        resultado = Seguimiento_Controlador.seguir_mascota(
            mascota_id=mascota.id, contexto=contexto, db=db
        )
        sigue = resultado.get("estado") == "ACEPTADO"

    ficha = perfil_servicio.ficha(db, mascota, contexto["mascota_id"])

    return {
        "handle": f"@{mascota.nombre_usuario}",
        "siguiendo": ficha["siguiendo"],
        "pendiente": ficha["pendiente"],
    }


@router.post("/{handle}/bloquear")
def alternar_bloqueo(
    handle: str,
    db: Session = Depends(get_db),
    contexto: dict = Depends(dame_mascota_ahorita),
) -> dict:
    """Interruptor de bloqueo; el desbloqueo reusa el mismo servicio."""

    mascota = perfil_servicio.por_handle(db, _limpia(handle))
    ficha = perfil_servicio.ficha(db, mascota, contexto["mascota_id"])

    if ficha["bloqueado"]:
        Seguimiento_Controlador.desbloquear_mascota(
            mascota_id=mascota.id, contexto=contexto, db=db
        )
    else:
        Seguimiento_Controlador.bloquear_mascota(
            mascota_id=mascota.id, contexto=contexto, db=db
        )

    return {"bloqueado": perfil_servicio.ficha(db, mascota, contexto["mascota_id"])["bloqueado"]}


@router.post("/{handle}/reportar", status_code=status.HTTP_201_CREATED)
def reportar_perfil(
    handle: str,
    datos: ReportarPerfil,
    db: Session = Depends(get_db),
    contexto: dict = Depends(dame_mascota_ahorita),
) -> dict:
    """Escribe el reporte en `REPORTE`; el panel lo recoge desde ahí."""

    mascota = perfil_servicio.por_handle(db, _limpia(handle))

    return perfil_servicio.reportar(
        db=db,
        mascota=mascota,
        reportante_id=contexto["mascota_id"],
        categoria=datos.categoria,
        detalle=datos.detalle,
    )
