from fastapi import APIRouter, Depends, status, Query
from typing import Optional
from sqlalchemy.orm import Session
from src.controllers.seguimiento_controlador import Seguimiento_Controlador
from src.config.database import get_db
from src.middleware.chequea_medio import dame_mascota_ahorita, pasen_contexto_opcional
from src.models.scheme_seguimiento import (
    seguimiento_respuesta, solicitud_rechazada_respuesta, bloqueado_respuesta, desbloqueo_respuesta, lista_seguidores_respuesta)

router = APIRouter(prefix="/api/mascota/social", tags=["Seguimiento"])

@router.post("/{mascota_id}/seguir", response_model=seguimiento_respuesta,status_code=status.HTTP_201_CREATED)

def seguir_mascota( mascota_id:int, db: Session = Depends(get_db), contexto: dict = Depends(dame_mascota_ahorita)):
    
    return Seguimiento_Controlador.seguir_mascota(
        mascota_id=mascota_id,
        contexto=contexto,
        db=db,
    )


@router.delete(
    "/{mascota_id}/dejar-de-seguir",
    status_code=status.HTTP_200_OK,
)
def dejar_de_seguir(
    mascota_id: int,
    db: Session = Depends(get_db),
    contexto: dict = Depends(dame_mascota_ahorita),
):
    """Quita el seguimiento; el frontend lo usa como interruptor."""

    return Seguimiento_Controlador.dejar_de_seguir(
        mascota_id=mascota_id, contexto=contexto, db=db
    )


@router.patch(
    "/seguimientos/solicitudes/{seguidor_id}/aceptar", 
    response_model=seguimiento_respuesta,status_code=status.HTTP_200_OK)

def aceptar_solicitud_seguimiento(
    seguidor_id: int,
    db:Session = Depends(get_db),
    contexto: dict = Depends(dame_mascota_ahorita)
):

    return Seguimiento_Controlador.aceptar_solicitud(
        seguidor_id=seguidor_id,
        contexto=contexto,
        db=db
    )

@router.delete(
    "/seguimientos/solicitudes/{seguidor_id}/rechazar", 
    response_model=solicitud_rechazada_respuesta, status_code=status.HTTP_200_OK)

def rechazar_solicitud_seguimiento(
    seguidor_id: int,
    db: Session = Depends(get_db),
    contexto: dict = Depends(dame_mascota_ahorita)):

    return Seguimiento_Controlador.reachazar_solicitud(
        seguidor_id=seguidor_id,
        contexto=contexto,
        db=db,
    )

@router.post("/{mascota_id}/bloquear",response_model=bloqueado_respuesta, status_code=status.HTTP_201_CREATED)

def bloquear_mascota(
    mascota_id: int,
    db: Session = Depends(get_db),
    contexto: dict = Depends(dame_mascota_ahorita)
):

    return Seguimiento_Controlador.bloquear_mascota(
        mascota_id=mascota_id,
        contexto=contexto,
        db=db
    )

@router.delete("/{mascota_id}/desbloquear", response_model=desbloqueo_respuesta, status_code=status.HTTP_200_OK)

def desbloquear_mascota(
    mascota_id: int,
    incluye_eliminadas: bool = Query(
        False, description="Incluir publicaciones borradas (solo el dueño)."
    ),
    db : Session = Depends(get_db),
    contexto: dict = Depends(dame_mascota_ahorita)
):

    return Seguimiento_Controlador.desbloquear_mascota(
        mascota_id=mascota_id,
        contexto=contexto,
        db=db
    )

@router.get(
    "/bloqueados",
    response_model=lista_seguidores_respuesta,
    status_code=status.HTTP_200_OK
)

def obtener_mascotas_bloqueadas(
    cursor: Optional[str] = Query(
        None, description="Cursor devuelto en next_cursor para la siguiente página"
    ),
    limite: int = Query(20, ge=1, le=50),
    db: Session = Depends(get_db),
    contexto: dict = Depends(dame_mascota_ahorita),
):

    return Seguimiento_Controlador.listar_bloqueados(
        cursor=cursor,
        limite=limite,
        contexto=contexto,
        db=db
    )

@router.get(
    "/{mascota_id}/seguidores",
    response_model=lista_seguidores_respuesta,
    status_code=status.HTTP_200_OK,
)

def dame_seguidores_mascota(
    mascota_id:int,
    cursor: Optional[str] = Query(
        None, description="Cursor devuelto en next_cursor para la siguiente página"
    ),
    limite: int = Query(20, ge=1, le=50),
    db: Session = Depends(get_db),
    contexto: dict = Depends(pasen_contexto_opcional),
):

    return Seguimiento_Controlador.lista_seguidores(
        mascota_id=mascota_id,
        cursor=cursor,
        limite=limite,
        contexto=contexto,
        db=db
    )

@router.get(
    "/{mascota_id}/seguidos",
    response_model=lista_seguidores_respuesta,
    status_code=status.HTTP_200_OK,
)

def dame_seguidos_mascota(
    mascota_id: int,
    cursor: Optional[str] = Query(
        None, description="Cursor devuelto en next_cursor para la siguiente página"
    ),
    limite: int = Query(20, ge=1, le=50),
    db: Session = Depends(get_db),
    contexto: dict = Depends(pasen_contexto_opcional),
):

    return Seguimiento_Controlador.listar_seguidos(
        mascota_id=mascota_id,
        cursor=cursor,
        limite=limite,
        contexto=contexto,
        db=db
    )
