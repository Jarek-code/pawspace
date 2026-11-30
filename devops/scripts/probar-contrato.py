#!/usr/bin/env python3
"""Comprueba que la API entrega la forma que consumen las pantallas.

Los mocks del frontend (`frontend/src/services/mocks/`) son el contrato: cada
pantalla lee de la respuesta unas claves concretas y, si una falta, la vista
entera cae en su estado de error aunque la petición responda 200. Las promesas
resuelven; el fallo aparece dentro del `render`.

Este guion recorre esas rutas y compara la respuesta real con la forma
esperada, campo por campo, en vez de comprobar sólo el código HTTP:

    ./devops/scripts/probar-contrato.py
    API_URL=http://otro-host:8000 ./devops/scripts/probar-contrato.py

Necesita una cuenta con mascota activa (`CONTRATO_EMAIL` y `CONTRATO_CLAVE`) y,
para las rutas del panel, una cuenta con rol (`CONTRATO_ADMIN_EMAIL` y
`CONTRATO_ADMIN_CLAVE`). Sin las credenciales de administración esas rutas se
omiten y el guion lo dice, igual que las que necesitan datos que la base no
tenga (una historia viva, por ejemplo).

Las claves se comparan por presencia y por tipo, nunca por valor: la base de
una instalación no tiene por qué parecerse a la de otra.
"""

from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request

API = os.environ.get("API_URL", "http://localhost:8000").rstrip("/")

# Tipos del contrato. `NULO` es una clave que existe y puede venir vacía;
# `ID` acepta texto o número porque cada instalación numera a su manera.
TEXTO = "texto"
NUMERO = "numero"
BOOLEANO = "booleano"
NULO = "nulo"
ID = "id"

pruebas = 0
fallos = 0
omitidas = 0


def _pedir(ruta: str, token: str = "") -> tuple[int, object]:
    peticion = urllib.request.Request(f"{API}{ruta}")
    peticion.add_header("Accept", "application/json")

    if token:
        peticion.add_header("Authorization", f"Bearer {token}")

    try:
        with urllib.request.urlopen(peticion, timeout=20) as respuesta:
            return respuesta.status, json.loads(respuesta.read() or b"null")
    except urllib.error.HTTPError as error:
        cuerpo = error.read()

        try:
            return error.code, json.loads(cuerpo or b"null")
        except json.JSONDecodeError:
            return error.code, None
    except urllib.error.URLError as error:
        print(f"No hay API en {API}: {error.reason}")
        raise SystemExit(2)


def _entrar(email: str, clave: str) -> str:
    cuerpo = json.dumps({"email": email, "contrasena": clave}).encode()
    peticion = urllib.request.Request(
        f"{API}/api/usuarios/login",
        data=cuerpo,
        headers={"Content-Type": "application/json"},
    )

    try:
        with urllib.request.urlopen(peticion, timeout=20) as respuesta:
            datos = json.loads(respuesta.read())
    except urllib.error.HTTPError as error:
        print(f"No se pudo entrar como {email}: {error.code} {error.read()[:200]!r}")
        raise SystemExit(2)

    return datos["token_acceso"]


def _activar_mascota(token: str) -> str:
    codigo, datos = _pedir("/api/mascotas", token)
    mascotas = (datos or {}).get("mascotas") or []

    if codigo != 200 or not mascotas:
        return ""

    peticion = urllib.request.Request(
        f"{API}/api/mascotas/{mascotas[0]['id']}/seleccionar",
        data=b"",
        method="POST",
    )
    peticion.add_header("Authorization", f"Bearer {token}")

    try:
        urllib.request.urlopen(peticion, timeout=20).read()
    except urllib.error.HTTPError:
        pass

    return mascotas[0]["usuario"]


def _tipo_real(valor) -> str:
    if valor is None:
        return NULO
    if isinstance(valor, bool):
        return BOOLEANO
    if isinstance(valor, (int, float)):
        return NUMERO
    if isinstance(valor, str):
        return TEXTO
    if isinstance(valor, list):
        return "lista"
    if isinstance(valor, dict):
        return "objeto"
    return type(valor).__name__


