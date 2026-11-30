import { legalDocumentPath } from '@/features/legal/legal-model.js';
import { h } from '@/lib/dom.js';

/**
 * CMP-118 — LegalSidebar.
 * Índice de tres niveles: Tema, Subtema y Apartado del subtema activo.
 */
export function createLegalSidebar({
  documento,
  temaSlug = '',
  subtemaSlug = '',
  onNavigate = null,
} = {}) {
  const temas = documento.temas.map((tema) => {
    const temaActive = tema.slug === temaSlug && !subtemaSlug;
    const temaParent = tema.slug === temaSlug && Boolean(subtemaSlug);

    const subtemas = tema.subtemas.map((subtema) => {
      const active = subtema.slug === subtemaSlug;
      // Un subtema sin `####` en el Markdown no tiene tercer nivel: su cuerpo va
      // en un apartado sin título que no se lista para no repetir el nombre.
      const conTitulo = (subtema.apartados || []).filter((apartado) => apartado.titulo);
      const apartados =
        active && conTitulo.length
          ? h(
              'div',
              { class: 'ps-legal-sidebar__apartados' },
              conTitulo.map((apartado) =>
                h(
                  'a',
                  {
                    class: 'ps-legal-sidebar__link ps-legal-sidebar__link--apartado',
                    href: `#${apartado.slug}`,
                  },
                  apartado.titulo,
                ),
              ),
            )
          : null;

      return h(
        'div',
        { class: 'ps-legal-sidebar__subtema' },
        h(
          'a',
          {
            class: `ps-legal-sidebar__link ps-legal-sidebar__link--subtema${active ? ' is-active' : ''}`,
            href: legalDocumentPath(documento, tema, subtema),
            attrs: active ? { 'aria-current': 'page' } : {},
          },
          subtema.titulo,
        ),
        apartados,
      );
    });

    return h(
      'div',
      { class: 'ps-legal-sidebar__tema' },
      h(
        'a',
        {
          class: `ps-legal-sidebar__link ps-legal-sidebar__link--tema${temaActive ? ' is-active' : ''}${temaParent ? ' is-parent' : ''}`,
          href: legalDocumentPath(documento, tema),
          attrs: temaActive ? { 'aria-current': 'page' } : {},
        },
        tema.titulo,
      ),
      h('div', { class: 'ps-legal-sidebar__subtemas' }, subtemas),
    );
  });

  const nav = h(
    'nav',
    {
      class: 'ps-legal-sidebar__nav',
      attrs: { 'aria-label': 'Contenido del documento' },
    },
    temas,
  );

  if (onNavigate) {
    nav.addEventListener('click', (event) => {
      if (event.target.closest('a')) {
        onNavigate();
      }
    });
  }

  return h(
    'aside',
    { class: 'ps-legal-sidebar', attrs: { 'aria-label': 'Índice del documento' } },
    h('p', { class: 'ps-legal-sidebar__overline', text: 'Documento' }),
    // El título del documento, aquí, es la etiqueta del índice: con un `h2`
    // quedaba un encabezado de nivel dos antes del `h1` del artículo y la
    // jerarquía del documento se rompía.
    h('p', { class: 'ps-legal-sidebar__title', text: documento.documento.titulo }),
    h('div', { class: 'ps-legal-sidebar__divider' }),
    nav,
  );
}
