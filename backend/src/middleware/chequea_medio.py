import jwt
import os
from typing import Optional
from datetime import datetime, timezone
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session
from sqlalchemy import text
from src.config.database import get_db
from src.models.USUARIO import Usuario
from src.models.MASCOTA import Mascota, UsuarioMascota

Llave_super_secreta = "odio israel"
Algoritmo_Cifrador = "HS256"
#oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/usuarios/login")   <- Esto se utiliza para el frontend cuando se implemente comentar abajo y solo dejar este
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/usuarios/token")   # <- Este se utiliza para el backend 

oauth2_scheme_opcional = OAuth2PasswordBearer(
    tokenUrl="/api/usuarios/token", auto_error=False
)

def credenciales_invalidas() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED, 
        detail="Token invalido o expirado")

def dame_sesion_ahorita(token: str = Depends(oauth2_scheme)) -> str:
    """Devuelve el `sid` del token.

    Lo que identifica la fila de SESION no hace falta decodificarlo en cada
    ruta: se pide aquí y se valida igual que en `dame_usuario_ahorita`.
    """

    try:
        payload = jwt.decode(token, Llave_super_secreta, algorithms=[Algoritmo_Cifrador])
    except Exception:
        raise credenciales_invalidas()

    sesion_id = payload.get("sid")

    if not sesion_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token sin sesion.")

    return sesion_id

def dame_usuario_ahorita(token:str = Depends(oauth2_scheme), db: Session = Depends(get_db)) -> int:
    

    #Decodificar el token
    try:
        payload = jwt.decode(token, Llave_super_secreta, algorithms=[Algoritmo_Cifrador])
        usuario_id = int(payload.get("sub"))
        token_iat = payload.get("iat")
    
    except Exception:
        raise credenciales_invalidas()
    
    if token_iat is None:
        raise credenciales_invalidas()

    if isinstance(token_iat, str):
        try:
            token_iat = float(token_iat)
        except ValueError:
            raise credenciales_invalidas()

    token_dado_en = datetime.fromtimestamp(token_iat, tz=timezone.utc)

    #Comprueba que la cuenta exista o este activa
    try:
        resultado = db.execute(text(
        # Se compara con `contrasena_actualizada_en`, no con `actualizado_en`:
        # cambiar el nombre, el correo o el avatar no debe cerrar la sesión, y
        # `actualizado_en` se mueve con cualquier escritura de la fila.
        "SELECT u.contrasena_actualizada_en, u.activo FROM USUARIO u WHERE u.id = :id"
        ), {"id": usuario_id}).fetchone()
    #{str:(e)}
    except Exception as e:
        print(f"Error consultado usuario {usuario_id} : {e}")
        raise credenciales_invalidas() 

    if resultado is None:
        raise credenciales_invalidas()
          
    ultimo_cambio_clave, activo = resultado

    if not activo:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Cuenta desactivada")


    token_dado_en = (datetime.fromtimestamp(token_iat, tz = timezone.utc)
    if isinstance(token_iat, (int, float))
    else token_iat)
    
    if ultimo_cambio_clave is not None:
        if ultimo_cambio_clave.tzinfo is None:
            ultimo_cambio_clave = ultimo_cambio_clave.replace(tzinfo=timezone.utc)
        if token_dado_en < ultimo_cambio_clave:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED, 
                detail="Sesion expirada. Porfavor iniciar sesion nuevamente"
                )


    sid = payload.get("sid")

    if sid:
        fila= db.execute(text(
            "SELECT cerrada_en, expira_en FROM SESION WHERE id = :sid AND usuario_id = :uid"
        ),{"sid": sid, "uid": usuario_id}).fetchone()
        if not fila or fila.cerrada_en is not None or fila.expira_en <= datetime.now():
            raise credenciales_invalidas()

    return usuario_id

#La seccion dame mascota ahorita tiene la funcionalidad de que debas seleccionar una mascota al inicio para poder realizar las acciones
#de publicar, comentar, dar like, etc.

def dame_mascota_ahorita(token: str = Depends(oauth2_scheme), db:Session = Depends(get_db))->dict:

    usuario_id = dame_usuario_ahorita (token=token, db=db)

    payload = jwt.decode(token, Llave_super_secreta, algorithms=[Algoritmo_Cifrador])
    mascota_id_xd = payload.get("mid")
    sesion_id = payload.get("sid")

    if not sesion_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, 
            detail="Token sin sesion.")
    
    fila = db.execute(text('''
        SELECT mascota_id, cerrada_en, expira_en
        FROM SESION WHERE id = :sid AND usuario_id = :uid
    '''), {"sid": sesion_id, "uid": usuario_id}).fetchone()

    if not fila or fila.cerrada_en is not None or fila.expira_en <= datetime.now():
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, 
            detail="Sesion expirada o cerrada")
    mascota_id_xd = fila.mascota_id

    if mascota_id_xd is None:
        if sesion_id:
            mascota_id_xd = db.execute(text("""
                SELECT mascota_id
                  FROM SESION
                 WHERE id = :sid
                   AND usuario_id = :uid
                   AND cerrada_en IS NULL
                   AND expira_en > NOW()
            """), {
                "sid": sesion_id,
                "uid": usuario_id,
            }).scalar()

    if mascota_id_xd is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, 
            detail="Primero debes seleccionar una mascota, antes de realizar cualquier accion.")

    mascota_id = int(mascota_id_xd)

    mascota = (
        db.query(Mascota.id, Mascota.eliminada_en)
        .filter(Mascota.id == mascota_id)
        .first()
    )

    if not mascota or mascota.eliminada_en is not None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Mascota no encontrada o fue eliminada.")

    vinculo = (
        db.query(UsuarioMascota)
        .filter(
            UsuarioMascota.usuario_id == usuario_id,
            UsuarioMascota.mascota_id == mascota_id)
            .first()
    )

    if not vinculo:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No tienes permisos sobre esta mascota.")

    return{
        "usuario_id": usuario_id,
        "mascota_id": mascota_id,
        "sesion_id" : sesion_id
    }

def pasen_contexto_opcional(
    token: Optional[str] = Depends(oauth2_scheme_opcional),
    db: Session = Depends(get_db),
) -> Optional[dict]:

    if not token:
        return None

    usuario_id = dame_usuario_ahorita(token=token, db=db)
    payload = jwt.decode(token, Llave_super_secreta, algorithms=[Algoritmo_Cifrador])
    sesion_id = payload.get("sid")

    mascota_id = None
    if sesion_id:
        mascota_id = db.execute(
            text("SELECT mascota_id FROM SESION WHERE id = :sid AND usuario_id = :uid"),
            {"sid": sesion_id, "uid": usuario_id},
        ).scalar()

    return {
        "usuario_id": usuario_id,
        "mascota_id": int(mascota_id) if mascota_id is not None else None,
    }
