import { createIcon } from '@/components/primitives/icon.js';
import { h } from '@/lib/dom.js';
import './verification.css';

/**
 * CMP-115 — VerificationCard.
 * Tarjeta de verificación con icono, overline, título y contenido.
 */
export function createVerificationCard({
  icon = 'mail',
  tone = 'default',
  overline = '',
  title = '',
  children = null,
  footer = null,
} = {}) {
  return h(
    'section',
    {
      class: 'ps-auth-card ps-verification-card',
      attrs: { 'aria-label': title ? `Verificación: ${title}` : null },
    },
    h(
      'div',
      {
        class: `ps-verification-card__icon ps-verification-card__icon--${tone}`,
        'aria-hidden': 'true',
      },
      createIcon(icon, { size: 28 }),
    ),
    overline ? h('p', { class: 'ps-verification-card__overline', text: overline }) : null,
    h('h1', { class: 'ps-auth-card__title', text: title }),
    h('div', { class: 'ps-verification-card__body' }, children),
    footer ? h('div', { class: 'ps-auth-card__footer' }, footer) : null,
  );
}
