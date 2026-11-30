"""Panel editorial del centro de ayuda (`docs/api.md` §10).

Escribir aquí es escritura en PostgreSQL, no en MariaDB. Las categorías se
declaran **antes** que `/ayuda/{articulo_id}` para que la ruta literal no la
capture el parámetro.
"""

from typing import Optional

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field

from src.middleware.autorizacion import dame_rol
from src.services import ayuda_servicio

router = APIRouter(prefix="/api/admin/ayuda", tags=["Panel de ayuda"])

ROLES_AYUDA = ("ADMIN", "EDITOR")


class ArticuloEntrada(BaseModel):
    """Los nombres son los que manda el editor del panel (`categoriaId`,
    `minutos`); el slug de la categoría también se acepta."""

    slug: str = Field(..., min_length=3, max_length=120)
    titulo: str = Field(..., min_length=3, max_length=200)
    categoriaId: Optional[str] = Field(None, max_length=60)
    categoria: Optional[str] = Field(None, max_length=60)
    resumen: Optional[str] = Field(None, max_length=500)
    contenido: str = Field("", max_length=20000)
    estado: Optional[str] = Field(None, max_length=20)
    minutos: Optional[int] = Field(None, ge=1, le=30)
    minutos_lectura: Optional[int] = Field(None, ge=1, le=30)
    orden: Optional[int] = Field(None, ge=0)


class EstadoArticulo(BaseModel):
    estado: str = Field(..., max_length=20)


class CategoriaEntrada(BaseModel):
    id: Optional[str] = Field(None, max_length=20)
    slug: str = Field(..., min_length=3, max_length=60)
    nombre: str = Field(..., min_length=3, max_length=120)
    descripcion: Optional[str] = Field(None, max_length=255)
    orden: Optional[int] = Field(None, ge=0)
    activa: bool = True
    activo: Optional[bool] = None


class Movimiento(BaseModel):
    direction: str = Field(..., max_length=5)


@router.get("/categorias")
def ver_categorias(_: int = Depends(dame_rol(*ROLES_AYUDA))) -> dict:
    return ayuda_servicio.listar_categorias()


@router.post("/categorias")
def guardar_categoria(
    datos: CategoriaEntrada,
    _: int = Depends(dame_rol(*ROLES_AYUDA)),
) -> dict:
    return ayuda_servicio.guardar_categoria(datos.model_dump())


@router.post("/categorias/{categoria_id}/alternar")
def alternar_categoria(
    categoria_id: int,
    _: int = Depends(dame_rol(*ROLES_AYUDA)),
) -> dict:
    return ayuda_servicio.alternar_categoria(categoria_id)


@router.post("/categorias/{categoria_id}/mover")
def mover_categoria(
    categoria_id: int,
    datos: Movimiento,
    _: int = Depends(dame_rol(*ROLES_AYUDA)),
) -> dict:
    return ayuda_servicio.mover_categoria(categoria_id, datos.direction)


@router.get("")
def ver_articulos(
    q: Optional[str] = Query(None, max_length=120),
    categoria: Optional[str] = Query(None, max_length=60),
    estado: Optional[str] = Query(None, max_length=20),
    page: int = Query(1, ge=1),
    _: int = Depends(dame_rol(*ROLES_AYUDA)),
) -> dict:
    return ayuda_servicio.listar_articulos(
        q=q, categoria=categoria, estado=estado, pagina=page
    )


@router.post("")
def guardar_articulo(
    datos: ArticuloEntrada,
    quien: int = Depends(dame_rol(*ROLES_AYUDA)),
) -> dict:
    return ayuda_servicio.guardar_articulo(datos.model_dump(), autor_usuario_id=quien)


@router.get("/{articulo_id}")
def ver_articulo(
    articulo_id: int,
    _: int = Depends(dame_rol(*ROLES_AYUDA)),
) -> dict:
    return ayuda_servicio.dame_articulo(articulo_id)


@router.post("/{articulo_id}/estado")
def cambiar_estado(
    articulo_id: int,
    datos: EstadoArticulo,
    _: int = Depends(dame_rol(*ROLES_AYUDA)),
) -> dict:
    return ayuda_servicio.cambiar_estado_articulo(articulo_id, datos.estado)
