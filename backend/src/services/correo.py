"""Envío de correo: verificación de la cuenta y acuse de las solicitudes.

La configuración llega por entorno (`CORREO_SMTP_*`), así que el emisor puede
cambiar sin tocar código. **Sin SMTP configurado nada se rompe**: el mensaje se
escribe en el registro del servicio con el enlace dentro, que es como se cerró
el flujo mientras no había servidor de correo.

El cuerpo va en texto y en HTML. El HTML se arma aquí, con los colores de la
marca, porque el correo no puede compartir la hoja de estilos de la aplicación.
"""

from __future__ import annotations

import json
import smtplib
import ssl
import urllib.error
import urllib.request
from dataclasses import dataclass
from email.message import EmailMessage
from email.utils import formataddr
from typing import Optional

from src.config.config import settings

CORAL = "#C94C41"
FOREST = "#1B3A2E"
CREMA = "#FFF8F0"
BORDE = "#E8D0B8"
GRIS = "#6B6259"


@dataclass(frozen=True)
class Ajustes:
    """Lo que hace falta para hablar con el servidor de correo."""

    host: str
    puerto: int
    usuario: str
    clave: str
    remitente: str
    seguridad: str  # "starttls" | "ssl" | "ninguna"


def ajustes() -> Optional[Ajustes]:
    """Los ajustes del entorno, o `None` si todavía no hay servidor de correo."""

    host = (settings.CORREO_SMTP_HOST or "").strip()

    if not host:
        return None

    return Ajustes(
        host=host,
        puerto=int(settings.CORREO_SMTP_PUERTO or 587),
        usuario=(settings.CORREO_SMTP_USUARIO or "").strip(),
        clave=settings.CORREO_SMTP_CLAVE or "",
        remitente=(settings.CORREO_DESDE or settings.CORREO_SMTP_USUARIO or "").strip(),
        seguridad=(settings.CORREO_SMTP_SEGURIDAD or "starttls").strip().lower(),
    )


def _api_brevo() -> Optional[str]:
    """La clave de la API de Brevo, si está puesta."""

    clave = (settings.CORREO_BREVO_CLAVE or "").strip()

    return clave or None


def configurado() -> bool:
    return _api_brevo() is not None or ajustes() is not None


def enviar(destino: str, asunto: str, texto: str, html: str) -> bool:
    """Manda un correo. Devuelve si salió; nunca lanza la excepción hacia fuera.

    Un fallo del servidor de correo no puede tumbar el registro de una cuenta ni
    la apertura de una solicitud: se anota en el registro y se sigue.
    """

    destino = (destino or "").strip()

    if not destino:
        return False

    clave_brevo = _api_brevo()

    if clave_brevo:
        return _enviar_brevo(clave_brevo, destino, asunto, texto, html)

    datos = ajustes()

    if datos is None:
        print(
            f"[correo] sin servidor de correo configurado; no se envía «{asunto}» a {destino}",
            flush=True,
        )
        return False

    mensaje = EmailMessage()
    mensaje["Subject"] = asunto
    mensaje["From"] = formataddr(("PawSpace", datos.remitente or datos.usuario))
    mensaje["To"] = destino
    mensaje.set_content(texto)
    mensaje.add_alternative(html, subtype="html")

    try:
        if datos.seguridad == "ssl":
            contexto = ssl.create_default_context()
            with smtplib.SMTP_SSL(datos.host, datos.puerto, context=contexto, timeout=15) as smtp:
                if datos.usuario:
                    smtp.login(datos.usuario, datos.clave)
                smtp.send_message(mensaje)
        else:
            with smtplib.SMTP(datos.host, datos.puerto, timeout=15) as smtp:
                smtp.ehlo()

                if datos.seguridad == "starttls":
                    smtp.starttls(context=ssl.create_default_context())
                    smtp.ehlo()

                if datos.usuario:
                    smtp.login(datos.usuario, datos.clave)

                smtp.send_message(mensaje)

        return True
    except Exception as error:  # noqa: BLE001 — el correo nunca rompe el flujo
        print(f"[correo] no se pudo enviar a {destino}: {error}", flush=True)
        return False