def _comparar(esperado, real, ruta: str, problemas: list[str]) -> None:
    tipo = _tipo_real(real)

    if isinstance(esperado, dict):
        if tipo != "objeto":
            problemas.append(f"{ruta}: la API entrega {tipo} y la pantalla espera un objeto")
            return

        for clave, forma in esperado.items():
            if clave not in real:
                problemas.append(f"{ruta}.{clave}: falta en la respuesta")
                continue

            _comparar(forma, real[clave], f"{ruta}.{clave}", problemas)
        return

    if isinstance(esperado, list):
        if tipo != "lista":
            problemas.append(f"{ruta}: la API entrega {tipo} y la pantalla espera una lista")
            return

        if esperado and real:
            _comparar(esperado[0], real[0], f"{ruta}[0]", problemas)
        return

    if esperado == NULO:
        return

    if esperado == ID:
        if tipo not in (TEXTO, NUMERO):
            problemas.append(f"{ruta}: se esperaba un identificador y llega {tipo}")
        return

    if esperado != tipo:
        problemas.append(f"{ruta}: se esperaba {esperado} y llega {tipo}")


def _enviar(ruta: str, token: str, cuerpo: dict) -> tuple[int, object]:
    datos = json.dumps(cuerpo).encode("utf-8")
    peticion = urllib.request.Request(f"{API}{ruta}", data=datos, method="POST")
    peticion.add_header("Content-Type", "application/json")
    peticion.add_header("Accept", "application/json")

    if token:
        peticion.add_header("Authorization", f"Bearer {token}")

    try:
        with urllib.request.urlopen(peticion, timeout=20) as respuesta:
            return respuesta.status, json.loads(respuesta.read() or b"null")
    except urllib.error.HTTPError as error:
        cuerpo_error = error.read()

        try:
            return error.code, json.loads(cuerpo_error or b"null")
        except json.JSONDecodeError:
            return error.code, None


def comprobar_relevancia(token: str) -> None:
    """El orden por lógica difusa tiene que puntuar y respetar el contrato.

    Comprueba tres cosas: que cada sugerencia trae su `relevancia` entre 0 y 1,
    que la lista viene ordenada de más a menos, y que el feed acepta el orden por
    relevancia sin cursor cronológico.
    """

    global pruebas, fallos

    pruebas += 1
    codigo, datos = _pedir("/api/sugerencias?limite=10", token)
    sugerencias = (datos or {}).get("sugerencias") or []

    if codigo != 200:
        fallos += 1
        print(f"  FALLA relevancia: /api/sugerencias respondió {codigo}")
        return

    if not sugerencias:
        omitir("relevancia: las sugerencias puntúan", "la cuenta no tiene candidatas")
        return

    valores = [sugerencia.get("relevancia") for sugerencia in sugerencias]

    if any(not isinstance(valor, (int, float)) for valor in valores):
        fallos += 1
        print("  FALLA relevancia: alguna sugerencia no trae `relevancia` numérica")
        return

    if any(not 0.0 <= valor <= 1.0 for valor in valores):
        fallos += 1
        print("  FALLA relevancia: hay puntuaciones fuera de [0, 1]")
        return

    if valores != sorted(valores, reverse=True):
        fallos += 1
        print("  FALLA relevancia: las sugerencias no vienen de más a menos relevante")
        return

    print(f"  ok    relevancia: las sugerencias puntúan y se ordenan ({valores[0]:.2f} la primera)")

    pruebas += 1
    codigo, feed = _pedir("/api/feed?orden=relevancia&limite=3", token)
    publicaciones = (feed or {}).get("publicaciones") or []

    if codigo != 200 or not publicaciones:
        fallos += 1
        print(f"  FALLA relevancia: el feed por relevancia respondió {codigo}")
        return

    if any("relevancia" not in publicacion for publicacion in publicaciones):
        fallos += 1
        print("  FALLA relevancia: el feed por relevancia no trae la puntuación")
        return

    if feed.get("next_cursor") is not None:
        fallos += 1
        print("  FALLA relevancia: el feed por relevancia devuelve cursor cronológico")
        return

    print("  ok    relevancia: el feed acepta el orden y no devuelve cursor")


