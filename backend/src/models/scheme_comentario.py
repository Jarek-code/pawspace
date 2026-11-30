from datetime import datetime
from typing import Optional, List, Literal
from pydantic import BaseModel, Field, field_validator, model_validator

# La OODB ancla los comentarios como COMENTARIO y sólo admite imagen: un
# comentario no lleva vídeo.
MAXIMO_ADJUNTOS_COMENTARIO = 4


class AdjuntoComentario(BaseModel):
    tipo: str = Field("IMAGEN", max_length=10)
    url: str = Field(..., min_length=8, max_length=2048)
    alt: Optional[str] = Field(None, max_length=255)
    posicion: int = Field(1, ge=1, le=MAXIMO_ADJUNTOS_COMENTARIO)

    @field_validator("tipo")
    @classmethod
    def solo_imagen(cls, valor: str) -> str:
        """Se valida aquí y no con `Literal` para poder explicarlo en español."""

        if valor.strip().upper() != "IMAGEN":
            raise ValueError("Un comentario sólo puede llevar imágenes.")

        return "IMAGEN"


class comentario_crear(BaseModel):
    # Un comentario puede ser sólo texto, sólo imagen o las dos cosas.
    texto: Optional[str] = Field(None, max_length=5000)
    comentario_padre_id: Optional[int] = Field(
        None, gt=0, descripcion="ID del comentario al que se responde."
    )
    media: List[AdjuntoComentario] = Field(default_factory=list)

    @field_validator("texto")
    @classmethod
    def validar_texto_no_vacio(cls, valor: Optional[str]) -> Optional[str]:
        if valor is None:
            return None
        texto_limpio = valor.strip()
        return texto_limpio or None

    @model_validator(mode="after")
    def exigir_contenido(self):
        if not self.texto and not self.media:
            raise ValueError("El comentario necesita texto o una imagen.")
        if len(self.media) > MAXIMO_ADJUNTOS_COMENTARIO:
            raise ValueError(
                f"Un comentario admite como máximo {MAXIMO_ADJUNTOS_COMENTARIO} imágenes."
            )
        return self

class comentario_respuesta(BaseModel):
    id: int
    publicacion_id: int
    mascota_id: int
    comentario_padre_id: Optional[int]
    texto: str
    fijado_en: Optional[datetime]
    creado_en: datetime
    actualizado_en: datetime
    adjuntos: List[AdjuntoComentario] = Field(default_factory=list)
    aviso: Optional[str] = None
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
    media: List[AdjuntoComentario] = Field(default_factory=list)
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
