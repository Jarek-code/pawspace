"""Perfiles de mascota: la ficha pública, la propia y sus acciones.

La ficha se arma con lo que ya existe: `MASCOTA` + el satélite `MASCOTA_PERFIL`,
especie y raza del catálogo, el tutor por `USUARIO_MASCOTA` (el primero que
registró a la mascota es el principal) y la rejilla con el mismo armado del feed.

Seguir, bloquear y desbloquear se delegan en `Seguimiento_Controlador`: las
reglas de bloqueo, perfil privado y notificaciones ya están ahí.
"""

from __future__ import annotations

from datetime import date
from typing import Optional

from fastapi import HTTPException, status
from sqlalchemy import func, text
from sqlalchemy.orm import Session

from src.models.MASCOTA import (
    Especie,
    Mascota,
    MascotaPerfil,
    MascotaPreferencias,
    Raza,
    UsuarioMascota,
)
from src.models.PUBLICACION import Publicacion
from src.models.SEGUIMIENTO import Bloqueo, Seguimiento
from src.models.USUARIO import Usuario
from src.services import feed_servicio
from src.services.mascota_servicio import sexo_a_texto
from src.services.ajustes_servicio import unir_ubicacion

CATEGORIAS_REPORTE = (
    "SPAM",
    "ACOSO",
    "CONTENIDO_INAPROPIADO",
    "VIOLENCIA",
    "SUPLANTACION",
    "DERECHOS_AUTOR",
    "OTRO",
)


def por_handle(db: Session, handle: str) -> Mascota:
    """Mascota viva por su handle; 404 si no existe."""

    limpio = (handle or "").strip().lstrip("@").lower()

    mascota = (
        db.query(Mascota)
        .filter(
            func.lower(Mascota.nombre_usuario) == limpio,
            Mascota.eliminada_en.is_(None),
        )
        .first()
    )

    if not mascota:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No encontramos esta mascota.",
        )

    return mascota


def _tutor(db: Session, mascota_id: int) -> Optional[dict]:
    """El tutor principal es el primero que registró a la mascota."""

    fila = (
        db.query(Usuario, UsuarioMascota.creado_en)
        .join(UsuarioMascota, UsuarioMascota.usuario_id == Usuario.id)
        .filter(UsuarioMascota.mascota_id == mascota_id)
        .order_by(UsuarioMascota.creado_en.asc(), Usuario.id.asc())
        .first()
    )

    if not fila:
        return None

    usuario, _ = fila

    return {
        "id": usuario.id,
        "nombre": usuario.nombre,
        # El handle de la persona comparte espacio con las mascotas.
        "handle": f"@{usuario.nombre_usuario}" if usuario.nombre_usuario else None,
    }


def _stats(db: Session, mascota_id: int) -> dict:
    publicaciones = (
        db.query(func.count())
        .select_from(Publicacion)
        .filter(
            Publicacion.mascota_id == mascota_id,
            Publicacion.eliminado_en.is_(None),
        )
        .scalar()
    )
    seguidores = (
        db.query(func.count())
        .filter(
            Seguimiento.seguido_id == mascota_id,
            Seguimiento.estado == "ACEPTADO",
        )
        .scalar()
    )
    siguiendo = (
        db.query(func.count())
        .filter(
            Seguimiento.seguidor_id == mascota_id,
            Seguimiento.estado == "ACEPTADO",
        )
        .scalar()
    )

    return {
        "publicaciones": int(publicaciones or 0),
        "seguidores": int(seguidores or 0),
        "siguiendo": int(siguiendo or 0),
    }


def lista_de_seguimiento(db: Session, mascota, sentido: str) -> dict:
    """Quiénes siguen a la mascota o a quiénes sigue, con su ficha de tarjeta.

    Es lo que abren los números del perfil: al tocar «Seguidores» se ve la lista
    y al tocar «Siguiendo», la otra.
    """

    sigue_a = str(sentido or "").strip().lower() in {"siguiendo", "following"}

    if sigue_a:
        consulta = (
            db.query(Mascota)
            .join(Seguimiento, Seguimiento.seguido_id == Mascota.id)
            .filter(
                Seguimiento.seguidor_id == mascota.id,
                Seguimiento.estado == "ACEPTADO",
                Mascota.eliminada_en.is_(None),
            )
        )
    else:
        consulta = (
            db.query(Mascota)
            .join(Seguimiento, Seguimiento.seguidor_id == Mascota.id)
            .filter(
                Seguimiento.seguido_id == mascota.id,
                Seguimiento.estado == "ACEPTADO",
                Mascota.eliminada_en.is_(None),
            )
        )

    filas = (
        consulta.outerjoin(
            MascotaPerfil, MascotaPerfil.mascota_id == Mascota.id
        )
        .add_columns(MascotaPerfil)
        .order_by(Mascota.nombre.asc())
        .limit(200)
        .all()
    )

    return {
        "handle": f"@{mascota.nombre_usuario}",
        "sentido": "siguiendo" if sigue_a else "seguidores",
        "mascotas": [
            {
                "id": fila[0].id,
                "nombre": fila[0].nombre,
                "handle": f"@{fila[0].nombre_usuario}",
                "avatar": fila[1].foto_perfil_url if fila[1] else None,
                "portada": fila[1].foto_portada_url if fila[1] else None,
                "bio": fila[1].biografia if fila[1] else None,
                "siguiendo": sigue_a,
            }
            for fila in filas
        ],
    }


