from contextlib import asynccontextmanager
from fastapi import FastAPI
from src.config.config import settings
from src.config.database import SessionLocal
from src.models.USUARIO import Usuario
from src.routes.usuario_ruta import router as usuario_ruta
from src.routes.mascota_ruta import router as mascota_ruta
from src.routes.mascotas_ruta import router as mascotas_ruta
from src.routes.publicacion_ruta import router as publicacion_ruta
from src.routes.feed_ruta import atajos as feed_atajos
from src.routes.feed_ruta import router as feed_ruta
from src.routes.sesion_ruta import router as sesion_ruta
from src.routes.adjuntos import router as adjunto
from src.routes.seguimiento_ruta import router as seguimiento_ruta
from src.routes.ajustes_ruta import router as ajustes_ruta
from src.routes.perfiles_ruta import router as perfiles_ruta
from src.routes.verificacion_ruta import router as verificacion_ruta
from src.routes.historias_ruta import router as historias_ruta
from src.routes.mensajes_ruta import router as mensajes_ruta
from src.routes.panel_ruta import router as panel_ruta
from src.routes.ayuda_ruta import router as ayuda_ruta
from src.routes.notificaciones_ruta import router as notificaciones_ruta
from src.routes.explorar_ruta import router as explorar_ruta
from src.routes.catalogo_ruta import router as catalogo_ruta
from src.routes.ayuda_admin_ruta import router as ayuda_admin_ruta
from src.routes.comentario_ruta import router as comentario_ruta
from pawspace_logs import ClienteLogs
from pawspace_logs.middleware import MiddlewareLogs
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.base import BaseHTTPMiddleware

logs = ClienteLogs(
    url=settings.MONGO_URL,
    bd=settings.MONGO_BD,
    sal_ip=settings.LOGS_SAL,
    muestreo=settings.LOGS_MUESTREO,
    retencion_eventos=settings.LOGS_RETENCION_DIAS,
)
#Este es un gestor de contexto el cual sirve para preparar y limpiar que estan separadas por una pausa 
@asynccontextmanager

#Prepara la aplicacion para que pueda mandar o modificar datos antes de que la aplicacion inicie la aplicacion
async def lifespan(app):
    #En esta parte arranca el servicio y ayuda atravez de una pausa a que todos los datos esten listos 
    #para el momento en que la aplicacion este encendida
    await logs.iniciar()

    # Mensajería: caché y bus de avisos. Si Redis no responde el backend sigue,
    # sólo que cada lectura irá a MariaDB y no habrá avisos en vivo.
    from src.services.cache import CACHE

    await CACHE.iniciar()
    #Guarda los log del sistema 
    app.state.logs = logs
    #La funcion yield es un pausa indefinida que nos permite seguir capturando los datos y sirve para que la aplicacion siga
    # funcionando y solo este esperando 
    yield
    #Cuando se detiene el servicion se ejecuta para que se cierre corectamente los archivos
    from src.services.cache import CACHE

    await CACHE.cerrar()
    await logs.cerrar()



app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    description="PawSpace - Social network for pets",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    # ESTA ES LA CLAVE: Debes usar una lista con corchetes [ ]
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"], 
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
) 

#hace que las rutas de usuario_ruta se puedan visualizar en el main
app.include_router(usuario_ruta)

app.include_router(sesion_ruta)

app.include_router(mascota_ruta)

# Rutas del contrato (docs/api.md): /api/mascotas
app.include_router(mascotas_ruta)

app.include_router(publicacion_ruta)

# Rutas del contrato (docs/api.md): /api/feed
app.include_router(feed_ruta)
app.include_router(feed_atajos)

app.include_router(comentario_ruta)

app.include_router(seguimiento_ruta)

# Rutas del contrato (docs/api.md): /api/ajustes
app.include_router(ajustes_ruta)

# Rutas del contrato (docs/api.md): /api/perfiles
app.include_router(perfiles_ruta)

# Rutas del contrato (docs/api.md): /api/verificacion
app.include_router(verificacion_ruta)

# Rutas del contrato (docs/api.md): /api/historias
app.include_router(historias_ruta)

# Rutas del contrato (docs/api.md): /api/mensajes
app.include_router(mensajes_ruta)

# Rutas del contrato (docs/api.md): /api/admin
app.include_router(panel_ruta)

# Rutas del contrato (docs/api.md): /api/ayuda y /api/soporte
app.include_router(ayuda_ruta)

# Rutas del contrato (docs/api.md): /api/notificaciones
app.include_router(notificaciones_ruta)

# Rutas del contrato (docs/api.md): /api/explorar y /api/buscar
app.include_router(explorar_ruta)

# Catálogo de especies y razas
app.include_router(catalogo_ruta)

# Rutas del contrato (docs/api.md): /api/admin/ayuda
app.include_router(ayuda_admin_ruta)

app.include_router(adjunto)


app.add_middleware(MiddlewareLogs,cliente=logs, excluir=("/health", "/docs", "/redoc", "/openapi.json"))

# Cabeceras de seguridad también en la API: el despliegue sirve la API detrás de
# nginx, pero hay clientes que la llaman de frente y no deben quedarse sin ellas.
CABECERAS_SEGURIDAD = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "Content-Security-Policy": "default-src 'none'; frame-ancestors 'none'",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=(), payment=()",
}


class MiddlewareSeguridad(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        respuesta = await call_next(request)

        for nombre, valor in CABECERAS_SEGURIDAD.items():
            respuesta.headers.setdefault(nombre, valor)

        return respuesta


app.add_middleware(MiddlewareSeguridad)

@app.get("/")
async def root():
    return {"message": "Welcome to PawSpace API", "status": "ok"}

@app.get("/health")
async def health():
    return {"status": "healthy"}


@app.get("/Usuarios")
async def From_US():
    db =  SessionLocal()

    try:
        Todo_usuarios = db.query(Usuario).all()
        return Todo_usuarios
    finally:
        db.close()

