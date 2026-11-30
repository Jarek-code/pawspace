#!/usr/bin/env python3
"""Rellena una instalación con cuentas y publicaciones de ejemplo.

Toma un `manifest.json` (publicaciones de un subreddit con su foto descargada) y,
por cada entrada: crea la cuenta si falta, deja su mascota activa y publica la
foto con su texto.

Las cuentas nacen sin verificar y el alta no abre sesión, así que el guion las da
por verificadas en la base (necesita `docker exec` contra el nodo spider, es
decir, se ejecuta en el servidor).

    ./devops/scripts/sembrar-ejemplos.py /tmp/reddit/manifest.json --clave Secreta2026!

El texto de cada publicación lleva al final la procedencia (`vía r/<sub> · u/<autor>`):
es contenido ajeno y conviene que se sepa de dónde salió.
"""

from __future__ import annotations

import argparse
import json
import mimetypes
import os
import pathlib
import secrets
import string
import subprocess
import sys
import urllib.error
import urllib.request
import uuid

API = os.environ.get("API_URL", "https://pawspace.space").rstrip("/")
ESPERA = "secreto2026"

# Reparto por subreddit: cada mascota se queda con una parte de las fotos.
CUENTAS = {
    "cats": [
        {"nombre": "Misi", "usuario": "misi.delpatio", "biografia": "Gata de patio, experta en cajas."},
        {"nombre": "Bigotes", "usuario": "bigotes.qduerme", "biografia": "Duerme 20 horas al día."},
        {"nombre": "Tuna", "usuario": "tuna.traviesa", "biografia": "Rompe tazas con elegancia."},
    ],
    "CryptidDogs": [
        {"nombre": "Ranger", "usuario": "ranger.raro", "biografia": "Perro de proporciones sospechosas."},
        {"nombre": "Chico", "usuario": "chico.sombra", "biografia": "Aparece en las fotos y no se sabe cómo."},
        {"nombre": "Osa", "usuario": "osa.larga", "biografia": "Demasiado larga para ser un perro normal."},
    ],
}


def peticion(metodo: str, ruta: str, token: str = "", cuerpo=None, multipart: tuple | None = None):
    """Una llamada a la API. Devuelve (código, datos)."""

    datos = None
    # Un agente propio: Cloudflare corta con 403 el de `Python-urllib` por defecto.
    cabeceras = {"Accept": "application/json", "User-Agent": "pawspace-seed/1.0"}

    if token:
        cabeceras["Authorization"] = f"Bearer {token}"

    if multipart is not None:
        nombre, contenido, tipo = multipart
        frontera = uuid.uuid4().hex
        cabeceras["Content-Type"] = f"multipart/form-data; boundary={frontera}"
        datos = (
            f"--{frontera}\r\n"
            f'Content-Disposition: form-data; name="archivo"; filename="{nombre}"\r\n'
            f"Content-Type: {tipo}\r\n\r\n"
        ).encode() + contenido + f"\r\n--{frontera}--\r\n".encode()
    elif cuerpo is not None:
        cabeceras["Content-Type"] = "application/json"
        datos = json.dumps(cuerpo).encode()

    peticion_http = urllib.request.Request(
        f"{API}{ruta}", data=datos, headers=cabeceras, method=metodo
    )

    try:
        with urllib.request.urlopen(peticion_http, timeout=60) as respuesta:
            crudo = respuesta.read()
            return respuesta.status, (json.loads(crudo) if crudo else None)
    except urllib.error.HTTPError as error:
        crudo = error.read()
        try:
            return error.code, json.loads(crudo or b"null")
        except json.JSONDecodeError:
            return error.code, crudo[:200]


def clave_aleatoria() -> str:
    alfabeto = string.ascii_letters + string.digits
    return "".join(secrets.choice(alfabeto) for _ in range(14)) + "!a"


def verificar_en_la_base(correo: str) -> None:
    """Da el correo por confirmado: sin esto el login responde 403."""

    raiz = pathlib.Path(__file__).resolve().parents[2]
    entorno = {}

    for linea in (raiz / ".env").read_text().splitlines():
        if "=" in linea and not linea.strip().startswith("#"):
            clave, valor = linea.split("=", 1)
            entorno[clave.strip()] = valor.strip()

    sql = f"UPDATE USUARIO SET email_verificado_en = NOW() WHERE email = '{correo}';"
    subprocess.run(
        [
            "docker", "exec", "-i", "pawspace-spider", "mariadb",
            "-uroot", f"-p{entorno.get('DB_ROOT_PASSWORD', 'rootpass')}", "pawspace", "-e", sql,
        ],
        check=True,
        capture_output=True,
    )


def asegurar_cuenta(persona: dict, subreddit: str, clave: str) -> str:
    """Devuelve el token de la cuenta, creándola y verificándola si hace falta."""

    correo = f"{persona['usuario']}.{subreddit.lower()}@pawspace.space"
    codigo, _ = peticion(
        "POST",
        "/api/usuarios/registro",
        cuerpo={"nombre": persona["nombre"], "email": correo, "contrasena": clave},
    )

    if codigo not in (201, 409, 400):
        raise SystemExit(f"alta de {correo} falló: {codigo}")

    verificar_en_la_base(correo)

    codigo, datos = peticion(
        "POST", "/api/usuarios/login", cuerpo={"email": correo, "contrasena": clave}
    )

    if codigo != 200 or not datos.get("token_acceso"):
        raise SystemExit(f"login de {correo} falló: {codigo} {datos}")

    return datos["token_acceso"]


