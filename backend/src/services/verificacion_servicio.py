"""Verificación de correo.

El registro crea la cuenta sin sesión; el enlace que llega por correo confirma la
cuenta y **abre** la sesión, que es lo que dice el flujo del frontend. En la
tabla se guarda la huella del token, nunca el token.

El envío lo hace `services/correo.py`: con `CORREO_SMTP_HOST` configurado sale
por SMTP, y sin él el enlace se escribe en el registro del servicio
(`docker logs pawspace-backend`) para poder cerrar el flujo a mano.
"""

from __future__ import annotations

import hashlib
import secrets
from datetime import datetime, timedelta
from typing import Optional

from fastapi import HTTPException, status
from sqlalchemy import func, text
from sqlalchemy.orm import Session

from src.config.config import settings
from src.models.USUARIO import Usuario
from src.services import correo as emisor

HORAS_DE_VIDA = 24
MINUTOS_ENTRE_ENVIOS = 2


def _huella(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _nuevo_token() -> str:
    return secrets.token_urlsafe(32)


def _cuenta_por_correo(db: Session, correo: str) -> Optional[Usuario]:
    limpio = (correo or "").strip().lower()

    if not limpio:
        return None

    return (
        db.query(Usuario)
        .filter(func.lower(Usuario.email) == limpio, Usuario.eliminada_en.is_(None))
        .first()
    )


def _emitir(db: Session, cuenta: Usuario, correo: Optional[str] = None) -> str:
    """Crea el enlace, tira los anteriores y devuelve el token en claro."""

    ahora = datetime.now()

    resultado = db.execute(
        text(
            """
            SELECT id, creado_en FROM CORREO_VERIFICACION
             WHERE usuario_id = :usuario AND usado_en IS NULL
             ORDER BY creado_en DESC, id DESC
             LIMIT 1
            """
        ),
        {"usuario": cuenta.id},
    ).fetchone()

    if resultado:
        emitido = resultado[1] or ahora
        espera = timedelta(minutes=MINUTOS_ENTRE_ENVIOS)

        if ahora - emitido < espera:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Espera un momento antes de pedir otro correo.",
            )

    db.execute(
        text(
            """
            UPDATE CORREO_VERIFICACION
               SET usado_en = :ahora
             WHERE usuario_id = :usuario AND usado_en IS NULL
            """
        ),
        {"ahora": ahora, "usuario": cuenta.id},
    )

    token = _nuevo_token()
    destino = (correo or cuenta.email).strip().lower()

    db.execute(
        text(
            """
            INSERT INTO CORREO_VERIFICACION
                (usuario_id, correo, token_hash, creado_en, expira_en)
            VALUES (:usuario, :correo, :huella, :ahora, :expira)
            """
        ),
        {
            "usuario": cuenta.id,
            "correo": destino,
            "huella": _huella(token),
            "ahora": ahora,
            "expira": ahora + timedelta(hours=HORAS_DE_VIDA),
        },
    )
    db.commit()

    return token


def solicitar(db: Session, correo: str) -> dict:
    """Reenvía el enlace. Nunca dice si el correo existe."""

    cuenta = _cuenta_por_correo(db, correo)

    if cuenta and cuenta.email_verificado_en is None:
        token = _emitir(db, cuenta)
        enlace = f"{settings.PUBLIC_URL.rstrip('/')}/verificar-correo/exito?token={token}"

        if not emisor.verificacion(cuenta.email, cuenta.nombre or "", enlace, HORAS_DE_VIDA):
            # Sin servidor de correo, o si falló: el enlace queda en el registro
            # del servicio para poder cerrar el flujo a mano.
            print(f"[verificacion] enlace para {cuenta.email}: {enlace}", flush=True)

    return {
        "mensaje": "Si el correo está registrado, te enviamos el enlace.",
        "reenviado_en": datetime.now().isoformat(),
    }


