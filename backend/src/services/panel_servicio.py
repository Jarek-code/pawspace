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


def resumen(db: Session, quien: Optional[int] = None) -> dict:
    """Los números del panel, contados en la base, con la forma del contrato."""

    from src.services.feed_servicio import hace_texto

    def contar(consulta: str, **parametros):
        return int(db.execute(text(consulta), parametros).scalar() or 0)

    reportes = contar("SELECT COUNT(*) FROM REPORTE WHERE estado = 'PENDIENTE'")
    revision = contar("SELECT COUNT(*) FROM REPORTE WHERE estado = 'EN_REVISION'")
    tickets = contar("SELECT COUNT(*) FROM TICKET_SOPORTE WHERE estado = 'ABIERTA'")
    esperan = contar("SELECT COUNT(*) FROM TICKET_SOPORTE WHERE estado = 'ESPERANDO_USUARIO'")
    apelaciones = contar("SELECT COUNT(*) FROM REPORTE_APELACION WHERE estado = 'PENDIENTE'")

    nuevas_revision = contar(
        "SELECT COUNT(*) FROM REPORTE WHERE estado = 'EN_REVISION' "
        "AND creado_en < NOW() - INTERVAL 1 DAY"
    )

    def nuevas_hoy(tabla: str) -> int:
        return contar(f"SELECT COUNT(*) FROM {tabla} WHERE creado_en >= CURDATE()")

    reportes_hoy = contar(
        "SELECT COUNT(*) FROM REPORTE WHERE estado = 'PENDIENTE' AND creado_en >= CURDATE()"
    )
    apelaciones_hoy = nuevas_hoy("REPORTE_APELACION")
    tickets_hoy = nuevas_hoy("TICKET_SOPORTE")

    reportes_recientes = db.execute(
        text(
            f"{_CONSULTA_REPORTE} WHERE r.estado IN ('PENDIENTE', 'EN_REVISION') "
            "ORDER BY r.creado_en ASC, r.id ASC LIMIT 4"
        )
    ).fetchall()

    tickets_recientes = db.execute(
        text(
            """
            SELECT t.id, t.asunto, t.tema, t.estado, t.creado_en,
                   u.nombre, m.nombre_usuario
              FROM TICKET_SOPORTE t
              LEFT JOIN USUARIO u ON u.id = t.usuario_id
              LEFT JOIN MASCOTA m ON m.id = t.mascota_id
             WHERE t.estado IN ('ABIERTA', 'EN_REVISION', 'ESPERANDO_USUARIO')
             ORDER BY t.creado_en ASC, t.id ASC LIMIT 3
            """
        )
    ).fetchall()

    apelaciones_recientes = db.execute(
        text(
            """
            SELECT a.id, a.estado, a.creado_en, a.reporte_id,
                   m.nombre, m.nombre_usuario
              FROM REPORTE_APELACION a
              LEFT JOIN MASCOTA m ON m.id = a.mascota_id
             WHERE a.estado = 'PENDIENTE'
             ORDER BY a.creado_en ASC, a.id ASC LIMIT 3
            """
        )
    ).fetchall()

    # El movimiento del día sale de lo que la base ya sabe: lo recibido hoy y
    # las decisiones tomadas hoy. No hay tabla de eventos que inventar.
    hoy = [fila for fila in reportes_recientes if fila[4] and fila[4].date() == datetime.now().date()]
    actividad = [
        {
            "hora": hace_texto(fila[4]).replace("hace ", ""),
            "texto": f"Reporte #{fila[0]} recibido ({fila[1].replace('_', ' ').lower()}).",
        }
        for fila in hoy
    ]

    for fila in db.execute(
        text(
            """
            SELECT r.id, r.resuelto_en, r.estado, u.nombre
              FROM REPORTE r
              LEFT JOIN USUARIO u ON u.id = r.resuelto_por_usuario_id
             WHERE r.resuelto_en >= CURDATE()
             ORDER BY r.resuelto_en DESC LIMIT 5
            """
        )
    ).fetchall():
        actividad.append(
            {
                "hora": hace_texto(fila[1]).replace("hace ", ""),
                "texto": (
                    f"Reporte #{fila[0]} {'resuelto' if fila[2] == 'RESUELTO' else 'rechazado'}"
                    + (f" por {fila[3]}" if fila[3] else "")
                    + "."
                ),
            }
        )

    cuenta = None

    if quien is not None:
        fila = db.execute(
            text("SELECT nombre, email, rol FROM USUARIO WHERE id = :id"), {"id": quien}
        ).fetchone()

        if fila:
            cuenta = {"nombre": fila[0], "email": fila[1], "rol": fila[2].capitalize()}

    return {
        "cuenta": cuenta,
        "resumen": {
            "total": reportes + revision + tickets + apelaciones,
            "nuevasHoy": reportes_hoy + apelaciones_hoy + tickets_hoy,
            "vencen24h": nuevas_revision,
        },
        "metricas": {
            "reportesPendientes": {
                "valor": reportes,
                "nota": f"{reportes_hoy} nuevas hoy",
            },
            "enRevision": {
                "valor": revision,
                "nota": (
                    f"{nuevas_revision} con más de 24 h"
                    if nuevas_revision
                    else "todas al día"
                ),
            },
            "ticketsAbiertos": {
                "valor": tickets,
                "nota": f"{esperan} esperan respuesta" if esperan else "sin respuestas pendientes",
            },
            "apelacionesPendientes": {
                "valor": apelaciones,
                "nota": f"{apelaciones_hoy} nuevas hoy",
            },
        },
        "reportesRecientes": [_fila_reporte(db, fila) for fila in reportes_recientes],
        "ticketsRecientes": [
            {
                "id": str(fila[0]),
                "asunto": fila[1],
                "persona": fila[5] or (f"@{fila[6]}" if fila[6] else "Cuenta"),
                "tema": (fila[2] or "").lower(),
                "temaLabel": TEMAS_TICKET.get((fila[2] or "").lower(), fila[2]),
                "estado": fila[3],
                "hace": hace_texto(fila[4]),
            }
            for fila in tickets_recientes
        ],
        "apelacionesRecientes": [
            {
                "id": str(fila[0]),
                "estado": fila[1],
                "hace": hace_texto(fila[2]),
                "reporteId": str(fila[3]),
                "nombre": fila[4],
                "handle": f"@{fila[5]}" if fila[5] else None,
            }
            for fila in apelaciones_recientes
        ],
        "actividad": actividad,
        "sistema": {
            "estado": "operativo",
            "title": "Panel conectado a la base",
            "checked": "ahora",
        },
    }


