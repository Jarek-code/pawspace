"""Feed en la forma del contrato (`docs/api.md` §3).

El alta y la edición siguen pasando por `Controlador_Publicacion`, que ya
maneja la transacción y los errores de integridad; aquí sólo se le da al
frontend el formato que pinta y se cuelgan los medios de la OODB.
"""

from typing import List, Optional

from fastapi import APIRouter, Body, Depends, Query, status
from pydantic import BaseModel, Field, field_validator, model_validator
from sqlalchemy.orm import Session

from src.config.database import get_db
from src.controllers.comentario_controlador import Comentario_Controlador
from src.controllers.publicacion_controlador import Controlador_Publicacion
from src.middleware.chequea_medio import (
    dame_mascota_ahorita,
    dame_usuario_ahorita,
    pasen_contexto_opcional,
)
from src.models.scheme_comentario import AdjuntoComentario, comentario_crear
from src.models.scheme_publicacion import (
    publicacion_compartir,
    publicacion_crear,
    publicacion_editar,
)
from src.routes.adjuntos import cliente_oodb
from src.services import feed_servicio
from src.services.oodb import ClienteOodb

router = APIRouter(prefix="/api/feed", tags=["Feed"])

# Atajos del feed que no cuelgan de una publicación.
atajos = APIRouter(prefix="/api", tags=["Feed"])

AVISO_MEDIOS = (
    "Las publicaciones se cargaron, pero el servicio de adjuntos no respondió: "
    "los archivos no se muestran."
)


class ComentarioNuevo(BaseModel):
    """Comentario del feed: texto, imágenes o las dos cosas."""

    texto: Optional[str] = Field(None, max_length=5000)
    comentario_padre_id: Optional[int] = Field(None, gt=0)
    media: List[AdjuntoComentario] = Field(default_factory=list)

    @field_validator("texto")

    @classmethod

    def texto_con_contenido(cls, valor: Optional[str]) -> Optional[str]:
        """Un texto de sólo espacios no es un comentario."""

        if valor is None:
            return None

        limpio = valor.strip()

        return limpio or None

    @model_validator(mode="after")

    def exigir_contenido(self):

        if not self.texto and not self.media:
            raise ValueError("Escribe un comentario antes de enviarlo.")

        return self


@router.get("")
async def ver_feed(
    cursor: Optional[str] = Query(
        None, max_length=200, description="Token opaco devuelto en next_cursor."
    ),
    limite: int = Query(feed_servicio.LIMITE_POR_DEFECTO, ge=1, le=feed_servicio.LIMITE_MAXIMO),
    solo_seguidos: bool = Query(False, description="Deja fuera lo de la mascota activa."),
    orden: str = Query(
        "cronologico",
        max_length=20,
        description="cronologico (por fecha) o relevancia (lógica difusa, ventana de 7 días).",
    ),
    alcance: str = Query(
        "conocidas",
        max_length=20,
        description=(
            "conocidas: lo propio y lo de las mascotas que sigo. "
            "todas: cualquier mascota visible (pestaña de recomendados)."
        ),
    ),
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
        solo_seguidos=solo_seguidos,
        usuario_id=contexto["usuario_id"],
        orden=orden,
        alcance=alcance,
    )
    degradado = await feed_servicio.con_medios(oodb, datos["publicaciones"])

    return {
        **datos,
        "degradado": degradado,
        "aviso": AVISO_MEDIOS if degradado else None,
    }


@router.get("/guardados")
async def ver_guardados(
    db: Session = Depends(get_db),
    contexto: dict = Depends(dame_mascota_ahorita),
    oodb: ClienteOodb = Depends(cliente_oodb),
) -> dict:
    """Lo que la cuenta guardó, en el orden en que lo guardó. Es la pantalla «Guardados»."""

    datos = feed_servicio.guardadas(
        db=db,
        usuario_id=contexto["usuario_id"],
        mascota_activa=contexto["mascota_id"],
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
        db=db,
        publi_id=creada["id"],
        mascota_activa=contexto["mascota_id"],
        usuario_id=contexto["usuario_id"],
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
        usuario_id=(contexto or {}).get("usuario_id"),
    )
    await feed_servicio.con_medios(oodb, [datos["publicacion"]])
    await feed_servicio.con_medios_comentarios(oodb, datos["comentarios"])

    return datos


@router.post("/{publi_id}/comentarios", status_code=status.HTTP_201_CREATED)
async def comentar(
    publi_id: int,
    datos: ComentarioNuevo = Body(...),
    db: Session = Depends(get_db),
    contexto: dict = Depends(dame_mascota_ahorita),
    oodb: ClienteOodb = Depends(cliente_oodb),
) -> dict:
    """Comenta como la mascota activa."""

    # El alta, la moderación y el permiso los resuelve el controlador de
    # comentarios; aquí sólo se le da la forma del contrato.
    creado = await Comentario_Controlador.crear_comentario(
        publicacion_id=publi_id,
        datos=comentario_crear(
            texto=datos.texto,
            comentario_padre_id=datos.comentario_padre_id,
            media=datos.media,
        ),
        contexto=contexto,
        db=db,
        oodb=oodb,
    )

    comentario = feed_servicio.comentario_creado(db, creado["id"])
    comentario["media"] = creado["adjuntos"]

    return {
        "comentario": comentario,
        "comentarios": feed_servicio.contar_comentarios(db, publi_id),
        "aviso": creado["aviso"],
        "mensaje": creado["mensaje"],
    }


