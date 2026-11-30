import base64
from datetime import datetime, timezone
from fastapi import HTTPException, status
from sqlalchemy.orm import Session, aliased
from typing import Dict, List, Optional, Tuple
from sqlalchemy import func, and_, exists, or_, tuple_
from src.models.COMENTARIO import Comentario
from src.models.scheme_comentario import comentario_crear
from src.models.MASCOTA import Mascota, MascotaPerfil, MascotaPreferencias, UsuarioMascota
from src.models.NOTIFICACION import Notificacion
from src.models.PUBLICACION import Publicacion
from src.models.SEGUIMIENTO import Seguimiento
from src.services.seguimiento_servicio import Seguimiento_Servicio

class Comentario_Servicio:

    @staticmethod
    def validar_preferencias_moderacion(
        db: Session,
        mascota_duena_id: int,
        mascota_comenta_id: int,
        texto: str
    ) -> None:

        if mascota_duena_id ==  mascota_comenta_id:
            return

        prefs = (
            db.query(MascotaPreferencias)
            .filter(MascotaPreferencias.mascota_id == mascota_duena_id)
            .first()
        )

        if not prefs:
            return

        if prefs.filtro_palabras and isinstance(prefs.filtro_palabras, list):
            texto_lower = texto.lower()
            for palabra in prefs.filtro_palabras:
                if(
                    isinstance(palabra, str)
                    and palabra.strip()
                    and palabra.lower() in texto_lower
                ):

                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail="El comentario contiene palabras restringidas por el autor de la publicación.",
                    )

    @staticmethod
    def crear_comentario_db(
        db: Session,
        publicacion_id: int,
        datos: comentario_crear,
        contexto: dict) -> Comentario:

        mascota_id = contexto["mascota_id"]
        usuario_id = contexto["usuario_id"]
        sesion_id = contexto["sesion_id"]

        resultado_pub = (
            db.query(Publicacion, Mascota)
            .join(Mascota, Publicacion.mascota_id == Mascota.id)
            .filter(
                Publicacion.id == publicacion_id,
                Publicacion.eliminado_en.is_(None)
            )
            .first()
        )

        if not resultado_pub:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="La publicación que intentas comentar no existe o fue eliminada.",
            )

        publicacion, mascota_autor_pub = resultado_pub

        if mascota_autor_pub.eliminada_en is not None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="La mascota autora de la publicación ya no está disponible.",
            )

        if mascota_autor_pub.id != mascota_id and mascota_autor_pub.es_privada:
            es_seguidor = (
                db.query(Seguimiento.seguidor_id)
                .filter(
                    Seguimiento.seguidor_id == mascota_id,
                    Seguimiento.seguido_id == mascota_autor_pub.id,
                    Seguimiento.estado == "ACEPTADO"
                )
                .first()
            )
        
            if not es_seguidor:
                raise HTTPException(
                        status_code=status.HTTP_403_FORBIDDEN,
                        detail="No puedes comentar en una publicación de un perfil privado que no sigues.",
                    )

        if datos.texto:
            Comentario_Servicio.validar_preferencias_moderacion(
                db=db,
                mascota_duena_id=mascota_autor_pub.id,
                mascota_comenta_id=mascota_id,
                texto=datos.texto
            )

        comentario_padre = None
        if datos.comentario_padre_id is not None:
            comentario_padre = (
                db.query(Comentario)
                .filter(
                    Comentario.id == datos.comentario_padre_id,
                    Comentario.eliminado_en.is_(None),
                )
                .first()
            )

            if not comentario_padre:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="El comentario al que intentas responder no existe o fue eliminado.",
                )

            if comentario_padre.publicacion_id != publicacion_id:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="El comentario padre pertenece a una publicación diferente.",
                )

            # El hilo tiene dos niveles: comentario y respuesta. Responder a una
            # respuesta dejaría huérfano el árbol que pinta la interfaz.
            if comentario_padre.comentario_padre_id is not None:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="Una respuesta no se puede responder: contesta al comentario original.",
                )

            if comentario_padre.mascota_id != mascota_id:
                Seguimiento_Servicio.verificar_sin_bloqueo(
                    db=db,
                    mascota_a_id=mascota_id,
                    mascota_b_id=comentario_padre.mascota_id,
                )

        nuevo_comentario = Comentario(
            publicacion_id= publicacion_id,
            mascota_id= mascota_id,
            comentario_padre_id=datos.comentario_padre_id,
            # La columna no admite nulo: un comentario sólo con imagen guarda "".
            texto=datos.texto or ""
        )

        db.add(nuevo_comentario)
        db.flush()

        # El aviso es derivado: si falla, el comentario se publica igual. Va en
        # un punto de guardado propio para que su error no aborte la transacción.
        if mascota_autor_pub.id != mascota_id:
            try:
                with db.begin_nested():
                    db.add(
                        Notificacion(
                            destinatario_id=mascota_autor_pub.id,
                            actor_id=mascota_id,
                            tipo="COMENTARIO",
                            publicacion_id=publicacion_id,
                            comentario_id=nuevo_comentario.id,
                        )
                    )
            except Exception as error:  # el aviso no rompe el alta
                print(f"[comentario] aviso no escrito: {error}", flush=True)
        
        if(
            comentario_padre is not None
            and comentario_padre.mascota_id != mascota_id
            and comentario_padre.mascota_id != mascota_autor_pub.id
        ):

            try:
                with db.begin_nested():
                    db.add(
                        Notificacion(
                            destinatario_id=comentario_padre.mascota_id,
                            actor_id=mascota_id,
                            tipo="RESPUESTA",
                            publicacion_id=publicacion_id,
                            comentario_id=nuevo_comentario.id,
                        )
                    )
            except Exception as error:  # idem: el aviso es derivado
                print(f"[comentario] aviso de respuesta no escrito: {error}", flush=True)

        return nuevo_comentario

    @staticmethod
    def altenar_fijar_comentario_db(
        db: Session,
        comentario_id: int,
        contexto: dict,) -> Comentario:

        mascota_activa_id = contexto["mascota_id"]
        usuario_id = contexto["usuario_id"]
        sesion_id = contexto["sesion_id"]

        resultado = (
            db.query(Comentario, Publicacion)
            .join(Publicacion, Comentario.publicacion_id == Publicacion.id)
            .filter(
                Comentario.id == comentario_id,
                Comentario.eliminado_en.is_(None)
            )
            .first()
        )

        if not resultado:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="El comentario no existe o fue eliminado.",
            )

        comentario, publicacion = resultado

        if publicacion.eliminado_en is not None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="La publicación asociada fue eliminada.",
            )

        if publicacion.mascota_id != mascota_activa_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Solo el autor de la publicación puede fijar o desfijar comentarios.",
            )

        se_esta_fijando = comentario.fijado_en is None

        if se_esta_fijando:
            db.query(Comentario).filter(
                Comentario.publicacion_id == publicacion.id,
                Comentario.id != comentario_id,
                Comentario.fijado_en.isnot(None),
            ).update({Comentario.fijado_en: None}, synchronize_session=False)

            comentario.fijado_en = func.now()
        else:
            comentario.fijado_en = None

        db.flush()

        return comentario

    @staticmethod
    def eliminar_comentario_db( db: Session, comentario_id: int, contexto: dict) -> Comentario:
        
        mascota_activa_id = contexto["mascota_id"]
        usuario_id = contexto["usuario_id"]
        sesion_id = contexto["sesion_id"]

        resultado = (
            db.query(Comentario, Publicacion)
            .join(Publicacion, Comentario.publicacion_id == Publicacion.id)
            .filter(
                Comentario.id == comentario_id,
                Comentario.eliminado_en.is_(None)
            )
            .first()
        )

        if not resultado:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="El comentario no existe o ya fue eliminado.",
            )

        comentario, publicacion = resultado

        es_autor_comentario = comentario.mascota_id == mascota_activa_id
        es_dueno_publicacion = publicacion.mascota_id == mascota_activa_id

        if not (es_autor_comentario or es_dueno_publicacion):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="No tienes permisos para eliminar este comentario.",
            )

        comentario.eliminado_en = func.now()
        comentario.fijado_en = None

        return comentario

    @staticmethod
    def codificar_cursor( fijado_en: Optional[datetime], creado_en: datetime, comentario_id: int) -> str:
        es_fijado = 1 if fijado_en is not None else 0
        fijado_str = fijado_en.isoformat() if fijado_en is not None else ""
        marca = f"{es_fijado}|{fijado_str}|{creado_en.isoformat()}|{comentario_id}"
        return base64.urlsafe_b64encode(marca.encode("utf-8")).decode("utf-8")

    @staticmethod
    def decodificar_cursor(cursor: str,) -> Tuple[int, Optional[datetime], datetime, int]:
        try:
            decodificado = base64.urlsafe_b64decode(cursor.encode("utf-8")).decode("utf-8")
            es_fijado_str, fijado_str, creado_str, id_str = decodificado.split("|", 3)
            es_fijado = int(es_fijado_str)
            fijado_en = datetime.fromisoformat(fijado_str) if fijado_str else None
            creado_en = datetime.fromisoformat(creado_str)
            return es_fijado, fijado_en, creado_en, int(id_str)

        except Exception:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="El cursor de paginación tiene un formato inválido.",
            )

    @staticmethod
    def verificar_acceso_publicacion(
        db: Session, publicacion_id: int, contexto: Optional[dict]
    ) -> Publicacion:

        resultado = (
            db.query(Publicacion, Mascota)
            .join(Mascota, Publicacion.mascota_id == Mascota.id)
            .filter(
                Publicacion.id == publicacion_id,
                Publicacion.eliminado_en.is_(None)
            )
            .first()
        )

        if not resultado:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="La publicación solicitada no existe o fue eliminada.",
            )

        publicacion, mascota_autor = resultado

        if mascota_autor.eliminada_en is not None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="La mascota autora de la publicación ya no está disponible.",
            )

        viewer_mascota_id = contexto.get("mascota_id") if contexto else None

        if viewer_mascota_id is not None and viewer_mascota_id != mascota_autor.id:
            Seguimiento_Servicio.verificar_sin_bloqueo(
                db=db,
                mascota_a_id=viewer_mascota_id,
                mascota_b_id=mascota_autor.id
            )

        if not mascota_autor.es_privada:
            return publicacion

        if not contexto:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Esta publicación pertenece a un perfil privado. Inicia sesión para continuar.",
            )

        if viewer_mascota_id == mascota_autor.id:
            return publicacion

        es_tutor = (
            db.query(UsuarioMascota.usuario_id)
            .filter(
                UsuarioMascota.usuario_id == contexto["usuario_id"],
                UsuarioMascota.mascota_id == mascota_autor.id
            )
            .first()
        ) 

        if es_tutor:
            return publicacion

        if viewer_mascota_id is not None:
            es_seguidor =(
                db.query(Seguimiento.seguidor_id)
                .filter(
                    Seguimiento.seguidor_id == viewer_mascota_id,
                    Seguimiento.seguido_id == mascota_autor.id,
                    Seguimiento.estado == "ACEPTADO"
                )
                .first()
            )
            if es_seguidor:
                return publicacion

        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No tienes autorización para ver los comentarios de esta publicación privada.",
        )

    @staticmethod
    def serializar_nodo_comentario( comentario: Comentario, mascota: Mascota, foto_perfil_url: Optional[str]) -> dict: 
        esta_eliminado = comentario. eliminado_en is not None
        return{
            "id": comentario.id,
            "publicacion_id": comentario.publicacion_id,
            "comentario_padre_id": comentario.comentario_padre_id,
            "autor":(
                None
                if esta_eliminado
                else{
                    "id": mascota.id,
                    "nombre": mascota.nombre,
                    "nombre_usuario": mascota.nombre_usuario,
                    "foto_perfil_url": foto_perfil_url,
                    "verificada": bool(mascota.verificada),
                }
            ),
            "texto": None if esta_eliminado else comentario.texto,
            "fijado":comentario.fijado_en is not None and not esta_eliminado,
            "fijado_en": None if esta_eliminado else comentario.fijado_en,
            "editado": (
                not esta_eliminado
                and comentario.actualizado_en > comentario.creado_en
            ),
            "eliminado": esta_eliminado,
            "creado_en": comentario.creado_en,
            "actualizado_en": comentario.actualizado_en,
            "respuestas": [],
        }

    @staticmethod
    def listar_comentarios_publicacion_db(
        db: Session,
        publicacion_id: int,
        viewer_mascota_id: Optional[int],
        cursor: Optional[str] = None,
        limite: int = 20        
    ) -> dict:

        ComentarioHijo = aliased(Comentario)

        tiene_respuestas_activas = exists().where(
            and_(
                ComentarioHijo.comentario_padre_id == Comentario.id,
                ComentarioHijo.eliminado_en.is_(None)
            )
        )

        query_raices = (
            db.query(Comentario, Mascota, MascotaPerfil.foto_perfil_url)
            .join(Mascota, Comentario.mascota_id == Mascota.id)
            .outerjoin(MascotaPerfil, Mascota.id == MascotaPerfil.mascota_id)
            .filter(
                Comentario.publicacion_id == publicacion_id,
                Comentario.comentario_padre_id.is_(None),
                or_(
                    Comentario.eliminado_en.is_(None),
                    tiene_respuestas_activas,
                ),
                Mascota.eliminada_en.is_(None),
                Seguimiento_Servicio.filtro_sin_bloqueo(
                    viewer_mascota_id, Comentario.mascota_id
                )
            )
        )

        if cursor:
            es_fijado, cursor_fijado_en, cursor_creado_en, cursor_id = (
                Comentario_Servicio.decodificar_cursor(cursor)
            )

            if es_fijado == 1 and cursor_fijado_en is not None:
                query_raices = query_raices.filter(
                    or_(
                        and_(
                            Comentario.fijado_en.isnot(None),
                            tuple_(
                                Comentario.fijado_en,
                                Comentario.creado_en,
                                Comentario.id
                            )
                            < (cursor_fijado_en, cursor_creado_en, cursor_id),
                        ),
                        Comentario.fijado_en.is_(None),
                    )
                )
            else:
                query_raices = query_raices.filter(
                    Comentario.fijado_en.is_(None),
                    tuple_(Comentario.creado_en, Comentario.id)
                    < (cursor_creado_en, cursor_id),
                )


        filas_raices = (
            query_raices.order_by(
                Comentario.fijado_en.isnot(None).desc(),
                Comentario.fijado_en.desc(),
                Comentario.creado_en.desc(),
                Comentario.id.desc(),
            )
            .limit(limite + 1)
            .all()
        )

        has_more = len(filas_raices) > limite
        raices_pagina = filas_raices [:limite]

        raices_ordenadas: List[dict] = []
        nodos_por_id: Dict[int, dict] = {}

        for comentario, mascota, foto_url in raices_pagina:
            nodo = Comentario_Servicio.serializar_nodo_comentario(
                comentario, mascota, foto_url
            )
            raices_ordenadas.append(nodo)
            nodos_por_id[comentario.id] = nodo

        ids_nivel_actual = list(nodos_por_id.keys())
        while ids_nivel_actual:
            filas_respuestas = (
                db.query(Comentario, Mascota, MascotaPerfil.foto_perfil_url)
                .join(Mascota, Comentario.mascota_id == Mascota.id)
                .outerjoin(MascotaPerfil, Mascota.id == MascotaPerfil.mascota_id)
                .filter(
                    Comentario.publicacion_id == publicacion_id,
                    Comentario.comentario_padre_id.in_(ids_nivel_actual),
                    Comentario.eliminado_en.is_(None),
                    Mascota.eliminada_en.is_(None),
                    Seguimiento_Servicio.filtro_sin_bloqueo(
                        viewer_mascota_id, Comentario.mascota_id
                    ),
                )
                .order_by(Comentario.creado_en.asc(), Comentario.id.asc())
                .all()
            )

            siguientes_ids: List[int] = []
            for resp_comentario, resp_mascota, resp_foto in filas_respuestas:
                nodo_hijo = Comentario_Servicio.serializar_nodo_comentario(
                    resp_comentario, resp_mascota, resp_foto
                )
                padre = nodos_por_id.get(resp_comentario.comentario_padre_id)

                if padre is not None:
                    padre["respuestas"].append(nodo_hijo)
                    nodos_por_id[resp_comentario.id] = nodo_hijo
                    siguientes_ids.append(resp_comentario.id)

            ids_nivel_actual = siguientes_ids

        next_cursor = None
        if has_more and raices_pagina:
            ultimo_comentario = raices_pagina[-1][0]

            next_cursor = Comentario_Servicio.codificar_cursor(
                ultimo_comentario.fijado_en,
                ultimo_comentario.creado_en,
                ultimo_comentario.id,
            )

        return{
            "publicacion_id": publicacion_id,
            "comentarios": raices_ordenadas,
            "next_cursor": next_cursor,
            "has_more": has_more
        }