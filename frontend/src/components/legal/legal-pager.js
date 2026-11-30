import { createIcon } from '@/components/primitives/icon.js';
import { h } from '@/lib/dom.js';

function pagerButton({ direction, page, label, onNavigate }) {
  const icon = direction === 'prev' ? 'arrow-left' : 'arrow-right';

  return h(
    'button',
    {
      class: `ps-legal-pager__button ps-legal-pager__button--${direction}`,
      type: 'button',
      disabled: !page,
      attrs: {
        'aria-label': page ? `${label}: ${page.title}` : label,
      },
      onClick: () => {
        if (page) {
          onNavigate?.(page.path);
        }
      },
    },
    createIcon(icon, { size: 24 }),
    h('span', { class: 'ps-legal-pager__label', text: label }),
  );
}

/**
 * CMP-119 — LegalPager.
 * Flechas laterales en escritorio y barra inferior en móvil.
 */
export function createLegalPager({
  prev = null,
  next = null,
  position = 1,
  total = 1,
  onNavigate,
} = {}) {
  return h(
    'nav',
    { class: 'ps-legal-pager', attrs: { 'aria-label': 'Paginación del documento' } },
    pagerButton({ direction: 'prev', page: prev, label: 'Anterior', onNavigate }),
    h('span', {
      class: 'ps-legal-pager__position',
      text: `${position} de ${total}`,
    }),
    pagerButton({ direction: 'next', page: next, label: 'Siguiente', onNavigate }),
  );
}