def mascota_activa(token: str, persona: dict) -> int:
    """Crea la mascota si no existe y la deja seleccionada. Devuelve su id."""

    codigo, datos = peticion("GET", "/api/mascotas", token)
    mascotas = (datos or {}).get("mascotas") or []

    if mascotas:
        identificador = mascotas[0]["id"]
    else:
        codigo, datos = peticion(
            "POST",
            "/api/mascotas",
            token,
            cuerpo={
                "nombre": persona["nombre"],
                "nombre_usuario": persona["usuario"],
                "especie_id": 2,
                "sexo": "Hembra",
                "biografia": persona["biografia"],
            },
        )

        if codigo != 201:
            raise SystemExit(f"alta de mascota {persona['usuario']} falló: {codigo} {datos}")

        identificador = datos["mascota"]["id"]

    peticion("POST", f"/api/mascotas/{identificador}/seleccionar", token)

    return identificador


def subir(token: str, archivo: pathlib.Path) -> str | None:
    tipo = mimetypes.guess_type(archivo.name)[0] or "image/jpeg"
    codigo, datos = peticion(
        "POST", "/api/adjuntos/archivo", token, multipart=(archivo.name, archivo.read_bytes(), tipo)
    )

    if codigo != 201:
        print(f"    la foto no subió: {codigo} {datos}")
        return None

    return datos["url"]


def main() -> int:
    analizador = argparse.ArgumentParser(description=__doc__)
    analizador.add_argument("manifest", type=pathlib.Path)
    analizador.add_argument("--clave", default=ESPERA, help="Contraseña de las cuentas de ejemplo.")
    analizador.add_argument("--limite", type=int, default=0, help="Cuántas publicar (0 = todas).")
    argumentos = analizador.parse_args()

    entradas = json.loads(argumentos.manifest.read_text())

    if argumentos.limite:
        entradas = entradas[: argumentos.limite]

    por_subreddit: dict[str, list] = {}

    for entrada in entradas:
        por_subreddit.setdefault(entrada["subreddit"], []).append(entrada)

    publicadas = 0

    for subreddit, lista in por_subreddit.items():
        personas = CUENTAS.get(subreddit) or CUENTAS["cats"]
        print(f"\n== r/{subreddit}: {len(lista)} publicaciones ==")

        sesiones = []
        for persona in personas:
            token = asegurar_cuenta(persona, subreddit, argumentos.clave)
            mascota_activa(token, persona)
            sesiones.append((persona, token))
            print(f"  cuenta lista: {persona['usuario']}")

        # Lo que ya está publicado no se vuelve a publicar: el guion se puede
        # repetir para completar lo que falló.
        # Cada mascota ve lo suyo y lo de a quien sigue, así que se miran todas
        # las bandejas: si no, se repetiría lo que publicó otra mascota.
        ya_publicado = set()
        for _, token_sesion in sesiones:
            codigo, actual = peticion("GET", "/api/feed?limite=50", token_sesion)
            for publicacion in (actual or {}).get("publicaciones") or []:
                if publicacion.get("texto"):
                    ya_publicado.add(publicacion["texto"].split("\n")[0].strip())

        # Las mascotas de ejemplo se siguen entre ellas: así el feed de la
        # demo tiene contenido desde el primer momento.
        for persona, token in sesiones:
            for otra in personas:
                if otra["usuario"] == persona["usuario"]:
                    continue

                codigo, perfil = peticion("GET", f"/api/perfiles/{otra['usuario']}", token)

                if codigo == 200 and perfil.get("siguiendo"):
                    continue

                peticion("POST", f"/api/perfiles/{otra['usuario']}/seguir", token)

        for indice, entrada in enumerate(lista):
            if entrada["titulo"].strip() in ya_publicado:
                print(f"  ya estaba: {entrada['titulo'][:46]}")
                continue

            persona, token = sesiones[indice % len(sesiones)]
            archivo = pathlib.Path(entrada["archivo"])

            if not archivo.exists():
                print(f"  falta {archivo}, se salta")
                continue

            url = subir(token, archivo)

            if not url:
                continue

            texto = f"{entrada['titulo'].strip()}\n\nvía r/{subreddit} · {entrada['autor']}"
            codigo, datos = peticion(
                "POST", "/api/feed", token, cuerpo={"texto": texto, "media": [{"url": url, "tipo": "IMAGEN"}]}
            )

            if codigo != 201:
                print(f"  no se publicó «{entrada['titulo'][:30]}»: {codigo} {datos}")
                continue

            publicadas += 1
            print(f"  ok  {persona['usuario']}: {entrada['titulo'][:52]}")

    print(f"\n{publicadas} publicaciones creadas.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
