"""Ajustes de la cuenta: lo que la persona ve y edita en `/ajustes/cuenta`.

La cuenta vive en `USUARIO`, sus datos fríos en el satélite `USUARIO_PERFIL`, la
privacidad y los filtros en `MASCOTA_PREFERENCIAS` (son por mascota, no por
cuenta) y los bloqueos en `BLOQUEO`.

El handle comparte espacio con el de las mascotas, así que al cambiarlo se
comprueba contra `MASCOTA.nombre_usuario` además de contra las otras cuentas:
un `UNIQUE` no puede cruzar tablas y el choque se vería como dos `@` iguales.
"""

from __future__ import annotations

import re
from datetime import datetime
from typing import Optional

from fastapi import HTTPException, status
from sqlalchemy import func, text
from sqlalchemy.orm import Session

from src.models.MASCOTA import (
    Mascota,
    MascotaPerfil,
    MascotaPreferencias,
    UsuarioMascota,
)
from src.models.SESION import Sesion
from src.models.SEGUIMIENTO import Bloqueo
from src.models.USUARIO import Usuario, Usuario_Credenciales, UsuarioPerfil
from src.services.feed_servicio import hace
from src.services.oodb import ruta_publica
from src.services.sesion_servicio import Sesion_Servicio

HANDLE = re.compile(r"^[A-Za-z0-9._]{3,30}$")
MAXIMO_BIO = 300
MESES = (
    "enero", "febrero", "marzo", "abril", "mayo", "junio",
    "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre",
)


# HELPERS

def partir_ubicacion(valor: Optional[str]) -> tuple[Optional[str], Optional[str]]:
    """«Madrid, España» -> (Madrid, España). Sin coma, todo cuenta como ciudad."""

    limpio = (valor or "").strip()

    if not limpio:
        return None, None

    if "," not in limpio:
        return limpio, None

    ciudad, pais = limpio.rsplit(",", 1)

    return ciudad.strip() or None, pais.strip() or None


def unir_ubicacion(ciudad: Optional[str], pais: Optional[str]) -> Optional[str]:
    partes = [parte for parte in (ciudad, pais) if parte]

    return ", ".join(partes) if partes else None


def mes_legible(fecha: Optional[datetime]) -> Optional[str]:
    if not fecha:
        return None

    return f"{MESES[fecha.month - 1]} {fecha.year}"


# LECTURA

def cuenta(db: Session, usuario: Usuario) -> dict:
    perfil = (
        db.query(UsuarioPerfil).filter(UsuarioPerfil.usuario_id == usuario.id).first()
    )

    return {
        "id": usuario.id,
        "nombre": usuario.nombre,
        "email": usuario.email,
        "handle": f"@{usuario.nombre_usuario}" if usuario.nombre_usuario else None,
        "telefono": perfil.telefono if perfil else None,
        "ubicacion": unir_ubicacion(
            perfil.ubicacion_ciudad if perfil else None,
            perfil.ubicacion_pais if perfil else None,
        ),
        "bio": perfil.biografia if perfil else None,
        "avatar": ruta_publica(perfil.foto_perfil_url) if perfil else None,
        "miembroDesde": mes_legible(usuario.creado_en),
        "rol": usuario.rol,
        "esAdmin": usuario.rol in ("ADMIN", "MODERADOR", "SOPORTE", "EDITOR"),
    }


def sesiones(db: Session, usuario_id: int, sesion_actual: Optional[str]) -> list[dict]:
    filas = Sesion_Servicio.listar_actividades(db, usuario_id)

    return [
        {
            "id": sesion.id,
            "dispositivo": sesion.dispositivo or "Dispositivo desconocido",
            "plataforma": sesion.plataforma,
            "ubicacion": unir_ubicacion(
                sesion.ubicacion_ciudad, sesion.ubicacion_pais
            ),
            "tiempo": hace(sesion.ultima_actividad_en),
            "iniciadaEn": (
                sesion.iniciada_en.isoformat() if sesion.iniciada_en else None
            ),
            "actual": sesion.id == sesion_actual,
        }
        for sesion in filas
    ]


