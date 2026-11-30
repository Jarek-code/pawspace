import logoUrl from '@/assets/brand/pawspace-logo-light.svg';
import { createIcon } from '@/components/primitives/icon.js';
import { h } from '@/lib/dom.js';
import { pickIllustration } from '@/lib/illustration.js';

const DEFAULT_BENEFITS = [
  'Perfil propio para cada mascota',
  'Historias, publicaciones y mensajes',
  'Privacidad bajo tu control',
];

/**
 * CMP-45 — BrandPanel.
 * Mascota + mensaje emocional + tres beneficios. La ilustración nunca se
 * deforma: object-fit contain.
 *
 * El pie legal no vive aquí: en móvil este panel se oculta y los documentos
 * tienen que seguir siendo alcanzables. Lo pone `auth-layout`.
 */
export function createBrandPanel({
  headline = 'Un espacio hecho para tu mascota.',
  benefits = DEFAULT_BENEFITS,
  illustrationAlt = 'Mascota astronauta de PawSpace',
} = {}) {
  const illustration = pickIllustration();

  const benefitItems = benefits.map((benefit) =>
    h(
      'li',
      { class: 'ps-brand-panel__benefit' },
      h(
        'span',
        { class: 'ps-brand-panel__benefit-icon', 'aria-hidden': 'true' },
        createIcon('check', { size: 16 }),
      ),
      h('span', { text: benefit }),
    ),
  );

  return h(
    'section',
    { class: 'ps-brand-panel', attrs: { 'aria-label': 'Presentación de PawSpace' } },
    // El logo vuelve al acceso desde cualquier pantalla de este layout.
    h(
      'a',
      {
        class: 'ps-brand-panel__header',
        href: '/',
        attrs: { 'aria-label': 'PawSpace, ir al acceso' },
      },
      h('img', {
        class: 'ps-brand-panel__logo',
        src: logoUrl,
        alt: '',
        width: 36,
        height: 48,
      }),
      h('p', { class: 'ps-brand-panel__name', text: 'PawSpace' }),
    ),
    h(
      'div',
      { class: 'ps-brand-panel__hero' },
      h(
        'div',
        { class: 'ps-brand-panel__illustration' },
        h('img', { src: illustration.url, alt: illustrationAlt }),
      ),
      h(
        'div',
        { class: 'ps-brand-panel__copy' },
        h('p', { class: 'ps-brand-panel__headline', text: headline }),
        h('ul', { class: 'ps-brand-panel__benefits' }, benefitItems),
      ),
    ),
  );
}
