import { createIcon } from '@/components/primitives/icon.js';
import { legalDocumentPath } from '@/features/legal/legal-model.js';
import { h } from '@/lib/dom.js';

/**
 * CMP-121 — LegalTopicList.
 * Página de Tema: introduce el tema y enlaza a sus subtemas.
 */
export function createLegalTopicList({ documento, tema } = {}) {
  return h(
    'div',
    { class: 'ps-legal-topic-list' },
    tema.subtemas.map((subtema) =>
      h(
        'a',
        {
          class: 'ps-legal-topic-card',
          href: legalDocumentPath(documento, tema, subtema),
        },
        h(
          'span',
          { class: 'ps-legal-topic-card__text' },
          h('span', { class: 'ps-legal-topic-card__title', text: subtema.titulo }),
          h('span', { class: 'ps-legal-topic-card__meta', text: subtema.lead }),
        ),
        h('span', {
          class: 'ps-legal-topic-card__count',
          text: `${subtema.apartados.length} apartados`,
        }),
        createIcon('arrow-right', { size: 20 }),
      ),
    ),
  );
}