def _preferencias(db: Session, mascota_id: int) -> Optional[MascotaPreferencias]:
    return (
        db.query(MascotaPreferencias)
        .filter(MascotaPreferencias.mascota_id == mascota_id)
        .first()
    )


def privacidad(db: Session, mascota_id: int) -> dict:
    """Los permisos son de la mascota activa, no de la cuenta."""

    preferencias = _preferencias(db, mascota_id)
    mascota = db.query(Mascota).filter(Mascota.id == mascota_id).first()

    if not preferencias:
        return {
            "perfilPublico": not (mascota.es_privada if mascota else False),
            "mostrarUbicacion": False,
            "mensajesDesconocidos": False,
            "compartirHistorias": True,
        }

    return {
        "perfilPublico": not (mascota.es_privada if mascota else False),
        "mostrarUbicacion": bool(preferencias.mostrar_ubicacion),
        "mensajesDesconocidos": bool(preferencias.permitir_mensajes_desconocidos),
        "compartirHistorias": bool(preferencias.compartir_historias_seguidores),
    }


def filtros(db: Session, mascota_id: int) -> dict:
    preferencias = _preferencias(db, mascota_id)

    if not preferencias:
        return {
            "ocultarComentariosOfensivos": False,
            "filtrarPalabrasClave": False,
            "ocultarCuentasSinFoto": False,
            "palabras": [],
        }

    palabras = preferencias.filtro_palabras or []

    return {
        "ocultarComentariosOfensivos": bool(preferencias.filtro_comentarios_ofensivos),
        "filtrarPalabrasClave": bool(palabras),
        "ocultarCuentasSinFoto": bool(preferencias.filtro_cuentas_sin_foto),
        "palabras": palabras if isinstance(palabras, list) else [],
    }


def reportes(db: Session, mascota_id: int, limite: int = 50) -> list[dict]:
    """Reportes enviados por la mascota activa, del más nuevo al más viejo.

    `REPORTE` todavía no tiene modelo de SQLAlchemy; se lee con una consulta
    directa mientras el panel no lo necesite con relaciones.
    """

    filas = db.execute(
        text(
            """
            SELECT r.id, r.categoria, r.estado, r.detalle, r.creado_en,
                   r.resuelto_en, r.resolucion
              FROM REPORTE r
             WHERE r.reportado_por_mascota_id = :mascota
             ORDER BY r.creado_en DESC, r.id DESC
             LIMIT :limite
            """
        ),
        {"mascota": mascota_id, "limite": limite},
    ).fetchall()

    return [
        {
            "id": str(fila[0]),
            "titulo": fila[1].replace("_", " ").capitalize(),
            "categoria": fila[1],
            "estado": fila[2],
            "detalle": fila[3],
            "fecha": hace(fila[4]),
            "creadoEn": fila[4].isoformat() if fila[4] else None,
            "resueltoEn": fila[5].isoformat() if fila[5] else None,
            "resolucion": fila[6],
            "cronologia": _cronologia(fila[4], fila[5], fila[6]),
        }
        for fila in filas
    ]


def _cronologia(creado, resuelto, resolucion) -> list[dict]:
    pasos = [{"fecha": "Envío", "texto": "Enviaste el reporte."}]

    if resuelto:
        pasos.append(
            {
                "fecha": hace(resuelto),
                "texto": resolucion or "El equipo resolvió el reporte.",
            }
        )

    return pasos


def bloqueados(db: Session, mascota_id: int) -> list[dict]:
    filas = (
        db.query(Mascota, MascotaPerfil.foto_perfil_url)
        .join(Bloqueo, Bloqueo.bloqueado_id == Mascota.id)
        .outerjoin(MascotaPerfil, MascotaPerfil.mascota_id == Mascota.id)
        .filter(Bloqueo.bloqueador_id == mascota_id, Mascota.eliminada_en.is_(None))
        .all()
    )

    return sorted(
        (
            {
                "id": mascota.id,
                "nombre": mascota.nombre,
                "handle": f"@{mascota.nombre_usuario}",
                "avatar": avatar,
            }
            for mascota, avatar in filas
        ),
        key=lambda item: item["nombre"].lower(),
    )


