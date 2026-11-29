import logoUrl from '@/assets/brand/pawspace-logo-light.svg';
import { createIcon } from '@/components/primitives/icon.js';
import { createThemeToggle } from '@/components/primitives/theme-toggle.js';
import { h } from '@/lib/dom.js';

function tab(href, label, active) {
  return h(
    'a',
    {
      class: `ps-legal-header__tab${active ? ' is-active' : ''}`,
      href,
      attrs: active ? { 'aria-current': 'page' } : {},
    },
    label,
  );
}

/**
 * Cabecera pública de la sección legal.
 * Las pestañas cambian de documento; la búsqueda y el índice se abren desde aquí.
 */
export function createLegalHeader({ documentoSlug = 'terminos', onSearch, onMenu } = {}) {
  const theme = createThemeToggle();
  theme.element.classList.add('ps-legal-header__theme');

  const menu = h(
    'button',
    {
      class: 'ps-legal-icon ps-legal-header__menu',
      type: 'button',
      attrs: { 'aria-label': 'Abrir índice del documento' },
      onClick: () => onMenu?.(),
    },
    createIcon('menu', { size: 20 }),
  );

  const search = h(
    'button',
    {
      class: 'ps-legal-icon',
      type: 'button',
      attrs: { 'aria-label': 'Buscar en este documento' },
      onClick: () => onSearch?.(),
    },
    createIcon('search', { size: 20 }),
  );

  return h(
    'header',
    { class: 'ps-legal-header' },
    h(
      'a',
      {
        class: 'ps-legal-header__brand',
        href: '/',
        attrs: { 'aria-label': 'PawSpace, ir al inicio' },
      },
      h('img', {
        class: 'ps-legal-header__logo',
        src: logoUrl,
        alt: '',
        width: 30,
        height: 40,
      }),
      h('span', { class: 'ps-legal-header__wordmark', text: 'PawSpace' }),
    ),
    h(
      'nav',
      {
        class: 'ps-legal-header__tabs',
        attrs: { 'aria-label': 'Documentos legales' },
      },
      tab('/legal/terminos', 'Términos de uso', documentoSlug === 'terminos'),
      tab('/legal/privacidad', 'Aviso de privacidad', documentoSlug === 'privacidad'),
    ),
    h('div', { class: 'ps-legal-header__actions' }, menu, search, theme.element),
  );
}
