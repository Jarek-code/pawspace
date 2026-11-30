from pydantic import BaseModel, Field, field_validator, model_validator
from datetime import datetime
from typing import Literal, Optional, List

# Los archivos no viajan en MariaDB: el cliente los deja en la OODB (o los sube
# por /api/adjuntos) y aquí llega su URL, que se ancla a la fila recién creada.
MAXIMO_ADJUNTOS = 10


class AdjuntoEntrada(BaseModel):
    tipo: Literal["IMAGEN", "VIDEO", "imagen", "video"]
    url: str = Field(..., min_length=8, max_length=2048)
    alt: Optional[str] = Field(None, max_length=255)
    posicion: int = Field(1, ge=1, le=MAXIMO_ADJUNTOS)
    duracion: Optional[int] = Field(None, ge=1, le=3600)

    @field_validator("tipo")

    @classmethod

    def tipo_en_mayusculas(cls, valor: str) -> str:
        return valor.upper()


class publicacion_crear(BaseModel):
    # Una publicación puede ser sólo texto, sólo archivo o las dos cosas.
    texto: Optional[str] = Field(None, max_length=5000)

    media: List[AdjuntoEntrada] = Field(default_factory=list)

    @field_validator("media", mode="before")

    @classmethod

    def media_nula_es_lista(cls, valor):
        """Un `media: null` es «sin adjuntos».

        El compositor mandaba null cuando no había foto y el esquema esperaba una
        lista: la respuesta era 422 con «Input should be a valid list». Se acepta
        el nulo para no romper a un cliente que todavía lo envíe así.
        """

        if valor is None:
            return []

        return valor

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
            raise ValueError("La publicación necesita texto o un archivo.")

        if len(self.media) > MAXIMO_ADJUNTOS:
            raise ValueError(f"Una publicación admite como máximo {MAXIMO_ADJUNTOS} archivos.")

        for adjunto in self.media:
            if adjunto.tipo == "VIDEO" and not adjunto.duracion:
                raise ValueError("Un vídeo necesita duración.")

        return self


class publicacion_respuesta(BaseModel):
    id: int
    texto: Optional[str] = None
    # Se devuelven tal como quedaron anclados; si la OODB no responde, `adjuntos`
    # viene vacío y `aviso` explica que la publicación sí se guardó.
    adjuntos: List[AdjuntoEntrada] = Field(default_factory=list)
    aviso: Optional[str] = None
    mensaje: str


class publicacion_editar(BaseModel):
    texto: str = Field(..., min_length=1, max_length=5000)

    @field_validator("texto")

    @classmethod

    def validar_texto_no_vacio(cls, valor: str) -> str:

        texto_limpio = valor.strip()

        if not texto_limpio:
            raise ValueError("El texto de la publicación no puede estar vacío.")
        return texto_limpio


class publicacion_editar_respuesta(BaseModel):
    id: int
    texto: str
    actualizado_en: datetime
    mensaje: str


class publicacion_compartir(BaseModel):
    texto: Optional[str] = Field(None, max_length=5000)

    @field_validator("texto")
    
    @classmethod
    
    def normalizar_texto_opcional(cls, valor: Optional[str]) -> Optional[str]:
        
        if valor is None:
            return None
        texto_limpio = valor.strip()
        return texto_limpio if texto_limpio else None

class publicacion_compartir_respuesta(BaseModel):
    id: int
    mascota_id: int
    publicacion_origen_id: int
    texto: Optional[str]
    mensaje: str

class publicacion_muro(BaseModel):
    id: int
    mascota_id: int
    publicacion_origen_id: Optional[int]
    texto: Optional[str]
    editada: bool
    creado_en: datetime
    actualizado_en: datetime

class publicacion_muro_respuesta(BaseModel):
    mascota_id: int
    publicaciones: List[publicacion_muro]
    next_cursor: Optional[str]
    has_more: bool