def todos(
    db: Session, usuario: Usuario, mascota_id: int, sesion_actual: Optional[str]
) -> dict:
    """El bloque completo que pinta la pantalla de ajustes."""

    return {
        "cuenta": cuenta(db, usuario),
        "sesiones": sesiones(db, usuario.id, sesion_actual),
        "privacidad": privacidad(db, mascota_id),
        "filtros": filtros(db, mascota_id),
        "reportes": reportes(db, mascota_id),
        "bloqueados": bloqueados(db, mascota_id),
    }


# ESCRITURA

def _handle_ocupado(db: Session, handle: str, usuario_id: int) -> Optional[str]:
    """Dice en qué tabla está ocupado, o `None` si está libre."""

    en_cuenta = (
        db.query(Usuario.id)
        .filter(
            func.lower(Usuario.nombre_usuario) == handle.lower(),
            Usuario.id != usuario_id,
        )
        .first()
    )

    if en_cuenta:
        return "cuenta"

    en_mascota = (
        db.query(Mascota.id)
        .filter(func.lower(Mascota.nombre_usuario) == handle.lower())
        .first()
    )

    if en_mascota:
        return "mascota"

    return None


def actualizar_cuenta(
    db: Session, usuario: Usuario, datos, actualizar_avatar: bool = True
) -> dict:
    """Aplica los cambios validados y devuelve la cuenta como quedó."""

    if datos.nombre is not None:
        nombre = datos.nombre.strip()

        if not nombre:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Escribe tu nombre.",
            )

        usuario.nombre = nombre

    if datos.email is not None:
        email = datos.email.strip().lower()

        if email != usuario.email:
            repetido = (
                db.query(Usuario.id).filter(Usuario.email == email).first()
            )

            if repetido:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Ese correo ya está registrado.",
                )

            usuario.email = email

    if datos.usuario is not None:
        handle = datos.usuario.strip().lstrip("@")

        if not HANDLE.match(handle):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=(
                    "Usa entre 3 y 30 caracteres: letras, números, punto o "
                    "guion bajo."
                ),
            )

        if handle.lower() != (usuario.nombre_usuario or "").lower():
            ocupado = _handle_ocupado(db, handle, usuario.id)

            if ocupado == "mascota":
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Ese nombre de usuario ya lo usa una mascota.",
                )

            if ocupado == "cuenta":
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Ese nombre de usuario ya está ocupado.",
                )

        usuario.nombre_usuario = handle

    if datos.bio is not None and len(datos.bio.strip()) > MAXIMO_BIO:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"La biografía supera los {MAXIMO_BIO} caracteres.",
        )

    perfil = (
        db.query(UsuarioPerfil).filter(UsuarioPerfil.usuario_id == usuario.id).first()
    )

    if perfil is None:
        perfil = UsuarioPerfil(usuario_id=usuario.id)
        db.add(perfil)

    if datos.telefono is not None:
        perfil.telefono = datos.telefono.strip() or None

    if datos.ubicacion is not None:
        ciudad, pais = partir_ubicacion(datos.ubicacion)
        perfil.ubicacion_ciudad = ciudad
        perfil.ubicacion_pais = pais

    if datos.bio is not None:
        perfil.biografia = datos.bio.strip() or None

    if actualizar_avatar and datos.avatar is not None:
        perfil.foto_perfil_url = datos.avatar or None

    db.commit()
    db.refresh(usuario)

    return cuenta(db, usuario)


def _preferencias_o_nuevas(db: Session, mascota_id: int) -> MascotaPreferencias:
    """Crea la fila de preferencias con los valores por defecto si no existe."""

    preferencias = _preferencias(db, mascota_id)

    if preferencias is None:
        preferencias = MascotaPreferencias(mascota_id=mascota_id)
        db.add(preferencias)
        db.flush()

    return preferencias


def mascota_por_handle(db: Session, handle: str):
    limpio = (handle or "").strip().lstrip("@").lower()

    return (
        db.query(Mascota)
        .filter(
            func.lower(Mascota.nombre_usuario) == limpio,
            Mascota.eliminada_en.is_(None),
        )
        .first()
    )


