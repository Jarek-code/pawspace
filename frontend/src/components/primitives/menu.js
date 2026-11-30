import { h } from '@/lib/dom.js';
import { createIcon } from '@/components/primitives/icon.js';

/**
 * CMP-62 — Menú de acciones.
 *
 * Botón de puntos suspensivos con una lista de opciones. Se usa en la tarjeta
 * de publicación y en cualquier tarjeta que necesite más de una acción.
 *
 * Accesibilidad: el disparador declara `aria-haspopup="menu"` y
 * `aria-expanded`; la lista es un `role="menu"` con sus `role="menuitem"`. Se
 * cierra con Escape, con un clic fuera y al elegir una opción; el foco vuelve
 * al disparador en los dos primeros casos.
 */
export function createMenu({
  label = 'Más opciones',
  items = [],
  align = 'end',
  buttonClass = 'ps-icon-button',
  icon = 'more-horizontal',
  onOpen = null,
} = {}) {
  const visibles = () => items.filter((item) => item && !item.hidden);

  const lista = h('ul', {
    class: `ps-menu__list ps-menu__list--${align}`,
    attrs: { role: 'menu', hidden: true, 'aria-label': label },
  });

  const disparador = h(
    'button',
    {
      class: buttonClass,
      type: 'button',
      attrs: {
        'aria-label': label,
        'aria-haspopup': 'menu',
        'aria-expanded': 'false',
      },
      onClick: (event) => {
        event.stopPropagation();
        alternar();
      },
    },
    createIcon(icon, { size: 20 }),
  );

  const contenedor = h('div', { class: 'ps-menu' }, disparador, lista);

  let abierto = false;

  function pintar() {
    lista.replaceChildren(
      ...visibles().map((item) =>
        h(
          'li',
          { attrs: { role: 'none' } },
          h(
            'button',
            {
              class: `ps-menu__item${item.danger ? ' ps-menu__item--danger' : ''}`,
              type: 'button',
              attrs: { role: 'menuitem', tabindex: '-1' },
              onClick: (event) => {
                event.stopPropagation();
                cerrar({ foco: false });
                item.onSelect?.();
              },
            },
            item.icon ? createIcon(item.icon, { size: 18 }) : null,
            h('span', { class: 'ps-menu__label', text: item.label }),
          ),
        ),
      ),
    );
  }

  function abrir() {
    if (abierto) {
      return;
    }

    pintar();

    if (!lista.children.length) {
      return;
    }

    abierto = true;
    lista.hidden = false;
    disparador.setAttribute('aria-expanded', 'true');
    contenedor.classList.add('is-open');
    document.addEventListener('click', fuera, true);
    document.addEventListener('keydown', teclado, true);
    onOpen?.();
  }

  function cerrar({ foco = true } = {}) {
    if (!abierto) {
      return;
    }

    abierto = false;
    lista.hidden = true;
    disparador.setAttribute('aria-expanded', 'false');
    contenedor.classList.remove('is-open');
    document.removeEventListener('click', fuera, true);
    document.removeEventListener('keydown', teclado, true);

    if (foco) {
      disparador.focus();
    }
  }

  function alternar() {
    if (abierto) {
      cerrar();
    } else {
      abrir();
    }
  }

  function fuera(event) {
    if (!contenedor.contains(event.target)) {
      cerrar({ foco: false });
    }
  }

  function teclado(event) {
    if (event.key === 'Escape') {
      event.stopPropagation();
      cerrar();
      return;
    }

    if (event.key !== 'ArrowDown' && event.key !== 'ArrowUp') {
      return;
    }

    event.preventDefault();

    const botones = [...lista.querySelectorAll('.ps-menu__item')];

    if (!botones.length) {
      return;
    }

    const actual = botones.indexOf(document.activeElement);
    const paso = event.key === 'ArrowDown' ? 1 : -1;
    const siguiente = actual === -1 ? 0 : (actual + paso + botones.length) % botones.length;

    botones[siguiente].focus();
  }

  return {
    element: contenedor,
    open: abrir,
    close: cerrar,
    isOpen: () => abierto,
  };
}
