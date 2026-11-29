from datetime import datetime
from enum import Enum
from pydantic import BaseModel
from typing import List, Optional

class estado_segumiento(str, Enum):
    PENDIENTE = "PENDIENTE"
    ACEPTADO = "ACEPTADO"

class seguimiento_respuesta(BaseModel):
    seguidor_id: int
    seguido_id: int
    estado: estado_segumiento
    creado_en: datetime
    mensaje: str

    class Config:
        from_attributes = True


class solicitud_rechazada_respuesta(BaseModel):
    seguidor_id: int
    seguido_id: int
    mensaje:str

class bloqueado_respuesta(BaseModel):
    bloqueador_id: int
    bloqueado_id: int
    creado_en: datetime
    seguimientos_eliminados: int
    mensaje: str

    class Config:
        from_attributes = True

class desbloqueo_respuesta(BaseModel):
    bloqueador_id: int
    bloqueado_id: int
    mensaje: str

class mascota_resumen_seguidores(BaseModel):
    id: int
    nombre: str
    nombre_usuario: str
    foto_perfil_url: Optional[str]
    verificada: bool
    es_privada: bool
    vinculado_en: datetime

class lista_seguidores_respuesta(BaseModel):
    mascota_id: int
    items: List[mascota_resumen_seguidores]
    next_cursor: Optional[str]
    has_more: bool