def actualizar_privacidad(db: Session, mascota_id: int, datos) -> dict:
    """`perfilPublico` vive en MASCOTA; el resto, en las preferencias."""

    preferencias = _preferencias_o_nuevas(db, mascota_id)

    if datos.perfilPublico is not None:
        db.query(Mascota).filter(Mascota.id == mascota_id).update(
            {Mascota.es_privada: not datos.perfilPublico}
        )

    if datos.mostrarUbicacion is not None:
        preferencias.mostrar_ubicacion = datos.mostrarUbicacion

    if datos.mensajesDesconocidos is not None:
        preferencias.permitir_mensajes_desconocidos = datos.mensajesDesconocidos

    if datos.compartirHistorias is not None:
        preferencias.compartir_historias_seguidores = datos.compartirHistorias

    db.commit()
    db.refresh(preferencias)

    return privacidad(db, mascota_id)


def actualizar_filtros(db: Session, mascota_id: int, datos) -> dict:
    preferencias = _preferencias_o_nuevas(db, mascota_id)

    if datos.ocultarComentariosOfensivos is not None:
        preferencias.filtro_comentarios_ofensivos = datos.ocultarComentariosOfensivos

    if datos.ocultarCuentasSinFoto is not None:
        preferencias.filtro_cuentas_sin_foto = datos.ocultarCuentasSinFoto

    if datos.palabras is not None:
        preferencias.filtro_palabras = datos.palabras or None
    elif datos.filtrarPalabrasClave is not None:
        # Encender el filtro sin lista lo deja vacío; apagarlo borra la lista.
        if not datos.filtrarPalabrasClave:
            preferencias.filtro_palabras = None

    db.commit()
    db.refresh(preferencias)

    return filtros(db, mascota_id)


def cambiar_contrasena(db: Session, usuario: Usuario, actual: str, nueva: str) -> None:
    """Cambia la contraseña; el resto de sesiones se cierra fuera, con su motivo."""

    from src.services.check_this import Auten_Token, contra_encrip

    credenciales = (
        db.query(Usuario_Credenciales)
        .filter(Usuario_Credenciales.usuario_id == usuario.id)
        .first()
    )

    if credenciales is None or not Auten_Token.verifica_contra(actual, credenciales.contrasena_hash):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="La contraseña actual no es correcta.",
        )

    if actual == nueva:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="La contraseña nueva debe ser distinta de la actual.",
        )

    credenciales.contrasena_hash = contra_encrip.hash(nueva)
    # Esta marca es la que invalida los tokens vivos: el guard compara el `iat`
    # del token con ella.
    usuario.contrasena_actualizada_en = datetime.now()

    db.commit()


def dar_de_baja(db: Session, usuario: Usuario, handle: str) -> dict:
    """Baja lógica en cascada: no se borra ninguna fila.

    La cuenta y sus mascotas quedan marcadas; el contenido, los seguidores y las
    conversaciones se conservan. `USUARIO_MASCOTA` no se toca: es la prueba de
    quién administraba la mascota, y las preferencias se guardan por si la cuenta
    vuelve.
    """

    esperado = f"@{usuario.nombre_usuario}" if usuario.nombre_usuario else None

    if not esperado:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="La cuenta no tiene nombre de usuario que confirmar.",
        )

    escrito = (handle or "").strip().lower()

    if escrito not in (esperado.lower(), esperado.lstrip("@").lower()):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Escribe el nombre de usuario exacto para confirmar.",
        )

    mascotas = [
        fila[0]
        for fila in db.query(UsuarioMascota.mascota_id)
        .join(Mascota, Mascota.id == UsuarioMascota.mascota_id)
        .filter(
            UsuarioMascota.usuario_id == usuario.id,
            Mascota.eliminada_en.is_(None),
        )
        .all()
    ]

    ahora = datetime.now()

    usuario.eliminada_en = ahora
    usuario.activo = False

    if mascotas:
        db.query(Mascota).filter(Mascota.id.in_(mascotas)).update(
            {Mascota.eliminada_en: ahora}, synchronize_session=False
        )

    db.query(Sesion).filter(
        Sesion.usuario_id == usuario.id, Sesion.cerrada_en.is_(None)
    ).update(
        {Sesion.cerrada_en: ahora, Sesion.cerrada_por: "CUENTA_ELIMINADA"},
        synchronize_session=False,
    )

    db.commit()

    return {"mascotasInactivas": len(mascotas)}
