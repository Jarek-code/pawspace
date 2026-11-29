import logoUrl from '@/assets/brand/pawspace-logo-light.svg';
import { createButton } from '@/components/primitives/button.js';
import { createThemeToggle } from '@/components/primitives/theme-toggle.js';
import { h } from '@/lib/dom.js';

/**
 * D47 / M34 — Página no encontrada.
 * El 404 es el protagonista; el logo de la mascota queda como marca de agua y
 * una sola acción devuelve a la persona a un lugar conocido.
 */
export function createPage({ router } = {}) {
  const home = createButton({
    label: 'Volver al inicio',
    size: 'lg',
    onClick: () => router.navigate('/'),
  });

  const themeToggle = createThemeToggle();

  const page = h(
    'div',
    { class: 'ps-not-found' },
    h(
      'header',
      { class: 'ps-not-found__header' },
      h(
        'a',
        {
          class: 'ps-not-found__brand',
          href: '/',
          attrs: { 'aria-label': 'PawSpace, ir al inicio' },
        },
        h('img', {
          class: 'ps-not-found__logo',
          src: logoUrl,
          alt: '',
          width: 693,
          height: 916,
        }),
        h('span', { class: 'ps-not-found__wordmark', text: 'PawSpace' }),
      ),
      themeToggle.element,
    ),
    h(
      'main',
      { id: 'contenido', class: 'ps-not-found__main' },
      h(
        'div',
        { class: 'ps-not-found__art' },
        h('span', { class: 'ps-not-found__watermark', 'aria-hidden': 'true' }),
        h('p', { class: 'ps-not-found__code', 'aria-hidden': 'true', text: '404' }),
      ),
      h('h1', { class: 'ps-not-found__title', text: 'Esta página se perdió' }),
      h('p', {
        class: 'ps-not-found__body',
        text: 'Parece que la mascota cavó un hoyo y se llevó esta página. Volvamos a un lugar conocido.',
      }),
      h('div', { class: 'ps-not-found__actions' }, home.element),
    ),
  );

  page.style.setProperty('--ps-not-found-logo', `url("${logoUrl}")`);

  return page;
}