def _relacion(db: Session, mascota_id: int, viewer: Optional[int]) -> dict:
    if viewer is None:
        return {"siguiendo": False, "pendiente": False, "bloqueado": False}

    fila = (
        db.query(Seguimiento.estado)
        .filter(
            Seguimiento.seguidor_id == viewer,
            Seguimiento.seguido_id == mascota_id,
        )
        .first()
    )
    bloqueado = (
        db.query(Bloqueo.bloqueador_id)
        .filter(
            Bloqueo.bloqueador_id == viewer,
            Bloqueo.bloqueado_id == mascota_id,
        )
        .first()
    )

    return {
        "siguiendo": bool(fila and fila[0] == "ACEPTADO"),
        "pendiente": bool(fila and fila[0] == "PENDIENTE"),
        "bloqueado": bool(bloqueado),
    }


def ficha(
    db: Session,
    mascota: Mascota,
    viewer: Optional[int],
    usuario_id: Optional[int] = None,
) -> dict:
    """El perfil como lo pinta la interfaz, con lo que el visitante puede ver."""

    perfil = (
        db.query(MascotaPerfil).filter(MascotaPerfil.mascota_id == mascota.id).first()
    )
    especie = (
        db.query(Especie.nombre).filter(Especie.id == mascota.especie_id).first()
    )
    raza = db.query(Raza.nombre).filter(Raza.id == mascota.raza_id).first()
    relacion = _relacion(db, mascota.id, viewer)
    es_propia = viewer == mascota.id
    privada_sin_permiso = bool(mascota.es_privada) and not (es_propia or relacion["siguiendo"])
    oculto = relacion["bloqueado"] or privada_sin_permiso

    # La ubicación sólo se publica si la mascota lo decidió en sus permisos;
    # quien la administra siempre la ve para poder editarla.
    fila = (
        db.query(MascotaPreferencias.mostrar_ubicacion)
        .filter(MascotaPreferencias.mascota_id == mascota.id)
        .first()
    )
    mostrar = es_propia or bool(fila[0]) if fila else es_propia

    ubicacion = None

    if perfil and mostrar:
        ubicacion = unir_ubicacion(
            perfil.ubicacion_ciudad, perfil.ubicacion_pais
        )

    return {
        "id": mascota.id,
        "nombre": mascota.nombre,
        "handle": f"@{mascota.nombre_usuario}",
        "especie": especie[0] if especie else None,
        "raza": raza[0] if raza else None,
        "sexo": sexo_a_texto(mascota.sexo),
        "fechaNacimiento": (
            mascota.fecha_nacimiento.isoformat() if mascota.fecha_nacimiento else None
        ),
        "bio": perfil.biografia if perfil else None,
        "avatar": perfil.foto_perfil_url if perfil else None,
        "portada": perfil.foto_portada_url if perfil else None,
        "sitioWeb": perfil.sitio_web if perfil else None,
        "ubicacion": ubicacion,
        "privacidad": "privado" if mascota.es_privada else "publico",
        "verificada": bool(mascota.verificada),
        "tutor": _tutor(db, mascota.id),
        "stats": _stats(db, mascota.id),
        "esPropia": es_propia,
        "siguiendo": relacion["siguiendo"],
        "pendiente": relacion["pendiente"],
        "bloqueado": relacion["bloqueado"],
        "contenidoBloqueado": oculto,
        "publicaciones": [] if oculto else feed_servicio.publicaciones_de_mascota(
            db, mascota.id, viewer, usuario_id=usuario_id
        ),
        "sugerencias": [] if oculto else _sugerencias(db, mascota.id, viewer),
    }


def _sugerencias(db: Session, mascota_id: int, viewer: Optional[int]) -> list[dict]:
    """Las mismas sugerencias del riel del feed, sin la mascota del perfil."""

    if viewer is None:
        return []

    datos = feed_servicio.sugerencias(db, viewer)
    vistas = set()

    limpias = []

    for item in datos["sugerencias"]:
        if item["id"] in (mascota_id, viewer) or item["id"] in vistas:
            continue

        vistas.add(item["id"])
        limpias.append(item)

    return limpias[:6]


# ESCRITURA

