"""Feed, detalle de publicación, comentarios y me gusta.

La lectura no inventa nada nuevo: reutiliza el cursor y las reglas de
visibilidad de `Publicacion_Servicio` y los procedimientos que ya genera la
distribución (`sp_me_gusta_publicacion`). Lo que agrega es la forma del
contrato (`docs/api.md` §3) y los medios, que viven en la OODB.

Los archivos se piden en paralelo y un fallo del almacén no rompe la lectura:
la publicación se devuelve sin medios y la respuesta lo avisa en `degradado`.
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from fastapi import HTTPException, status
from sqlalchemy import func, or_, text, tuple_
from sqlalchemy.orm import Session

from src.models.COMENTARIO import Comentario
from src.models.HASHTAG import Hashtag, PublicacionHashtag
from src.models.MASCOTA import Especie, Mascota, MascotaPerfil, MascotaPreferencias, Raza
from src.models.ME_GUSTA import Me_gusta_publicacion
from src.models.PUBLICACION import Publicacion, Publicacion_guardada, Publicacion_texto
from src.models.SEGUIMIENTO import Bloqueo, Seguimiento
from src.services.comentario_servicio import Comentario_Servicio
from src.services.oodb import ClienteOodb, OodbError
from src.services import recomendacion_servicio
from src.services.publicacion_servicio import Publicacion_Servicio

LIMITE_POR_DEFECTO = 15
LIMITE_MAXIMO = 50
# El hilo se pide completo para poder aplanarlo sin cortar respuestas.
LIMITE_COMENTARIOS = 100
# Ventana del orden por relevancia: lo que se recomienda es lo reciente.
DIAS_RECOMENDACION = 7
# Tope de candidatas que se puntúan en una petición de relevancia.
MAXIMO_CANDIDATAS = recomendacion_servicio.MAXIMO_CANDIDATAS

ESTADOS_QUE_VEN = ("ACEPTADO",)


def hace(fecha: Optional[datetime]) -> str:
    """Tiempo relativo en español, como lo pintan las tarjetas del feed."""

    if fecha is None:
        return "ahora"

    ahora = datetime.now(timezone.utc).replace(tzinfo=None)
    segundos = int((ahora - fecha).total_seconds())

    if segundos < 60:
        return "ahora"

    minutos = segundos // 60

    if minutos < 60:
        return f"{minutos} min"

    horas = minutos // 60

    if horas < 24:
        return f"{horas} h"

    dias = horas // 24

    return f"{dias} d"


def minutos_desde(fecha: Optional[datetime]) -> int:
    """Minutos transcurridos; las colas del panel ordenan por antigüedad."""

    if fecha is None:
        return 0

    ahora = datetime.now(timezone.utc).replace(tzinfo=None)

    return max(0, int((ahora - fecha).total_seconds() // 60))


def hace_texto(fecha: Optional[datetime]) -> str:
    """Tiempo relativo en palabras: «hace 3 días», «hace 2 semanas»."""

    minutos = minutos_desde(fecha)

    if minutos < 1:
        return "hace un momento"

    if minutos < 60:
        return f"hace {minutos} min"

    horas = minutos // 60

    if horas < 24:
        return f"hace {horas} h"

    dias = horas // 24

    if dias < 7:
        return "hace 1 día" if dias == 1 else f"hace {dias} días"

    semanas = dias // 7

    if dias < 30:
        return "hace 1 semana" if semanas == 1 else f"hace {semanas} semanas"

    meses = dias // 30

    if dias < 365:
        return "hace 1 mes" if meses == 1 else f"hace {meses} meses"

    anios = dias // 365

    return "hace 1 año" if anios == 1 else f"hace {anios} años"


def _handle(nombre_usuario: str) -> str:
    return f"@{nombre_usuario}"


def _sin_tildes(texto: str) -> str:
    """Para comparar palabras sin que «café» y «cafe» se escapen."""

    reemplazos = str.maketrans("áéíóúüñÁÉÍÓÚÜÑ", "aeiouunAEIOUUN")

    return (texto or "").translate(reemplazos).lower()


def filtros_del_visor(db: Session, mascota_id: Optional[int]) -> dict:
    """Lo que la mascota activa decidió no ver, ya listo para comparar."""

    if mascota_id is None:
        return {"palabras": [], "sin_foto": False}

    preferencias = (
        db.query(MascotaPreferencias)
        .filter(MascotaPreferencias.mascota_id == mascota_id)
        .first()
    )

    if preferencias is None:
        return {"palabras": [], "sin_foto": False}

    palabras = preferencias.filtro_palabras or []

    return {
        "palabras": [
            _sin_tildes(str(palabra).strip())
            for palabra in (palabras if isinstance(palabras, list) else [])
            if str(palabra).strip()
        ],
        "sin_foto": bool(preferencias.filtro_cuentas_sin_foto),
    }


def _publicacion_filtrada(publicacion: dict, filtros: dict) -> bool:
    """`True` si la publicación cae por los filtros de quien mira.

    Lo propio no se filtra: quien escribió la palabra la sigue viendo.
    """

    if filtros.get("sin_foto") and not publicacion["mascota"].get("avatar"):
        return True

    if not filtros.get("palabras"):
        return False

    texto = _sin_tildes(
        " ".join(
            parte
            for parte in (publicacion.get("texto"), publicacion["mascota"].get("nombre"))
            if parte
        )
    )

    return any(palabra in texto for palabra in filtros["palabras"])


def _autores_que_sigo(db: Session, mascota_id: int) -> list[int]:
    return [
        fila[0]
        for fila in db.query(Seguimiento.seguido_id)
        .filter(
            Seguimiento.seguidor_id == mascota_id,
            Seguimiento.estado.in_(ESTADOS_QUE_VEN),
        )
        .all()
    ]


def _bloqueos(db: Session, mascota_id: int) -> list[int]:
    """Quién no debe aparecer: ni los que bloqueé ni los que me bloquearon."""

    mios = db.query(Bloqueo.bloqueado_id).filter(Bloqueo.bloqueador_id == mascota_id)
    suyos = db.query(Bloqueo.bloqueador_id).filter(Bloqueo.bloqueado_id == mascota_id)

    return [fila[0] for fila in mios.union(suyos).all()]


def _consulta_visible(db: Session, mascota_activa: Optional[int]):
    """Publicaciones vivas de autores con perfil vivo."""

    return (
        db.query(Publicacion, Publicacion_texto.texto, Mascota, MascotaPerfil)
        .outerjoin(
            Publicacion_texto, Publicacion.id == Publicacion_texto.publicacion_id
        )
        .join(Mascota, Publicacion.mascota_id == Mascota.id)
        .outerjoin(MascotaPerfil, MascotaPerfil.mascota_id == Mascota.id)
        .filter(Publicacion.eliminado_en.is_(None), Mascota.eliminada_en.is_(None))
    )


def _contadores(
    db: Session,
    ids: list[int],
    mascota_activa: Optional[int],
    usuario_id: Optional[int] = None,
) -> dict:
    """Cuatro consultas para todo el lote: me gusta, comentarios y los míos."""

    if not ids:
        return {"gusta": {}, "comentarios": {}, "mios": set(), "guardadas": set()}

    gusta = dict(
        db.query(Me_gusta_publicacion.publicacion_id, func.count())
        .filter(Me_gusta_publicacion.publicacion_id.in_(ids))
        .group_by(Me_gusta_publicacion.publicacion_id)
        .all()
    )

    comentarios = dict(
        db.query(Comentario.publicacion_id, func.count())
        .filter(
            Comentario.publicacion_id.in_(ids),
            Comentario.eliminado_en.is_(None),
        )
        .group_by(Comentario.publicacion_id)
        .all()
    )

    mios = set()

    if mascota_activa is not None:
        mios = {
            fila[0]
            for fila in db.query(Me_gusta_publicacion.publicacion_id)
            .filter(
                Me_gusta_publicacion.mascota_id == mascota_activa,
                Me_gusta_publicacion.publicacion_id.in_(ids),
            )
            .all()
        }

    guardadas = set()

    if usuario_id is not None:
        guardadas = {
            fila[0]
            for fila in db.query(Publicacion_guardada.publicacion_id)
            .filter(
                Publicacion_guardada.usuario_id == usuario_id,
                Publicacion_guardada.publicacion_id.in_(ids),
            )
            .all()
        }

    return {
        "gusta": gusta,
        "comentarios": comentarios,
        "mios": mios,
        "guardadas": guardadas,
    }


def _originales(db: Session, ids: list[int]) -> dict[int, dict]:
    """La publicación citada en una republicación, sin recursión."""

    if not ids:
        return {}

    filas = (
        db.query(Publicacion.id, Publicacion_texto.texto, Mascota)
        .outerjoin(
            Publicacion_texto, Publicacion.id == Publicacion_texto.publicacion_id
        )
        .join(Mascota, Publicacion.mascota_id == Mascota.id)
        .filter(Publicacion.id.in_(ids), Publicacion.eliminado_en.is_(None))
        .all()
    )

    return {
        fila[0]: {
            "id": fila[0],
            "texto": fila[1],
            "mascota": {
                "id": fila[2].id,
                "nombre": fila[2].nombre,
                "handle": _handle(fila[2].nombre_usuario),
            },
            # La foto del original la rellena `con_medios`, que es quien habla
            # con la OODB.
            "media": None,
        }
        for fila in filas
    }


def _como_publicacion(fila, contadores: dict, originales: dict) -> dict:
    publicacion, texto, mascota, perfil = fila

    return {
        "id": publicacion.id,
        "mascota": {
            "id": mascota.id,
            "nombre": mascota.nombre,
            "handle": _handle(mascota.nombre_usuario),
            "avatar": perfil.foto_perfil_url if perfil else None,
        },
        "tiempo": hace(publicacion.creado_en),
        "creadoEn": publicacion.creado_en.isoformat() if publicacion.creado_en else None,
        "texto": texto or None,
        "media": None,
        "likes": contadores["gusta"].get(publicacion.id, 0),
        "comentarios": contadores["comentarios"].get(publicacion.id, 0),
        "meGusta": publicacion.id in contadores["mios"],
        "guardado": publicacion.id in contadores["guardadas"],
        "editada": bool(
            publicacion.actualizado_en
            and publicacion.creado_en
            and publicacion.actualizado_en > publicacion.creado_en
        ),
        "republicacion": originales.get(publicacion.publicacion_origen_id),
    }


def _armar(
    db: Session,
    filas: list,
    mascota_activa: Optional[int],
    usuario_id: Optional[int] = None,
) -> list[dict]:
    ids = [fila[0].id for fila in filas]
    contadores = _contadores(db, ids, mascota_activa, usuario_id)
    originales = _originales(
        db, [fila[0].publicacion_origen_id for fila in filas if fila[0].publicacion_origen_id]
    )

    return [_como_publicacion(fila, contadores, originales) for fila in filas]


def feed(
    db: Session,
    mascota_activa: int,
    cursor: Optional[str] = None,
    limite: int = LIMITE_POR_DEFECTO,
    solo_seguidos: bool = False,
    usuario_id: Optional[int] = None,
    orden: str = "cronologico",
    alcance: str = "conocidas",
) -> dict:
    """Lo mío y lo de las mascotas que sigo.

    Con `solo_seguidos` se deja fuera lo propio: es la pestaña «Siguiendo» del
    feed, frente a «Para ti», que incluye también lo que publica la mascota
    activa.

    Con `orden="relevancia"` la página no es la más reciente sino la que el motor
    difuso considera mejor, dentro de una ventana de días. En ese modo el cursor
    cronológico no aplica: se devuelven las mejores del momento y `next_cursor`
    llega en nulo.
    """

    limite = max(1, min(limite, LIMITE_MAXIMO))
    por_relevancia = str(orden or "").strip().lower() in {"relevancia", "relevante", "para-ti"}
    # `alcance="todas"` es la pestaña de recomendados: el motor difuso elige entre
    # todas las mascotas, no sólo entre las que ya se siguen.
    todas = str(alcance or "").strip().lower() in {"todas", "todo", "recomendados"}
    autores = {*_autores_que_sigo(db, mascota_activa)}

    if not solo_seguidos or todas:
        autores.add(mascota_activa)

    bloqueados = _bloqueos(db, mascota_activa)

    consulta = _consulta_visible(db, mascota_activa)

    if todas:
        # Recomendados es para descubrir: lo propio ya se ve en el perfil.
        consulta = consulta.filter(Publicacion.mascota_id != mascota_activa)
    else:
        consulta = consulta.filter(Publicacion.mascota_id.in_(autores))

    if bloqueados:
        consulta = consulta.filter(~Publicacion.mascota_id.in_(bloqueados))

    if por_relevancia:
        # Ventana reciente: recomendar algo de hace un mes no aporta nada al
        # feed del día. El cursor no se usa porque el orden no es cronológico.
        desde = datetime.now() - timedelta(days=DIAS_RECOMENDACION)
        consulta = consulta.filter(Publicacion.creado_en >= desde)
        filas = (
            consulta.order_by(Publicacion.creado_en.desc(), Publicacion.id.desc())
            .limit(MAXIMO_CANDIDATAS)
            .all()
        )
    else:
        if cursor:
            fecha, publi_id = Publicacion_Servicio.decodificar_cursor(cursor)
            consulta = consulta.filter(
                tuple_(Publicacion.creado_en, Publicacion.id) < (fecha, publi_id)
            )

        filas = (
            consulta.order_by(Publicacion.creado_en.desc(), Publicacion.id.desc())
            .limit(limite + 1)
            .all()
        )

    hay_mas = len(filas) > limite and not por_relevancia
    pagina = filas if por_relevancia else filas[:limite]

    siguiente = None

    if hay_mas and pagina:
        ultima = pagina[-1][0]
        siguiente = Publicacion_Servicio.codificar_cursor(
            ultima.creado_en, ultima.id
        )

    armadas = _armar(db, pagina, mascota_activa, usuario_id)
    filtros = filtros_del_visor(db, mascota_activa)
    visibles = [
        publicacion
        for publicacion in armadas
        if publicacion["mascota"]["id"] == mascota_activa
        or not _publicacion_filtrada(publicacion, filtros)
    ]

    if por_relevancia:
        visibles = recomendacion_servicio.puntuar_publicaciones(
            db, visibles, mascota_activa, limite=limite
        )

    return {
        "publicaciones": visibles,
        "next_cursor": siguiente,
        "has_more": hay_mas,
        # Si los filtros recortan la página, el cliente puede pedir la siguiente.
        "filtradas": len(armadas) - len(visibles),
    }


def guardadas(
    db: Session,
    usuario_id: int,
    mascota_activa: Optional[int] = None,
    limite: int = 50,
) -> dict:
    """Las publicaciones que la cuenta guardó, de la más reciente a la más vieja.

    El guardado es de la cuenta (`PUBLICACION_GUARDADA`), no de la mascota, así
    que la lista no cambia al cambiar de mascota activa.
    """

    filas = (
        db.query(Publicacion, Publicacion_texto.texto, Mascota, MascotaPerfil)
        .join(
            Publicacion_guardada,
            Publicacion_guardada.publicacion_id == Publicacion.id,
        )
        .outerjoin(
            Publicacion_texto, Publicacion.id == Publicacion_texto.publicacion_id
        )
        .join(Mascota, Publicacion.mascota_id == Mascota.id)
        .outerjoin(MascotaPerfil, MascotaPerfil.mascota_id == Mascota.id)
        .filter(
            Publicacion_guardada.usuario_id == usuario_id,
            Publicacion.eliminado_en.is_(None),
            Mascota.eliminada_en.is_(None),
        )
        .order_by(Publicacion_guardada.creado_en.desc(), Publicacion.id.desc())
        .limit(max(1, min(limite, LIMITE_MAXIMO)))
        .all()
    )

    # Lo guardado de un perfil que dejó de ser visible no se muestra: el
    # guardado no da permiso sobre un perfil privado.
    visibles = [fila for fila in filas if _puede_ver(db, fila[0], mascota_activa)]

    return {"publicaciones": _armar(db, visibles, mascota_activa, usuario_id)}


def _puede_ver(db: Session, publicacion: Publicacion, mascota_activa: Optional[int]) -> bool:
    if mascota_activa is not None and publicacion.mascota_id == mascota_activa:
        return True

    autor = (
        db.query(Mascota.es_privada)
        .filter(Mascota.id == publicacion.mascota_id)
        .first()
    )

    if not autor:
        return False

    if not autor[0]:
        return True

    if mascota_activa is None:
        return False

    sigue = (
        db.query(Seguimiento.seguidor_id)
        .filter(
            Seguimiento.seguidor_id == mascota_activa,
            Seguimiento.seguido_id == publicacion.mascota_id,
            Seguimiento.estado.in_(ESTADOS_QUE_VEN),
        )
        .first()
    )

    return bool(sigue)


def publicaciones_de_mascota(
    db: Session,
    mascota_id: int,
    viewer_mascota_id: Optional[int] = None,
    limite: int = 12,
    usuario_id: Optional[int] = None,
) -> list[dict]:
    """La rejilla del perfil, con la misma tarjeta que el feed."""

    limite = max(1, min(limite, LIMITE_MAXIMO))

    filas = (
        _consulta_visible(db, viewer_mascota_id)
        .filter(Publicacion.mascota_id == mascota_id)
        .order_by(Publicacion.creado_en.desc(), Publicacion.id.desc())
        .limit(limite)
        .all()
    )

    return _armar(db, filas, viewer_mascota_id, usuario_id)


def detalle(
    db: Session,
    publi_id: int,
    mascota_activa: Optional[int],
    usuario_id: Optional[int] = None,
) -> dict:
    """Una publicación con sus comentarios; 404 si no existe o no se puede ver."""

    fila = (
        _consulta_visible(db, mascota_activa)
        .filter(Publicacion.id == publi_id)
        .first()
    )

    if not fila:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="La publicación no existe o fue eliminada.",
        )

    if not _puede_ver(db, fila[0], mascota_activa):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Esta publicación pertenece a un perfil privado.",
        )

    publicacion = _armar(db, [fila], mascota_activa, usuario_id)[0]

    return {
        "publicacion": publicacion,
        "comentarios": comentarios(db, publi_id, {"mascota_id": mascota_activa}),
    }


def _comentario_del_contrato(nodo: dict) -> dict:
    """Traduce el nodo del servicio de comentarios a la tarjeta del contrato.

    El servicio devuelve el hilo con autor, fijado y respuestas anidadas; el
    frontend pinta una lista plana con `mascota`, `tiempo` y `texto`.
    """

    autor = nodo.get("autor") or {}
    creado = nodo.get("creado_en")

    return {
        "id": nodo.get("id"),
        "mascota": {
            "id": autor.get("id"),
            "nombre": autor.get("nombre"),
            "handle": _handle(autor.get("nombre_usuario") or ""),
            "avatar": autor.get("foto_perfil_url"),
            "verificada": autor.get("verificada"),
        },
        "comentario_padre_id": nodo.get("comentario_padre_id"),
        "fijado": bool(nodo.get("fijado")),
        "editado": bool(nodo.get("editado")),
        "eliminado": bool(nodo.get("eliminado")),
        "tiempo": hace(creado) if isinstance(creado, datetime) else "ahora",
        "creadoEn": creado.isoformat() if isinstance(creado, datetime) else None,
        "texto": nodo.get("texto"),
    }


def comentarios(db: Session, publi_id: int, contexto: Optional[dict] = None) -> list[dict]:
    """Comentarios de una publicación, con el motor que ya existe.

    Se aplana el hilo (raíz y respuestas) porque la tarjeta del feed es una
    lista; el orden deja el comentario fijado primero, como lo devuelve el
    servicio.
    """

    respuesta = Comentario_Servicio.listar_comentarios_publicacion_db(
        db=db,
        publicacion_id=publi_id,
        viewer_mascota_id=(contexto or {}).get("mascota_id"),
        limite=LIMITE_COMENTARIOS,
    )

    planos = []

    def recorrer(nodos):
        for nodo in nodos:
            planos.append(_comentario_del_contrato(nodo))
            recorrer(nodo.get("respuestas") or [])

    recorrer(respuesta.get("comentarios") or [])

    filtros = filtros_del_visor(db, (contexto or {}).get("mascota_id"))

    if not filtros["palabras"]:
        return planos

    return [
        comentario
        for comentario in planos
        if comentario["mascota"]["id"] == (contexto or {}).get("mascota_id")
        or not any(
            palabra in _sin_tildes(comentario.get("texto") or "")
            for palabra in filtros["palabras"]
        )
    ]


def contar_comentarios(db: Session, publi_id: int) -> int:
    total = (
        db.query(func.count())
        .select_from(Comentario)
        .filter(
            Comentario.publicacion_id == publi_id,
            Comentario.eliminado_en.is_(None),
        )
        .scalar()
    )

    return int(total or 0)


def alternar_me_gusta(db: Session, publi_id: int, mascota_activa: int) -> dict:
    """Quita el me gusta si estaba y lo da si no, con el procedimiento del clúster."""

    fila = (
        _consulta_visible(db, mascota_activa)
        .filter(Publicacion.id == publi_id)
        .first()
    )

    if not fila:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="La publicación no existe o fue eliminada.",
        )

    if not _puede_ver(db, fila[0], mascota_activa):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No puedes reaccionar a una publicación de un perfil privado.",
        )

    existente = (
        db.query(Me_gusta_publicacion)
        .filter(
            Me_gusta_publicacion.publicacion_id == publi_id,
            Me_gusta_publicacion.mascota_id == mascota_activa,
        )
        .first()
    )

    if existente:
        db.delete(existente)
        me_gusta = False
    else:
        db.execute(
            text("CALL sp_me_gusta_publicacion(:mid, :pid, @nuevo_me_gusta)"),
            {"mid": mascota_activa, "pid": publi_id},
        )
        me_gusta = True

    db.flush()

    likes = (
        db.query(func.count())
        .select_from(Me_gusta_publicacion)
        .filter(Me_gusta_publicacion.publicacion_id == publi_id)
        .scalar()
    )

    return {"id": publi_id, "meGusta": me_gusta, "likes": int(likes or 0)}


def sugerencias(db: Session, mascota_activa: int, limite: int = 10) -> dict:
    """Mascotas públicas que no sigo, de las más seguidas a las menos.

    Cada una llega con la ficha que pinta la tarjeta de mascota: es la misma
    que usan el buscador y explorar.
    """

    limite = max(1, min(limite, 20))
    excluir = {mascota_activa, *_autores_que_sigo(db, mascota_activa), *_bloqueos(db, mascota_activa)}

    seguidores = dict(
        db.query(Seguimiento.seguido_id, func.count())
        .filter(Seguimiento.estado.in_(ESTADOS_QUE_VEN))
        .group_by(Seguimiento.seguido_id)
        .all()
    )
    publicaciones = dict(
        db.query(Publicacion.mascota_id, func.count())
        .filter(Publicacion.eliminado_en.is_(None))
        .group_by(Publicacion.mascota_id)
        .all()
    )

    filas = (
        db.query(Mascota, MascotaPerfil, Especie.nombre, Raza.nombre)
        .outerjoin(MascotaPerfil, MascotaPerfil.mascota_id == Mascota.id)
        .outerjoin(Especie, Especie.id == Mascota.especie_id)
        .outerjoin(Raza, Raza.id == Mascota.raza_id)
        .filter(Mascota.eliminada_en.is_(None), Mascota.es_privada.is_(False))
        .all()
    )

    candidatas = [
        ficha_resumida(
            mascota,
            perfil,
            especie=especie,
            raza=raza,
            seguidores=seguidores.get(mascota.id, 0),
            publicaciones=publicaciones.get(mascota.id, 0),
        )
        for mascota, perfil, especie, raza in filas
        if mascota.id not in excluir
    ]

    # El orden lo pone el motor difuso: afinidad, actividad, popularidad y trato
    # previo. El número de seguidores sigue ahí como desempate y como dato de la
    # ficha, pero deja de ser el único criterio.
    senales = recomendacion_servicio.senales_mascotas(db, mascota_activa)
    ordenadas = recomendacion_servicio.puntuar_mascotas(candidatas, senales)

    return {"sugerencias": ordenadas[:limite]}


def ficha_resumida(
    mascota: Mascota,
    perfil: Optional[MascotaPerfil],
    *,
    especie: Optional[str] = None,
    raza: Optional[str] = None,
    seguidores: int = 0,
    publicaciones: int = 0,
    siguiendo: bool = False,
    pendiente: bool = False,
    es_propia: bool = False,
) -> dict:
    """Lo justo de una mascota para pintar su tarjeta en explorar y buscar."""

    return {
        "id": mascota.id,
        "nombre": mascota.nombre,
        "handle": _handle(mascota.nombre_usuario),
        "especie": especie,
        "raza": raza,
        "bio": perfil.biografia if perfil else None,
        "avatar": perfil.foto_perfil_url if perfil else None,
        # La portada es lo que pinta la cabecera de la tarjeta en explorar.
        "portada": perfil.foto_portada_url if perfil else None,
        "seguidores": int(seguidores or 0),
        "publicaciones": int(publicaciones or 0),
        "siguiendo": bool(siguiendo),
        "pendiente": bool(pendiente),
        "esPropia": bool(es_propia),
    }


def tendencias(db: Session, limite: int = 10, dias: int = 7) -> dict:
    """Etiquetas más usadas en publicaciones vivas de los últimos días."""

    limite = max(1, min(limite, 20))
    desde = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(days=dias)

    usos = func.count(PublicacionHashtag.publicacion_id)

    filas = (
        db.query(Hashtag.texto, usos)
        .join(PublicacionHashtag, PublicacionHashtag.hashtag_id == Hashtag.id)
        .join(Publicacion, Publicacion.id == PublicacionHashtag.publicacion_id)
        .filter(
            Publicacion.eliminado_en.is_(None),
            Publicacion.creado_en >= desde,
        )
        .group_by(Hashtag.texto)
        .order_by(usos.desc(), Hashtag.texto.asc())
        .limit(limite)
        .all()
    )

    return {
        "tendencias": [
            {
                "tag": f"#{texto}",
                "total": int(total),
                "count": f"{int(total)} publicación" if int(total) == 1 else f"{int(total)} publicaciones",
            }
            for texto, total in filas
        ]
    }


async def con_medios_comentarios(oodb: ClienteOodb, comentarios: list[dict]) -> bool:
    """Cuelga la imagen de cada comentario; 404 significa «sin adjuntos»."""

    if not comentarios or not oodb.disponible:
        return False

    resultados = await asyncio.gather(
        *(oodb.contenido("COMENTARIO", comentario["id"]) for comentario in comentarios),
        return_exceptions=True,
    )

    degradado = False

    for comentario, resultado in zip(comentarios, resultados):
        if isinstance(resultado, Exception):
            if (
                isinstance(resultado, OodbError)
                and resultado.codigo == status.HTTP_404_NOT_FOUND
            ):
                continue
            degradado = True
            continue

        adjuntos = resultado.get("adjuntos") or []

        if adjuntos:
            comentario["media"] = [
                {
                    "tipo": adjunto.get("tipo"),
                    "url": adjunto.get("url"),
                    "posicion": adjunto.get("posicion"),
                }
                for adjunto in adjuntos
            ]

    return degradado


async def con_medios(oodb: ClienteOodb, publicaciones: list[dict]) -> bool:
    """Cuelga los medios de cada publicación. Devuelve si hubo degradación.

    La OODB responde 404 cuando la fila no tiene nada anclado, y eso no es un
    error: la publicación simplemente no lleva archivos.
    """

    if not publicaciones:
        return False

    if not oodb.disponible:
        return True

    resultados = await asyncio.gather(
        *(
            oodb.contenido("PUBLICACION", publicacion["id"])
            for publicacion in publicaciones
        ),
        return_exceptions=True,
    )

    degradado = False

    for publicacion, resultado in zip(publicaciones, resultados):
        if isinstance(resultado, Exception):
            if isinstance(resultado, OodbError) and resultado.codigo == status.HTTP_404_NOT_FOUND:
                continue
            degradado = True
            continue

        adjuntos = resultado.get("adjuntos") or []

        if adjuntos:
            publicacion["media"] = [
                {
                    "tipo": adjunto.get("tipo"),
                    "url": adjunto.get("url"),
                    "posicion": adjunto.get("posicion"),
                    "duracion": adjunto.get("duracion"),
                }
                for adjunto in adjuntos
            ]

    # La publicación citada en una republicación también enseña su foto.
    citadas = {
        publicacion["republicacion"]["id"]: publicacion["republicacion"]
        for publicacion in publicaciones
        if publicacion.get("republicacion") and publicacion["republicacion"].get("id")
    }

    if citadas:
        resultados = await asyncio.gather(
            *(oodb.contenido("PUBLICACION", original_id) for original_id in citadas),
            return_exceptions=True,
        )

        for original_id, resultado in zip(citadas, resultados):
            if isinstance(resultado, Exception):
                continue

            adjuntos = resultado.get("adjuntos") or []

            if adjuntos:
                citadas[original_id]["media"] = {
                    "tipo": adjuntos[0].get("tipo"),
                    "url": adjuntos[0].get("url"),
                }

    return degradado


def alternar_guardado(db: Session, publi_id: int, usuario_id: int) -> dict:
    """Guarda o quita de guardados la publicación, y dice cómo quedó.

    `PUBLICACION_GUARDADA` se identifica por la pareja (cuenta, publicación),
    así que repetir la operación no duplica nada: alterna.
    """

    viva = (
        db.query(Publicacion.id)
        .filter(Publicacion.id == publi_id, Publicacion.eliminado_en.is_(None))
        .first()
    )

    if not viva:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="La publicación no existe o fue eliminada.",
        )

    guardada = (
        db.query(Publicacion_guardada)
        .filter(
            Publicacion_guardada.usuario_id == usuario_id,
            Publicacion_guardada.publicacion_id == publi_id,
        )
        .first()
    )

    if guardada:
        db.delete(guardada)
        db.commit()
        return {"guardado": False, "publicacion_id": publi_id}

    db.add(Publicacion_guardada(usuario_id=usuario_id, publicacion_id=publi_id))
    db.commit()

    return {"guardado": True, "publicacion_id": publi_id}


def comentario_creado(db: Session, comentario_id: int) -> dict:
    """El comentario recién creado, con la misma forma que la lista.

    La alta devolvía la fila cruda y la pantalla pintaba el comentario con la
    forma del contrato: sin autor, el render reventaba. Se lee la fila con su
    mascota y su perfil y se traduce igual que el resto del hilo.
    """

    fila = (
        db.query(Comentario, Mascota, MascotaPerfil.foto_perfil_url)
        .join(Mascota, Comentario.mascota_id == Mascota.id)
        .outerjoin(MascotaPerfil, MascotaPerfil.mascota_id == Mascota.id)
        .filter(Comentario.id == comentario_id)
        .first()
    )

    if not fila:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="El comentario no existe.",
        )

    comentario, mascota, avatar = fila

    return _comentario_del_contrato(
        {
            "id": comentario.id,
            "comentario_padre_id": comentario.comentario_padre_id,
            "texto": comentario.texto,
            "fijado": bool(comentario.fijado_en),
            "eliminado": comentario.eliminado_en is not None,
            "editado": bool(
                comentario.actualizado_en
                and comentario.creado_en
                and comentario.actualizado_en > comentario.creado_en
            ),
            "creado_en": comentario.creado_en,
            "autor": {
                "id": mascota.id,
                "nombre": mascota.nombre,
                "nombre_usuario": mascota.nombre_usuario,
                "foto_perfil_url": avatar,
                "verificada": bool(mascota.verificada),
            },
        }
    )


CATEGORIAS_REPORTE = (
    "SPAM",
    "ACOSO",
    "CONTENIDO_INAPROPIADO",
    "VIOLENCIA",
    "SUPLANTACION",
    "DERECHOS_AUTOR",
    "OTRO",
)


def reportar_publicacion(
    db: Session,
    publi_id: int,
    reportante_id: int,
    categoria: str,
    detalle: Optional[str] = None,
) -> dict:
    """Reporta una publicación. Un segundo reporte abierto del mismo caso da 409."""

    limpia = (categoria or "").strip().upper()

    if limpia not in CATEGORIAS_REPORTE:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Esa categoría de reporte no existe.",
        )

    fila = (
        db.query(Publicacion.mascota_id)
        .filter(Publicacion.id == publi_id, Publicacion.eliminado_en.is_(None))
        .first()
    )

    if not fila:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="La publicación no existe o fue eliminada.",
        )

    if fila[0] == reportante_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No puedes reportar tu propia publicación.",
        )

    abierto = db.execute(
        text(
            """
            SELECT id FROM REPORTE
             WHERE reportado_por_mascota_id = :reportante
               AND publicacion_id = :publicacion
               AND estado IN ('PENDIENTE', 'EN_REVISION')
             LIMIT 1
            """
        ),
        {"reportante": reportante_id, "publicacion": publi_id},
    ).fetchone()

    if abierto:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Ya reportaste esta publicación; el reporte #{abierto[0]} sigue abierto.",
        )

    db.execute(
        text(
            """
            INSERT INTO REPORTE
                (reportado_por_mascota_id, categoria, publicacion_id, detalle, estado)
            VALUES (:reportante, :categoria, :publicacion, :detalle, 'PENDIENTE')
            """
        ),
        {
            "reportante": reportante_id,
            "categoria": limpia,
            "publicacion": publi_id,
            "detalle": (detalle or "").strip() or None,
        },
    )
    db.commit()

    return {
        "reporte": True,
        "publicacion_id": publi_id,
        "categoria": limpia,
        "mensaje": "Recibimos tu reporte. El equipo de moderación lo revisará.",
    }
