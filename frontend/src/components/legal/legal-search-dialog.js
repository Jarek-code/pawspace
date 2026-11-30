import { createIcon } from '@/components/primitives/icon.js';
import { createModal } from '@/components/primitives/modal.js';
import { searchLegalDocument } from '@/features/legal/legal-model.js';
import { h } from '@/lib/dom.js';

/**
 * CMP-120 — LegalSearchDialog.
 * Búsqueda local sobre el documento completo ya cargado.
 */
export function createLegalSearchDialog({ documento, onNavigate } = {}) {
  const input = h('input', {
    class: 'ps-legal-search__input',
    type: 'search',
    placeholder: 'Busca una palabra o frase',
    autocomplete: 'off',
    attrs: {
      'aria-label': 'Buscar en este documento',
      'data-autofocus': '',
    },
  });

  const results = h('div', {
    class: 'ps-legal-search__results',
    attrs: { 'aria-live': 'polite' },
  });

  const body = h(
    'div',
    { class: 'ps-legal-search' },
    h('div', { class: 'ps-legal-search__field' }, createIcon('search', { size: 20 }), input),
    results,
  );

  const modal = createModal({
    title: `Buscar en ${documento.documento.titulo}`,
    size: 'lg',
    children: body,
  });

  function render(value) {
    const query = value.trim();
    results.replaceChildren();

    if (query.length < 2) {
      results.append(
        h('p', {
          class: 'ps-legal-search__empty',
          text: 'Escribe al menos dos letras para buscar en este documento.',
        }),
      );
      return;
    }

    const matches = searchLegalDocument(documento, query);

    if (matches.length === 0) {
      results.append(
        h('p', {
          class: 'ps-legal-search__empty',
          text: 'No encontramos resultados. Prueba con otra palabra.',
        }),
      );
      return;
    }

    results.append(
      h('p', {
        class: 'ps-legal-search__count',
        text: `${matches.length} ${matches.length === 1 ? 'resultado' : 'resultados'}`,
      }),
      h(
        'div',
        { class: 'ps-legal-search__list' },
        matches.map((match) =>
          h(
            'button',
            {
              class: 'ps-legal-search__result',
              type: 'button',
              dataset: { path: match.path },
              onClick: () => {
                modal.close();
                onNavigate?.(match.path);
              },
            },
            h(
              'span',
              { class: 'ps-legal-search__result-top' },
              h('span', { class: 'ps-legal-search__kind', text: match.kind }),
              h('span', { class: 'ps-legal-search__title', text: match.title }),
            ),
            h('span', { class: 'ps-legal-search__context', text: match.context }),
            match.snippet
              ? h('span', { class: 'ps-legal-search__snippet', text: match.snippet })
              : null,
          ),
        ),
      ),
    );
  }

  input.addEventListener('input', () => render(input.value));

  input.addEventListener('keydown', (event) => {
    if (event.key !== 'Enter') {
      return;
    }

    const first = results.querySelector('[data-path]');

    if (first) {
      event.preventDefault();
      first.click();
    }
  });

  function open() {
    input.value = '';
    render('');
    modal.open();
  }

  return {
    element: modal.element,
    open,
  };
}
