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
    tema.subtemas.map((subtema) => {
      // El contador sólo tiene sentido cuando el subtema se parte en apartados
      // con nombre; si no, la tarjeta es una página y basta con el título.
      const apartados = (subtema.apartados || []).filter((apartado) => apartado.titulo);

      return h(
        'a',
        {
          class: 'ps-legal-topic-card',
          href: legalDocumentPath(documento, tema, subtema),
        },
        h(
          'span',
          { class: 'ps-legal-topic-card__text' },
          h('span', { class: 'ps-legal-topic-card__title', text: subtema.titulo }),
          subtema.lead
            ? h('span', { class: 'ps-legal-topic-card__meta', text: subtema.lead })
            : null,
        ),
        apartados.length > 1
          ? h('span', {
              class: 'ps-legal-topic-card__count',
              text: `${apartados.length} apartados`,
            })
          : null,
        createIcon('arrow-right', { size: 20 }),
      );
    }),
  );
}