# REPORTES DEL PANEL

ESTADOS_REPORTE = ("PENDIENTE", "EN_REVISION", "RESUELTO", "RECHAZADO")

CONTEOS_REPORTE = {
    "PENDIENTE": "pendientes",
    "EN_REVISION": "enRevision",
    "RESUELTO": "resueltos",
    "RECHAZADO": "rechazados",
}

CONTEOS_APELACION = {
    "PENDIENTE": "pendientes",
    "ACEPTADA": "aceptadas",
    "RECHAZADA": "rechazadas",
}

CONTEOS_TICKET = {
    "ABIERTA": "abiertas",
    "EN_REVISION": "enRevision",
    "ESPERANDO_USUARIO": "esperando",
    "RESUELTA": "resueltas",
    "CERRADA": "cerradas",
}

# Los mismos rótulos que usa el formulario de soporte.
TEMAS_TICKET = {
    "cuenta": "Cuenta y acceso",
    "privacidad": "Privacidad y seguridad",
    "mensajes": "Mensajería",
    "reportes": "Reportes y moderación",
    "historias": "Historias",
    "otro": "Otro",
}

# Qué se está reportando, según la clave ajena que venga rellena.
TIPOS_OBJETIVO = (
    ("publicacion", 10, "Publicación"),
    ("comentario", 11, "Comentario"),
    ("historia", 12, "Historia"),
    ("mensaje", 13, "Mensaje"),
    ("mascota", 14, "Cuenta"),
)

# Cómo se nombra lo reportado dentro de una frase.
FRASES_OBJETIVO = {
    "publicacion": "la publicación",
    "comentario": "el comentario",
    "historia": "la historia",
    "mensaje": "el mensaje",
    "mascota": "la cuenta",
}

# De dónde sale el texto del contenido reportado.
TEXTO_OBJETIVO = {
    "publicacion": ("PUBLICACION_TEXTO", "publicacion_id"),
    "comentario": ("COMENTARIO", "id"),
    "historia": ("HISTORIA", "id"),
    "mensaje": ("MENSAJE", "id"),
}


def _tipo_reporte(fila) -> tuple[str, str]:
    """Qué se reportó y cómo se llama, mirando la clave que viene rellena."""

    for tipo, indice, etiqueta in TIPOS_OBJETIVO:
        if fila[indice]:
            return tipo, etiqueta

    return "cuenta", "Cuenta"


