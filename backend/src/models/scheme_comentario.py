from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, Field, field_validator

class comentario_crear(BaseModel):
    texto: str = Field(..., min_length=1, max_length=5000)
    comentario_padre_id: Optional[int] = Field(
        None, gt=0, descripcion="ID del comentario al que se responde."
    )

    @field_validator("texto")
    @classmethod
    def validar_texto_no_vacio(cls, valor:str) -> str:
        texto_limpio = valor.strip()
        if not texto_limpio:
            raise ValueError("El texto del comentario no puede estar vacio")
        return texto_limpio

class comentario_respuesta(BaseModel):
    id: int
    publicacion_id: int
    mascota_id: int
    comentario_padre_id: Optional[int]
    texto: str
    fijado_en: Optional[datetime]
    creado_en: datetime
    actualizado_en: datetime
    mensaje: str

class comentario_fijado_respuesta(BaseModel):
    id: int
    publicacion_id: int
    fijado: bool
    fijado_en: Optional[datetime]
    mensaje: str

class comentario_eliminado_respuesta(BaseModel):
    id: int
    publicacion_id: int
    mensaje: str

class autor_comentario_resumen(BaseModel):
    id: int
    nombre: str
    nombre_usuario: str
    foto_perfil_url: Optional[str]
    verificada: bool

class comentario_hilo_item(BaseModel):
    id: int
    publicacion_id: int
    comentario_padre_id: Optional[int]
    autor: Optional[autor_comentario_resumen]
    texto: Optional[str]
    fijado: bool
    fijado_en: Optional[datetime]
    editado: bool
    eliminado: bool
    creado_en: datetime
    actualizado_en: datetime
    respuestas: List["comentario_hilo_item"] = Field(default_factory=list)

comentario_hilo_item.model_rebuild()

class comentarios_publicacion_respuesta(BaseModel):
    publicacion_id: int
    comentarios: List[comentario_hilo_item]
    next_cursor: Optional[str]
    has_more: bool
