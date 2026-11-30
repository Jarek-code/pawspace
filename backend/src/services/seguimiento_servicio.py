import base64
from datetime import datetime,timezone
from fastapi import HTTPException, status
from typing import Optional, Tuple
from sqlalchemy import and_, or_, exists, true, tuple_
from sqlalchemy.orm import Session
from src.models.MASCOTA import Mascota, MascotaPerfil, UsuarioMascota
from src.models.NOTIFICACION import Notificacion
from src.models.SEGUIMIENTO import Bloqueo, Seguimiento

class Seguimiento_Servicio:

    @staticmethod
    def verificar_sin_bloqueo(db: Session, mascota_a_id: int, mascota_b_id: int) -> None:

        bloqueo = (
            db.query(Bloqueo)
            .filter(
                or_(
                    and_(
                        Bloqueo.bloqueador_id == mascota_a_id,
                        Bloqueo.bloqueado_id ==  mascota_b_id
                    ),
                    and_(
                        Bloqueo.bloqueador_id == mascota_b_id,
                        Bloqueo.bloqueado_id == mascota_a_id
                    ),
                )
            )
            .first()
        )

        if bloqueo:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN, 
                detail="No es posible interactuar debido a un bloqueo entre perfiles.")

    @staticmethod
    def seguir_mascota_db(db: Session, seguido_id: int, contexto: dict) -> Seguimiento:
        
        seguidor_id = contexto["mascota_id"]
        usuario_id = contexto["usuario_id"]
        sesion_id = contexto["sesion_id"]

        if seguidor_id == seguido_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST, 
                detail="No puedes seguirte a ti mismo.")

        mascota_destino = (
            db.query( Mascota.id, Mascota.es_privada, Mascota.eliminada_en)
            .filter(Mascota.id == seguido_id)
            .first()
        )

        if not mascota_destino or mascota_destino.eliminada_en is not None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, 
                detail="La mascota fue eliminada o no existe.")

        Seguimiento_Servicio.verificar_sin_bloqueo(db, seguidor_id, seguido_id)

        relacion_existente = (
            db.query(Seguimiento)
            .filter(
                Seguimiento.seguidor_id == seguidor_id,
                Seguimiento.seguido_id == seguido_id
            )
            .first()
        )

        if relacion_existente:
            if relacion_existente.estado == "ACEPTADO":
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST, 
                    detail="Ya sigues a esta mascota")
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Ya tiene una solicitud de segumiento pendiente con esta mascota." 
            )

        es_privada = bool(mascota_destino.es_privada)
        estado_inicial = "PENDIENTE" if es_privada else "ACEPTADO"
        tipo_notificacion = (
            "SOLICITUD_SEGUIMIENTO" if es_privada else "SEGUIMIENTO"
        )

        nuevo_seguimiento = Seguimiento(
            seguidor_id = seguidor_id,
            seguido_id  = seguido_id,
            estado      = estado_inicial
        )

        db.add(nuevo_seguimiento)

        notificacion = Notificacion(
            destinatario_id = seguido_id,
            actor_id        = seguidor_id,
            tipo            = tipo_notificacion,
            creado_en       = datetime.now(),
        )

        db.add(notificacion)

        db.flush()

        return nuevo_seguimiento

    @staticmethod
    def dejar_de_seguir_db(db: Session, seguido_id: int, contexto: dict) -> Seguimiento:
        """Quita el seguimiento, sea aceptado o una solicitud pendiente."""

        seguidor_id = contexto["mascota_id"]

        if seguidor_id == seguido_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="No puedes dejar de seguirte a ti mismo.")

        relacion = (
            db.query(Seguimiento)
            .filter(
                Seguimiento.seguidor_id == seguidor_id,
                Seguimiento.seguido_id == seguido_id,
            )
            .first()
        )

        if not relacion:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="No sigues a esta mascota.")

        db.delete(relacion)
        db.flush()

        return relacion

    @staticmethod
    def aceptar_solicitud_db( db: Session, seguidor_id: int, contexto: dict,) -> Seguimiento:
        seguido_id  = contexto["mascota_id"]
        usuario_id  = contexto["usuario_id"]
        sesion_id   = contexto["sesion_id"]

        solicitud = (
            db.query(Seguimiento)
            .filter(
                Seguimiento.seguidor_id ==seguidor_id,
                Seguimiento.seguido_id == seguido_id,
                Seguimiento.estado == "PENDIENTE",
            )
            .first()
        )

        if not solicitud:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="No tienes solicitudes de seguimiento en este momento.")

        Seguimiento_Servicio.verificar_sin_bloqueo(db, seguido_id, seguidor_id)

        solicitud.estado = "ACEPTADO"

        notificacion = Notificacion(
            destinatario_id = seguido_id,
            actor_id        = seguidor_id,
            tipo            = "SEGUIMIENTO",
            creado_en       = datetime.now(),
        )

        db.add(notificacion)

        db.flush()

        return solicitud


    @staticmethod
    def rechazar_solicitud_db(db: Session, seguidor_id: int, contexto: dict,
    ) -> None:

        seguido_id = contexto["mascota_id"]
        usuario_id = contexto["usuario_id"]
        sesion_id = contexto["sesion_id"]

        solicitud = (
            db.query(Seguimiento)
            .filter(
                Seguimiento.seguidor_id ==seguidor_id,
                Seguimiento.seguido_id == seguido_id,
                Seguimiento.estado == "PENDIENTE",
            )
            .first()
        )

        if not solicitud:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="No tienes solicitudes de seguimiento en este momento.")

        db.delete(solicitud)

    @staticmethod
    def bloquear_mascota_db(db: Session, bloqueado_id: int, contexto: dict ) -> tuple[Bloqueo, int]:
        
        bloqueador_id = contexto["mascota_id"]
        usuario_id = contexto["usuario_id"]
        sesion_id = contexto["sesion_id"]

        if bloqueador_id == bloqueado_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Una mascota no puede bloquearse a sí misma.",
            )

        mascota_objetivo = (
            db.query(Mascota.id, Mascota.eliminada_en)
            .filter(Mascota.id == bloqueado_id)
            .first()
        )

        if not mascota_objetivo or mascota_objetivo.eliminada_en is not None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="La mascota que intentas bloquear no existe o fue eliminada.",
            )

        bloqueo_existente = (
            db.query(Bloqueo)
            .filter(
                Bloqueo.bloqueador_id == bloqueador_id,
                Bloqueo.bloqueado_id == bloqueado_id,
            )
            .first()
        )

        if bloqueo_existente:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Ya has bloqueado a esta mascota anteriormente.",
            )

        nuevo_bloqueo = Bloqueo(
            bloqueador_id= bloqueador_id,
            bloqueado_id=bloqueado_id
        )

        db.add(nuevo_bloqueo)

        seguimientos_eliminados = (
            db.query(Seguimiento)
            .filter(
                or_(
                    and_(
                        Seguimiento.seguidor_id == bloqueador_id,
                        Seguimiento.seguido_id == bloqueado_id
                    ),
                    and_(
                        Seguimiento.seguidor_id == bloqueado_id,
                        Seguimiento.seguido_id == bloqueador_id,
                    )
                )
            )
            .delete(synchronize_session=False)
        )

        db.flush()

        return nuevo_bloqueo, seguimientos_eliminados

    @staticmethod
    def desbloquear_mascota_db( db: Session, bloqueado_id: int, contexto: dict) -> None:
        
        bloqueador_id = contexto["mascota_id"]
        usuario_id = contexto["usuario_id"]
        sesion_id = contexto["sesion_id"]

        bloqueo = (
            db.query(Bloqueo)
            .filter(
                Bloqueo.bloqueador_id == bloqueador_id,
                Bloqueo.bloqueado_id == bloqueado_id,
            )
            .first()
        )

        if not bloqueo:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="No existe un bloqueo activo hacia esta mascota.",
            )

        db.delete(bloqueo)

    @staticmethod
    def codificar_cursor(fecha: datetime, mascota_id: int) -> str:
        marca = f"{fecha.isoformat()}|{mascota_id}"
        return base64.urlsafe_b64encode(marca.encode("utf-8")).decode("utf-8")


    @staticmethod
    def decodificar_cursor(cursor: str) -> Tuple[datetime, int]:
        try:
            decodificado = base64.urlsafe_b64decode(cursor.encode("utf-8")).decode("utf-8")
            fecha_str, id_str = decodificado.split("|", 1)
            return datetime.fromisoformat(fecha_str), int(id_str)
        except Exception:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="El cursor de paginación tiene un formato inválido.",
            )

    @staticmethod
    def filtro_sin_bloqueo(
        viewer_mascota_id: Optional[int], columna_mascota_id
    ):

        if viewer_mascota_id is None:
            return true()

        return ~exists().where(
            or_(
                and_(
                    Bloqueo.bloqueador_id == viewer_mascota_id,
                    Bloqueo.bloqueado_id == columna_mascota_id,
                ),
                and_(
                    Bloqueo.bloqueador_id ==columna_mascota_id,
                    Bloqueo.bloqueado_id == viewer_mascota_id
                )
            )
        )

    @staticmethod
    def verificar_acceso(db: Session, mascota_objetivo_id: int, contexto: Optional[dict]) -> None:
        mascota = (
            db.query(Mascota.id, Mascota.es_privada, Mascota.eliminada_en)
            .filter(Mascota.id == mascota_objetivo_id)
            .first()
        )

        if not mascota or mascota.eliminada_en is not None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="La mascota solicitada no existe o fue eliminada.",
            )

        viewer_mascota_id = contexto.get("mascota_id") if contexto else None

        if viewer_mascota_id is not None and viewer_mascota_id != mascota_objetivo_id:
            Seguimiento_Servicio.verificar_sin_bloqueo(
                db=db,
                mascota_a_id=viewer_mascota_id,
                mascota_b_id=mascota_objetivo_id,
            )

        if not mascota.es_privada:
            return

        if not contexto:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Este perfil es privado. Inicia sesión para continuar.",
            )

        if viewer_mascota_id == mascota_objetivo_id:
            return

        es_tutor = (
            db.query(UsuarioMascota.usuario_id)
            .filter(
                UsuarioMascota.usuario_id == contexto["usuario_id"],
                UsuarioMascota.mascota_id == mascota_objetivo_id
            )
            .first()
        )

        if es_tutor:
            return

        if viewer_mascota_id is not None:
            es_seguidor_aprobado = (
                db.query(Seguimiento.seguidor_id)
                .filter(
                    Seguimiento.seguidor_id == viewer_mascota_id,
                    Seguimiento.seguido_id == mascota_objetivo_id,
                    Seguimiento.estado == "ACEPTADO",
                )
                .first()
            )

            if es_seguidor_aprobado:
                return
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No tienes autorización para ver las conexiones de esta mascota privada.",
        )

    @staticmethod
    def lista_seguidores_db(
    db: Session,
    mascota_id: int,
    viewer_mascota_id: Optional[int],
    cursor: Optional[str] = None,
    limite: int = 20,
    ) -> dict:

        query = (
            db.query(
                Mascota.id,
                Mascota.nombre,
                Mascota.nombre_usuario,
                Mascota.verificada,
                Mascota.es_privada,
                MascotaPerfil.foto_perfil_url,
                Seguimiento.creado_en.label("vinculado_en")
            )
            .join(Mascota, Seguimiento.seguidor_id == Mascota.id)
            .outerjoin(MascotaPerfil, Mascota.id == MascotaPerfil.mascota_id)
            .filter(
                Seguimiento.seguido_id == mascota_id,
                Seguimiento.estado == "ACEPTADO",
                Mascota.eliminada_en.is_(None),
                Seguimiento_Servicio.filtro_sin_bloqueo(
                    viewer_mascota_id, Mascota.id
                ),
            )
        )

        if cursor:
            cursor_fecha, cursor_id = Seguimiento_Servicio.decodificar_cursor(cursor)
            query = query.filter(
                tuple_(Seguimiento.creado_en, Seguimiento.seguidor_id)
                < (cursor_fecha, cursor_id)
            )
        
        filas = (
            query.order_by(
                Seguimiento.creado_en.desc(), Seguimiento.seguidor_id.desc()
            )
            .limit(limite + 1)
            .all()
        )

        has_more = len(filas) > limite
        filas_pagina = filas[:limite]

        items = [
            {
                "id": fila.id,
                "nombre": fila.nombre,
                "nombre_usuario": fila.nombre_usuario,
                "foto_perfil_url": fila.foto_perfil_url,
                "verificada": bool(fila.verificada),
                "es_privada": bool(fila.es_privada),
                "vinculado_en": fila.vinculado_en
            }
            for fila in filas_pagina
        ]

        next_cursor = None
        if has_more and filas_pagina:
            ultimo = filas_pagina[-1]
            next_cursor = Seguimiento_Servicio.codificar_cursor(
                ultimo.vinculado_en, ultimo.id
            )

        return {
            "mascota_id": mascota_id,
            "items": items,
            "next_cursor": next_cursor,
            "has_more": has_more
        }

    @staticmethod
    def lista_seguidos_db(
    db: Session,
    mascota_id: int,
    viewer_mascota_id: Optional[int],
    cursor: Optional[str] = None,
    limite: int = 20,
    ) -> dict:

        query = (
            db.query(
                Mascota.id,
                Mascota.nombre,
                Mascota.nombre_usuario,
                Mascota.verificada,
                Mascota.es_privada,
                MascotaPerfil.foto_perfil_url,
                Seguimiento.creado_en.label("vinculado_en")
            )
            .join(Mascota, Seguimiento.seguido_id == Mascota.id)
            .outerjoin(MascotaPerfil, Mascota.id == MascotaPerfil.mascota_id)
            .filter(
                Seguimiento.seguidor_id == mascota_id,
                Seguimiento.estado == "ACEPTADO",
                Mascota.eliminada_en.is_(None),
                Seguimiento_Servicio.filtro_sin_bloqueo(
                    viewer_mascota_id, Mascota.id
                ),
            )
        )

        if cursor:
            cursor_fecha, cursor_id = Seguimiento_Servicio.decodificar_cursor(cursor)
            query = query.filter(
                tuple_(Seguimiento.creado_en, Seguimiento.seguido_id)
                < (cursor_fecha, cursor_id)
            )
        
        filas = (
            query.order_by(
                Seguimiento.creado_en.desc(), Seguimiento.seguido_id.desc()
            )
            .limit(limite + 1)
            .all()
        )

        has_more = len(filas) > limite
        filas_pagina = filas[:limite]

        items = [
            {
                "id": fila.id,
                "nombre": fila.nombre,
                "nombre_usuario": fila.nombre_usuario,
                "foto_perfil_url": fila.foto_perfil_url,
                "verificada": bool(fila.verificada),
                "es_privada": bool(fila.es_privada),
                "vinculado_en": fila.vinculado_en
            }
            for fila in filas_pagina
        ]

        next_cursor = None
        if has_more and filas_pagina:
            ultimo = filas_pagina[-1]
            next_cursor = Seguimiento_Servicio.codificar_cursor(
                ultimo.vinculado_en, ultimo.id
            )

        return {
            "mascota_id": mascota_id,
            "items": items,
            "next_cursor": next_cursor,
            "has_more": has_more
        }

    @staticmethod
    def lista_bloqueados_db(
    db: Session,
    mascota_activa_id: int,
    cursor: Optional[str] = None,
    limite: int = 20,
    ) -> dict:

        query = (
            db.query(
                Mascota.id,
                Mascota.nombre,
                Mascota.nombre_usuario,
                Mascota.verificada,
                Mascota.es_privada,
                MascotaPerfil.foto_perfil_url,
                Bloqueo.creado_en.label("vinculado_en")
            )
            .join(Mascota, Bloqueo.bloqueado_id == Mascota.id)
            .outerjoin(MascotaPerfil, Mascota.id == MascotaPerfil.mascota_id)
            .filter(
                Bloqueo.bloqueador_id == mascota_activa_id,
                Mascota.eliminada_en.is_(None),
            )
        )

        if cursor:
            cursor_fecha, cursor_id = Seguimiento_Servicio.decodificar_cursor(cursor)
            query = query.filter(
                tuple_(Bloqueo.creado_en, Bloqueo.bloqueado_id)
                < (cursor_fecha, cursor_id)
            )
        
        filas = (
            query.order_by(
                Bloqueo.creado_en.desc(), Bloqueo.bloqueado_id.desc()
            )
            .limit(limite + 1)
            .all()
        )

        has_more = len(filas) > limite
        filas_pagina = filas[:limite]

        items = [
            {
                "id": fila.id,
                "nombre": fila.nombre,
                "nombre_usuario": fila.nombre_usuario,
                "foto_perfil_url": fila.foto_perfil_url,
                "verificada": bool(fila.verificada),
                "es_privada": bool(fila.es_privada),
                "vinculado_en": fila.vinculado_en
            }
            for fila in filas_pagina
        ]

        next_cursor = None
        if has_more and filas_pagina:
            ultimo = filas_pagina[-1]
            next_cursor = Seguimiento_Servicio.codificar_cursor(
                ultimo.vinculado_en, ultimo.id
            )

        return {
            "mascota_id": mascota_activa_id,
            "items": items,
            "next_cursor": next_cursor,
            "has_more": has_more
        }