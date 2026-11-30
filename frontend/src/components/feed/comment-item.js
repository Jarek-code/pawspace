import { createAvatar } from '@/components/primitives/avatar.js';
import { createIcon } from '@/components/primitives/icon.js';
import { h } from '@/lib/dom.js';

/**
 * CMP-49 — CommentItem.
 * Avatar, autor, tiempo, texto y la imagen adjunta si la hay. El texto largo
 * envuelve sin empujar el avatar.
 *
 * La API entrega `media` como lista de adjuntos, igual que en las
 * publicaciones; sin pintarla, una foto comentada se guardaba y no se veía.
 *
 * Con `onDelete` el comentario propio lleva su botón de borrar: la pantalla es
 * la que confirma y llama a la API.
 */
export function createCommentItem({ comment, onDelete = null } = {}) {
  // Un comentario sin autor (por ejemplo, de una mascota que ya no está) no
  // puede tumbar la lista entera: se pinta con un nombre genérico.
  const mascota = comment.mascota || { nombre: 'Mascota', handle: '' };
  const { tiempo, texto } = comment;
  const adjuntos = (
    Array.isArray(comment.media) ? comment.media : comment.media ? [comment.media] : []
  )
    .filter((adjunto) => adjunto?.url)
    .slice(0, 1);

  const media = adjuntos.length
    ? h(
        'a',
        {
          class: 'ps-comment-item__media',
          href: adjuntos[0].url,
          target: '_blank',
          rel: 'noopener',
        },
        h('img', {
          class: 'ps-comment-item__image',
          src: adjuntos[0].url,
          alt: adjuntos[0].alt || `Imagen del comentario de ${mascota.nombre}`,
          width: 96,
          height: 96,
          loading: 'lazy',
        }),
      )
    : null;

  const borrar = onDelete
    ? h(
        'button',
        {
          class: 'ps-comment-item__delete',
          type: 'button',
          attrs: { 'aria-label': 'Eliminar tu comentario' },
          onClick: () => onDelete(comment),
        },
        createIcon('trash-2', { size: 14 }),
        h('span', { class: 'ps-comment-item__delete-text', text: 'Eliminar' }),
      )
    : null;

  return h(
    'li',
    { class: 'ps-comment-item', dataset: { commentId: comment.id ?? '' } },
    createAvatar({ name: mascota.nombre, src: mascota.avatar, size: 'sm' }),
    h(
      'div',
      { class: 'ps-comment-item__content' },
      h(
        'p',
        { class: 'ps-comment-item__meta' },
        h('span', { class: 'ps-comment-item__name', text: mascota.nombre }),
        h('span', { class: 'ps-comment-item__handle', text: `${mascota.handle} · ${tiempo}` }),
        borrar,
      ),
      texto ? h('p', { class: 'ps-comment-item__text', text: texto }) : null,
      media,
    ),
  );
}