def cambiar_correo(db: Session, correo_actual: str, correo_nuevo: str) -> dict:
    """Cambia el correo de una cuenta sin verificar y manda el enlace al nuevo."""

    actual = (correo_actual or "").strip().lower()
    nuevo = (correo_nuevo or "").strip().lower()

    if actual == nuevo:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="El correo nuevo debe ser diferente.",
        )

    cuenta = _cuenta_por_correo(db, actual)

    if not cuenta:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No hay una verificación pendiente para ese correo.",
        )

    if cuenta.email_verificado_en is not None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Esa cuenta ya está verificada.",
        )

    ocupado = _cuenta_por_correo(db, nuevo)

    if ocupado and ocupado.id != cuenta.id:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Ese correo ya está registrado.",
        )

    cuenta.email = nuevo
    db.commit()

    token = _emitir(db, cuenta, nuevo)
    enlace = f"{settings.PUBLIC_URL.rstrip('/')}/verificar-correo/exito?token={token}"

    if not emisor.verificacion(nuevo, cuenta.nombre or "", enlace, HORAS_DE_VIDA):
        print(f"[verificacion] enlace para {nuevo}: {enlace}", flush=True)

    return {"mensaje": "Correo actualizado. Te enviamos el enlace al nuevo.", "email": nuevo}


async def confirmar(db: Session, token: str, logs=None, origen: Optional[dict] = None) -> dict:
    """Confirma la cuenta y abre la sesión que el registro no abrió."""

    if not token or not token.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="El enlace no es válido.",
        )

    fila = db.execute(
        text(
            """
            SELECT id, usuario_id, correo, expira_en, usado_en
              FROM CORREO_VERIFICACION
             WHERE token_hash = :huella
             LIMIT 1
            """
        ),
        {"huella": _huella(token.strip())},
    ).fetchone()

    if not fila:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="El enlace no es válido.",
        )

    identificador, usuario_id, correo, expira_en, usado_en = fila

    if usado_en is not None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Ese enlace ya se usó. Pide uno nuevo.",
        )

    if expira_en and expira_en < datetime.now():
        raise HTTPException(
            status_code=status.HTTP_410_GONE,
            detail="El enlace venció. Pide uno nuevo.",
        )

    cuenta = db.query(Usuario).filter(Usuario.id == usuario_id).first()

    if not cuenta or cuenta.eliminada_en is not None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="La cuenta ya no está disponible.",
        )

    if not cuenta.activo:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Esta cuenta ha sido desactivada.",
        )

    ahora = datetime.now()

    db.execute(
        text("UPDATE CORREO_VERIFICACION SET usado_en = :ahora WHERE id = :id"),
        {"ahora": ahora, "id": identificador},
    )

    if cuenta.email_verificado_en is None:
        cuenta.email_verificado_en = ahora

    # El correo se confirmó con el enlace, así que la cuenta es de quien lo abrió.
    if cuenta.email != correo:
        ocupado = _cuenta_por_correo(db, correo)

        if ocupado and ocupado.id != cuenta.id:
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Ese correo ya lo usa otra cuenta.",
            )

        cuenta.email = correo

    sesion_id = None

    if logs is not None:
        try:
            sesion_id = await logs.iniciar_sesion(
                {"tipo": "USUARIO", "id": cuenta.id}, origen=origen
            )
        except Exception:
            sesion_id = None

    if not sesion_id:
        sesion_id = f"ses_{secrets.token_hex(12)}"

    db.execute(
        text(
            """
            INSERT INTO SESION
                (id, usuario_id, mascota_id, dispositivo, plataforma,
                 iniciada_en, ultima_actividad_en, expira_en)
            VALUES (:sid, :uid, NULL, :dispositivo, :plataforma,
                    NOW(), NOW(), DATE_ADD(NOW(), INTERVAL 7 DAY))
            """
        ),
        {
            "sid": sesion_id,
            "uid": cuenta.id,
            "dispositivo": (origen or {}).get("dispositivo"),
            "plataforma": (origen or {}).get("plataforma"),
        },
    )

    db.commit()

    from src.services.check_this import Auten_Token

    token_acceso = Auten_Token.crea_token(cuenta.id, sesion_id)

    return {
        "nombre": cuenta.nombre,
        "email": cuenta.email,
        "verificado": True,
        "token_acceso": token_acceso,
        "token_tipo": "bearer",
        "access_token": token_acceso,
        "token_type": "bearer",
        "sesion_id": sesion_id,
    }
