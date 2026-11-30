"""Feed en la forma del contrato (`docs/api.md` §3).

El alta y la edición siguen pasando por `Controlador_Publicacion`, que ya
maneja la transacción y los errores de integridad; aquí sólo se le da al
frontend el formato que pinta y se cuelgan los medios de la OODB.
"""

from typing import Optional

from fastapi import APIRouter, Body, Depends, Query, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from src.config.database import get_db
from src.controllers.publicacion_controlador import Controlador_Publicacion
from src.middleware.chequea_medio import (
    dame_mascota_ahorita,
    pasen_contexto_opcional,
)
from src.models.scheme_publicacion import publicacion_crear
from src.routes.adjuntos import cliente_oodb
from src.services import feed_servicio
from src.services.oodb import ClienteOodb

router = APIRouter(prefix="/api/feed", tags=["Feed"])

AVISO_MEDIOS = (
    "Las publicaciones se cargaron, pero el servicio de adjuntos no respondió: "
    "los archivos no se muestran."
)


class ComentarioNuevo(BaseModel):
    texto: str = Field(..., min_length=1, max_length=2000)
    comentario_padre_id: Optional[int] = Field(None, gt=0)


@router.get("")
async def ver_feed(
    cursor: Optional[str] = Query(
        None, max_length=200, description="Token opaco devuelto en next_cursor."
    ),
    limite: int = Query(feed_servicio.LIMITE_POR_DEFECTO, ge=1, le=feed_servicio.LIMITE_MAXIMO),
    db: Session = Depends(get_db),
    contexto: dict = Depends(dame_mascota_ahorita),
    oodb: ClienteOodb = Depends(cliente_oodb),
) -> dict:
    """Lo que publican la mascota activa y las que sigue."""

    datos = feed_servicio.feed(
        db=db,
        mascota_activa=contexto["mascota_id"],
        cursor=cursor,
        limite=limite,
    )
    degradado = await feed_servicio.con_medios(oodb, datos["publicaciones"])

    return {
        **datos,
        "degradado": degradado,
        "aviso": AVISO_MEDIOS if degradado else None,
    }


@router.post("", status_code=status.HTTP_201_CREATED)
async def crear_publicacion(
    datos: publicacion_crear,
    db: Session = Depends(get_db),
    contexto: dict = Depends(dame_mascota_ahorita),
    oodb: ClienteOodb = Depends(cliente_oodb),
) -> dict:
    """Publica como la mascota activa y devuelve la tarjeta ya armada."""

    creada = await Controlador_Publicacion.crear_publicacion(
        datos=datos, contexto=contexto, db=db, oodb=oodb
    )

    detalle = feed_servicio.detalle(
        db=db, publi_id=creada["id"], mascota_activa=contexto["mascota_id"]
    )
    await feed_servicio.con_medios(oodb, [detalle["publicacion"]])

    return {"publicacion": detalle["publicacion"], "aviso": creada["aviso"]}


@router.get("/{publi_id}")
async def ver_publicacion(
    publi_id: int,
    db: Session = Depends(get_db),
    contexto: Optional[dict] = Depends(pasen_contexto_opcional),
    oodb: ClienteOodb = Depends(cliente_oodb),
) -> dict:
    """La publicación con sus comentarios. Un perfil público se lee sin sesión."""

    datos = feed_servicio.detalle(
        db=db,
        publi_id=publi_id,
        mascota_activa=(contexto or {}).get("mascota_id"),
    )
    await feed_servicio.con_medios(oodb, [datos["publicacion"]])

    return datos


@router.post("/{publi_id}/comentarios", status_code=status.HTTP_201_CREATED)
def comentar(
    publi_id: int,
    datos: ComentarioNuevo = Body(...),
    db: Session = Depends(get_db),
    contexto: dict = Depends(dame_mascota_ahorita),
) -> dict:
    """Comenta como la mascota activa."""

    resultado = feed_servicio.crear_comentario(
        db=db,
        publi_id=publi_id,
        mascota_activa=contexto["mascota_id"],
        texto=datos.texto,
        padre_id=datos.comentario_padre_id,
    )
    db.commit()

    return resultado


@router.post("/{publi_id}/me-gusta")
def dar_me_gusta(
    publi_id: int,
    db: Session = Depends(get_db),
    contexto: dict = Depends(dame_mascota_ahorita),
) -> dict:
    """Alterna el me gusta de la mascota activa."""

    resultado = feed_servicio.alternar_me_gusta(
        db=db, publi_id=publi_id, mascota_activa=contexto["mascota_id"]
    )
    db.commit()

    return resultado