def _enviar_brevo(clave: str, destino: str, asunto: str, texto: str, html: str) -> bool:
    """La API HTTP de Brevo: una llamada, sin puertos SMTP de por medio."""

    remitente = (settings.CORREO_DESDE or "").strip()

    if not remitente:
        print("[correo] falta CORREO_DESDE para enviar por Brevo", flush=True)
        return False

    cuerpo = json.dumps(
        {
            "sender": {"email": remitente, "name": "PawSpace"},
            "to": [{"email": destino}],
            "subject": asunto,
            "htmlContent": html,
            "textContent": texto,
        }
    ).encode("utf-8")

    peticion = urllib.request.Request(
        "https://api.brevo.com/v3/smtp/email",
        data=cuerpo,
        headers={
            "api-key": clave,
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
        method="POST",
    )

    try:
        with urllib.request.urlopen(peticion, timeout=20) as respuesta:
            respuesta.read()
        return True
    except urllib.error.HTTPError as error:
        detalle = error.read()[:300]
        print(f"[correo] Brevo rechazó el envío a {destino}: {error.code} {detalle!r}", flush=True)
        return False
    except Exception as error:  # noqa: BLE001 — el correo nunca rompe el flujo
        print(f"[correo] no se pudo enviar a {destino}: {error}", flush=True)
        return False


# PLANTILLAS

def _envoltura(titulo: str, cuerpo: str) -> str:
    """El marco común: cabecera con la marca y pie con la dirección del sitio."""

    return f"""<!doctype html>
<html lang="es">
  <head>
    <meta charset="utf-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1" />
    <title>{titulo}</title>
  </head>
  <body style="margin:0;padding:0;background:{CREMA};font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Arial,sans-serif;color:{FOREST};">
    <table role="presentation" cellpadding="0" cellspacing="0" width="100%" style="background:{CREMA};padding:32px 16px;">
      <tr>
        <td align="center">
          <table role="presentation" cellpadding="0" cellspacing="0" width="100%" style="max-width:520px;background:#FFFFFF;border:1px solid {BORDE};border-radius:20px;overflow:hidden;">
            <tr>
              <td style="background:{FOREST};padding:22px 28px;">
                <span style="color:{CREMA};font-size:20px;font-weight:700;letter-spacing:.02em;">PawSpace</span>
              </td>
            </tr>
            <tr>
              <td style="padding:28px;">
                {cuerpo}
              </td>
            </tr>
            <tr>
              <td style="padding:18px 28px 26px;border-top:1px solid {BORDE};">
                <p style="margin:0;color:{GRIS};font-size:12px;line-height:18px;">
                  Te escribimos desde PawSpace, la red social de mascotas.<br />
                  Si no reconoces este mensaje, puedes ignorarlo.
                </p>
              </td>
            </tr>
          </table>
        </td>
      </tr>
    </table>
  </body>
</html>"""


def _boton(enlace: str, etiqueta: str) -> str:
    return (
        f'<a href="{enlace}" style="display:inline-block;background:{CORAL};color:#FFFFFF;'
        'text-decoration:none;font-weight:600;font-size:16px;padding:14px 26px;'
        'border-radius:999px;">'
        f"{etiqueta}</a>"
    )


def verificacion(destino: str, nombre: str, enlace: str, horas: int) -> bool:
    """El enlace que confirma la cuenta y abre la sesión."""

    saludo = f"Hola, {nombre}." if nombre else "Hola."
    texto = (
        f"{saludo}\n\n"
        "Confirma tu correo para terminar de crear tu cuenta en PawSpace:\n\n"
        f"{enlace}\n\n"
        f"El enlace vence en {horas} horas y sólo se puede usar una vez.\n"
        "Si no fuiste tú, ignora este mensaje: la cuenta seguirá sin confirmar.\n"
    )

    html = _envoltura(
        "Confirma tu correo",
        f"""
        <h1 style="margin:0 0 12px;font-size:22px;line-height:30px;color:{FOREST};">Confirma tu correo</h1>
        <p style="margin:0 0 18px;font-size:15px;line-height:23px;color:{GRIS};">{saludo}</p>
        <p style="margin:0 0 24px;font-size:15px;line-height:23px;color:{GRIS};">
          Pulsa el botón para confirmar tu correo y entrar a PawSpace. El enlace
          vence en {horas} horas y sólo se puede usar una vez.
        </p>
        <p style="margin:0 0 26px;">{_boton(enlace, "Confirmar mi correo")}</p>
        <p style="margin:0 0 8px;font-size:13px;line-height:20px;color:{GRIS};">
          Si el botón no funciona, copia esta dirección en tu navegador:
        </p>
        <p style="margin:0;font-size:12px;line-height:18px;word-break:break-all;color:{CORAL};">
          <a href="{enlace}" style="color:{CORAL};">{enlace}</a>
        </p>
        <p style="margin:22px 0 0;font-size:13px;line-height:20px;color:{GRIS};">
          Si no creaste esta cuenta, ignora este mensaje.
        </p>
        """,
    )

    return enviar(destino, "Confirma tu correo en PawSpace", texto, html)


def acuse_soporte(destino: str, persona: str, numero: str, asunto: str, plazo_horas: int) -> bool:
    """El acuse de una solicitud de soporte, con su número."""

    saludo = f"Hola, {persona}." if persona else "Hola."
    texto = (
        f"{saludo}\n\n"
        f"Recibimos tu solicitud {numero}: «{asunto}».\n"
        f"Te responderemos a este mismo correo en un plazo estimado de {plazo_horas} horas "
        "laborables. Puedes seguirla desde el Centro de ayuda, en Soporte.\n\n"
        "Si necesitas añadir algo, responde a este mensaje citándolo.\n"
    )

    html = _envoltura(
        "Recibimos tu solicitud",
        f"""
        <h1 style="margin:0 0 12px;font-size:22px;line-height:30px;color:{FOREST};">Recibimos tu solicitud</h1>
        <p style="margin:0 0 18px;font-size:15px;line-height:23px;color:{GRIS};">{saludo}</p>
        <p style="margin:0 0 18px;font-size:15px;line-height:23px;color:{GRIS};">
          Tu solicitud <strong style="color:{FOREST};">{numero}</strong> ya está abierta:
        </p>
        <p style="margin:0 0 20px;padding:14px 18px;background:{CREMA};border-left:3px solid {CORAL};
                  border-radius:8px;font-size:15px;line-height:23px;color:{FOREST};">
          {asunto}
        </p>
        <p style="margin:0;font-size:15px;line-height:23px;color:{GRIS};">
          Te responderemos a este mismo correo en un plazo estimado de
          <strong style="color:{FOREST};">{plazo_horas} horas laborables</strong>.
          Puedes seguirla cuando quieras desde el Centro de ayuda, en Soporte.
        </p>
        """,
    )

    return enviar(destino, f"Recibimos tu solicitud {numero} · PawSpace", texto, html)
