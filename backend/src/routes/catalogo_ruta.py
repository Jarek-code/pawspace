"""Catálogo de especies y razas.

El registro de una mascota necesita elegir especie (obligatoria) y raza
(opcional). El catálogo vive en `ESPECIE` y `RAZA`; aquí se lee y se amplía,
porque si la especie no está la persona no puede terminar el onboarding.
"""

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import func
from sqlalchemy.orm import Session

from src.config.database import get_db
from src.middleware.chequea_medio import dame_usuario_ahorita
from src.models.MASCOTA import Especie, Raza

router = APIRouter(prefix="/api", tags=["Catalogo"])


class EspecieNueva(BaseModel):
    nombre: str = Field(..., min_length=2, max_length=100)
    raza: Optional[str] = Field(None, max_length=100)

    @field_validator("nombre", "raza")

    @classmethod

    def limpio(cls, valor: Optional[str]) -> Optional[str]:

        if valor is None:
            return None

        return " ".join(valor.split())


@router.get("/especies")
def listar_especies(db: Session = Depends(get_db)) -> dict:
    """Catálogo con sus razas, que es lo que necesita el formulario."""

    especies = db.query(Especie).order_by(Especie.nombre.asc()).all()
    razas: dict[int, list[str]] = {}

    for fila in db.query(Raza).order_by(Raza.nombre.asc()).all():
        razas.setdefault(fila.especie_id, []).append(fila.nombre)

    return {
        "especies": [
            {
                "id": especie.id,
                "nombre": especie.nombre,
                "razas": razas.get(especie.id, []),
            }
            for especie in especies
        ]
    }


@router.post("/especies", status_code=status.HTTP_201_CREATED)
def agregar_especie(
    datos: EspecieNueva,
    db: Session = Depends(get_db),
    _: int = Depends(dame_usuario_ahorita),
) -> dict:
    """Agrega la especie que falta y, si viene, su primera raza."""

    nombre = datos.nombre.strip()

    existente = (
        db.query(Especie)
        .filter(func.lower(Especie.nombre) == nombre.lower())
        .first()
    )

    if existente:
        especie = existente
    else:
        especie = Especie(nombre=nombre)
        db.add(especie)
        db.flush()

    raza_creada = None

    if datos.raza:
        repetida = (
            db.query(Raza)
            .filter(
                Raza.especie_id == especie.id,
                func.lower(Raza.nombre) == datos.raza.lower(),
            )
            .first()
        )

        if not repetida:
            raza_creada = Raza(especie_id=especie.id, nombre=datos.raza)
            db.add(raza_creada)
            db.flush()

    db.commit()

    return {
        "especie": {
            "id": especie.id,
            "nombre": especie.nombre,
            "raza": raza_creada.nombre if raza_creada else None,
            "raza_id": raza_creada.id if raza_creada else None,
            "creada": existente is None,
        }
    }
