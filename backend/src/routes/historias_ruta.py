"""Historias (`docs/api.md` §4).

El carrusel, el visor y el archivo leen de `HISTORIA`; las vistas y los me gusta
van por sus procedimientos; el medio se ancla en la OODB como `HISTORIA`.
"""

from typing import Optional

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from src.config.database import get_db
from src.middleware.chequea_medio import (
    dame_mascota_ahorita,
    pasen_contexto_opcional,
)
from src.models.scheme_historia import HistoriaCrear
from src.routes.adjuntos import cliente_oodb
from src.services import historia_servicio
from src.services.oodb import ClienteOodb, OodbError

router = APIRouter(prefix="/api/historias", tags=["Historias"])


@router.get("")
def ver_carrusel(
    db: Session = Depends(get_db),
    contexto: dict = Depends(dame_mascota_ahorita),
) -> dict:
    """El riel del feed: una entrada por mascota con su estado."""

    return historia_servicio.carrusel(db, contexto["mascota_id"])


@router.get("/archivo")
async def ver_archivo(
    db: Session = Depends(get_db),
    contexto: dict = Depends(dame_mascota_ahorita),
    oodb: ClienteOodb = Depends(cliente_oodb),
) -> dict:
    """Activas y archivadas de la mascota activa."""

    datos = historia_servicio.archivo(
        db, contexto["mascota_id"], contexto["mascota_id"]
    )
    await historia_servicio.con_medios(oodb, datos["activas"])
    await historia_servicio.con_medios(oodb, datos["archivadas"])

    return datos


@router.post("", status_code=status.HTTP_201_CREATED)
async def crear_historia(
    datos: HistoriaCrear,
    db: Session = Depends(get_db),
    contexto: dict = Depends(dame_mascota_ahorita),
    oodb: ClienteOodb = Depends(cliente_oodb),
) -> dict:
    """Publica la historia y ancla su archivo; si la OODB falla, la historia vive."""

    historia = historia_servicio.crear(
        db=db,
        mascota_id=contexto["mascota_id"],
        texto=datos.texto,
        audiencia=datos.audiencia,
        permite_respuestas=datos.permite_respuestas,
    )

    aviso = None

    try:
        await oodb.anclar("HISTORIA", historia.id, datos.texto)

        for adjunto in datos.media:
            await oodb.adjuntar(
                "HISTORIA",
                historia.id,
                adjunto.tipo,
                adjunto.url,
                posicion=1,
                duracion=adjunto.duracion,
            )
    except OodbError as error:
        aviso = f"La historia se guardó, pero el archivo no: {error}"

    ficha = historia_servicio.ficha(db, historia, contexto["mascota_id"])

    # El ancla acaba de escribirse: la respuesta la refleja sin releerla.
    if aviso is None and datos.media:
        ficha["media"] = {
            "tipo": datos.media[0].tipo,
            "url": datos.media[0].url,
            "duracion": datos.media[0].duracion,
        }

    return {"historia": ficha, "aviso": aviso}


@router.get("/{handle}")
async def ver_visor(
    handle: str,
    db: Session = Depends(get_db),
    contexto: Optional[dict] = Depends(pasen_contexto_opcional),
    oodb: ClienteOodb = Depends(cliente_oodb),
) -> dict:
    """Los grupos del visor, empezando por la mascota pedida."""

    datos = historia_servicio.visor(
        db, handle, (contexto or {}).get("mascota_id")
    )

    for grupo in datos["grupos"]:
        await historia_servicio.con_medios(oodb, grupo["stories"])
        # Una historia sin adjunto no se puede pintar: no entra al visor.
        grupo["stories"] = [historia for historia in grupo["stories"] if historia.get("media")]

    datos["grupos"] = [grupo for grupo in datos["grupos"] if grupo["stories"]]
    datos["inicio"] = min(datos.get("inicio") or 0, max(0, len(datos["grupos"]) - 1))

    return datos


@router.post("/{historia_id}/vista")
def marcar_vista(
    historia_id: int,
    db: Session = Depends(get_db),
    contexto: dict = Depends(dame_mascota_ahorita),
) -> dict:
    """Cuenta la vista una sola vez por mascota; repetirla sólo mueve la fecha."""

    historia = historia_servicio.dame_viva(db, historia_id)

    return historia_servicio.marcar_vista(db, historia, contexto["mascota_id"])


@router.post("/{historia_id}/me-gusta")
def dar_me_gusta(
    historia_id: int,
    db: Session = Depends(get_db),
    contexto: dict = Depends(dame_mascota_ahorita),
) -> dict:
    """Alterna el me gusta con el procedimiento del clúster."""

    historia = historia_servicio.dame_viva(db, historia_id)

    return historia_servicio.alternar_me_gusta(
        db, historia, contexto["mascota_id"]
    )


@router.delete("/{historia_id}")
def borrar_historia(
    historia_id: int,
    db: Session = Depends(get_db),
    contexto: dict = Depends(dame_mascota_ahorita),
) -> dict:
    """Borrado lógico; el archivo se queda en la OODB hasta la purga."""

    historia = historia_servicio.dame_viva(db, historia_id)

    return historia_servicio.borrar(db, historia, contexto["mascota_id"])