def _contenido_reportado(db: Session, tipo: str, fila) -> str:
    """El texto del contenido reportado; vacío si ya no está."""

    tabla = TEXTO_OBJETIVO.get(tipo)

    if not tabla:
        return ""

    nombre, clave = tabla
    objetivo = next((fila[indice] for tipo_fila, indice, _ in TIPOS_OBJETIVO if tipo_fila == tipo), None)

    if not objetivo:
        return ""

    consulta = (
        f"SELECT texto FROM {nombre} WHERE {clave} = :id"
        if nombre == "PUBLICACION_TEXTO"
        else f"SELECT texto FROM {nombre} WHERE id = :id"
    )
    valor = db.execute(text(consulta), {"id": objetivo}).fetchone()

    return (valor[0] or "") if valor else ""


# De qué tabla y columna sale el autor cuando `REPORTE.mascota_id` viene vacío
# (es lo normal en un reporte de contenido).
AUTOR_OBJETIVO = {
    "publicacion": ("SELECT mascota_id FROM PUBLICACION WHERE id = :id", 10),
    "comentario": ("SELECT mascota_id FROM COMENTARIO WHERE id = :id", 11),
    "historia": ("SELECT mascota_id FROM HISTORIA WHERE id = :id", 12),
    "mensaje": ("SELECT remitente_id FROM MENSAJE WHERE id = :id", 13),
}


def _autor_reportado(db: Session, tipo: str, fila) -> tuple[Optional[str], Optional[str]]:
    """Handle y nombre de quien publicó lo reportado."""

    if fila[8]:
        return f"@{fila[8]}", fila[9]

    origen = AUTOR_OBJETIVO.get(tipo)

    if not origen:
        return None, None

    consulta, indice = origen
    autor = db.execute(text(consulta), {"id": fila[indice]}).fetchone()

    if not autor:
        return None, None

    mascota = db.execute(
        text("SELECT nombre, nombre_usuario FROM MASCOTA WHERE id = :id"), {"id": autor[0]}
    ).fetchone()

    if not mascota:
        return None, None

    return f"@{mascota[1]}", mascota[0]


