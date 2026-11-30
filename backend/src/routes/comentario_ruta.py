from typing import Optional
from fastapi import APIRouter, Depends, status, Query
from sqlalchemy.orm import Session
from src.controllers.comentario_controlador import Comentario_Controlador
from src.config.database import get_db
from src.middleware.chequea_medio import dame_mascota_ahorita, pasen_contexto_opcional
from src.routes.adjuntos import cliente_oodb
from src.services.oodb import ClienteOodb
from src.models.scheme_comentario import (
    comentario_crear, comentario_respuesta, comentario_eliminado_respuesta,
    comentario_fijado_respuesta, comentarios_publicacion_respuesta,
)

router = APIRouter(prefix="/api/comentarios", tags=["Comentarios"])

@router.post(
    "/{publicacion_id}/comentar",
    response_model=comentario_respuesta,
    status_code=status.HTTP_201_CREATED
)

async def comentar_publicacion(
    publicacion_id: int,
    datos: comentario_crear,
    db: Session = Depends(get_db),
    contexto: dict = Depends(dame_mascota_ahorita),
    oodb: ClienteOodb = Depends(cliente_oodb),
):

    return await Comentario_Controlador.crear_comentario(
        publicacion_id=publicacion_id,
        datos=datos,
        contexto=contexto,
        db=db,
        oodb=oodb,
    )

@router.patch(
    "/{comentario_id}/fijar",
    response_model=comentario_fijado_respuesta,
    status_code=status.HTTP_200_OK
)

def fijar_comentario_destacado(
    comentario_id: int,
    db: Session = Depends(get_db),
    contexto: dict = Depends(dame_mascota_ahorita)
):

    return Comentario_Controlador.fijar_comentario(
        comentario_id=comentario_id,
        contexto=contexto,
        db=db
    )

@router.delete(
    "/{comentario_id}/borrar",
    response_model=comentario_eliminado_respuesta,
    status_code=status.HTTP_200_OK
)

def eliminar_comentario(
    comentario_id: int,
    db: Session = Depends(get_db),
    contexto: dict = Depends(dame_mascota_ahorita)
):

    return Comentario_Controlador.eliminar_comentario(
        comentario_id=comentario_id,
        contexto=contexto,
        db=db
    )

@router.get(
    "/{publicacion_id}/comentarios",
    response_model=comentarios_publicacion_respuesta,
    status_code=status.HTTP_200_OK
)

def obtener_comentarios_publicacion(
    publicacion_id: int,
    cursor: Optional[str] = Query(
        None, description="Cursor devuelto en next_cursor para cargar más comentarios"
    ),
    limite: int = Query(
        20, ge=1, le=50, description="Cantidad de comentarios raíz por página"
    ),
    db: Session = Depends(get_db),
    contexto: Optional[dict] = Depends(pasen_contexto_opcional),
):

    return Comentario_Controlador.listar_comentarios(
        publicacion_id=publicacion_id,
        cursor=cursor,
        limite=limite,
        contexto=contexto,
        db=db
    )
