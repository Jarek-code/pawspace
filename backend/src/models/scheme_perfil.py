from datetime import date
from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator


class PerfilActualizar(BaseModel):
    """Lo que se puede editar de la ficha de la propia mascota.

    El handle se llama `usuario` porque así lo manda el frontend; el avatar y la
    portada llegan ya subidos a la OODB, como el resto de medios.
    """

    nombre: Optional[str] = Field(None, min_length=1, max_length=100)
    usuario: Optional[str] = Field(None, max_length=50)
    bio: Optional[str] = Field(None, max_length=1000)
    especie_id: Optional[int] = Field(None, gt=0)
    raza_id: Optional[int] = Field(None, gt=0)
    # La especie y la raza también viajan por nombre: si no están en el catálogo
    # se crean al guardar, sin pasar por moderación.
    especie: Optional[str] = Field(None, max_length=100)
    raza: Optional[str] = Field(None, max_length=100)
    sexo: Optional[str] = Field(None, max_length=20)

    @field_validator("sexo")
    @classmethod
    def sexo_en_letra(cls, valor: Optional[str]) -> Optional[str]:
        from src.services.mascota_servicio import sexo_a_columna

        return sexo_a_columna(valor)

    @field_validator("fechaNacimiento", mode="before")
    @classmethod
    def fecha_vacia(cls, valor):
        """El formulario manda cadena vacía cuando no hay fecha: se guarda nula.

        Sin esto, guardar cualquier otro campo de una mascota sin fecha de
        nacimiento devolvía 422 y el perfil no se podía editar.
        """

        if isinstance(valor, str) and not valor.strip():
            return None

        return valor

    fechaNacimiento: Optional[date] = None
    privacidad: Optional[Literal["publico", "privado"]] = None
    avatar: Optional[str] = Field(None, max_length=2048)
    portada: Optional[str] = Field(None, max_length=2048)
    sitio_web: Optional[str] = Field(None, max_length=255)

    @field_validator("usuario")

    @classmethod

    def sin_arroba(cls, valor: Optional[str]) -> Optional[str]:

        if valor is None:
            return None

        return valor.strip().lstrip("@") or None


class ReportarPerfil(BaseModel):
    categoria: str = Field("OTRO", max_length=40)
    detalle: Optional[str] = Field(None, max_length=2000)
