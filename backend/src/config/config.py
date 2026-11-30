from pydantic_settings import BaseSettings

# Cookie con la que el canal de avisos (SSE) recibe su token.
#
# `EventSource` no puede mandar cabeceras, y un token en la URL acaba en los
# registros del proxy, en el historial y en las referencias: el login deja esta
# cookie HttpOnly, limitada a esta ruta, y el frontend abre el flujo sin
# parámetros.
COOKIE_EVENTOS = "pawspace_eventos"
RUTA_COOKIE_EVENTOS = "/api/mensajes/eventos"
SEGUNDOS_COOKIE_EVENTOS = 7 * 24 * 3600


class Settings(BaseSettings):
    PROJECT_NAME: str = "PawSpace"
    VERSION: str = "0.1.0"
    
    DB_HOST: str = "127.0.0.1"
    DB_PORT: int = 14306
    DB_NAME: str = "pawspace"
    DB_USER: str = "pawuser"
    DB_PASSWORD: str = "pawpass"
    DB_ROOT_PASSWORD: str = "rootpass"

    # Servicio de la OODB. Si OODB_URL queda vacío, el backend trabaja sin adjuntos.
    OODB_URL: str = ""
    OODB_TOKEN: str = ""
    OODB_TIEMPO_MAX: float = 2.0
    # Base con la que se anuncian los archivos al frontend.
    PUBLIC_URL: str = "http://localhost:8000"

    # Centro de ayuda y documentos legales: viven en PostgreSQL, no en MariaDB.
    AYUDA_URL: str = ""

    # Correo saliente. Con `CORREO_BREVO_CLAVE` se manda por la API de Brevo;
    # si no, por SMTP con los `CORREO_SMTP_*`. Sin ninguno de los dos no se
    # envía nada: el enlace de verificación se escribe en el registro.
    CORREO_BREVO_CLAVE: str = ""
    CORREO_SMTP_HOST: str = ""
    CORREO_SMTP_PUERTO: int = 587
    CORREO_SMTP_USUARIO: str = ""
    CORREO_SMTP_CLAVE: str = ""
    # "starttls" (587), "ssl" (465) o "ninguna" (un relay local).
    CORREO_SMTP_SEGURIDAD: str = "starttls"
    CORREO_DESDE: str = ""

    # Mensajeria instantanea. Sin REDIS_URL no hay cache ni avisos en vivo: el
    # backend funciona igual, solo que cada lectura va a MariaDB.
    REDIS_URL: str = ""

    #Conexion con mondongo_db
    MONGO_URL:str = ""
    MONGO_BD: str ="pawspace_logs"
    LOGS_SAL:str =""
    LOGS_MUESTREO: float = 0.1
    LOGS_RETENCION_DIAS: int = 180
 
    
    @property
    def DATABASE_URL(self) -> str:
        return f"mysql+pymysql://{self.DB_USER}:{self.DB_PASSWORD}@{self.DB_HOST}:{self.DB_PORT}/{self.DB_NAME}?charset=utf8mb4"
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"

settings = Settings()
