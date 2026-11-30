"""Centro de ayuda (`docs/api.md` §9): tres rutas del usuario y el soporte.

El contenido vive en PostgreSQL (`ayuda_servicio`); las solicitudes de soporte
viven en MariaDB (`TICKET_SOPORTE` + `TICKET_MENSAJE`). Si `AYUDA_URL` no está
configurado, estas rutas responden 503 con un mensaje claro: el resto de la API
sigue funcionando.
"""

from typing import Optional

from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import text
from sqlalchemy.orm import Session

from src.config.database import get_db
from src.middleware.chequea_medio import (
    dame_mascota_ahorita,
    dame_usuario_ahorita,
    pasen_contexto_opcional,
)
from src.routes.adjuntos import cliente_oodb
from src.services import ayuda_servicio
from src.services.oodb import ClienteOodb, OodbError

router = APIRouter(prefix="/api", tags=["Ayuda"])

TEMAS = ("cuenta", "privacidad", "mensajeria", "reportes", "historias", "otro")
PLAZO_HORAS = 48


class Feedback(BaseModel):
    valor: str = Field(..., max_length=2)


class SolicitudSoporte(BaseModel):
    tema: str = Field(..., max_length=40)
    correo: EmailStr
    asunto: str = Field(..., min_length=3, max_length=200)
    descripcion: str = Field(..., min_length=10, max_length=4000)
    privacidad: bool = True
    # La captura es opcional; se ancla en la OODB después de crear la solicitud.
    adjunto: Optional[dict] = None


@router.get("/ayuda")
def ver_centro(
    q: Optional[str] = Query(None, max_length=120),
    categoria: Optional[str] = Query(None, max_length=40),
) -> dict:
    """Categorías, populares y resultados de la búsqueda."""

    return ayuda_servicio.centro(q=q, categoria=categoria)


@router.get("/ayuda/{slug}")
def ver_articulo(
    slug: str,
    contexto: Optional[dict] = Depends(pasen_contexto_opcional),
) -> dict:
    """Un artículo con sus relacionados y el feedback ya enviado."""

    return ayuda_servicio.articulo(
        db=None, slug=slug, mascota_id=(contexto or {}).get("mascota_id")
    )


@router.post("/ayuda/{slug}/feedback")
def enviar_feedback(
    slug: str,
    datos: Feedback,
    contexto: dict = Depends(dame_mascota_ahorita),
) -> dict:
    """Guarda si el artículo sirvió."""

    return ayuda_servicio.registrar_feedback(
        articulo_slug=slug, mascota_id=contexto["mascota_id"], valor=datos.valor
    )


@router.get("/soporte")
def ver_soporte(
    db: Session = Depends(get_db),
    usuario_id: int = Depends(dame_usuario_ahorita),
    contexto: dict = Depends(dame_mascota_ahorita),
) -> dict:
    """Mis solicitudes de soporte y los temas disponibles."""

    filas = db.execute(
        text(
            """
            SELECT t.id, t.asunto, t.tema, t.estado, t.creado_en, t.cerrada_en
              FROM TICKET_SOPORTE t
             WHERE t.usuario_id = :usuario
             ORDER BY t.creado_en DESC, t.id DESC
             LIMIT 30
            """
        ),
        {"usuario": usuario_id},
    ).fetchall()

    return {
        "temas": TEMAS,
        "plazoHoras": PLAZO_HORAS,
        "tickets": [
            {
                "id": str(fila[0]),
                "numero": f"#{fila[0]}",
                "asunto": fila[1],
                "tema": fila[2],
                "estado": fila[3],
                "creadoEn": fila[4].isoformat() if fila[4] else None,
                "cerradaEn": fila[5].isoformat() if fila[5] else None,
            }
            for fila in filas
        ],
    }


@router.post("/soporte", status_code=status.HTTP_201_CREATED)
async def crear_solicitud(
    datos: SolicitudSoporte,
    db: Session = Depends(get_db),
    usuario_id: int = Depends(dame_usuario_ahorita),
    contexto: dict = Depends(dame_mascota_ahorita),
    oodb: ClienteOodb = Depends(cliente_oodb),
) -> dict:
    """Abre una solicitud de soporte con su plazo estimado."""

    tema = (datos.tema or "").strip().lower()

    if tema not in TEMAS:
        from fastapi import HTTPException

        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Ese tema de soporte no existe.",
        )

    if not datos.privacidad:
        from fastapi import HTTPException

        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Hay que aceptar el aviso de privacidad para enviar la solicitud.",
        )

    db.execute(
        text(
            """
            INSERT INTO TICKET_SOPORTE
                (usuario_id, mascota_id, tema, correo_contacto, asunto, descripcion,
                 privacidad_aceptada_en)
            VALUES (:usuario, :mascota, :tema, :correo, :asunto, :descripcion, NOW())
            """
        ),
        {
            "usuario": usuario_id,
            "mascota": contexto["mascota_id"],
            "tema": tema,
            "correo": str(datos.correo),
            "asunto": datos.asunto.strip(),
            "descripcion": datos.descripcion.strip(),
        },
    )
    nuevo = db.execute(text("SELECT LAST_INSERT_ID()")).scalar()
    db.commit()

    aviso = None
    adjunto = datos.adjunto or {}

    if adjunto.get("url"):
        try:
            await oodb.anclar("TICKET_SOPORTE", int(nuevo), datos.descripcion)
            await oodb.adjuntar(
                "TICKET_SOPORTE",
                int(nuevo),
                "IMAGEN",
                adjunto["url"],
                posicion=1,
                duracion=None,
            )
        except OodbError as error:
            aviso = f"La solicitud se abrió, pero la captura no: {error}"

    return {
        "ticket": {
            "id": str(nuevo),
            "numero": f"#{nuevo}",
            "estado": "ABIERTA",
            "tema": tema,
            "asunto": datos.asunto.strip(),
            "adjunto": adjunto or None,
        },
        "plazoHoras": PLAZO_HORAS,
        "aviso": aviso,
    }


@router.post("/soporte/{ticket_id}/reabrir")
def reabrir(
    ticket_id: int,
    db: Session = Depends(get_db),
    usuario_id: int = Depends(dame_usuario_ahorita),
) -> dict:
    """Reabre dentro de los 30 días siguientes al cierre."""

    from fastapi import HTTPException

    fila = db.execute(
        text(
            """
            SELECT estado, cerrada_en FROM TICKET_SOPORTE
             WHERE id = :id AND usuario_id = :usuario
            """
        ),
        {"id": ticket_id, "usuario": usuario_id},
    ).fetchone()

    if not fila:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No encontramos esa solicitud.",
        )

    estado, cerrada_en = fila

    if estado != "CERRADA":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Esa solicitud no está cerrada.",
        )

    from datetime import datetime, timedelta

    if cerrada_en and cerrada_en < datetime.now() - timedelta(days=30):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="El plazo para reabrir venció: son 30 días desde el cierre.",
        )

    db.execute(
        text(
            "UPDATE TICKET_SOPORTE SET estado = 'ABIERTA', cerrada_en = NULL WHERE id = :id"
        ),
        {"id": ticket_id},
    )
    db.commit()

    return {"ticket": {"id": str(ticket_id), "estado": "ABIERTA"}}


@router.get("/legal/{slug}")
def ver_documento_legal(slug: str) -> dict:
    """Términos, privacidad y normas: la versión vigente desde PostgreSQL."""

    from src.services import legal_servicio

    return legal_servicio.documento(slug)
