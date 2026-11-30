from fastapi import APIRouter, Depends, Request, HTTPException, status
from pydantic import ValidationError
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session
from src.config.database import get_db
from src.config.database import get_logs
from src.models.schema_c_usuario import UsuarioCrear, TokenSesion, UserLogin, CambioEstado
from src.controllers.usuario_controller import UsuarioControl
from src.middleware.chequea_medio import dame_usuario_ahorita
from pawspace_logs import ClienteLogs

#Con esta linea de codigo indico que todas las rutas de este archivo iniciaran con api/usuarios"
# el tag sirve para agrupar todas las rutas al momento de ver el docs de fastapi
router = APIRouter(prefix="/api/usuarios",tags=["Usuarios"])

@router.post("/registro", status_code=status.HTTP_201_CREATED)

#define los datos que se van a registrar y manda a llamar al controlador para que registre al usuario
async def ruta_reg_usuario(usuario_in: UsuarioCrear, db: Session = Depends(get_db)):
    
    return await UsuarioControl.registrar_us(usuario_in, db)

#Se reciben los datos que usuario mando y comprueba que sean correctos 
@router.post("/login",response_model=TokenSesion)

async def sesion_sesiada(credenciales: UserLogin, request: Request ,db: Session = Depends(get_db),
logs: ClienteLogs = Depends(get_logs)):
 
    return await UsuarioControl.chequea_login(credenciales, db, request, logs)

#Consulta global: cuenta en MariaDB + actividad en MongoDB
@router.get("/{usuario_id}/actividad")

async def ruta_actividad(usuario_id: int, request: Request, db: Session = Depends(get_db),
logs: ClienteLogs = Depends(get_logs)):

    return await UsuarioControl.actividad_us(usuario_id, db, logs)

#Actualiza el estado de la cuenta en las dos fuentes
@router.patch("/{usuario_id}/estado")

async def ruta_cambia_estado(usuario_id: int, cambio: CambioEstado, request: Request,
db: Session = Depends(get_db), logs: ClienteLogs = Depends(get_logs)):

    return await UsuarioControl.cambia_estado_us(usuario_id, cambio, db, request, logs)



#Esto esto es para hacer pruebas desde el /docs se tiene que eliminar en el futuro
@router.post("/token", response_model=TokenSesion)
async def token_para_swagger(
    request: Request,
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db),
    logs: ClienteLogs = Depends(get_logs)
):
    try:
        credenciales = UserLogin(
            email=(form_data.username or "").strip(),
            contrasena=form_data.password,
        )
    except ValidationError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Correo o contrasena incorrecta :(",
        )

    return await UsuarioControl.chequea_login(credenciales, db, request, logs)

@router.get("/yo")
def ruta_quien_soy(
    db: Session = Depends(get_db),
    usuario_id: int = Depends(dame_usuario_ahorita),
):
    """La cuenta del token: lo que el shell necesita sin pedir los ajustes."""

    from src.services import ajustes_servicio
    from src.models.USUARIO import Usuario

    usuario = db.query(Usuario).filter(Usuario.id == usuario_id).first()
    datos = ajustes_servicio.cuenta(db, usuario)

    return {
        "id": datos["id"],
        "nombre": datos["nombre"],
        "email": datos["email"],
        "handle": datos["handle"],
        "avatar": datos["avatar"],
        "rol": datos["rol"],
        "es_admin": datos["esAdmin"],
    }
