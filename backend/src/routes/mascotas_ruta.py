"""Rutas de mascotas en la forma que consume el frontend.

`/api/mascota` sigue existiendo con el alta y la selección de siempre; estas
rutas son las del contrato (`docs/api.md` §2) y no repiten lógica: el alta llama
a `Mascota_Controlador.crear_mascota`, la selección a `MascotaSeleccion` y la
lectura a `Mascota_Servicio`.
"""

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from src.config.database import get_db
from src.controllers.mascota_controlador import Mascota_Controlador
from src.middleware.chequea_medio import dame_sesion_ahorita, dame_usuario_ahorita
from src.models.scheme_c_mascota import MascotaCrear
from src.services.mascota_servicio import MascotaSeleccion, Mascota_Servicio

router = APIRouter(prefix="/api/mascotas", tags=["Mascotas"])


@router.get("")
def listar_mascotas(
    db: Session = Depends(get_db),
    usuario_id: int = Depends(dame_usuario_ahorita),
) -> dict:
    """Las mascotas que administra la cuenta. Es lo que llena D11 y el shell."""

    return {"mascotas": Mascota_Servicio.listar_mascotas(db, usuario_id)}


@router.post("", status_code=status.HTTP_201_CREATED)
def crear_mascota(
    mascota_in: MascotaCrear,
    db: Session = Depends(get_db),
    usuario_id: int = Depends(dame_usuario_ahorita),
) -> dict:
    """Crea la mascota y la vincula a la cuenta; devuelve la ficha completa."""

    creada = Mascota_Controlador.crear_mascota(mascota_in, usuario_id, db)

    return {
        "mascota": Mascota_Servicio.dame_mascota(db, creada["mascota_id"], usuario_id)
    }


@router.post("/{mascota_id}/seleccionar")
def seleccionar_mascota(
    mascota_id: int,
    db: Session = Depends(get_db),
    usuario_id: int = Depends(dame_usuario_ahorita),
    sesion_id: str = Depends(dame_sesion_ahorita),
) -> dict:
    """Fija la mascota activa en SESION: a partir de aquí la mascota actúa."""

    elegida = MascotaSeleccion.seleccion_mascota(
        db=db,
        usuario_id=usuario_id,
        mascota_id=mascota_id,
        sesion_id=sesion_id,
    )
    elegida["mascota_activa"]["handle"] = f"@{elegida['mascota_activa']['nombre_usuario']}"

    return elegida
