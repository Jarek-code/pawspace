from pydantic import BaseModel, EmailStr, Field, field_validator
from typing import Optional


class CuentaActualizar(BaseModel):
    """Lo que la pantalla de ajustes puede cambiar de la cuenta.

    Todos los campos son opcionales: la interfaz manda sólo lo que tocó.
    """

    nombre: Optional[str] = Field(None, min_length=1, max_length=255)
    email: Optional[EmailStr] = None
    usuario: Optional[str] = Field(None, max_length=50, description="Handle sin @.")
    telefono: Optional[str] = Field(None, max_length=32)
    ubicacion: Optional[str] = Field(None, max_length=210, description="Ciudad, país.")
    bio: Optional[str] = Field(None, max_length=300)
    avatar: Optional[str] = Field(None, max_length=2048)

    @field_validator("usuario")

    @classmethod

    def sin_arroba(cls, valor: Optional[str]) -> Optional[str]:

        if valor is None:
            return None

        limpio = valor.strip().lstrip("@")

        return limpio or None


class PrivacidadActualizar(BaseModel):
    """Permisos por mascota; todos opcionales, se guardan al instante."""

    perfilPublico: Optional[bool] = None
    mostrarUbicacion: Optional[bool] = None
    mensajesDesconocidos: Optional[bool] = None
    compartirHistorias: Optional[bool] = None


class FiltrosActualizar(BaseModel):
    """Filtros de contenido que el backend aplica al armar el feed."""

    ocultarComentariosOfensivos: Optional[bool] = None
    filtrarPalabrasClave: Optional[bool] = None
    ocultarCuentasSinFoto: Optional[bool] = None
    palabras: Optional[list[str]] = Field(None, max_length=200)

    @field_validator("palabras")

    @classmethod

    def palabras_limpias(cls, valor: Optional[list[str]]) -> Optional[list[str]]:

        if valor is None:
            return None

        limpias = []

        for palabra in valor:
            limpia = str(palabra).strip().lower()

            if limpia and limpia not in limpias:
                limpias.append(limpia[:60])

        return limpias


class ContrasenaCambiar(BaseModel):
    actual: str = Field(..., min_length=1, max_length=255)
    nueva: str = Field(..., min_length=8, max_length=255)

    @field_validator("nueva")

    @classmethod

    def distinta_de_la_actual(cls, valor: str, info) -> str:

        if not valor.strip():
            raise ValueError("La contraseña nueva no puede estar vacía.")

        return valor


class Apelacion(BaseModel):
    motivo: str = Field(..., min_length=1, max_length=2000)
