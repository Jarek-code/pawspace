"""Catálogo de especies y razas: búsqueda por nombre y alta al vuelo.

Las pantallas piden la especie y la raza por su nombre —es lo que la persona
escribe—, así que el backend las resuelve aquí. Si el nombre no está en el
catálogo se crea en el momento: nadie tiene que esperar a que moderación agregue
«ajolote» o «pollo bantam» para terminar de registrar a su mascota.

`ESPECIE` y `RAZA` son tablas replicadas y sin fragmentar (no llevan clave de
paridad), así que un alta aquí se propaga a los demás nodos como cualquier otra.
"""

from __future__ import annotations

from typing import Optional

from sqlalchemy import func
from sqlalchemy.orm import Session

from src.models.MASCOTA import Especie, Raza


def _limpio(valor: Optional[str]) -> Optional[str]:
    if valor is None:
        return None

    return " ".join(str(valor).split()) or None


def buscar_especie(db: Session, nombre: str) -> Optional[Especie]:
    limpio = _limpio(nombre)

    if not limpio:
        return None

    return (
        db.query(Especie)
        .filter(func.lower(Especie.nombre) == limpio.lower())
        .first()
    )


def resolver_especie(
    db: Session, especie_id: Optional[int] = None, nombre: Optional[str] = None
) -> Optional[int]:
    """La especie por id o por nombre, creándola si el nombre es nuevo."""

    if especie_id:
        return int(especie_id)

    limpio = _limpio(nombre)

    if not limpio:
        return None

    existente = buscar_especie(db, limpio)

    if existente:
        return existente.id

    creada = Especie(nombre=limpio)
    db.add(creada)
    db.flush()

    return creada.id


def resolver_raza(
    db: Session,
    especie_id: Optional[int],
    raza_id: Optional[int] = None,
    nombre: Optional[str] = None,
) -> Optional[int]:
    """La raza por id o por nombre dentro de su especie, creándola si falta."""

    if raza_id:
        return int(raza_id)

    limpio = _limpio(nombre)

    if not limpio or not especie_id:
        return None

    existente = (
        db.query(Raza)
        .filter(
            Raza.especie_id == especie_id,
            func.lower(Raza.nombre) == limpio.lower(),
        )
        .first()
    )

    if existente:
        return existente.id

    creada = Raza(especie_id=especie_id, nombre=limpio)
    db.add(creada)
    db.flush()

    return creada.id