def comprobar_guardado(token: str) -> None:
    """Guardar una publicación tiene que sobrevivir a la recarga.

    La tarjeta pintaba el botón sin memoria: cambiaba de estado y volvía a
    apagado al recargar. Se comprueba el ciclo completo (guardar, leer, quitar)
    y se deja la publicación como estaba.
    """

    global pruebas, fallos

    codigo, datos = _pedir("/api/feed", token)
    publicaciones = (datos or {}).get("publicaciones") or []

    if codigo != 200 or not publicaciones:
        omitir("guardado: la publicación se queda guardada", "la cuenta no tiene publicaciones")
        return

    publicacion = publicaciones[0]
    ruta = f"/api/feed/{publicacion['id']}/guardar"

    pruebas += 1
    codigo, alta = _enviar(ruta, token, {})

    if codigo != 200 or not isinstance(alta, dict) or "guardado" not in alta:
        fallos += 1
        print(f"  FALLA guardado: la alta respondió {codigo} en {ruta}")
        return

    esperado = not publicacion.get("guardado")

    if bool(alta.get("guardado")) != esperado:
        fallos += 1
        print("  FALLA guardado: el estado devuelto no es el contrario del que tenía")
        return

    pruebas += 1
    _, despues = _pedir("/api/feed", token)
    fila = next(
        (p for p in (despues or {}).get("publicaciones") or [] if p.get("id") == publicacion["id"]),
        None,
    )

    if fila is None or bool(fila.get("guardado")) != esperado:
        fallos += 1
        print("  FALLA guardado: el feed no refleja lo que se guardó")
        return

    print("  ok    guardado: la publicación se queda guardada")

    # Se deja como estaba.
    _enviar(ruta, token, {})


def comprobar(
    nombre: str,
    ruta: str,
    forma,
    token: str,
    codigo_esperado: int = 200,
    hay_muestra=None,
) -> None:
    global pruebas, fallos

    pruebas += 1
    codigo, datos = _pedir(ruta, token)

    if codigo != codigo_esperado:
        fallos += 1
        print(f"  FALLA {nombre}: {codigo} en {ruta} (se esperaba {codigo_esperado})")
        print(f"        {str(datos)[:200]}")
        return

    if hay_muestra is not None and not hay_muestra(datos):
        omitir(nombre, "la cuenta de prueba no tiene datos de este tipo")
        return

    problemas: list[str] = []
    _comparar(forma, datos, "$", problemas)

    if problemas:
        fallos += 1
        print(f"  FALLA {nombre}")
        for problema in problemas[:12]:
            print(f"        {problema}")
        if len(problemas) > 12:
            print(f"        … y {len(problemas) - 12} más")
        return

    print(f"  ok    {nombre}")


def comprobar_legal(token: str) -> None:
    """Los subtemas necesitan slug propio: con uno repetido sólo se abre el
    primero de la sección y el índice marca varios a la vez."""

    global pruebas, fallos

    for documento in ("terminos", "privacidad", "normas-comunidad"):
        pruebas += 1
        codigo, datos = _pedir(f"/api/legal/{documento}")

        if codigo != 200:
            fallos += 1
            print(f"  FALLA legal/{documento}: {codigo}")
            continue

        repetidos = []

        for tema in datos.get("temas") or []:
            slugs = [subtema.get("slug") for subtema in tema.get("subtemas") or []]

            if len(slugs) != len(set(slugs)):
                repetidos.append(tema.get("slug"))

        if repetidos:
            fallos += 1
            print(f"  FALLA legal/{documento}: subtemas con el mismo slug en {', '.join(repetidos[:3])}")
            continue

        print(f"  ok    legal/{documento}: cada subtema con su slug")


def omitir(nombre: str, motivo: str) -> None:
    global omitidas

    omitidas += 1
    print(f"  omite {nombre}: {motivo}")


