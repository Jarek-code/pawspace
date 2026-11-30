import { h } from '@/lib/dom.js';
import { createAvatar } from '@/components/primitives/avatar.js';
import { createIcon } from '@/components/primitives/icon.js';

/**
 * CMP-50 — StoryRing.
 * Anillo de 3 px separado 3 px del avatar. Estados: propia (anillo `primary` +
 * badge de suma), no vista (`primary`), vista (`secondary` con nombre apagado)
 * y `nueva` (la mascota activa todavía no tiene historia: abre el compositor).
 */
export function createStoryRing({ story, onOpen = null, onCreate = null } = {}) {
  const { mascota, estado } = story;
  const esNueva = estado === 'nueva';

  const avatar = createAvatar({ name: mascota.nombre, src: mascota.avatar, size: 'md' });

  const badge =
    estado === 'propia' || esNueva
      ? h(
          'span',
          { class: 'ps-story-ring__badge', 'aria-hidden': 'true' },
          createIcon('plus', { size: 12 }),
        )
      : null;

  const button = h(
    'button',
    {
      class: `ps-story-ring ps-story-ring--${estado}`,
      type: 'button',
      attrs: {
        'aria-label': esNueva
          ? 'Crear tu historia'
          : `Historia de ${mascota.nombre}`,
      },
    },
    h('span', { class: 'ps-story-ring__ring' }, avatar),
    badge,
  );

  const name = h('span', {
    class: 'ps-story-ring__name',
    text: estado === 'propia' || esNueva ? 'Tu historia' : mascota.nombre,
  });

  const element = h('li', { class: 'ps-story-ring__item' }, button, name);

  if (esNueva && onCreate) {
    button.addEventListener('click', () => onCreate());
  } else if (onOpen) {
    button.addEventListener('click', () => onOpen(story));
  }

  return { element };
}

/**
 * CMP-50 — fila de historias (contenedor).
 *
 * Devuelve `{element}`, como el resto de los componentes: el feed pedía
 * `.element` y recibía `undefined`, así que la fila de historias no llegaba a
 * pintarse nunca.
 */
export function createStoryRow({ stories = [], onOpen = null, onCreate = null } = {}) {
  const items = stories.map(
    (story) => createStoryRing({ story, onOpen, onCreate }).element,
  );

  return {
    element: h('ul', { class: 'ps-story-row', attrs: { 'aria-label': 'Historias' } }, items),
  };
}
