import { createAvatar } from '@/components/primitives/avatar.js';
import { createFollowButton } from '@/components/profile/follow-button.js';
import { h } from '@/lib/dom.js';

/**
 * Riel derecho del feed: tarjeta de mascota activa, sugerencias para seguir,
 * tendencias y pie. Información secundaria que no compite con el contenido.
 */
/** Ruta del perfil de una mascota a partir de su handle. */
export function perfilDe(handle) {
  return `/mascota/${String(handle || '').replace(/^@/, '')}`;
}

export function createRail({
  pet,
  sugerencias = [],
  tendencias = [],
  onChangePet = null,
  onFollow = null,
  onFollowError = null,
} = {}) {
  const cards = [createActivePetCard(pet, onChangePet)];

  if (sugerencias.length) {
    cards.push(createSugerenciasCard(sugerencias, { onFollow, onFollowError }));
  }

  if (tendencias.length) {
    cards.push(createTendenciasCard(tendencias));
  }

  cards.push(h('p', { class: 'ps-rail__footer' }, 'Acerca de · Ayuda · Privacidad'));

  return cards.filter(Boolean);
}

export function createActivePetCard(pet, onChangePet) {
  if (!pet) {
    return null;
  }

  const visibility = pet.privacidad === 'publico' ? 'Perfil público' : 'Perfil privado';

  return h(
    'section',
    { class: 'ps-rail__card', attrs: { 'aria-label': 'Mascota activa' } },
    h(
      'div',
      { class: 'ps-rail__pet' },
      h(
        'a',
        { class: 'ps-rail__pet-perfil', href: perfilDe(pet.handle) },
        createAvatar({ name: pet.nombre, src: pet.avatar, size: 'md' }),
        h(
          'span',
          { class: 'ps-rail__pet-info' },
          h('span', { class: 'ps-rail__pet-name', text: pet.nombre }),
          h('span', { class: 'ps-rail__pet-handle', text: pet.handle }),
          h('span', { class: 'ps-rail__pet-visibility', text: visibility }),
        ),
      ),
      h('button', { class: 'ps-rail__link', type: 'button', onClick: onChangePet }, 'Cambiar'),
    ),
  );
}

function createSugerenciasCard(sugerencias, { onFollow = null, onFollowError = null } = {}) {
  return h(
    'section',
    { class: 'ps-rail__card' },
    h('h2', { class: 'ps-rail__title', text: 'Sugerencias para seguir' }),
    h(
      'ul',
      { class: 'ps-rail__list' },
      sugerencias.map((pet) =>
        h(
          'li',
          { class: 'ps-rail__row' },
          // La foto y el nombre llevan al perfil de la mascota, como en la
          // tarjeta de una publicación.
          h(
            'a',
            { class: 'ps-rail__row-perfil', href: perfilDe(pet.handle) },
            createAvatar({ name: pet.nombre, src: pet.avatar, size: 'sm' }),
            h(
              'span',
              { class: 'ps-rail__row-info' },
              h('span', { class: 'ps-rail__row-name', text: pet.nombre }),
              h('span', { class: 'ps-rail__row-handle', text: pet.handle }),
            ),
          ),
          createFollowButton({
            siguiendo: Boolean(pet.siguiendo),
            pendiente: Boolean(pet.pendiente),
            privado: pet.privacidad === 'privado',
            size: 'sm',
            onToggle: () => onFollow?.(pet),
            onError: onFollowError,
          }).element,
        ),
      ),
    ),
  );
}

function createTendenciasCard(tendencias) {
  return h(
    'section',
    { class: 'ps-rail__card' },
    h('h2', { class: 'ps-rail__title', text: 'Tendencias' }),
    h(
      'ul',
      { class: 'ps-rail__list' },
      tendencias.map((trend) =>
        h(
          'li',
          {},
          h(
            'a',
            {
              class: 'ps-rail__trend',
              href: `/buscar?q=${encodeURIComponent(trend.tag)}`,
            },
            h('span', { class: 'ps-rail__trend-tag', text: trend.tag }),
            h('span', { class: 'ps-rail__trend-count', text: trend.count }),
          ),
        ),
      ),
    ),
  );
}
