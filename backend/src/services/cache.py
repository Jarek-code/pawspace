"""Caché y bus de avisos sobre Redis.

Dos usos, uno para cada problema:

* **Caché**: la bandeja y el hilo se leen mucho y cambian poco. Se guardan con
  su clave por mascota para que abrir la pantalla no vuelva a pegarle a MariaDB
  a través de los cinco nodos.
* **Bus**: cuando alguien manda un mensaje se publica un aviso; las sesiones
  conectadas por SSE lo reciben y piden lo que falte. El aviso lleva sólo lo
  justo para saber a quién avisar, nunca el texto del mensaje.

Sin `REDIS_URL` todo queda desactivado y el backend sigue funcionando: la caché
no es la fuente de verdad y los avisos se pierden, no se corrompen.
"""

from __future__ import annotations

import asyncio
import json
from typing import Any, AsyncIterator, Optional

from src.config.config import settings

try:  # la dependencia es opcional en tiempo de importación
    from redis.asyncio import Redis
except Exception:  # pragma: no cover
    Redis = None  # type: ignore


CANAL_MENSAJES = "pawspace:mensajes"

# Segundos de vida por tipo de clave: la bandeja aguanta un poco más porque se
# abre y se cierra todo el rato; el hilo se invalida al escribir.
VIDA_BANDEJA = 30
VIDA_HILO = 20
VIDA_PERFIL = 60


class Cache:
    """Envoltura mínima: si Redis falla, todo se comporta como si no hubiera."""

    def __init__(self, url: Optional[str] = None) -> None:
        self.url = (url if url is not None else settings.REDIS_URL) or ""
        self._cliente = None
        self._aviso = None

    @property
    def disponible(self) -> bool:
        return bool(self.url) and Redis is not None

    async def _conexion(self):
        if not self.disponible:
            return None

        if self._cliente is None:
            self._cliente = Redis.from_url(
                self.url, encoding="utf-8", decode_responses=True
            )

        return self._cliente

    async def iniciar(self) -> bool:
        """Comprueba la conexión al arrancar; no revienta si no está."""

        cliente = await self._conexion()

        if cliente is None:
            return False

        try:
            await cliente.ping()
            return True
        except Exception as error:  # noqa: BLE001
            self._aviso = str(error)
            self._cliente = None
            return False

    async def cerrar(self) -> None:
        if self._cliente is not None:
            try:
                await self._cliente.aclose()
            except Exception:  # noqa: BLE001
                pass
            self._cliente = None

    async def leer(self, clave: str) -> Optional[Any]:
        cliente = await self._conexion()

        if cliente is None:
            return None

        try:
            crudo = await cliente.get(clave)
        except Exception:  # noqa: BLE001
            return None

        if crudo is None:
            return None

        try:
            return json.loads(crudo)
        except Exception:  # noqa: BLE001
            return None

    async def guardar(self, clave: str, valor: Any, segundos: int) -> None:
        cliente = await self._conexion()

        if cliente is None:
            return

        try:
            await cliente.set(clave, json.dumps(valor, default=str), ex=segundos)
        except Exception:  # noqa: BLE001
            pass

    async def olvidar(self, *claves: str) -> None:
        cliente = await self._conexion()

        if cliente is None or not claves:
            return

        try:
            await cliente.delete(*claves)
        except Exception:  # noqa: BLE001
            pass

    async def olvidar_prefijo(self, prefijo: str, tope: int = 500) -> None:
        """Borra las claves que empiezan por el prefijo, de a tandas."""

        cliente = await self._conexion()

        if cliente is None:
            return

        try:
            lote = []

            async for clave in cliente.scan_iter(match=f"{prefijo}*", count=100):
                lote.append(clave)

                if len(lote) >= 100:
                    await cliente.delete(*lote)
                    lote = []

                if len(lote) == 0 and tope <= 0:
                    break

            if lote:
                await cliente.delete(*lote)
        except Exception:  # noqa: BLE001
            pass

    async def publicar(self, evento: dict) -> None:
        cliente = await self._conexion()

        if cliente is None:
            return

        try:
            await cliente.publish(
                CANAL_MENSAJES, json.dumps(evento, default=str)
            )
        except Exception:  # noqa: BLE001
            pass

    async def escuchar(self) -> AsyncIterator[dict]:
        """Itera los avisos del canal. Si Redis cae, la iteración termina."""

        cliente = await self._conexion()

        if cliente is None:
            return

        pubsub = cliente.pubsub()

        try:
            await pubsub.subscribe(CANAL_MENSAJES)

            while True:
                mensaje = await pubsub.get_message(
                    ignore_subscribe_messages=True, timeout=1.0
                )

                if mensaje is None:
                    await asyncio.sleep(0.05)
                    continue

                if mensaje.get("type") != "message":
                    continue

                try:
                    yield json.loads(mensaje["data"])
                except Exception:  # noqa: BLE001
                    continue
        finally:
            try:
                await pubsub.unsubscribe(CANAL_MENSAJES)
                await pubsub.aclose()
            except Exception:  # noqa: BLE001
                pass


def clave_bandeja(mascota_id: int) -> str:
    return f"pawspace:bandeja:{mascota_id}"


def clave_hilo(mascota_id: int, otro_id: int) -> str:
    return f"pawspace:hilo:{mascota_id}:{otro_id}"


def clave_conversacion(conversacion_id: int) -> str:
    return f"pawspace:conversacion:{conversacion_id}"


# Instancia compartida por la aplicación: la caché es un recurso del proceso.
CACHE = Cache()
