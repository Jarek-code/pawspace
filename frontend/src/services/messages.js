import { config } from '@/app/config.js';
import { getActivePet, getToken } from '@/lib/storage.js';
import { del, get, post } from '@/services/http.js';

/**
 * Servicio de mensajería directa.
 *
 * La conversación se identifica por el handle de la otra mascota. Las
 * solicitudes se resuelven aparte para no mezclarlas con la bandeja.
 */
function cleanHandle(handle) {
  return encodeURIComponent(String(handle || '').replace(/^@/, ''));
}

export async function loadInbox() {
  return get('/mensajes');
}

export async function loadConversation(handle) {
  return get(`/mensajes/${cleanHandle(handle)}`);
}

export async function sendMessage(
  handle,
  { texto = '', adjuntos = [], clave_cliente = null } = {},
) {
  // El alta espera una lista de adjuntos con `tipo` (IMAGEN o VIDEO) y la URL
  // que sirve `/api/adjuntos`; un objeto suelto, o una URL `blob:` del
  // navegador, devuelven 422.
  const lista = (Array.isArray(adjuntos) ? adjuntos : adjuntos ? [adjuntos] : []).map(
    (adjunto, indice) => ({
      tipo: adjunto.tipo || 'IMAGEN',
      url: adjunto.url,
      posicion: adjunto.posicion ?? indice + 1,
      ...(adjunto.duracion ? { duracion: adjunto.duracion } : {}),
    }),
  );

  return post(`/mensajes/${cleanHandle(handle)}`, {
    texto,
    adjuntos: lista,
    clave_cliente,
  });
}

/** Borra un mensaje propio. El ajeno responde 403. */
export async function deleteMessage(id) {
  return del(`/mensajes/${encodeURIComponent(id)}`);
}

export async function acceptRequest(handle) {
  return post(`/mensajes/solicitudes/${cleanHandle(handle)}/aceptar`);
}

export async function ignoreRequest(handle) {
  return post(`/mensajes/solicitudes/${cleanHandle(handle)}/ignorar`);
}

export async function toggleSilence(handle) {
  return post(`/mensajes/${cleanHandle(handle)}/silenciar`);
}

export async function toggleBlock(handle) {
  return post(`/mensajes/${cleanHandle(handle)}/bloquear`);
}

export async function reportConversation(handle, { categoria = 'OTRO', detalle = '' } = {}) {
  return post(`/mensajes/${cleanHandle(handle)}/reportar`, { categoria, detalle });
}


/**
 * Avisos en vivo de la mensajería.
 *
 * Abre un único `EventSource` por sesión contra `/api/mensajes/eventos` y avisa
 * a quien se suscriba cuando llega un mensaje o cambia una conversación. La
 * pantalla no recarga: repite la lectura que ya hace.
 *
 * `EventSource` no puede mandar cabeceras, así que el token viaja en la consulta;
 * es el único endpoint que lo acepta así.
 */
let fuente = null;
const oyentes = new Set();

function avisar(evento) {
  let datos = null;

  try {
    datos = JSON.parse(evento.data || 'null');
  } catch {
    datos = null;
  }

  for (const oyente of oyentes) {
    try {
      oyente(datos);
    } catch {
      // Un oyente roto no puede tumbar el flujo de los demás.
    }
  }
}

function abrirFuente() {
  if (fuente || typeof EventSource === 'undefined' || config.useMocks) {
    return;
  }

  // Sin sesión o sin mascota activa el flujo no tiene a quién avisar: abrirlo
  // daría un 403 y el navegador lo apuntaría como error de red.
  if (!getToken() || !getActivePet()) {
    return;
  }

  // El token no viaja en la URL: el login dejó una cookie HttpOnly que el
  // navegador envía sola a esta ruta. Así no queda escrito en registros ni en
  // el historial.
  fuente = new EventSource(`${config.apiBase}/mensajes/eventos`);

  fuente.addEventListener('mensaje.nuevo', avisar);
  fuente.addEventListener('conversacion.actualizada', avisar);
  fuente.addEventListener('error', () => {
    if (fuente && fuente.readyState === EventSource.CLOSED) {
      fuente.close();
      fuente = null;
    }
  });
}

/**
 * Olvida a los suscriptores de la pantalla que se va.
 *
 * La llama el router al cambiar de pantalla. El canal se queda abierto a
 * propósito: cerrarlo y volver a abrirlo en cada navegación hacía que el
 * navegador anotara cada cierre como conexión abortada. Hay una sola conexión
 * por sesión, y las pantallas de mensajería se suscriben al montarse.
 */
export function limpiarAvisos() {
  oyentes.clear();
}

/** Cierra el canal (al salir de la sesión). */
export function cerrarAvisos() {
  oyentes.clear();

  if (fuente) {
    fuente.close();
    fuente = null;
  }
}

/** Se suscribe a los avisos. Devuelve la función para darse de baja. */
export function onMensajeNuevo(oyente) {
  oyentes.add(oyente);
  abrirFuente();

  return () => {
    oyentes.delete(oyente);

    if (oyentes.size === 0 && fuente) {
      fuente.close();
      fuente = null;
    }
  };
}
