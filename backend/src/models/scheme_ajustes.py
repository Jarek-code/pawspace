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
