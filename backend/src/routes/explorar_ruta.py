"""Explorar y búsqueda (`docs/api.md` §5)."""

from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from src.config.database import get_db
from src.middleware.chequea_medio import dame_mascota_ahorita
from src.services import explorar_servicio

router = APIRouter(prefix="/api", tags=["Explorar"])


@router.get("/explorar")
def ver_explorar(
    db: Session = Depends(get_db),
    contexto: dict = Depends(dame_mascota_ahorita),
) -> dict:
    """Tendencias, categorías por especie y sugerencias."""

    return explorar_servicio.explorar(db, contexto["mascota_id"])


@router.get("/buscar")
def buscar(
    q: Optional[str] = Query(None, max_length=120),
    especie: Optional[str] = Query(None, max_length=60),
    raza: Optional[str] = Query(None, max_length=60),
    orden: str = Query("relevancia", max_length=20),
    db: Session = Depends(get_db),
    contexto: dict = Depends(dame_mascota_ahorita),
) -> dict:
    """Mascotas, publicaciones y etiquetas; sin tildes ni mayúsculas."""

    return explorar_servicio.buscar(
        db=db,
        mascota_id=contexto["mascota_id"],
        q=q,
        especie=especie,
        raza=raza,
        orden=orden,
    )
