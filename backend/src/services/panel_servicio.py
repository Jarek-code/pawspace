"""Utilidades del panel y de la cuenta que tocan `REPORTE` y `SANCION`.

`REPORTE` todavía no tiene modelo de SQLAlchemy (nadie lo necesitaba con
relaciones). Aquí se lee con consultas directas, que es suficiente para la
apelación y el resumen del panel.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Optional

from fastapi import HTTPException, status
from sqlalchemy import text
from sqlalchemy.orm import Session

from src.models.USUARIO import Usuario


def apelar_reporte(
    db: Session, mascota_id: int, reporte_id: int, motivo: str
) -> dict:
    """Una apelación por reporte, sólo si la decisión ya está tomada."""

    limpio = (motivo or "").strip()

    if not limpio:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Explica por qué apelas la decisión.",
        )

    if len(limpio) > 2000:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="El motivo supera los 2000 caracteres.",
        )

    fila = db.execute(
        text(
            """
            SELECT id, estado, resuelto_en, reportado_por_mascota_id
              FROM REPORTE
             WHERE id = :id
            """
        ),
        {"id": reporte_id},
    ).fetchone()

    if not fila:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No encontramos ese reporte.",
        )

    if fila[3] != mascota_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Sólo quien envió el reporte puede apelarlo.",
        )

    if fila[1] not in ("RESUELTO", "RECHAZADO"):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Sólo se puede apelar un reporte ya resuelto o rechazado.",
        )

    if fila[2] and fila[2] < datetime.now() - timedelta(days=30):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="El plazo para apelar venció: son 30 días desde la decisión.",
        )

    ya = db.execute(
        text("SELECT id FROM REPORTE_APELACION WHERE reporte_id = :id"),
        {"id": reporte_id},
    ).fetchone()

    if ya:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Ese reporte ya tiene una apelación.",
        )

    db.execute(
        text(
            """
            INSERT INTO REPORTE_APELACION (reporte_id, mascota_id, motivo)
            VALUES (:reporte, :mascota, :motivo)
            """
        ),
        {"reporte": reporte_id, "mascota": mascota_id, "motivo": limpio},
    )
    nuevo = db.execute(text("SELECT LAST_INSERT_ID()")).scalar()
    db.commit()

    return {
        "apelacion": {
            "id": str(nuevo),
            "reporteId": str(reporte_id),
            "estado": "PENDIENTE",
            "motivo": limpio,
        }
    }


def suspender_cuenta(
    db: Session, usuario_id: int, aplicada_por: int, motivo: str
) -> dict:
    """Suspende la cuenta y deja la sanción en el historial.

    No se puede suspender a una cuenta administradora ni a una eliminada: es la
    regla que el panel ya muestra en su diálogo.
    """

    limpio = (motivo or "").strip()

    if not limpio:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Escribe el motivo de la suspensión.",
        )

    cuenta = db.query(Usuario).filter(Usuario.id == usuario_id).first()

    if not cuenta:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No encontramos esa cuenta.",
        )

    if cuenta.eliminada_en is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Una cuenta eliminada no se puede suspender.",
        )

    if cuenta.rol in ("ADMIN", "MODERADOR", "SOPORTE", "EDITOR"):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="No puedes suspender una cuenta administradora.",
        )

    ahora = datetime.now()

    db.execute(
        text(
            """
            INSERT INTO SANCION
                (usuario_id, tipo, motivo, aplicada_por_usuario_id, desde)
            VALUES (:usuario, 'SUSPENSION', :motivo, :por, :desde)
            """
        ),
        {
            "usuario": usuario_id,
            "motivo": limpio[:500],
            "por": aplicada_por,
            "desde": ahora,
        },
    )
    sancion = db.execute(text("SELECT LAST_INSERT_ID()")).scalar()

    cuenta.activo = False
    db.commit()

    return {
        "usuario": {"id": cuenta.id, "activo": False},
        "sancion": {"id": str(sancion), "motivo": limpio, "desde": ahora.isoformat()},
    }


def reactivar_cuenta(db: Session, usuario_id: int, aplicada_por: int) -> dict:
    """Devuelve la cuenta a activa y marca la sanción vigente como revocada."""

    cuenta = db.query(Usuario).filter(Usuario.id == usuario_id).first()

    if not cuenta:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No encontramos esa cuenta.",
        )

    if cuenta.eliminada_en is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Una cuenta eliminada no se puede reactivar.",
        )

    db.execute(
        text(
            """
            UPDATE SANCION
               SET revocada_en = :ahora
             WHERE usuario_id = :usuario
               AND tipo = 'SUSPENSION'
               AND revocada_en IS NULL
            """
        ),
        {"ahora": datetime.now(), "usuario": usuario_id},
    )

    cuenta.activo = True
    db.commit()

    return {"usuario": {"id": cuenta.id, "activo": True}}


def resumen(db: Session) -> dict:
    """Los números del panel, contados en la base."""

    def contar(consulta: str, **parametros):
        return int(db.execute(text(consulta), parametros).scalar() or 0)

    reportes = contar("SELECT COUNT(*) FROM REPORTE WHERE estado = 'PENDIENTE'")
    revision = contar("SELECT COUNT(*) FROM REPORTE WHERE estado = 'EN_REVISION'")
    tickets = contar("SELECT COUNT(*) FROM TICKET_SOPORTE WHERE estado = 'ABIERTA'")
    apelaciones = contar(
        "SELECT COUNT(*) FROM REPORTE_APELACION WHERE estado = 'PENDIENTE'"
    )
    cuentas = contar("SELECT COUNT(*) FROM USUARIO WHERE eliminada_en IS NULL")
    suspendidas = contar(
        "SELECT COUNT(*) FROM USUARIO WHERE activo = 0 AND eliminada_en IS NULL"
    )
    historias = contar(
        "SELECT COUNT(*) FROM HISTORIA WHERE eliminada_en IS NULL AND vence_en > NOW()"
    )

    return {
        "resumen": {
            "total": reportes + revision + tickets + apelaciones,
            "reportesPendientes": reportes,
            "enRevision": revision,
            "ticketsAbiertos": tickets,
            "apelacionesPendientes": apelaciones,
        },
        "metricas": {
            "cuentas": cuentas,
            "suspendidas": suspendidas,
            "historiasActivas": historias,
        },
    }


# REPORTES DEL PANEL

ESTADOS_REPORTE = ("PENDIENTE", "EN_REVISION", "RESUELTO", "RECHAZADO")


def _fila_reporte(fila) -> dict:
    """La tarjeta de la bandeja con lo que el panel pinta."""

    return {
        "id": str(fila[0]),
        "categoria": fila[1],
        "categoriaLabel": fila[1].replace("_", " ").capitalize(),
        "estado": fila[2],
        "detalle": fila[3],
        "creadoEn": fila[4].isoformat() if fila[4] else None,
        "resueltoEn": fila[5].isoformat() if fila[5] else None,
        "resolucion": fila[6],
        "reportadoPor": f"@{fila[7]}" if fila[7] else None,
        "handle": f"@{fila[8]}" if fila[8] else None,
        "nombre": fila[9],
        "objetivo": {
            "publicacion": fila[10],
            "comentario": fila[11],
            "historia": fila[12],
            "mensaje": fila[13],
            "mascota": fila[14],
        },
        "resueltoPor": fila[15],
    }


_CONSULTA_REPORTE = """
    SELECT r.id, r.categoria, r.estado, r.detalle, r.creado_en, r.resuelto_en,
           r.resolucion,
           rm.nombre_usuario, m.nombre_usuario, m.nombre,
           r.publicacion_id, r.comentario_id, r.historia_id, r.mensaje_id,
           r.mascota_id, r.resuelto_por_usuario_id
      FROM REPORTE r
      LEFT JOIN MASCOTA rm ON rm.id = r.reportado_por_mascota_id
      LEFT JOIN MASCOTA m ON m.id = r.mascota_id
