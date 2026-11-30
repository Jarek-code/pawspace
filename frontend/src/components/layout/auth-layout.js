import logoUrl from '@/assets/brand/pawspace-logo-light.svg';
import { createThemeToggle } from '@/components/primitives/theme-toggle.js';
import { h } from '@/lib/dom.js';

/**
 * CMP-35 — SkipLink + CMP-44 — AuthLayout.
 * Dos columnas en escritorio y una en móvil. El panel de marca se oculta por
 * debajo de 1024 px y aparece una cabecera compacta dentro del formulario.
 *
 * El pie con los documentos legales vive aquí y no en el panel de marca: así se
 * ve también en móvil, donde el panel no se pinta. Son enlaces de verdad, no
 * texto plano.
 */
export function createAuthLayout({ brand = null, children } = {}) {
  const mobileBrand = h(
    'a',
    {
      class: 'ps-auth-layout__mobile-brand',
      href: '/',
      attrs: { 'aria-label': 'PawSpace, ir al acceso' },
    },
    h('img', {
      class: 'ps-auth-layout__mobile-logo',
      src: logoUrl,
      alt: '',
      width: 29,
      height: 38,
    }),
    h('p', { class: 'ps-auth-layout__mobile-name', text: 'PawSpace' }),
  );

  return h(
    'div',
    { class: `ps-auth-layout${brand ? '' : ' ps-auth-layout--centered'}` },
    h('a', { class: 'ps-skip-link', href: '#contenido' }, 'Saltar al contenido'),
    brand ? h('div', { class: 'ps-auth-layout__brand' }, brand) : null,
    h(
      'main',
      { id: 'contenido', class: 'ps-auth-layout__main' },
      createThemeToggle().element,
      mobileBrand,
      children,
      h(
        'footer',
        {
          class: 'ps-auth-layout__legal',
          attrs: { 'aria-label': 'Documentos legales' },
        },
        h('span', { text: '© 2026 PawSpace' }),
        h(
          'span',
          { class: 'ps-auth-layout__legal-sep', attrs: { 'aria-hidden': 'true' }, text: '·' },
        ),
        // Los dos enlaces van juntos: si el pie parte en dos líneas, se mueven
        // como bloque y no queda un separador colgando al principio.
        h(
          'span',
          { class: 'ps-auth-layout__legal-docs' },
          h('a', { href: '/legal/terminos' }, 'Términos de uso'),
          h(
            'span',
            { class: 'ps-auth-layout__legal-sep', attrs: { 'aria-hidden': 'true' }, text: '·' },
          ),
          h('a', { href: '/legal/privacidad' }, 'Aviso de privacidad'),
        ),
      ),
    ),
  );
}