# FORMAS: lo que cada pantalla lee de verdad. Se escriben a mano a partir de
# los mocks; si una vista deja de necesitar un campo, se quita de aquí.

TARJETA_MASCOTA = {
    "id": ID,
    "nombre": TEXTO,
    "handle": TEXTO,
    "especie": NULO,
    "raza": NULO,
    "bio": NULO,
    "avatar": NULO,
    "seguidores": NUMERO,
    "publicaciones": NUMERO,
    "siguiendo": BOOLEANO,
    "pendiente": BOOLEANO,
    "esPropia": BOOLEANO,
}

CATEGORIA_AYUDA = {
    "id": TEXTO,
    "title": TEXTO,
    "description": TEXTO,
    "shortDescription": TEXTO,
    "icon": TEXTO,
    "keywords": [],
    "count": NUMERO,
}

ESTADO_SERVICIO = {
    "estado": TEXTO,
    "title": TEXTO,
    "checked": TEXTO,
    "historial": [],
}

FORMA_AYUDA = {
    "categorias": [CATEGORIA_AYUDA],
    "populares": [{"label": TEXTO, "query": TEXTO}],
    "preguntasFrecuentes": [{"id": TEXTO, "question": TEXTO, "answer": TEXTO, "slug": TEXTO}],
    "guias": [{"slug": TEXTO, "title": TEXTO, "readingTime": NUMERO}],
    "estado": ESTADO_SERVICIO,
    "sugerencias": [],
}

FORMA_MASCOTA_EN_CHARLA = {
    "nombre": TEXTO,
    "handle": TEXTO,
    "especie": NULO,
    "raza": NULO,
    "avatar": NULO,
}

FORMA_CONVERSACION = {
    "id": ID,
    "mascota": FORMA_MASCOTA_EN_CHARLA,
    "enLinea": BOOLEANO,
    "ultimoMensaje": TEXTO,
    "tiempo": TEXTO,
    "noLeidos": NUMERO,
    "silenciada": BOOLEANO,
    "bloqueada": BOOLEANO,
    "archivos": [],
}

FORMA_SOPORTE = {
    "topics": [{"value": TEXTO, "label": TEXTO}],
    "beforeWriting": [],
    "responseTime": {"hours": TEXTO, "label": TEXTO, "schedule": TEXTO},
    "status": ESTADO_SERVICIO,
    "tickets": [
        {
            "id": TEXTO,
            "asunto": TEXTO,
            "tema": TEXTO,
            "temaLabel": TEXTO,
            "estado": TEXTO,
            "fecha": TEXTO,
            "ultimoMovimiento": TEXTO,
            "detalle": TEXTO,
            "cronologia": [],
        }
    ],
}

FORMA_REPORTE_PANEL = {
    "id": TEXTO,
    "tipo": TEXTO,
    "tipoLabel": TEXTO,
    "titulo": TEXTO,
    "nombre": NULO,
    "handle": NULO,
    "categoria": TEXTO,
    "categoriaLabel": TEXTO,
    "estado": TEXTO,
    "hace": TEXTO,
    "minutos": NUMERO,
    "contenido": TEXTO,
    "cronologia": [{"fecha": TEXTO, "texto": TEXTO}],
    "reportadoPor": NULO,
}

FORMA_TICKET_PANEL = {
    "id": TEXTO,
    "asunto": TEXTO,
    "persona": TEXTO,
    "correo": TEXTO,
    "tema": TEXTO,
    "temaLabel": TEXTO,
    "estado": TEXTO,
    "hace": TEXTO,
    "ultimoMovimiento": TEXTO,
    "detalle": TEXTO,
    "cronologia": [],
}

FORMA_ARTICULO_PANEL = {
    "id": TEXTO,
    "slug": TEXTO,
    "titulo": TEXTO,
    "categoriaId": TEXTO,
    "categoriaNombre": TEXTO,
    "minutos": NUMERO,
    "estado": TEXTO,
    "orden": NUMERO,
    "actualizado": NULO,
    "creado": NULO,
}

