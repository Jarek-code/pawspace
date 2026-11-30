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
