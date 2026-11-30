from fastapi import HTTPException, status
from typing import Optional
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import Session
from src.services.seguimiento_servicio import Seguimiento_Servicio

class Seguimiento_Controlador:

    @staticmethod
    def seguir_mascota( mascota_id: int, contexto: dict, db: Session,) -> dict:
        try:
            seguimiento = Seguimiento_Servicio.seguir_mascota_db(
                db=db,
                seguido_id=mascota_id,
                contexto=contexto,
            )

            db.commit()
            db.refresh(seguimiento)

            mensaje = (
                "Solicitud de segumiento enviada."
                if seguimiento.estado =="PENDIENTE"
                else "Ahora sigues a esta mascota"
            )

            return{
                "seguidor_id": seguimiento.seguidor_id,
                "seguido_id": seguimiento.seguido_id,
                "estado": seguimiento.estado,
                "creado_en": seguimiento.creado_en,
                "mensaje": mensaje
            }

        except HTTPException:
            
            db.rollback()
            raise

        except (OperationalError, IntegrityError) as e:

            db.rollback()

            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Operación rechazada por regla de integridad: {str(e.orig)}",
            )

        except Exception as e:

            db.rollback()

            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Error interno al procesar el seguimiento: {str(e)}",
            )

    @staticmethod
    def dejar_de_seguir(mascota_id: int, contexto: dict, db: Session) -> dict:

        try:
            Seguimiento_Servicio.dejar_de_seguir_db(
                db=db, seguido_id=mascota_id, contexto=contexto
            )

            db.commit()

            return {
                "seguidor_id": contexto["mascota_id"],
                "seguido_id": mascota_id,
                "siguiendo": False,
                "mensaje": "Has dejado de seguir a esta mascota.",
            }

        except HTTPException:
            db.rollback()
            raise
        except Exception as e:
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Error interno al dejar de seguir: {str(e)}",
            )

    @staticmethod
    def aceptar_solicitud( seguidor_id: int, contexto: dict, db: Session) -> dict:
        try:
            seguimiento = Seguimiento_Servicio.aceptar_solicitud_db(
                db=db,
                seguidor_id=seguidor_id,
                contexto=contexto,
            )

            db.commit()
            db.refresh(seguimiento)

            return{
                "seguidor_id":seguimiento.seguidor_id,
                "seguido_id": seguimiento.seguido_id,
                "estado": seguimiento.estado,
                "creado_en": seguimiento.creado_en,
                "mensaje": "Solicitud de seguimineto aceptada."
            }
        
        except HTTPException:
            db.rollback()
            raise
        except Exception as e:
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Error interno al aceptar la solicitud: {str(e)}",
            )

    @staticmethod
    def reachazar_solicitud( seguidor_id: int, contexto: dict, db: Session ) -> dict:
        try:
            Seguimiento_Servicio.rechazar_solicitud_db(
                db=db,
                seguidor_id=seguidor_id,
                contexto=contexto,
            )

            db.commit()

            return{
                "seguidor_id": seguidor_id,
                "seguido_id": contexto["mascota_id"],
                "mensaje": "Solicitud de seguimiento rechazada."
            }

        except HTTPException:
            db.rollback()
            raise
        except Exception as e:
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Error interno al rechazar la solicitud: {str(e)}",
            )

    @staticmethod
    def bloquear_mascota(
        mascota_id: int,
        contexto: dict,
        db:Session,
    ) -> dict:
        try:
            bloqueo, seguimientos_eliminados = Seguimiento_Servicio.bloquear_mascota_db(
                db=db,
                bloqueado_id=mascota_id,
                contexto=contexto,
            )

            db.commit()
            db.refresh(bloqueo)

            return{
                "bloqueador_id": bloqueo.bloqueador_id,
                "bloqueado_id": bloqueo.bloqueado_id,
                "creado_en": bloqueo.creado_en,
                "seguimientos_eliminados": seguimientos_eliminados,
                "mensaje": "Mascota bloqueada correctamente.",
            }

        except HTTPException:
            db.rollback()
            raise
        except (OperationalError, IntegrityError) as e:
            db.rollback()
            mensaje_bd = str(e.orig) if getattr(e, "orig", None) else str(e)
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Operación rechazada por regla de integridad: {mensaje_bd}",
            )
        except Exception as e:
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Error interno al bloquear la mascota: {str(e)}",
            )

    @staticmethod
    def desbloquear_mascota(
        mascota_id: int,
        contexto: dict,
        db:Session,
    ) -> dict:

        try:
            Seguimiento_Servicio.desbloquear_mascota_db(
                db=db,
                bloqueado_id=mascota_id,
                contexto=contexto,
            )

            db.commit()

            return{
                "bloqueador_id": contexto["mascota_id"],
                "bloqueado_id": mascota_id,
                "mensaje": "Mascota desbloqueada correctamente.",
            }

        except HTTPException:
            db.rollback()
            raise
        except Exception as e:
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Error interno al desbloquear la mascota: {str(e)}",
            )

    @staticmethod
    def lista_seguidores(
        mascota_id: int,
        cursor: Optional[str],
        limite: int,
        contexto: Optional[dict],
        db: Session
    ) -> dict:

        Seguimiento_Servicio.verificar_acceso(
            db=db, mascota_objetivo_id=mascota_id, contexto=contexto
        )

        viewer_mascota_id = contexto.get("mascota_id") if contexto else None

        return Seguimiento_Servicio.lista_seguidores_db(
            db=db,
            mascota_id=mascota_id,
            viewer_mascota_id=viewer_mascota_id,
            cursor=cursor,
            limite=limite
        )

    @staticmethod
    def listar_seguidos(
         mascota_id: int,
        cursor: Optional[str],
        limite: int,
        contexto: Optional[dict],
        db: Session
    ) -> dict:

        Seguimiento_Servicio.verificar_acceso(
            db=db, mascota_objetivo_id=mascota_id, contexto=contexto
        )

        viewer_mascota_id = contexto.get("mascota_id") if contexto else None

        return Seguimiento_Servicio.lista_seguidos_db(
            db=db,
            mascota_id=mascota_id,
            viewer_mascota_id=viewer_mascota_id,
            cursor=cursor,
            limite=limite
        )

    @staticmethod
    def listar_bloqueados(
        cursor: Optional[str],
        limite: int,
        contexto: dict,
        db: Session
    ) -> dict:

        return Seguimiento_Servicio.lista_bloqueados_db(
            db=db,
            mascota_activa_id=contexto["mascota_id"],
            cursor=cursor,
            limite=limite
        )