# Ruta -> (nombre de la pantalla, forma, necesita rol)
RUTAS = [
    (
        "/api/explorar",
        "explorar: tendencias, categorías y sugeridas",
        {
            "tendencias": [{"tag": TEXTO, "count": TEXTO}],
            "categorias": [{"value": TEXTO, "label": TEXTO, "icon": TEXTO, "count": TEXTO}],
            "sugerencias": [TARJETA_MASCOTA],
            "busquedasRecientes": [],
        },
        False,
    ),
    (
        "/api/buscar?q=a",
        "buscar: mascotas con su ficha y sus publicaciones",
        {
            "consulta": TEXTO,
            "totales": {
                "todo": NUMERO,
                "mascotas": NUMERO,
                "publicaciones": NUMERO,
                "etiquetas": NUMERO,
            },
            "mascotas": [TARJETA_MASCOTA],
            "publicaciones": [],
            "etiquetas": [],
        },
        False,
    ),
    ("/api/ayuda", "ayuda: el centro completo", FORMA_AYUDA, False),
    (
        "/api/ayuda?categoria=cuenta",
        "ayuda: la categoría abierta",
        {**FORMA_AYUDA, "categoriaActiva": CATEGORIA_AYUDA, "articulos": []},
        False,
    ),
    (
        "/api/ayuda?q=contrasena",
        "ayuda: los resultados de la búsqueda",
        {
            **FORMA_AYUDA,
            "resultados": {
                "query": TEXTO,
                "articulos": [
                    {
                        "slug": TEXTO,
                        "title": TEXTO,
                        "summary": TEXTO,
                        "category": TEXTO,
                        "categoryTitle": TEXTO,
                        "readingTime": NUMERO,
                    }
                ],
                "categorias": [CATEGORIA_AYUDA],
                "preguntas": [],
                "total": NUMERO,
            },
        },
        False,
    ),
    (
        "/api/ayuda/crear-tu-cuenta",
        "ayuda: el artículo con sus secciones",
        {
            "articulo": {
                "slug": TEXTO,
                "category": TEXTO,
                "title": TEXTO,
                "summary": TEXTO,
                "updated": TEXTO,
                "readingTime": NUMERO,
                "keywords": [],
                "intro": TEXTO,
                "sections": [{"id": TEXTO, "title": TEXTO, "steps": []}],
                "related": [],
            },
            "categoria": CATEGORIA_AYUDA,
            "relacionados": [],
            "feedback": NULO,
            "estado": ESTADO_SERVICIO,
        },
        False,
    ),
    ("/api/soporte", "soporte: el formulario y mis solicitudes", FORMA_SOPORTE, False),
    (
        "/api/mensajes",
        "mensajes: la bandeja, las solicitudes y las sugeridas",
        {
            "conversaciones": [FORMA_CONVERSACION],
            "solicitudes": [FORMA_CONVERSACION],
            "totales": {
                "conversaciones": NUMERO,
                "sinLeer": NUMERO,
                "solicitudes": NUMERO,
            },
            "sugerencias": [TARJETA_MASCOTA],
        },
        False,
    ),
    (
        "/api/notificaciones",
        "avisos: la lista y su resumen",
        {
            "notificaciones": [],
            "sinLeer": NUMERO,
            "resumen": {"sinLeer": NUMERO},
            "sugerencias": [TARJETA_MASCOTA],
        },
        False,
    ),
    (
        "/api/ajustes",
        "ajustes: cuenta, sesiones y privacidad",
        {
            "cuenta": {"nombre": TEXTO, "email": TEXTO, "handle": NULO},
            "sesiones": [],
            "privacidad": {},
            "filtros": {},
        },
        False,
    ),
    (
        "/api/feed",
        "feed: las publicaciones de quien sigo",
        {
            "publicaciones": [
                {
                    "id": ID,
                    "texto": NULO,
                    "tiempo": TEXTO,
                    "likes": NUMERO,
                    "comentarios": NUMERO,
                    "meGusta": BOOLEANO,
                    "guardado": BOOLEANO,
                    "mascota": {"nombre": TEXTO, "handle": TEXTO},
                }
            ],
            "next_cursor": NULO,
            "has_more": BOOLEANO,
        },
        False,
    ),
    (
        "/api/historias",
        "historias: el riel del feed",
        {"historias": [{"mascota": {"nombre": TEXTO, "handle": TEXTO}, "estado": TEXTO}]},
        False,
    ),
    (
        "/api/tendencias",
        "tendencias: las etiquetas de la semana",
        {"tendencias": [{"tag": TEXTO, "count": TEXTO}]},
        False,
    ),
    (
        "/api/sugerencias",
        "sugerencias: mascotas para seguir",
        {"sugerencias": [TARJETA_MASCOTA]},
        False,
    ),
    (
        "/api/legal/terminos",
        "legal: el documento con sus tres niveles",
        {
            "documento": {"slug": TEXTO, "titulo": TEXTO},
            "temas": [
                {
                    "slug": TEXTO,
                    "titulo": TEXTO,
                    "intro": TEXTO,
                    "subtemas": [
                        {
                            "slug": TEXTO,
                            "titulo": TEXTO,
                            "lead": TEXTO,
                            "apartados": [{"slug": TEXTO, "titulo": TEXTO, "parrafos": []}],
                        }
                    ],
                }
            ],
        },
        False,
    ),
    (
        "/api/perfiles/mios",
        "perfil: la ficha propia",
        {"handle": TEXTO, "stats": {"publicaciones": NUMERO, "seguidores": NUMERO}, "tutor": NULO},
        False,
    ),
    (
        "/api/admin/resumen",
        "panel: el resumen del día",
        {
            "cuenta": {"nombre": TEXTO, "email": TEXTO, "rol": TEXTO},
            "resumen": {"total": NUMERO, "nuevasHoy": NUMERO, "vencen24h": NUMERO},
            "metricas": {
                "reportesPendientes": {"valor": NUMERO, "nota": TEXTO},
                "enRevision": {"valor": NUMERO, "nota": TEXTO},
                "ticketsAbiertos": {"valor": NUMERO, "nota": TEXTO},
                "apelacionesPendientes": {"valor": NUMERO, "nota": TEXTO},
            },
            "reportesRecientes": [],
            "ticketsRecientes": [],
            "apelacionesRecientes": [],
            "actividad": [],
            "sistema": {"estado": TEXTO, "title": TEXTO},
        },
        True,
    ),
    (
        "/api/admin/reportes?estado=pendientes",
        "panel: la bandeja de reportes",
        {
            "reportes": [FORMA_REPORTE_PANEL],
            "total": NUMERO,
            "pagina": NUMERO,
            "paginaSize": NUMERO,
            "conteos": {
                "pendientes": NUMERO,
                "enRevision": NUMERO,
                "resueltos": NUMERO,
                "rechazados": NUMERO,
            },
        },
        True,
    ),
    (
        "/api/admin/apelaciones",
        "panel: las apelaciones",
        {
            "apelaciones": [
                {
                    "id": TEXTO,
                    "estado": TEXTO,
                    "motivo": TEXTO,
                    "hace": TEXTO,
                    "nueva": BOOLEANO,
                    "reporteId": TEXTO,
                }
            ],
            "conteos": {"pendientes": NUMERO, "aceptadas": NUMERO, "rechazadas": NUMERO},
        },
        True,
    ),
    (
        "/api/admin/soporte",
        "panel: las solicitudes",
        {
            "tickets": [FORMA_TICKET_PANEL],
            "conteos": {
                "abiertas": NUMERO,
                "enRevision": NUMERO,
                "esperando": NUMERO,
                "resueltas": NUMERO,
                "cerradas": NUMERO,
            },
            "temas": [{"value": TEXTO, "label": TEXTO}],
        },
        True,
    ),
    (
        "/api/admin/usuarios",
        "panel: las cuentas",
        {
            "usuarios": [
                {
                    "id": TEXTO,
                    "nombre": TEXTO,
                    "correo": TEXTO,
                    "handle": NULO,
                    "mascotaNombre": NULO,
                    "activo": BOOLEANO,
                    "es_admin": BOOLEANO,
                    "eliminada": BOOLEANO,
                    "alta": NULO,
                    "estado": TEXTO,
                }
            ],
            "conteos": {
                "activos": NUMERO,
                "suspendidos": NUMERO,
                "administradores": NUMERO,
                "eliminadas": NUMERO,
            },
        },
        True,
    ),
    (
        "/api/admin/ayuda",
        "panel: los artículos",
        {"articulos": [FORMA_ARTICULO_PANEL], "total": NUMERO, "categorias": []},
        True,
    ),
    (
        "/api/admin/ayuda/categorias",
        "panel: las categorías",
        {
            "categorias": [
                {
                    "id": TEXTO,
                    "slug": TEXTO,
                    "nombre": TEXTO,
                    "descripcion": NULO,
                    "orden": NUMERO,
                    "activa": BOOLEANO,
                    "articulos": NUMERO,
                }
            ]
        },
        True,
    ),
]