def actualizar(
    db: Session,
    mascota: Mascota,
    datos,
    usuario_id: int,
) -> Mascota:
    """Edita la ficha de la propia mascota; el handle no puede pisar a otra."""

    if datos.nombre is not None:
        nombre = datos.nombre.strip()

        if not nombre:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Escribe el nombre de tu mascota.",
            )

        mascota.nombre = nombre

    if datos.usuario is not None:
        handle = datos.usuario.strip().lstrip("@")

        if not (3 <= len(handle) <= 30):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=(
                    "Usa entre 3 y 30 caracteres: letras, números, punto o "
                    "guion bajo."
                ),
            )

        if handle.lower() != mascota.nombre_usuario.lower():
            ocupada = (
                db.query(Mascota.id)
                .filter(
                    func.lower(Mascota.nombre_usuario) == handle.lower(),
                    Mascota.id != mascota.id,
                )
                .first()
            )

            if ocupada:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Ese nombre de usuario ya está ocupado.",
                )

            # El handle de la persona comparte espacio con el de las mascotas: no
            # vale ni el de la propia cuenta que administra la mascota.
            en_cuenta = (
                db.query(Usuario.id)
                .filter(func.lower(Usuario.nombre_usuario) == handle.lower())
                .first()
            )

            if en_cuenta:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Ese nombre de usuario lo usa una cuenta.",
                )

        mascota.nombre_usuario = handle

    if datos.especie_id is not None or (datos.especie or "").strip():
        from src.services import catalogo_servicio

        especie_id = catalogo_servicio.resolver_especie(
            db, datos.especie_id, datos.especie
        )

        existe = (
            db.query(Especie.id).filter(Especie.id == especie_id).first()
            if especie_id
            else None
        )

        if not existe:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Esa especie no está en el catálogo.",
            )

        mascota.especie_id = especie_id

    if datos.raza_id is not None or datos.raza is not None:
        from src.services import catalogo_servicio

        raza_id = catalogo_servicio.resolver_raza(
            db, mascota.especie_id, datos.raza_id, datos.raza
        )

        if raza_id is not None:
            raza = db.query(Raza.id).filter(Raza.id == raza_id).first()

            if not raza:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="Esa raza no está en el catálogo.",
                )

            mascota.raza_id = raza_id

    if datos.sexo is not None:
        mascota.sexo = datos.sexo or None

    if datos.fechaNacimiento is not None:
        if datos.fechaNacimiento > date.today():
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="La fecha de nacimiento no puede estar en el futuro.",
            )

        mascota.fecha_nacimiento = datos.fechaNacimiento

    if datos.privacidad is not None:
        mascota.es_privada = datos.privacidad == "privado"

    perfil = (
        db.query(MascotaPerfil).filter(MascotaPerfil.mascota_id == mascota.id).first()
    )

    if perfil is None:
        perfil = MascotaPerfil(mascota_id=mascota.id)
        db.add(perfil)

    if datos.bio is not None:
        if len(datos.bio.strip()) > 1000:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="La biografía supera los 1000 caracteres.",
            )

        perfil.biografia = datos.bio.strip() or None

    if datos.avatar is not None:
        perfil.foto_perfil_url = datos.avatar or None

    if datos.portada is not None:
        perfil.foto_portada_url = datos.portada or None

    if datos.sitio_web is not None:
        perfil.sitio_web = datos.sitio_web.strip() or None

    db.commit()
    db.refresh(mascota)

    return mascota


def reportar(
    db: Session,
    mascota: Mascota,
    reportante_id: int,
    categoria: str,
    detalle: Optional[str],
) -> dict:
    """Reporta una mascota. Un segundo reporte abierto del mismo caso da 409."""

    limpia = (categoria or "").strip().upper()

    if limpia not in CATEGORIAS_REPORTE:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Esa categoría de reporte no existe.",
        )

    if reportante_id == mascota.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No puedes reportar tu propia mascota.",
        )

    abierto = db.execute(
        text(
            """
            SELECT id FROM REPORTE
             WHERE reportado_por_mascota_id = :reportante
               AND mascota_id = :mascota
               AND estado IN ('PENDIENTE', 'EN_REVISION')
             LIMIT 1
            """
        ),
        {"reportante": reportante_id, "mascota": mascota.id},
    ).fetchone()

    if abierto:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Ya reportaste esta mascota; el reporte #{abierto[0]} sigue abierto.",
        )

    db.execute(
        text(
            """
            INSERT INTO REPORTE
                (reportado_por_mascota_id, categoria, mascota_id, detalle)
            VALUES (:reportante, :categoria, :mascota, :detalle)
            """
        ),
        {
            "reportante": reportante_id,
            "categoria": limpia,
            "mascota": mascota.id,
            "detalle": (detalle or "").strip()[:2000] or None,
        },
    )

    nuevo = db.execute(text("SELECT LAST_INSERT_ID()")).scalar()
    db.commit()

    return {"id": str(nuevo), "categoria": limpia, "reportado": True}
