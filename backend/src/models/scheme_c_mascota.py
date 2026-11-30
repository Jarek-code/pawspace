from pydantic import BaseModel, Field, field_validator, model_validator
from typing import Optional
from datetime import date

class MascotaCrear(BaseModel):

    nombre : str = Field(..., min_length = 2, max_length = 100)

    nombre_usuario: str = Field(..., min_length = 2, max_length = 50)

    # La especie llega por id o por nombre; el nombre permite escribir una que
    # todavía no esté en el catálogo (ajolote, gallo bantam…).
    especie_id : Optional[int] = Field(None, gt = 0)

    especie: Optional[str] = Field(None, max_length = 100)

    raza: Optional[str] = Field(None, max_length = 100)

    biografia : Optional[str] = Field(None, max_length = 1000)

    foto_perfil_url: Optional[str] = Field(None, max_length=2048)

    foto_portada_url: Optional[str] = Field(None, max_length=2048)

    sitio_web: Optional[str] = Field(None,max_length=255)

    ubicacion_ciudad: Optional[str] = Field(None, max_length=100)

    ubicacion_pais: Optional[str] = Field(None, max_length=100)

    latitud: Optional[float] = Field(None, ge=-90, le=90)

    longitud: Optional[float] = Field(None, ge=-180, le=180)

    raza_id: Optional[int] = None

    # La pantalla manda «Hembra»/«Macho»/«No especificado»; la columna guarda una letra.
    sexo: Optional[str] = Field(None, max_length=20)

    @field_validator("sexo")
    @classmethod
    def sexo_en_letra(cls, valor: Optional[str]) -> Optional[str]:
        from src.services.mascota_servicio import sexo_a_columna

        return sexo_a_columna(valor)

    fecha_nacimiento: Optional[date] = None
    
    es_privado: bool = False

    @model_validator(mode="after")
    def exigir_especie(self):
        """La mascota necesita especie: por identificador o por nombre."""

        if self.especie_id or (self.especie or "").strip():
            return self

        raise ValueError("Elige o escribe la especie de la mascota.")