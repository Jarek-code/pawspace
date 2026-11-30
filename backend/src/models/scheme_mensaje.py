from typing import List, Optional

from pydantic import BaseModel, Field, field_validator, model_validator

MAXIMO_ADJUNTOS = 4


class AdjuntoMensaje(BaseModel):
    tipo: str = Field("IMAGEN", max_length=10)
    url: str = Field(..., min_length=8, max_length=2048)
    posicion: int = Field(1, ge=1, le=MAXIMO_ADJUNTOS)
    duracion: Optional[int] = Field(None, ge=1, le=60)

    @field_validator("tipo")

    @classmethod

    def tipo_valido(cls, valor: str) -> str:

        limpio = valor.strip().upper()

        if limpio not in ("IMAGEN", "VIDEO"):
            raise ValueError("Un mensaje lleva imágenes o vídeos.")

        return limpio


class MensajeNuevo(BaseModel):
    texto: Optional[str] = Field(None, max_length=2000)
    adjunto: Optional[AdjuntoMensaje] = None
    adjuntos: List[AdjuntoMensaje] = Field(default_factory=list)
    clave_cliente: Optional[str] = Field(None, max_length=36)

    @field_validator("texto")

    @classmethod

    def texto_limpio(cls, valor: Optional[str]) -> Optional[str]:

        if valor is None:
            return None

        return valor.strip() or None

    @model_validator(mode="after")

    def exigir_contenido(self):

        if self.adjunto is not None and not self.adjuntos:
            self.adjuntos = [self.adjunto]

        if not self.texto and not self.adjuntos:
            raise ValueError("Escribe algo o adjunta un archivo.")

        if len(self.adjuntos) > MAXIMO_ADJUNTOS:
            raise ValueError(
                f"Un mensaje admite como máximo {MAXIMO_ADJUNTOS} archivos."
            )

        for adjunto in self.adjuntos:
            if adjunto.tipo == "VIDEO" and not adjunto.duracion:
                raise ValueError("Un vídeo necesita duración.")

        return self