def main() -> int:
    email = os.environ.get("CONTRATO_EMAIL", "")
    clave = os.environ.get("CONTRATO_CLAVE", "")
    admin_email = os.environ.get("CONTRATO_ADMIN_EMAIL", "")
    admin_clave = os.environ.get("CONTRATO_ADMIN_CLAVE", "")

    if not email or not clave:
        print("Faltan CONTRATO_EMAIL y CONTRATO_CLAVE: son la cuenta con la que se prueba.")
        print("Ejemplo:")
        print("  CONTRATO_EMAIL=demo@pawspace.mx CONTRATO_CLAVE=… ./devops/scripts/probar-contrato.py")
        return 2

    token = _entrar(email, clave)
    handle = _activar_mascota(token)
    admin = _entrar(admin_email, admin_clave) if admin_email and admin_clave else ""

    print(f"Contrato de las pantallas contra {API}\n")

    comprobar_guardado(token)
    comprobar_relevancia(token)

    for ruta, nombre, forma, pide_rol in RUTAS:
        if pide_rol and not admin:
            omitir(nombre, "sin CONTRATO_ADMIN_EMAIL y CONTRATO_ADMIN_CLAVE")
            continue

        comprobar(nombre, ruta, forma, admin if pide_rol else token)

    # El visor necesita una mascota con historias vivas: se toma la primera del
    # riel. Si no hay ninguna, la forma de la historia no se puede comprobar.
    _, riel = _pedir("/api/historias", token)
    con_historias = [
        grupo.get("mascota", {}).get("handle", "").lstrip("@")
        for grupo in (riel or {}).get("historias") or []
    ]

    if con_historias:
        handle = con_historias[0]
        comprobar(
            "historias: el visor con sus grupos",
            f"/api/historias/{handle}",
            {
                "inicio": NUMERO,
                "grupos": [
                    {
                        "handle": TEXTO,
                        "nombre": TEXTO,
                        "avatar": NULO,
                        "propia": BOOLEANO,
                        "stories": [
                            {
                                "id": ID,
                                "creadoEn": TEXTO,
                                "fecha": TEXTO,
                                "vistas": NUMERO,
                                "likes": NUMERO,
                                "meGusta": BOOLEANO,
                                "propia": BOOLEANO,
                                "media": {
                                    "type": TEXTO,
                                    "url": TEXTO,
                                    "alt": TEXTO,
                                },
                            }
                        ],
                    }
                ],
            },
            token,
            hay_muestra=lambda datos: bool((datos or {}).get("grupos")),
        )
    else:
        omitir("historias: el visor con sus grupos", "no hay historias vivas en la base")

    comprobar_legal(token)

    print()

    if fallos:
        print(f"{pruebas} comprobaciones, {fallos} con fallo.")
        return 1

    print(f"{pruebas} comprobaciones, todas correctas.")

    if omitidas:
        print(f"{omitidas} rutas del panel omitidas por falta de credenciales.")

    return 0


if __name__ == "__main__":
    sys.exit(main())
