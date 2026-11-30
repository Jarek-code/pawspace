from typing import List, Literal, Optional

from pydantic import BaseModel, Field, field_validator, model_validator

MAXIMO_ADJUNTOS = 1


class AdjuntoHistoria(BaseModel):
    """La OODB admite imagen y vídeo en las historias; el vídeo pide duración."""

    tipo: str = Field("IMAGEN", max_length=10)
    url: str = Field(..., min_length=8, max_length=2048)
    alt: Optional[str] = Field(None, max_length=255)
    duracion: Optional[int] = Field(None, ge=1, le=60)

    @field_validator("tipo")

    @classmethod

    def tipo_valido(cls, valor: str) -> str:

        limpio = valor.strip().upper()

        if limpio not in ("IMAGEN", "VIDEO"):
            raise ValueError("Una historia lleva una imagen o un vídeo.")

        return limpio


class HistoriaCrear(BaseModel):
    texto: Optional[str] = Field(None, max_length=500)
    audiencia: Literal["PUBLICO", "SEGUIDORES", "SOLO_YO"] = "PUBLICO"
    permite_respuestas: bool = True
    media: List[AdjuntoHistoria] = Field(default_factory=list)

    @field_validator("media", mode="before")

    @classmethod

    def media_nula_es_lista(cls, valor):
        """Un `media: null` es «sin adjuntos»; la historia se valida después."""

        return [] if valor is None else valor

    @field_validator("texto")

    @classmethod

    def texto_limpio(cls, valor: Optional[str]) -> Optional[str]:

        if valor is None:
            return None

        return valor.strip() or None

    @model_validator(mode="after")

    def exigir_media(self):

        if not self.media:
            raise ValueError("Elige una foto o un vídeo para tu historia.")

        if len(self.media) > MAXIMO_ADJUNTOS:
            raise ValueError(
                f"Una historia lleva como máximo {MAXIMO_ADJUNTOS} archivo."
            )

        for adjunto in self.media:
            if adjunto.tipo == "VIDEO" and not adjunto.duracion:
                raise ValueError("Un vídeo necesita duración.")

        return self
