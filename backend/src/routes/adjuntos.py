"""Rutas de adjuntos: el puente entre FastAPI y el servicio de la OODB."""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile, status
from pydantic import BaseModel, Field

from src.config.config import settings
from ..services.oodb import ClienteOodb, OodbError

# El prefijo lleva /api porque el frontend solo reenvia al backend lo que entra
# por /api/ (nginx y el proxy de Vite): sin el, los adjuntos quedan inalcanzables.
router = APIRouter(prefix="/api/adjuntos", tags=["adjuntos"])

# Ruta pública con la que el frontend pide los archivos al backend.
#
# La URL que se devuelve es absoluta (`PUBLIC_URL` + esta ruta): la OODB exige
# `http://` o `https://` al anclar un adjunto, así que no puede guardarse una
# ruta relativa. El origen que se anuncia aquí es el que la política de
# contenido del frontend permite para las imágenes.
RUTA_PUBLICA = "/api/adjuntos/archivo"

# Fotos sueltas (avatar de la persona, foto y portada de la mascota): no cuelgan
# de ninguna fila, así que se guardan sin ancla y se devuelve su URL.
TIPOS_SUELTOS = ("image/jpeg", "image/png", "image/webp", "image/gif")
# El navegador comprime las fotos antes de subirlas (quedan en unos cientos de
# KB), así que este tope es de cordura. Se queda por debajo del máximo que acepta
# la OODB (64 MB) para no prometer lo que el almacén va a rechazar.
TOPE_SUELTO = 20 * 1024 * 1024


def cliente_oodb() -> ClienteOodb:
    """Cliente del servicio; se sustituye en las pruebas."""
    return ClienteOodb()


class AdjuntoNuevo(BaseModel):
    """Cuerpo para colgar un archivo."""

    tipo: str = Field(pattern="^(IMAGEN|VIDEO|imagen|video)$")
    url: str = Field(min_length=8, max_length=2048)
    posicion: int = Field(default=1, ge=1)
    duracion: Optional[int] = Field(default=None, ge=1, le=3600)


def _traducir(error: OodbError) -> HTTPException:
    codigo = error.codigo or status.HTTP_503_SERVICE_UNAVAILABLE
    if codigo >= 500:
        codigo = status.HTTP_503_SERVICE_UNAVAILABLE
    return HTTPException(status_code=codigo, detail=str(error))


@router.get("/salud")
async def salud(oodb: ClienteOodb = Depends(cliente_oodb)) -> dict:
    """Estado del almacén de objetos."""
    try:
        return await oodb.resumen()
    except OodbError as error:
        raise _traducir(error) from error


@router.post("/archivo", status_code=status.HTTP_201_CREATED)
async def subir_suelto(
    archivo: UploadFile = File(...),
    oodb: ClienteOodb = Depends(cliente_oodb),
) -> dict:
    """Sube una imagen sin anclarla a ninguna fila y devuelve su URL.

    Sirve para lo que no vive en la OODB como adjunto de contenido: la foto de
    la persona y la foto o la portada de una mascota. El navegador manda el
    archivo ya comprimido; aquí sólo se valida el tipo y el tamaño.
    """

    tipo = (archivo.content_type or "").lower()

    if tipo not in TIPOS_SUELTOS:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Sólo se admiten imágenes JPEG, PNG, WebP o GIF.",
        )

    contenido = await archivo.read()

    if not contenido:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="El archivo está vacío.",
        )

    if len(contenido) > TOPE_SUELTO:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="La imagen supera los 20 MB.",
        )

    try:
        subido = await oodb.subir(contenido, tipo)
    except OodbError as error:
        raise _traducir(error) from error

    return {
        "url": f"{settings.PUBLIC_URL.rstrip('/')}{RUTA_PUBLICA}/{subido['nombre']}",
        "nombre": subido["nombre"],
        "tipo": subido.get("tipo"),
        "bytes": len(contenido),
    }


@router.get("/archivo/{nombre}")
async def archivo(
    nombre: str,
    oodb: ClienteOodb = Depends(cliente_oodb),
) -> Response:
    """Sirve un archivo guardado en la OODB."""
    try:
        contenido, tipo = await oodb.archivo(nombre)
    except OodbError as error:
        raise _traducir(error) from error
    return Response(content=contenido, media_type=tipo)


@router.post("/{tabla}/{registro_id}/subir", status_code=status.HTTP_201_CREATED)
async def subir(
    tabla: str,
    registro_id: int,
    archivo: UploadFile = File(...),
    posicion: int = Form(1),
    duracion: Optional[int] = Form(None),
    oodb: ClienteOodb = Depends(cliente_oodb),
) -> dict:
    """Recibe un archivo, lo guarda en la OODB y lo cuelga del contenido."""
    contenido = await archivo.read()
    try:
        subido = await oodb.subir(contenido, archivo.content_type or "")
        url = f"{settings.PUBLIC_URL.rstrip('/')}{RUTA_PUBLICA}/{subido['nombre']}"
        if subido.get("tipo") == "VIDEO":
            if duracion is None:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="un vídeo necesita duración",
                )
            adjunto = await oodb.adjuntar(
                tabla.upper(), registro_id, "VIDEO", url, posicion, duracion
            )
        else:
            adjunto = await oodb.adjuntar(
                tabla.upper(), registro_id, "IMAGEN", url, posicion, None
            )
    except OodbError as error:
        raise _traducir(error) from error
    return {**adjunto, "url": url, "nombre": subido["nombre"]}


@router.post("/{tabla}/{registro_id}", status_code=status.HTTP_201_CREATED)
async def anclar(
    tabla: str,
    registro_id: int,
    texto: Optional[str] = None,
    oodb: ClienteOodb = Depends(cliente_oodb),
) -> dict:
    """Ancla una publicación, historia o comentario recién creado."""
    try:
        return await oodb.anclar(tabla.upper(), registro_id, texto)
    except OodbError as error:
        raise _traducir(error) from error


@router.get("/{tabla}/{registro_id}")
async def listar(
    tabla: str,
    registro_id: int,
    oodb: ClienteOodb = Depends(cliente_oodb),
) -> dict:
    """Contenido anclado con sus adjuntos."""
    try:
        return await oodb.contenido(tabla.upper(), registro_id)
    except OodbError as error:
        raise _traducir(error) from error


@router.post("/{tabla}/{registro_id}/archivos", status_code=status.HTTP_201_CREATED)
async def colgar(
    tabla: str,
    registro_id: int,
    adjunto: AdjuntoNuevo,
    oodb: ClienteOodb = Depends(cliente_oodb),
) -> dict:
    """Cuelga una imagen o un vídeo del contenido."""
    try:
        return await oodb.adjuntar(
            tabla.upper(),
            registro_id,
            adjunto.tipo,
            adjunto.url,
            adjunto.posicion,
            adjunto.duracion,
        )
    except OodbError as error:
        raise _traducir(error) from error


@router.delete("/{tabla}/{registro_id}")
async def borrar(
    tabla: str,
    registro_id: int,
    oodb: ClienteOodb = Depends(cliente_oodb),
) -> dict:
    """Borra el contenido y sus adjuntos; se llama al eliminar la fila."""
    try:
        return await oodb.borrar(tabla.upper(), registro_id)
    except OodbError as error:
        raise _traducir(error) from error