@router.post("/{publi_id}/guardar")
def guardar_publicacion(
    publi_id: int,
    db: Session = Depends(get_db),
    quien: int = Depends(dame_usuario_ahorita),
) -> dict:
    """Alterna el guardado de la publicación para la cuenta que la mira."""

    return feed_servicio.alternar_guardado(db, publi_id, quien)


class ReportePublicacion(BaseModel):
    """Motivo con el que se reporta una publicación."""

    categoria: str = Field("OTRO", max_length=40)
    detalle: Optional[str] = Field(None, max_length=2000)


@router.post("/{publi_id}/reportar", status_code=status.HTTP_201_CREATED)
def reportar_publicacion(
    publi_id: int,
    datos: ReportePublicacion = Body(...),
    db: Session = Depends(get_db),
    contexto: dict = Depends(dame_mascota_ahorita),
) -> dict:
    """Levanta un reporte de moderación sobre la publicación."""

    return feed_servicio.reportar_publicacion(
        db=db,
        publi_id=publi_id,
        reportante_id=contexto["mascota_id"],
        categoria=datos.categoria,
        detalle=datos.detalle,
    )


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


@router.patch("/{publi_id}")
async def editar_publicacion(
    publi_id: int,
    datos: publicacion_editar,
    db: Session = Depends(get_db),
    contexto: dict = Depends(dame_mascota_ahorita),
    oodb: ClienteOodb = Depends(cliente_oodb),
) -> dict:
    """Sólo la mascota que publicó puede editar su texto."""

    Controlador_Publicacion.editar_publi(
        db=db, publi_id=publi_id, datos=datos, contexto=contexto
    )

    detalle = feed_servicio.detalle(
        db=db, publi_id=publi_id, mascota_activa=contexto["mascota_id"]
    )
    await feed_servicio.con_medios(oodb, [detalle["publicacion"]])

    return {"publicacion": detalle["publicacion"]}


@router.delete("/{publi_id}")
def borrar_publicacion(
    publi_id: int,
    db: Session = Depends(get_db),
    contexto: dict = Depends(dame_mascota_ahorita),
) -> dict:
    """Borrado lógico: los archivos se quedan en la OODB.

    La fila se puede restaurar, así que los adjuntos no se borran aquí; la
    limpieza de lo que ya no cuelga de nada es trabajo de `/revisar`.
    """

    return Controlador_Publicacion.elimar_publi(
        db=db, publi_id=publi_id, contexto=contexto
    )


@router.post("/{publi_id}/republicar", status_code=status.HTTP_201_CREATED)
async def republicar(
    publi_id: int,
    datos: publicacion_compartir = Body(default_factory=publicacion_compartir),
    db: Session = Depends(get_db),
    contexto: dict = Depends(dame_mascota_ahorita),
    oodb: ClienteOodb = Depends(cliente_oodb),
) -> dict:
    """Comparte la publicación citando el original, como ya hacía /compartir."""

    creada = Controlador_Publicacion.compartir_publi(
        publicacion_origen_id=publi_id, datos=datos, contexto=contexto, db=db
    )

    detalle = feed_servicio.detalle(
        db=db,
        publi_id=creada["id"],
        mascota_activa=contexto["mascota_id"],
        usuario_id=contexto["usuario_id"],
    )
    await feed_servicio.con_medios(oodb, [detalle["publicacion"]])

    return {
        "publicacion": detalle["publicacion"],
        "origen": detalle["publicacion"]["republicacion"],
    }


@atajos.get("/sugerencias")
def ver_sugerencias(
    limite: int = Query(10, ge=1, le=20),
    db: Session = Depends(get_db),
    contexto: dict = Depends(dame_mascota_ahorita),
) -> dict:
    """Mascotas públicas que la mascota activa todavía no sigue.

    El orden lo decide el motor difuso: afinidad de especie y raza, actividad,
    popularidad y trato previo. Cada ficha lleva su `relevancia` para que la
    pantalla pueda explicar por qué está ahí.
    """

    return feed_servicio.sugerencias(
        db=db, mascota_activa=contexto["mascota_id"], limite=limite
    )


@atajos.get("/tendencias")
def ver_tendencias(
    limite: int = Query(10, ge=1, le=20),
    dias: int = Query(7, ge=1, le=30),
    db: Session = Depends(get_db),
    _: dict = Depends(dame_mascota_ahorita),
) -> dict:
    """Etiquetas más usadas en los últimos días."""

    return feed_servicio.tendencias(db=db, limite=limite, dias=dias)
