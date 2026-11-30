from typing import Optional

from pydantic import BaseModel, EmailStr, Field


class ReenviarVerificacion(BaseModel):
    email: EmailStr


class CambiarCorreo(BaseModel):
    email_actual: EmailStr
    email_nuevo: EmailStr
