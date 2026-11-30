import re
import uuid
import jwt
from sqlalchemy.orm import Session
from sqlalchemy import select, text
#Se  importan las librerias necesarias para el archivo y se asigna una variable para encriptar a contrasena
from passlib.context import CryptContext
from datetime import datetime, timedelta, timezone
from src.models.schema_c_usuario import UsuarioCrear
from src.models.USUARIO import Usuario, Usuario_Credenciales, UsuarioPreferencias
from pymongo.database import Database

#Se utilizo el schemes argon2 por que permite contrasenas mas largar y deprecated verifica la contrasena
contra_encrip = CryptContext(schemes=["argon2"], deprecated="auto")
Llave_super_secreta ="odio israel"
Algoritmo_Cifrador = "HS256"


def handle_libre(base: str, ident: int) -> str:
    """Handle de la persona a partir del correo, con el id de sufijo.

    El id es único, así que el resultado también; y así el handle no choca con
    el de una mascota, que vive en otra tabla y no se puede comprobar con un
    UNIQUE. El mismo criterio usa la migración para las cuentas viejas.
    """

    limpio = re.sub(r"[^a-z0-9._]", "", (base or "").split("@")[0].lower())[:40]

    return f"{limpio or 'tutor'}.{ident}"


class Check_This:

    @staticmethod
    # Se utiliza from sqlalchemy.orm import Session para idicarle a sqlalchemy que se le va a enviar una peticion
    # sin necesidad de abrir una conexion directa con la base de datos de eso se encarga route

    def crear_usuario_db(db: Session, usuario: UsuarioCrear) -> int:

        # El "-> int" que esta al final sirve para indicar que el valor que se devolvera es un entero en este caso el id 
        hash_generado = contra_encrip.hash(usuario.contrasena)
        
        #Llama al procedure que envia los datos a la base de datos. Escribe la cuenta,
        #sus credenciales y el perfil del tutor: lo que no llega en el registro va vacio.
        resultado = db.execute(
            text("CALL sp_usuario_crear(:nombre, :email, :hash, :telefono, :ciudad, :pais, :biografia, :foto, @nuevo_id)"),
            {
            "nombre": usuario.nombre, 
            "email": usuario.email, 
            "hash": hash_generado,
            "telefono": usuario.telefono, 
            "ciudad": usuario.ciudad, 
            "pais": usuario.pais, 
            "biografia": usuario.biografia,
            # El avatar se sube después del registro, desde Ajustes.
            "foto": usuario.foto_perfil_url
            },
        )
        #Cierra el proceso
        resultado.close()

        #Obtiene el ID que genero el procedure y utilizamos .scalar() por que sabemos que va a devolver un 
        # unico valor en este caso el ID 
        nuevo_id = db.execute(text("SELECT @nuevo_id")).scalar()

        if not nuevo_id:
            raise RuntimeError("No se devolvio un id")

        # El handle se elige en Ajustes; hasta entonces queda uno derivado del
        # correo para que la interfaz tenga siempre un @ que mostrar.
        db.execute(
            text("""
                UPDATE USUARIO
                   SET nombre_usuario = :handle
                 WHERE id = :id
                   AND (nombre_usuario IS NULL OR nombre_usuario = '')
            """),
            {"handle": handle_libre(usuario.email, nuevo_id), "id": nuevo_id},
        )

        return nuevo_id
class Cuenta:

    #Lee de la base relacional los datos publicos de la cuenta
    @staticmethod
    def dame_cuenta(db: Session, usuario_id: int):

        consulta = (select(
        Usuario.id,
        Usuario.nombre,
        Usuario.email,
        Usuario.activo,
        Usuario.creado_en,
        Usuario.actualizado_en,
        ).where(Usuario.id == usuario_id)
)

        return db.execute(consulta, {"id": usuario_id}).fetchone()

    #Cambia el estado de la cuenta y devuelve cuantas filas se modificaron
    @staticmethod
    def cambia_activo(db: Session, usuario_id: int, activo: bool) -> int:

        resultado = db.execute(
            text("UPDATE USUARIO SET activo = :activo WHERE id = :id"),
            {"activo": 1 if activo else 0, "id": usuario_id})

        return resultado.rowcount


#se crea la calse que nos creara los tokens de acceso
class Auten_Token :

    @staticmethod
    #este metodo le pide a la vase de datos que le de la contrasena (ya con hash)
    def dame_contra(db: Session, email: str):

        consulta = (select(
            Usuario.id,
            Usuario_Credenciales.contrasena_hash,
            Usuario.activo,
            Usuario.actualizado_en,
            Usuario.rol,
            Usuario.email_verificado_en,
        ).
        select_from(Usuario)
        .join(
            Usuario_Credenciales,
            Usuario.id == Usuario_Credenciales.usuario_id,
        ).where(Usuario.email == email))

        return db.execute(consulta,{"email": email}).fetchone()


    #datos provicionales en lo que traigo cosas de otra branch
    @staticmethod
    def log_evento_malo(mongo: Database, email: str, ip: str, motivo: str):
        evento = {
            "accion": "cuenta.fallar",
            "ocurrio_en": datetime.now(timezone.utc),
            "resultado" : "error",
            "detalles" : {
                "email_intento": email,
                "ip_origen": ip,
                "motivo" : motivo

            }
        }
        mongo["eventos"].insert_one(evento)

    @staticmethod
    def log_evento_bueno(mongo: Database, usuario_id: int, ip:str) -> str:
        rig_now= datetime.now(timezone.utc)
        sesion_id = f"ses-{uuid.uuid4().hex[:12]}"

        sesion_doc = {
            "_id": sesion_id,
            "usuario_id" : usuario_id,
            "iniciado_en" : rig_now,
            "cerrado_en" : None,
            "duracion_seg": 0,
            "ip_origen" : ip
        }
        mongo["eventos"].insert_one(sesion_doc)

        evento_doc = {
            "accion":"cuenta.acceder",
            "ocurrido_en": rig_now,
            "resultado":"ok",
            "actor":{"id": usuario_id},
            "sesion_id" : sesion_id,
            "entidad": {"tipo":"USUARIO","id":usuario_id}           
        }
        mongo["eventos"].insert_one(evento_doc)

        return sesion_id

    @staticmethod
    #verifica que la contrasena que trajo de la base de datos sea la misma del usuario
    def verifica_contra(contra_plana: str, hash_guardao: str) -> bool:
        return contra_encrip.verify(contra_plana, hash_guardao)

    @staticmethod
    #Despues de confirmar que es la misma contrasena genera el token para el usuario
    def crea_token(usuario_id : int, sesion_id: str | None = None) -> str:
        #para que el token no funcione de forma indefinida tiene un tiempo de expiracion de una semana
        #fecha_actual = datetime.now(timezone.utc)

        expira = datetime.now(timezone.utc) + timedelta(days=7)

        dato_guardao = {

            "sub": str(usuario_id),
            "exp": expira,
            "iat": datetime.now(timezone.utc)
        }
        if sesion_id:
            dato_guardao["sid"] = sesion_id
        return jwt.encode(dato_guardao, Llave_super_secreta, algorithm=Algoritmo_Cifrador)