import logoUrl from '@/assets/brand/pawspace-logo-light.svg';
import { createIcon } from '@/components/primitives/icon.js';
import { createLegalSidebar } from '@/components/legal/legal-sidebar.js';
import { h } from '@/lib/dom.js';

const FOCUSABLE = [
  'a[href]',
  'button:not([disabled])',
  'input:not([disabled])',
  '[tabindex]:not([tabindex="-1"])',
].join(',');

/**
 * Índice móvil de la sección legal.
 * Drawer izquierdo con overlay, foco atrapado, Esc y retorno de foco.
 */
export function createLegalDrawer({ documento, temaSlug = '', subtemaSlug = '' } = {}) {
  let openState = false;
  let previousFocus = null;
  let previousOverflow = '';

  const closeButton = h(
    'button',
    {
      class: 'ps-legal-icon ps-legal-drawer__close',
      type: 'button',
      attrs: { 'aria-label': 'Cerrar índice' },
    },
    createIcon('x', { size: 20 }),
  );

  const sidebar = createLegalSidebar({
    documento,
    temaSlug,
    subtemaSlug,
    onNavigate: () => close(),
  });

  const panel = h(
    'aside',
    {
      class: 'ps-legal-drawer__panel',
      role: 'dialog',
      attrs: {
        'aria-modal': 'true',
        'aria-label': 'Índice del documento',
      },
    },
    h(
      'header',
      { class: 'ps-legal-drawer__header' },
      h(
        'a',
        {
          class: 'ps-legal-drawer__brand',
          href: '/',
          attrs: { 'aria-label': 'PawSpace, ir al inicio' },
        },
        h('img', { src: logoUrl, alt: '', width: 26, height: 34 }),
        h('span', { text: 'PawSpace' }),
      ),
      closeButton,
    ),
    h('div', { class: 'ps-legal-drawer__body' }, sidebar),
    h('div', { class: 'ps-legal-drawer__footer' }, h('a', { href: '/' }, 'Volver a PawSpace')),
  );

  const element = h('div', { class: 'ps-legal-drawer', hidden: true }, panel);

  function focusable() {
    return Array.from(panel.querySelectorAll(FOCUSABLE)).filter(
      (node) => node.offsetParent !== null || node === document.activeElement,
    );
  }

  function open() {
    if (openState) {
      return;
    }

    openState = true;
    previousFocus = document.activeElement;
    previousOverflow = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    element.hidden = false;

    window.requestAnimationFrame(() => {
      closeButton.focus({ preventScroll: true });
    });
  }

  function close() {
    if (!openState) {
      return;
    }

    openState = false;
    element.hidden = true;
    document.body.style.overflow = previousOverflow;

    if (previousFocus && typeof previousFocus.focus === 'function') {
      previousFocus.focus({ preventScroll: true });
    }
  }

  closeButton.addEventListener('click', close);

  element.addEventListener('click', (event) => {
    if (event.target === element) {
      close();
    }
  });

  element.addEventListener('keydown', (event) => {
    if (event.key === 'Escape') {
      event.preventDefault();
      close();
      return;
    }

    if (event.key !== 'Tab') {
      return;
    }

    const nodes = focusable();

    if (nodes.length === 0) {
      event.preventDefault();
      panel.focus({ preventScroll: true });
      return;
    }

    const first = nodes[0];
    const last = nodes[nodes.length - 1];

    if (
      event.shiftKey &&
      (document.activeElement === first || !panel.contains(document.activeElement))
    ) {
      event.preventDefault();
      last.focus();
      return;
    }

    if (!event.shiftKey && document.activeElement === last) {
      event.preventDefault();
      first.focus();
    }
  });

  return { element, open, close };
}