def _fila_reporte(db: Session, fila) -> dict:
    """La tarjeta de la bandeja con lo que el panel pinta."""

    from src.services.feed_servicio import hace_texto, minutos_desde

    tipo, tipoLabel = _tipo_reporte(fila)
    handle, nombre = _autor_reportado(db, tipo, fila)
    titulo = f"{tipoLabel} de {handle or nombre or 'una cuenta'}"

    cronologia = [
        {
            "fecha": hace_texto(fila[4]),
            "texto": f"{fila[7] or 'Alguien'} reportó {FRASES_OBJETIVO[tipo]}.",
        }
    ]

    if fila[5]:
        cronologia.append(
            {
                "fecha": hace_texto(fila[5]),
                "texto": fila[6] or "El equipo tomó una decisión.",
            }
        )

    return {
        "id": str(fila[0]),
        "tipo": tipo,
        "tipoLabel": tipoLabel,
        "titulo": titulo,
        "nombre": nombre,
        "handle": handle,
        "categoria": fila[1],
        "categoriaLabel": (fila[1] or "").replace("_", " ").capitalize(),
        "estado": fila[2],
        "hace": hace_texto(fila[4]),
        "minutos": minutos_desde(fila[4]),
        "detalle": fila[3],
        "contenido": _contenido_reportado(db, tipo, fila) or (fila[3] or ""),
        "cronologia": cronologia,
        "publicacionId": fila[10],
        "creadoEn": fila[4].isoformat() if fila[4] else None,
        "resueltoEn": fila[5].isoformat() if fila[5] else None,
        "resolucion": fila[6],
        "reportadoPor": f"@{fila[7]}" if fila[7] else None,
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


# El panel filtra con nombres legibles; la columna guarda el ENUM.
FILTROS_REPORTE = {
    "pendientes": "PENDIENTE",
    "en-revision": "EN_REVISION",
    "resueltos": "RESUELTO",
    "rechazados": "RECHAZADO",
}

FILTROS_APELACION = {
    "pendientes": "PENDIENTE",
    "aceptadas": "ACEPTADA",
    "rechazadas": "RECHAZADA",
}

# Qué clave ajena tiene que venir rellena para cada tipo del desplegable.
COLUMNAS_TIPO = {
    "publicacion": "r.publicacion_id",
    "comentario": "r.comentario_id",
    "historia": "r.historia_id",
    "mensaje": "r.mensaje_id",
}

FILTROS_FECHA = {
    "hoy": "r.creado_en >= CURDATE()",
    "semana": "r.creado_en >= NOW() - INTERVAL 7 DAY",
    "anteriores": "r.creado_en < NOW() - INTERVAL 7 DAY",
}


def listar_reportes(
    db: Session,
    estado: Optional[str] = None,
    categoria: Optional[str] = None,
    tipo: Optional[str] = None,
    fecha: Optional[str] = None,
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
        parametros["estado"] = FILTROS_REPORTE.get(estado, estado.upper())

    if tipo and tipo in COLUMNAS_TIPO:
        condiciones.append(f"{COLUMNAS_TIPO[tipo]} IS NOT NULL")

    if fecha and fecha in FILTROS_FECHA:
        condiciones.append(FILTROS_FECHA[fecha])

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
        CONTEOS_REPORTE[clave]: int(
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
        "reportes": [_fila_reporte(db, fila) for fila in filas],
        "total": total,
        "pagina": pagina,
        "paginaSize": por_pagina,
        "abiertos": conteos["pendientes"] + conteos["enRevision"],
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

    datos = _fila_reporte(db, fila)
    datos["contenidoNoDisponible"] = not bool(datos["contenido"])
    datos["accion"] = fila[2] if fila[2] in ("RESUELTO", "RECHAZADO") else None
    datos["suspension"] = _sancion_de(db, fila[14])
    datos["motivo"] = fila[6] if fila[2] == "RECHAZADO" else None
    datos["denunciante"] = _persona_reporte(db, fila[7])
    # El denunciado se resuelve también por el autor del contenido reportado.
    datos["denunciado"] = _persona_reporte(
        db, (datos.get("handle") or "").lstrip("@") or None
    )
    datos["relacionados"] = _relacionados_reporte(db, fila)
    datos["metadatos"] = {
        "id": str(fila[0]),
        "creado": fila[4].strftime("%d %b %Y, %H:%M") if fila[4] else None,
        "categoria": datos["categoriaLabel"],
        # No se guarda el canal: el reporte sólo entra por la aplicación.
        "origen": "Aplicación",
    }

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


def _persona_reporte(db: Session, nombre_usuario: Optional[str]) -> Optional[dict]:
    """Quién está detrás de un handle, con cuántos reportes lleva encima."""

    if not nombre_usuario:
        return None

    fila = db.execute(
        text(
            """
            SELECT m.id, m.nombre, m.nombre_usuario,
                   (SELECT COUNT(*) FROM REPORTE r
                     WHERE r.reportado_por_mascota_id = m.id) AS enviados,
                   (SELECT COUNT(*) FROM REPORTE r2
                     WHERE r2.mascota_id = m.id) AS recibidos
              FROM MASCOTA m WHERE m.nombre_usuario = :handle
            """
        ),
        {"handle": nombre_usuario},
    ).fetchone()

    if not fila:
        return {"id": None, "handle": f"@{nombre_usuario}", "nombre": nombre_usuario, "reportes": 0}

    return {
        "id": str(fila[0]),
        "handle": f"@{fila[2]}",
        "nombre": fila[1],
        "reportes": int(fila[3] or 0),
        "recibidos": int(fila[4] or 0),
    }


def _sancion_de(db: Session, usuario_id: Optional[int]) -> Optional[dict]:
    """La sanción vigente de una cuenta, si la hay."""

    if not usuario_id:
        return None

    fila = db.execute(
        text(
            """
            SELECT tipo, motivo, desde, hasta FROM SANCION
             WHERE usuario_id = :id AND revocada_en IS NULL
             ORDER BY creado_en DESC, id DESC LIMIT 1
            """
        ),
        {"id": usuario_id},
    ).fetchone()

    if not fila:
        return None

    return {
        "tipo": fila[0],
        "motivo": fila[1],
        "desde": fila[2].isoformat() if fila[2] else None,
        "hasta": fila[3].isoformat() if fila[3] else None,
    }


def _relacionados_reporte(db: Session, fila) -> list[dict]:
    """Otros reportes abiertos sobre la misma mascota o el mismo contenido."""

    objetivos = [fila[index] for _, index, _ in TIPOS_OBJETIVO if fila[index]]

    if not objetivos:
        return []

    from src.services.feed_servicio import hace_texto

    filas = db.execute(
        text(
            """
            SELECT r.id, r.categoria, r.estado, r.creado_en
              FROM REPORTE r
             WHERE r.id <> :id
               AND (r.mascota_id <=> :mascota OR r.publicacion_id <=> :publicacion
                    OR r.comentario_id <=> :comentario OR r.historia_id <=> :historia
                    OR r.mensaje_id <=> :mensaje)
             ORDER BY r.creado_en DESC LIMIT 5
            """
        ),
        {
            "id": fila[0],
            "mascota": fila[14],
            "publicacion": fila[10],
            "comentario": fila[11],
            "historia": fila[12],
            "mensaje": fila[13],
        },
    ).fetchall()

    return [
        {
            "id": str(relacion[0]),
            "categoria": relacion[1],
            "categoriaLabel": (relacion[1] or "").replace("_", " ").capitalize(),
            "estado": relacion[2],
            "hace": hace_texto(relacion[3]),
        }
        for relacion in filas
        if relacion[0] != fila[0]
    ]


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
    from src.services.feed_servicio import hace_texto, minutos_desde

    pagina = max(1, pagina)
    condiciones = []
    parametros: dict = {}

    if estado and estado != "todos":
        condiciones.append("a.estado = :estado")
        parametros["estado"] = FILTROS_APELACION.get(estado, estado.upper())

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
        CONTEOS_APELACION[clave]: int(
            db.execute(
                text("SELECT COUNT(*) FROM REPORTE_APELACION WHERE estado = :estado"),
                {"estado": clave},
            ).scalar()
            or 0
        )
        for clave in CONTEOS_APELACION
    }

    return {
        "apelaciones": [
            {
                "id": str(fila[0]),
                "estado": fila[1],
                "motivo": fila[2],
                "hace": hace_texto(fila[3]),
                # Una apelación es nueva mientras nadie la haya revisado.
                "nueva": fila[1] == "PENDIENTE"
                and minutos_desde(fila[3]) < 24 * 60,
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
                   r.estado, r.resolucion, um.usuario_id
              FROM REPORTE_APELACION a
              LEFT JOIN MASCOTA m ON m.id = a.mascota_id
              LEFT JOIN REPORTE r ON r.id = a.reporte_id
              LEFT JOIN USUARIO_MASCOTA um ON um.mascota_id = m.id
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

    from src.services.feed_servicio import hace_texto, minutos_desde

    return {
        "id": str(fila[0]),
        "estado": fila[1],
        "motivo": fila[2],
        "hace": hace_texto(fila[3]),
        "nueva": fila[1] == "PENDIENTE" and minutos_desde(fila[3]) < 24 * 60,
        "creadoEn": fila[3].isoformat() if fila[3] else None,
        "resolucion": fila[4],
        "resueltoEn": fila[5].isoformat() if fila[5] else None,
        "handle": f"@{fila[6]}" if fila[6] else None,
        "nombre": fila[7],
        "usuarioId": str(fila[13]) if fila[13] else None,
        "reporteId": str(fila[8]),
        "reporteOriginal": (
            {
                "id": str(fila[8]),
                "titulo": f"Reporte #{fila[8]} · {(fila[9] or '').replace('_', ' ').capitalize()}",
                "categoriaLabel": (fila[9] or "").replace("_", " ").capitalize(),
                "detalle": fila[10],
                "estado": fila[11],
                "resolucion": fila[12],
            }
            if fila[8]
            else None
        ),
        # Se conserva la clave anterior: hay consumidores que ya la leen.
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


# SOPORTE Y CUENTAS DEL PANEL

ESTADOS_TICKET = ("ABIERTA", "EN_REVISION", "CERRADA")


def listar_tickets(
    db: Session,
    estado: Optional[str] = None,
    tema: Optional[str] = None,
    q: Optional[str] = None,
    pagina: int = 1,
    por_pagina: int = 8,
) -> dict:
    pagina = max(1, pagina)
    condiciones = []
    parametros: dict = {}

    if estado:
        condiciones.append("t.estado = :estado")
        parametros["estado"] = estado.upper()

    if tema:
        condiciones.append("t.tema = :tema")
        parametros["tema"] = tema

    if q:
        condiciones.append("(t.asunto LIKE :q OR t.correo_contacto LIKE :q)")
        parametros["q"] = f"%{q}%"

    where = f" WHERE {' AND '.join(condiciones)}" if condiciones else ""

    total = int(
        db.execute(text(f"SELECT COUNT(*) FROM TICKET_SOPORTE t{where}"), parametros).scalar()
        or 0
    )

    filas = db.execute(
        text(
            f"""
            SELECT t.id, t.asunto, t.tema, t.estado, t.correo_contacto, t.creado_en,
                   m.nombre_usuario, t.descripcion, u.nombre
              FROM TICKET_SOPORTE t
              LEFT JOIN MASCOTA m ON m.id = t.mascota_id
              LEFT JOIN USUARIO u ON u.id = t.usuario_id
              {where}
             ORDER BY t.creado_en DESC, t.id DESC
             LIMIT :limite OFFSET :salto
            """
        ),
        {**parametros, "limite": por_pagina, "salto": (pagina - 1) * por_pagina},
    ).fetchall()

    conteos = {
        CONTEOS_TICKET[clave]: int(
            db.execute(
                text("SELECT COUNT(*) FROM TICKET_SOPORTE WHERE estado = :estado"),
                {"estado": clave},
            ).scalar()
            or 0
        )
        for clave in CONTEOS_TICKET
    }

    return {
        "tickets": [_fila_ticket(db, fila) for fila in filas],
        "total": total,
        "pagina": pagina,
        "porPagina": por_pagina,
        "paginaSize": por_pagina,
        "conteos": conteos,
        "temas": [{"value": valor, "label": etiqueta} for valor, etiqueta in TEMAS_TICKET.items()],
    }


def _fila_ticket(db: Session, fila) -> dict:
    """La solicitud como la pinta el panel: quien escribe, desde cuándo y por
    dónde va la conversación."""

    from src.services.feed_servicio import hace_texto

    ticket_id = fila[0]
    hilo = db.execute(
        text(
            """
            SELECT autor_tipo, texto, creado_en
              FROM TICKET_MENSAJE WHERE ticket_id = :id
             ORDER BY creado_en ASC, id ASC
            """
        ),
        {"id": ticket_id},
    ).fetchall()

    persona = fila[8] or (f"@{fila[6]}" if fila[6] else "Cuenta")
    tema = (fila[2] or "").lower()

    return {
        "id": str(ticket_id),
        "asunto": fila[1],
        "persona": persona,
        "correo": fila[4],
        "tema": tema,
        "temaLabel": TEMAS_TICKET.get(tema, fila[2]),
        "estado": fila[3],
        "hace": hace_texto(fila[5]),
        "ultimoMovimiento": hilo[-1][1] if hilo else "Recibimos tu solicitud.",
        "detalle": fila[7] or "",
        "cronologia": [
            {
                "fecha": hace_texto(mensaje[2]),
                "texto": mensaje[1],
                "autor": "soporte" if mensaje[0] == "SOPORTE" else "usuario",
            }
            for mensaje in hilo
        ],
        "contacto": {"persona": persona, "correo": fila[4]},
        "creadoEn": fila[5].isoformat() if fila[5] else None,
        "handle": f"@{fila[6]}" if fila[6] else None,
    }


def dame_ticket(db: Session, ticket_id: int) -> dict:
    fila = db.execute(
        text(
            """
            SELECT t.id, t.asunto, t.tema, t.estado, t.correo_contacto, t.creado_en,
                   m.nombre_usuario, t.descripcion, u.nombre
              FROM TICKET_SOPORTE t
              LEFT JOIN MASCOTA m ON m.id = t.mascota_id
              LEFT JOIN USUARIO u ON u.id = t.usuario_id
             WHERE t.id = :id
            """
        ),
        {"id": ticket_id},
    ).fetchone()

    if not fila:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No encontramos esa solicitud.",
        )

    datos = _fila_ticket(db, fila)

    # El hilo son las respuestas del equipo; el primer globo es el mensaje con
    # el que se abrió la solicitud.
    datos["hilo"] = [
        {
            "fecha": entrada["fecha"],
            "texto": entrada["texto"],
            "propio": entrada["autor"] == "soporte",
        }
        for entrada in datos["cronologia"]
        # El primer mensaje es el texto con el que se abrió la solicitud, y ese
        # ya se pinta como primer globo: repetirlo confunde la lectura.
        if not (entrada["autor"] == "usuario" and entrada["texto"] == datos["detalle"])
    ]

    return datos


def responder_ticket(db: Session, ticket_id: int, mensaje: str, quien: int) -> dict:
    limpio = (mensaje or "").strip()

    if not limpio:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Escribe la respuesta.",
        )

    existe = db.execute(
        text("SELECT id FROM TICKET_SOPORTE WHERE id = :id"), {"id": ticket_id}
    ).fetchone()

    if not existe:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No encontramos esa solicitud.",
        )

    db.execute(
        text(
            """
            INSERT INTO TICKET_MENSAJE (ticket_id, autor_tipo, autor_usuario_id, texto)
            VALUES (:ticket, 'SOPORTE', :quien, :texto)
            """
        ),
        {"ticket": ticket_id, "quien": quien, "texto": limpio[:2000]},
    )
    db.execute(
        text(
            "UPDATE TICKET_SOPORTE SET estado = 'EN_REVISION' WHERE id = :id AND estado = 'ABIERTA'"
        ),
        {"id": ticket_id},
    )
    db.commit()

    return dame_ticket(db, ticket_id)


def cambiar_estado_ticket(db: Session, ticket_id: int, estado: str) -> dict:
    limpio = (estado or "").strip().upper()

    if limpio not in ESTADOS_TICKET:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Ese estado de solicitud no existe.",
        )

    resultado = db.execute(
        text(
            """
            UPDATE TICKET_SOPORTE
               SET estado = :estado,
                   cerrada_en = IF(:estado = 'CERRADA', NOW(), NULL)
             WHERE id = :id
            """
        ),
        {"estado": limpio, "id": ticket_id},
    )

    if resultado.rowcount == 0:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No encontramos esa solicitud.",
        )

    db.commit()

    return dame_ticket(db, ticket_id)


TIPOS_SANCION = {
    "SUSPENSION": "Suspensión",
    "ADVERTENCIA": "Advertencia",
    "LIMITACION": "Limitación",
}


def _estado_cuenta(activo: bool, eliminada_en) -> str:
    """El estado que pinta la píldora del panel."""

    if eliminada_en is not None:
        return "ELIMINADA"

    return "ACTIVA" if activo else "SUSPENDIDA"


def listar_usuarios(
    db: Session,
    filtro: Optional[str] = None,
    q: Optional[str] = None,
    pagina: int = 1,
    por_pagina: int = 8,
) -> dict:
    pagina = max(1, pagina)
    condiciones = []
    parametros: dict = {}

    if filtro == "activos":
        condiciones.append("u.activo = 1 AND u.eliminada_en IS NULL")
    elif filtro == "suspendidos":
        condiciones.append("u.activo = 0 AND u.eliminada_en IS NULL")
    elif filtro == "eliminados":
        condiciones.append("u.eliminada_en IS NOT NULL")
    elif filtro == "administradores":
        condiciones.append("u.rol IN ('ADMIN', 'MODERADOR', 'SOPORTE', 'EDITOR')")

    if q:
        condiciones.append("(u.nombre LIKE :q OR u.email LIKE :q OR u.nombre_usuario LIKE :q)")
        parametros["q"] = f"%{q}%"

    where = f" WHERE {' AND '.join(condiciones)}" if condiciones else ""

    total = int(
        db.execute(text(f"SELECT COUNT(*) FROM USUARIO u{where}"), parametros).scalar() or 0
    )

    filas = db.execute(
        text(
            f"""
            SELECT u.id, u.nombre, u.email, u.nombre_usuario, u.rol, u.activo,
                   u.eliminada_en, u.creado_en,
                   (SELECT COUNT(*) FROM USUARIO_MASCOTA um WHERE um.usuario_id = u.id) AS mascotas,
                   (SELECT m.nombre FROM MASCOTA m
                      JOIN USUARIO_MASCOTA um2 ON um2.mascota_id = m.id
                     WHERE um2.usuario_id = u.id AND m.eliminada_en IS NULL
                     ORDER BY m.id LIMIT 1) AS mascota
              FROM USUARIO u
              {where}
             ORDER BY u.creado_en DESC, u.id DESC
             LIMIT :limite OFFSET :salto
            """
        ),
        {**parametros, "limite": por_pagina, "salto": (pagina - 1) * por_pagina},
    ).fetchall()

    conteos = {
        "activos": int(db.execute(text("SELECT COUNT(*) FROM USUARIO WHERE activo = 1 AND eliminada_en IS NULL")).scalar() or 0),
        "suspendidos": int(db.execute(text("SELECT COUNT(*) FROM USUARIO WHERE activo = 0 AND eliminada_en IS NULL")).scalar() or 0),
        "administradores": int(db.execute(text("SELECT COUNT(*) FROM USUARIO WHERE rol IN ('ADMIN', 'MODERADOR', 'SOPORTE', 'EDITOR') AND eliminada_en IS NULL")).scalar() or 0),
        "eliminadas": int(db.execute(text("SELECT COUNT(*) FROM USUARIO WHERE eliminada_en IS NOT NULL")).scalar() or 0),
    }

    return {
        "usuarios": [
            {
                "id": str(fila[0]),
                "nombre": fila[1],
                "correo": fila[2],
                "handle": f"@{fila[3]}" if fila[3] else None,
                "mascotaNombre": fila[9],
                "activo": bool(fila[5]),
                "es_admin": (fila[4] or "TUTOR") != "TUTOR",
                "eliminada": fila[6] is not None,
                "alta": fila[7].strftime("%d %b %Y") if fila[7] else None,
                "estado": _estado_cuenta(bool(fila[5]), fila[6]),
                "rol": fila[4],
                "mascotas": int(fila[8] or 0),
            }
            for fila in filas
        ],
        "total": total,
        "pagina": pagina,
        "paginaSize": por_pagina,
        "conteos": conteos,
    }


def dame_usuario(db: Session, usuario_id: int) -> dict:
    from src.services.feed_servicio import hace_texto

    fila = db.execute(
        text(
            """
            SELECT u.id, u.nombre, u.email, u.nombre_usuario, u.rol, u.activo,
                   u.eliminada_en, u.creado_en, u.email_verificado_en
              FROM USUARIO u WHERE u.id = :id
            """
        ),
        {"id": usuario_id},
    ).fetchone()

    if not fila:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No encontramos esa cuenta.",
        )

    mascotas = db.execute(
        text(
            """
            SELECT m.id, m.nombre, m.nombre_usuario FROM MASCOTA m
              JOIN USUARIO_MASCOTA um ON um.mascota_id = m.id
             WHERE um.usuario_id = :id AND m.eliminada_en IS NULL
            """
        ),
        {"id": usuario_id},
    ).fetchall()

    sanciones = db.execute(
        text(
            """
            SELECT id, tipo, motivo, desde, hasta, revocada_en
              FROM SANCION WHERE usuario_id = :id
             ORDER BY creado_en DESC, id DESC LIMIT 20
            """
        ),
        {"id": usuario_id},
    ).fetchall()

    # La actividad de la cuenta sale de lo que la base guarda de ella: el alta,
    # las sanciones y los reportes que envió. No hay bitácora por usuario.
    actividad = []

    if fila[7]:
        actividad.append({"fecha": hace_texto(fila[7]), "texto": "La cuenta se creó."})

    for sancion in sanciones:
        actividad.append(
            {
                "fecha": hace_texto(sancion[3]),
                "texto": (
                    f"{TIPOS_SANCION.get(sancion[1], sancion[1])}: {sancion[2]}"
                    if sancion[5] is None
                    else f"{TIPOS_SANCION.get(sancion[1], sancion[1])} revocada: {sancion[2]}"
                ),
            }
        )

    for reporte in db.execute(
        text(
            """
            SELECT r.id, r.categoria, r.creado_en
              FROM REPORTE r
              JOIN USUARIO_MASCOTA um ON um.mascota_id = r.reportado_por_mascota_id
             WHERE um.usuario_id = :id
             ORDER BY r.creado_en DESC LIMIT 10
            """
        ),
        {"id": usuario_id},
    ).fetchall():
        actividad.append(
            {
                "fecha": hace_texto(reporte[2]),
                "texto": f"Envió el reporte #{reporte[0]} ({(reporte[1] or '').replace('_', ' ').lower()}).",
            }
        )

    return {
        "id": str(fila[0]),
        "nombre": fila[1],
        "correo": fila[2],
        "handle": f"@{fila[3]}" if fila[3] else None,
        "mascotaNombre": mascotas[0][1] if mascotas else None,
        "activo": bool(fila[5]),
        "es_admin": (fila[4] or "TUTOR") != "TUTOR",
        "eliminada": fila[6] is not None,
        "alta": fila[7].strftime("%d %b %Y") if fila[7] else None,
        "estado": _estado_cuenta(bool(fila[5]), fila[6]),
        "verificada": fila[8] is not None,
        "actividad": actividad,
        "usuario": {
            "id": str(fila[0]),
            "nombre": fila[1],
            "correo": fila[2],
            "handle": f"@{fila[3]}" if fila[3] else None,
            "rol": fila[4],
            "activo": bool(fila[5]),
            "eliminada": fila[6] is not None,
            "alta": fila[7].isoformat() if fila[7] else None,
            "verificada": fila[8] is not None,
        },
        "mascotas": [
            {"id": mascota[0], "nombre": mascota[1], "handle": f"@{mascota[2]}"}
            for mascota in mascotas
        ],
        "sanciones": [
            {
                "id": str(sancion[0]),
                "tipo": sancion[1],
                "motivo": sancion[2],
                "desde": sancion[3].isoformat() if sancion[3] else None,
                "hasta": sancion[4].isoformat() if sancion[4] else None,
                "revocada": sancion[5] is not None,
            }
            for sancion in sanciones
        ],
    }
