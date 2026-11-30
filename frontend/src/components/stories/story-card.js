import { createIcon } from '@/components/primitives/icon.js';
import { h } from '@/lib/dom.js';

/**
 * CMP-67 — StoryCard. Tarjeta 9:16 para historias activas y archivo.
 */
export function createStoryCard({ story, onOpen = null, onDelete = null } = {}) {
  const isVideo = story.media?.type === 'video';
  const caption = story.media?.alt || 'Historia';
  const url = story.media?.url || '';

  // Sin medio no se pinta la etiqueta de imagen: un <img src=""> deja un
  // recurso roto en el documento. La tarjeta conserva su texto y su estado.
  const media = !url
    ? null
    : isVideo
      ? h('video', {
          class: 'ps-story-card__media',
          src: url,
          muted: true,
          loop: true,
          playsinline: true,
          attrs: { 'aria-hidden': 'true' },
        })
      : h('img', {
          class: 'ps-story-card__media',
          src: url,
          alt: caption,
          width: 270,
          height: 480,
          loading: 'lazy',
        });

  const stats = h(
    'span',
    { class: 'ps-story-card__stats' },
    story.fecha ? h('span', { text: story.fecha }) : null,
    h(
      'span',
      { class: 'ps-story-card__stat' },
      createIcon('eye', { size: 14 }),
      h('span', { text: String(story.vistas || 0) }),
    ),
  );

  const open = onOpen
    ? h(
        'button',
        {
          class: 'ps-story-card__open',
          type: 'button',
          onClick: () => onOpen(story),
        },
        media,
        // El nombre accesible se compone del texto oculto y del visible (la
        // fecha y las vistas): con un `aria-label` que no los contenía, el
        // control decía una cosa y mostraba otra.
        h('span', { class: 'ps-sr-only', text: `Ver ${caption}. ` }),
        stats,
      )
    : h('div', { class: 'ps-story-card__open' }, media, stats);

  const remove = onDelete
    ? h(
        'button',
        {
          class: 'ps-story-card__delete',
          type: 'button',
          attrs: { 'aria-label': `Eliminar ${caption}` },
          onClick: () => onDelete(story),
        },
        createIcon('trash-2', { size: 16 }),
      )
    : null;

  return h('article', { class: 'ps-story-card' }, open, remove);
}