"""


def listar_reportes(
    db: Session,
    estado: Optional[str] = None,
    categoria: Optional[str] = None,
    q: Optional[str] = None,
    pagina: int = 1,
    por_pagina: int = 8,
) -> dict:
    """Bandeja de reportes con conteos por estado, como la pinta el panel."""

    pagina = max(1, pagina)
    condiciones = []
    parametros: dict = {}

    if estado and estado != "todos":
        condiciones.append("r.estado = :estado")
        parametros["estado"] = estado.upper()

    if categoria:
        condiciones.append("r.categoria = :categoria")
        parametros["categoria"] = categoria.upper()

    if q:
        condiciones.append("(m.nombre_usuario LIKE :q OR m.nombre LIKE :q OR r.detalle LIKE :q)")
        parametros["q"] = f"%{q}%"

    where = f" WHERE {' AND '.join(condiciones)}" if condiciones else ""

    total = int(
        db.execute(text(f"SELECT COUNT(*) FROM REPORTE r LEFT JOIN MASCOTA m ON m.id = r.mascota_id{where}"), parametros).scalar()
        or 0
    )

    conteos = {
        clave: int(
            db.execute(
                text("SELECT COUNT(*) FROM REPORTE WHERE estado = :estado"),
                {"estado": clave},
            ).scalar()
            or 0
        )
        for clave in ESTADOS_REPORTE
    }

    filas = db.execute(
        text(
            f"{_CONSULTA_REPORTE}{where} ORDER BY r.creado_en DESC, r.id DESC LIMIT :limite OFFSET :salto"
        ),
        {**parametros, "limite": por_pagina, "salto": (pagina - 1) * por_pagina},
    ).fetchall()

    return {
        "reportes": [_fila_reporte(fila) for fila in filas],
        "total": total,
        "pagina": pagina,
        "paginaSize": por_pagina,
        "abiertos": conteos["PENDIENTE"] + conteos["EN_REVISION"],
        "conteos": conteos,
    }


def dame_reporte(db: Session, reporte_id: int) -> dict:
    fila = db.execute(
        text(f"{_CONSULTA_REPORTE} WHERE r.id = :id"), {"id": reporte_id}
    ).fetchone()

    if not fila:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No encontramos ese reporte.",
        )

    datos = _fila_reporte(fila)
    datos["cronologia"] = _cronologia_reporte(fila[4], fila[5], fila[6])

    apelacion = db.execute(
        text(
            """
            SELECT id, estado, motivo, resolucion, creado_en
              FROM REPORTE_APELACION WHERE reporte_id = :id
            """
        ),
        {"id": reporte_id},
    ).fetchone()

    datos["apelacion"] = (
        {
            "id": str(apelacion[0]),
            "estado": apelacion[1],
            "motivo": apelacion[2],
            "resolucion": apelacion[3],
            "creadoEn": apelacion[4].isoformat() if apelacion[4] else None,
        }
        if apelacion
        else None
    )

    return datos


def _cronologia_reporte(creado, resuelto, resolucion) -> list[dict]:
    pasos = [{"fecha": creado.isoformat() if creado else None, "texto": "Se recibió el reporte."}]

    if resuelto:
        pasos.append(
            {
                "fecha": resuelto.isoformat(),
                "texto": resolucion or "Se resolvió el reporte.",
            }
        )

    return pasos


def _cambiar_estado(
    db: Session,
    reporte_id: int,
    estado: str,
    resolucion: Optional[str],
    quien: int,
) -> dict:
    fila = db.execute(
        text("SELECT estado FROM REPORTE WHERE id = :id"), {"id": reporte_id}
    ).fetchone()

    if not fila:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No encontramos ese reporte.",
        )

    if fila[0] in ("RESUELTO", "RECHAZADO"):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Ese reporte ya está decidido.",
        )

    db.execute(
        text(
            """
            UPDATE REPORTE
               SET estado = :estado,
                   resolucion = COALESCE(:resolucion, resolucion),
                   resuelto_por_usuario_id = :quien,
                   resuelto_en = IF(:estado IN ('RESUELTO','RECHAZADO'), NOW(), resuelto_en)
             WHERE id = :id
            """
        ),
        {
            "estado": estado,
            "resolucion": resolucion,
            "quien": quien,
            "id": reporte_id,
        },
    )
    db.commit()

    return dame_reporte(db, reporte_id)


def marcar_en_revision(db: Session, reporte_id: int, quien: int) -> dict:
    return _cambiar_estado(db, reporte_id, "EN_REVISION", None, quien)


def resolver_reporte(db: Session, reporte_id: int, nota: str, quien: int) -> dict:
    limpia = (nota or "").strip()

    if not limpia:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Escribe la resolución del reporte.",
        )

    return _cambiar_estado(db, reporte_id, "RESUELTO", limpia[:1000], quien)


def rechazar_reporte(db: Session, reporte_id: int, motivo: str, quien: int) -> dict:
    limpio = (motivo or "").strip()

    if not limpio:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Escribe el motivo del rechazo.",
        )

    return _cambiar_estado(db, reporte_id, "RECHAZADO", limpio[:1000], quien)


def moderar_contenido(
    db: Session, reporte_id: int, accion: str, motivo: str, quien: int
) -> dict:
    """Oculta, elimina o suspende según la decisión del panel."""

    accion = (accion or "").strip().lower()

    if accion not in ("ocultar", "eliminar", "suspender"):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Esa acción de moderación no existe.",
        )

    fila = db.execute(
        text(
            """
            SELECT publicacion_id, comentario_id, historia_id, mensaje_id, mascota_id
              FROM REPORTE WHERE id = :id
            """
        ),
        {"id": reporte_id},
    ).fetchone()

    if not fila:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No encontramos ese reporte.",
        )

    publicacion_id, comentario_id, historia_id, mensaje_id, mascota_id = fila
    afectado = None

    if accion == "suspender":
        if not mascota_id:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="El reporte no apunta a una mascota.",
            )

        dueno = db.execute(
            text(
                """
                SELECT usuario_id FROM USUARIO_MASCOTA
                 WHERE mascota_id = :mascota ORDER BY creado_en ASC LIMIT 1
                """
            ),
            {"mascota": mascota_id},
        ).scalar()

        if not dueno:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="No encontramos la cuenta que administra esa mascota.",
            )

        suspender_cuenta(db, usuario_id=int(dueno), aplicada_por=quien, motivo=motivo or "Decisión de moderación")
        afectado = {"tipo": "cuenta", "id": str(dueno)}
    else:
        tabla = None

        if publicacion_id:
            tabla, identificador = "PUBLICACION", publicacion_id
        elif comentario_id:
            tabla, identificador = "COMENTARIO", comentario_id
        elif historia_id:
            tabla, identificador = "HISTORIA", historia_id
        elif mensaje_id:
            tabla, identificador = "MENSAJE", mensaje_id

        if not tabla:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="El reporte no apunta a contenido que se pueda moderar.",
            )

        db.execute(
            text(f"UPDATE {tabla} SET eliminado_en = NOW() WHERE id = :id AND eliminado_en IS NULL"),
            {"id": identificador},
        )
        db.commit()
        afectado = {"tipo": tabla.lower(), "id": identificador}

    return {
        "reporte": dame_reporte(db, reporte_id),
        "accion": accion,
        "afectado": afectado,
    }


# APELACIONES DEL PANEL

def listar_apelaciones(
    db: Session, estado: Optional[str] = None, pagina: int = 1, por_pagina: int = 8
) -> dict:
    pagina = max(1, pagina)
    condiciones = []
    parametros: dict = {}

    if estado and estado != "todos":
        condiciones.append("a.estado = :estado")
        parametros["estado"] = estado.upper()

    where = f" WHERE {' AND '.join(condiciones)}" if condiciones else ""

    total = int(
        db.execute(
            text(f"SELECT COUNT(*) FROM REPORTE_APELACION a{where}"), parametros
        ).scalar()
        or 0
    )

    filas = db.execute(
        text(
            f"""
            SELECT a.id, a.estado, a.motivo, a.creado_en, a.resolucion,
                   m.nombre_usuario, m.nombre, a.reporte_id
              FROM REPORTE_APELACION a
              LEFT JOIN MASCOTA m ON m.id = a.mascota_id
              {where}
             ORDER BY a.creado_en DESC, a.id DESC
             LIMIT :limite OFFSET :salto
            """
        ),
        {**parametros, "limite": por_pagina, "salto": (pagina - 1) * por_pagina},
    ).fetchall()

    conteos = {
        clave: int(
            db.execute(
                text("SELECT COUNT(*) FROM REPORTE_APELACION WHERE estado = :estado"),
                {"estado": clave},
            ).scalar()
            or 0
        )
        for clave in ("PENDIENTE", "ACEPTADA", "RECHAZADA")
    }

    return {
        "apelaciones": [
            {
                "id": str(fila[0]),
                "estado": fila[1],
                "motivo": fila[2],
                "creadoEn": fila[3].isoformat() if fila[3] else None,
                "resolucion": fila[4],
                "handle": f"@{fila[5]}" if fila[5] else None,
                "nombre": fila[6],
                "reporteId": str(fila[7]),
            }
            for fila in filas
        ],
        "total": total,
        "pagina": pagina,
        "paginaSize": por_pagina,
        "conteos": conteos,
    }


def dame_apelacion(db: Session, apelacion_id: int) -> dict:
    fila = db.execute(
        text(
            """
            SELECT a.id, a.estado, a.motivo, a.creado_en, a.resolucion, a.resuelto_en,
                   m.nombre_usuario, m.nombre, a.reporte_id, r.categoria, r.detalle,
                   r.estado, r.resolucion
              FROM REPORTE_APELACION a
              LEFT JOIN MASCOTA m ON m.id = a.mascota_id
              LEFT JOIN REPORTE r ON r.id = a.reporte_id
             WHERE a.id = :id
            """
        ),
        {"id": apelacion_id},
    ).fetchone()

    if not fila:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No encontramos esa apelación.",
        )

    return {
        "id": str(fila[0]),
        "estado": fila[1],
        "motivo": fila[2],
        "creadoEn": fila[3].isoformat() if fila[3] else None,
        "resolucion": fila[4],
        "resueltoEn": fila[5].isoformat() if fila[5] else None,
        "handle": f"@{fila[6]}" if fila[6] else None,
        "nombre": fila[7],
        "reporte": {
            "id": str(fila[8]),
            "categoria": fila[9],
            "detalle": fila[10],
            "estado": fila[11],
            "resolucion": fila[12],
        },
    }


def resolver_apelacion(
    db: Session, apelacion_id: int, aceptar: bool, resolucion: str, quien: int
) -> dict:
    limpia = (resolucion or "").strip()

    if not limpia:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Escribe la resolución de la apelación.",
        )

    fila = db.execute(
        text("SELECT estado, reporte_id FROM REPORTE_APELACION WHERE id = :id"),
        {"id": apelacion_id},
    ).fetchone()

    if not fila:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No encontramos esa apelación.",
        )

    if fila[0] != "PENDIENTE":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Esa apelación ya está resuelta.",
        )

    db.execute(
        text(
            """
            UPDATE REPORTE_APELACION
               SET estado = :estado, resolucion = :resolucion,
                   resuelto_por_usuario_id = :quien, resuelto_en = NOW()
             WHERE id = :id
            """
        ),
        {
            "estado": "ACEPTADA" if aceptar else "RECHAZADA",
            "resolucion": limpia[:1000],
            "quien": quien,
            "id": apelacion_id,
        },
    )

    # Si la apelación prospera, el reporte vuelve a revisión: la decisión anterior
    # deja de valer.
    if aceptar:
        db.execute(
            text(
                """
                UPDATE REPORTE
                   SET estado = 'EN_REVISION', resolucion = NULL,
                       resuelto_en = NULL, resuelto_por_usuario_id = NULL
                 WHERE id = :id
                """
            ),
            {"id": fila[1]},
        )

    db.commit()

    return dame_apelacion(db, apelacion_id)
