import { createIcon } from '@/components/primitives/icon.js';
import { h } from '@/lib/dom.js';

/**
 * CMP-52 — MessageBubble.
 * Entrante en superficie blanca, saliente en coral. La hora va al pie y los
 * mensajes propios muestran el estado de envío. Un fallo conserva el texto y
 * ofrece reintentar. Con `onDelete`, el mensaje propio lleva su botón de
 * borrar: la pantalla confirma y llama a la API.
 */
export function createMessageBubble({ mensaje, onRetry = null, onDelete = null } = {}) {
  const propia = Boolean(mensaje.propia);
  const adjunto = mensaje.adjunto || null;
  const estado = mensaje.estado || (propia ? 'enviado' : '');

  const attachment = adjunto
    ? h(
        'span',
        { class: 'ps-message__attachment' },
        adjunto.tipo === 'image' && adjunto.url
          ? h('img', {
              class: 'ps-message__attachment-image',
              src: adjunto.url,
              alt: adjunto.nombre || 'Imagen adjunta',
              width: 56,
              height: 56,
            })
          : h(
              'span',
              { class: 'ps-message__attachment-icon', 'aria-hidden': 'true' },
              createIcon('image', { size: 24 }),
            ),
        // La foto se basta sola; el pie con el nombre sólo tiene sentido cuando
        // el adjunto no trae vista previa.
        adjunto.tipo === 'image' && adjunto.url
          ? null
          : h(
              'span',
              { class: 'ps-message__attachment-info' },
              h('span', {
                class: 'ps-message__attachment-name',
                text: adjunto.nombre || 'Archivo',
              }),
              adjunto.tamano
                ? h('span', { class: 'ps-message__attachment-size', text: adjunto.tamano })
                : null,
            ),
      )
    : null;

  const retry =
    estado === 'error'
      ? h(
          'button',
          {
            class: 'ps-message__retry',
            type: 'button',
            onClick: () => onRetry?.(mensaje),
          },
          createIcon('rotate-ccw', { size: 14 }),
          'Reintentar',
        )
      : null;

  const borrar =
    propia && onDelete && estado !== 'enviando' && estado !== 'error'
      ? h(
          'button',
          {
            class: 'ps-message__delete',
            type: 'button',
            attrs: { 'aria-label': 'Eliminar tu mensaje' },
            onClick: () => onDelete(mensaje),
          },
          createIcon('trash-2', { size: 14 }),
        )
      : null;

  return h(
    'div',
    {
      class: [
        'ps-message',
        propia ? 'ps-message--out' : 'ps-message--in',
        adjunto ? 'ps-message--attachment' : '',
        estado === 'error' ? 'is-error' : '',
      ]
        .filter(Boolean)
        .join(' '),
    },
    h('span', { class: 'ps-sr-only', text: propia ? 'Tú: ' : '' }),
    mensaje.texto ? h('p', { class: 'ps-message__text', text: mensaje.texto }) : null,
    attachment,
    h(
      'span',
      { class: 'ps-message__footer' },
      estado === 'enviando' ? h('span', { text: 'Enviando…' }) : null,
      h('time', { class: 'ps-message__time', text: mensaje.hora || '' }),
      propia && estado !== 'enviando' && estado !== 'error'
        ? h(
            'span',
            { class: 'ps-message__status' },
            createIcon('check-check', { size: 14 }),
            h('span', { class: 'ps-sr-only', text: 'Enviado' }),
          )
        : null,
      borrar,
    ),
    retry,
  );
}
