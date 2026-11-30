from fastapi import HTTPException,status
from typing import Optional
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from src.models.scheme_comentario import comentario_crear
from src.services.comentario_servicio import Comentario_Servicio
from src.services.oodb import ClienteOodb, OodbError

class Comentario_Controlador:

    @staticmethod
    async def crear_comentario(
        publicacion_id: int,
        datos: comentario_crear,
        contexto: dict,
        db: Session,
        oodb: Optional[ClienteOodb] = None,
    ) -> dict:

        try:
            comentario = Comentario_Servicio.crear_comentario_db(
                db=db,
                publicacion_id=publicacion_id,
                datos=datos,
                contexto=contexto
            )
            db.commit()
            db.refresh(comentario)

            # Los adjuntos se cuelgan después de la fila: el ancla de la OODB es
            # (tabla, id). Si el almacén no responde, el comentario ya está
            # guardado y la respuesta lo dice en `aviso`.
            adjuntos, aviso = [], None

            if datos.media and oodb is not None:
                try:
                    await oodb.anclar("COMENTARIO", comentario.id, datos.texto)

                    for adjunto in datos.media:
                        await oodb.adjuntar(
                            "COMENTARIO",
                            comentario.id,
                            adjunto.tipo,
                            adjunto.url,
                            adjunto.posicion,
                            None,
                        )
                    adjuntos = [adjunto.model_dump() for adjunto in datos.media]
                except OodbError as error:
                    aviso = f"El comentario se guardó, pero la imagen no: {error}"

            return{
                "adjuntos": adjuntos,
                "aviso": aviso,
                "id":comentario.id,
                "publicacion_id": comentario.publicacion_id,
                "mascota_id": comentario.mascota_id,
                "comentario_padre_id":comentario.comentario_padre_id,
                "texto": comentario.texto,
                "fijado_en":comentario.fijado_en,
                "creado_en":comentario.creado_en,
                "actualizado_en": comentario.actualizado_en,
                "mensaje": ("Respuesta publicada correctamente."
                    if comentario.comentario_padre_id is not None
                    else "Comentario publicado correctamente."
                ),
            }
        except HTTPException:
            db.rollback()
            raise
        except IntegrityError as error:
            db.rollback()
            print(f"[comentario] integridad: {error}", flush=True)
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Error de integridad: verifica que la publicación y el comentario padre existan.",
            )
        except Exception as e:
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Error interno al publicar el comentario: {str(e)}",
            )

    @staticmethod
    def fijar_comentario(
        comentario_id: int,
        contexto:dict,
        db: Session
    ) -> dict:

        try:
            comentario = Comentario_Servicio.altenar_fijar_comentario_db(
                db=db,
                comentario_id=comentario_id,
                contexto=contexto,
            )

            db.commit()
            db.refresh(comentario)

            esta_fijando = comentario.fijado_en is not None
            return{
                "id": comentario.id,
                "publicacion_id":comentario.publicacion_id,
                "fijado": esta_fijando,
                "fijado_en": comentario.fijado_en,
                "mensaje": (
                    "Comentario fijado como destacado."
                    if esta_fijando
                    else "Comentario desfijado.")
            }
        except HTTPException:
            db.rollback()
            raise
        except Exception as e:
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Error interno al actualizar el fijado del comentario: {str(e)}",
            )

    @staticmethod
    def eliminar_comentario(
        comentario_id:int ,
        contexto: dict,
        db:Session
    ) -> dict:

        try:
            comentario = Comentario_Servicio.eliminar_comentario_db(
                db=db,
                comentario_id=comentario_id,
                contexto=contexto,
            )
            db.commit()

            return{
                "id": comentario.id,
                "publicacion_id": comentario.publicacion_id,
                "mensaje": "Comentario eliminado correctamente."
            }

        except HTTPException:
            db.rollback()
            raise
        except Exception as e:
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Error interno al eliminar el comentario: {str(e)}",
            )

    @staticmethod
    def listar_comentarios(
        publicacion_id: int,
        cursor: Optional[str],
        limite: int,
        contexto: Optional[dict],
        db:Session
    ) -> dict:

        Comentario_Servicio.verificar_acceso_publicacion(
            db=db, publicacion_id=publicacion_id, contexto=contexto
        )

        viewer_mascota_id = contexto.get("mascota_id") if contexto else None

    
        return Comentario_Servicio.listar_comentarios_publicacion_db(
            db=db,
            publicacion_id=publicacion_id,
            viewer_mascota_id=viewer_mascota_id,
            cursor=cursor,
            limite=limite
        )