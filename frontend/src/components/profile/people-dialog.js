import { createAvatar } from '@/components/primitives/avatar.js';
import { createModal } from '@/components/primitives/modal.js';
import { createSkeleton } from '@/components/primitives/skeleton.js';
import { h } from '@/lib/dom.js';
import { loadFollowers, loadFollowing } from '@/services/profiles.js';

const TITULOS = {
  seguidores: 'Seguidores',
  siguiendo: 'Siguiendo',
};

/**
 * Lista de seguidores o de a quiénes sigue una mascota.
 *
 * Es lo que abren los números del perfil. Cada fila lleva a su perfil.
 */
export function abrirListaDePersonas({ sentido = 'seguidores', profile, router, container = document.body } = {}) {
  const cargar = sentido === 'siguiendo' ? loadFollowing : loadFollowers;

  const lista = h('div', { class: 'ps-people' }, createSkeleton({ width: '100%', height: '56px' }));

  const modal = createModal({
    title: `${TITULOS[sentido] || 'Personas'} de ${profile?.nombre || 'la mascota'}`,
    size: 'md',
    children: lista,
    onClose: () => modal.element.remove(),
  });

  cargar(profile?.handle)
    .then((datos) => {
      const personas = datos?.mascotas || [];

      if (!personas.length) {
        lista.replaceChildren(
          h('p', {
            class: 'ps-people__empty',
            text:
              sentido === 'siguiendo'
                ? 'Todavía no sigue a ninguna mascota.'
                : 'Todavía no tiene seguidores.',
          }),
        );
        return;
      }

      lista.replaceChildren(
        h(
          'ul',
          { class: 'ps-people__list' },
          personas.map((persona) =>
            h(
              'li',
              { class: 'ps-people__row' },
              h(
                'a',
                {
                  class: 'ps-people__link',
                  href: `/mascota/${String(persona.handle).replace(/^@/, '')}`,
                  onClick: () => modal.close(),
                },
                createAvatar({ name: persona.nombre, src: persona.avatar, size: 'md' }),
                h(
                  'span',
                  { class: 'ps-people__info' },
                  h('span', { class: 'ps-people__name', text: persona.nombre }),
                  h('span', { class: 'ps-people__handle', text: persona.handle }),
                ),
              ),
            ),
          ),
        ),
      );
    })
    .catch(() => {
      lista.replaceChildren(
        h('p', { class: 'ps-people__empty', text: 'No pudimos cargar la lista.' }),
      );
    });

  container.append(modal.element);
  modal.open();

  return modal;
}
