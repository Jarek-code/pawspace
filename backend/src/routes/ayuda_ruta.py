"""Centro de ayuda (`docs/api.md` §9): tres rutas del usuario y el soporte.

El contenido vive en PostgreSQL (`ayuda_servicio`); las solicitudes de soporte
viven en MariaDB (`TICKET_SOPORTE` + `TICKET_MENSAJE`). Si `AYUDA_URL` no está
configurado, estas rutas responden 503 con un mensaje claro: el resto de la API
sigue funcionando.
"""

from typing import Optional

from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import bindparam, text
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

# Los valores son los del ENUM de `TICKET_SOPORTE`: el formulario los manda de
# vuelta tal cual, así que no pueden diferir de la columna.
TEMAS = {
    "cuenta": "Cuenta y acceso",
    "privacidad": "Privacidad y seguridad",
    "mensajes": "Mensajería",
    "reportes": "Reportes y moderación",
    "historias": "Historias",
    "otro": "Otro",
}
PLAZO_HORAS = 48

# Lo que conviene tener a mano antes de escribir; es texto del producto.
ANTES_DE_ESCRIBIR = (
    "Revisa el centro de ayuda",
    "Incluye capturas o mensajes de error",
    "Indica qué dispositivo usas",
)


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


def _mis_solicitudes(db: Session, usuario_id: int) -> list[dict]:
    """Mis solicitudes con lo que pinta la lista: fecha, último movimiento y
    la cronología del hilo."""

    from src.services.feed_servicio import hace_texto

    tickets = db.execute(
        text(
            """
            SELECT t.id, t.asunto, t.tema, t.estado, t.descripcion, t.creado_en
              FROM TICKET_SOPORTE t
             WHERE t.usuario_id = :usuario
             ORDER BY t.creado_en DESC, t.id DESC
             LIMIT 30
            """
        ),
        {"usuario": usuario_id},
    ).fetchall()

    if not tickets:
        return []

    ids = [fila[0] for fila in tickets]
    mensajes: dict[int, list] = {ticket_id: [] for ticket_id in ids}

    for mensaje in db.execute(
        text(
            """
            SELECT ticket_id, autor_tipo, texto, creado_en
              FROM TICKET_MENSAJE
             WHERE ticket_id IN :ids
             ORDER BY creado_en ASC, id ASC
            """
        ).bindparams(bindparam("ids", expanding=True)),
        {"ids": ids},
    ).fetchall():
        mensajes[mensaje[0]].append(mensaje)

    lista = []

    for ticket_id, asunto, tema, estado, descripcion, creado in tickets:
        hilo = mensajes.get(ticket_id, [])
        ultimo = hilo[-1][2] if hilo else "Recibimos tu solicitud."

        lista.append(
            {
                "id": str(ticket_id),
                "asunto": asunto,
                "tema": (tema or "").lower(),
                "temaLabel": TEMAS.get((tema or "").lower(), tema),
                "estado": estado,
                "fecha": hace_texto(creado),
                "ultimoMovimiento": ultimo,
                "detalle": descripcion,
                "cronologia": [
                    {
                        "fecha": hace_texto(mensaje[3]),
                        "texto": mensaje[2],
                        "autor": "soporte" if mensaje[1] == "SOPORTE" else "tu",
                    }
                    for mensaje in hilo
                ],
            }
        )

    return lista


@router.get("/soporte")
def ver_soporte(
    db: Session = Depends(get_db),
    usuario_id: int = Depends(dame_usuario_ahorita),
    contexto: dict = Depends(dame_mascota_ahorita),
) -> dict:
    """El formulario de soporte y mis solicitudes."""

    return {
        "topics": [{"value": valor, "label": etiqueta} for valor, etiqueta in TEMAS.items()],
        "beforeWriting": list(ANTES_DE_ESCRIBIR),
        "responseTime": {
            "hours": f"{PLAZO_HORAS} h",
            "label": "Plazo estimado de respuesta",
            "schedule": "Días laborables",
        },
        "status": ayuda_servicio.estado(),
        "tickets": _mis_solicitudes(db, usuario_id),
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

    # El hilo empieza con lo que escribió la persona: es lo que se ve en la
    # cronología de la solicitud y en el panel de soporte.
    db.execute(
        text(
            """
            INSERT INTO TICKET_MENSAJE (ticket_id, autor_tipo, texto)
            VALUES (:ticket, 'USUARIO', :texto)
            """
        ),
        {"ticket": nuevo, "texto": datos.descripcion.strip()},
    )
    db.commit()

    # Acuse al correo de contacto: es la dirección que la persona escribió y
    # donde espera la respuesta.
    from src.services import correo

    correo.acuse_soporte(
        str(datos.correo),
        "",
        f"#{nuevo}",
        datos.asunto.strip(),
        PLAZO_HORAS,
    )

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

    solicitud = next(
        (item for item in _mis_solicitudes(db, usuario_id) if item["id"] == str(nuevo)),
        {
            "id": str(nuevo),
            "asunto": datos.asunto.strip(),
            "tema": tema,
            "temaLabel": TEMAS.get(tema),
            "estado": "ABIERTA",
            "fecha": "hace un momento",
            "ultimoMovimiento": "Recibimos tu solicitud.",
            "detalle": datos.descripcion.strip(),
            "cronologia": [],
        },
    )

    return {
        # La confirmación repite lo que la persona escribió y el plazo real.
        "ticket": {**solicitud, "adjunto": adjunto or None},
        "correo": str(datos.correo),
        "plazo": f"{PLAZO_HORAS} horas",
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

    return {"tickets": _mis_solicitudes(db, usuario_id)}


@router.get("/legal/{slug}")
def ver_documento_legal(slug: str) -> dict:
    """Términos, privacidad y normas: la versión vigente desde PostgreSQL."""

    from src.services import legal_servicio

    return legal_servicio.documento(slug)
