import { createIcon } from '@/components/primitives/icon.js';
import { createSpinner } from '@/components/primitives/spinner.js';
import { createLegalDrawer } from '@/components/legal/legal-drawer.js';
import { createLegalHeader } from '@/components/legal/legal-header.js';
import { createLegalPager } from '@/components/legal/legal-pager.js';
import { createLegalSearchDialog } from '@/components/legal/legal-search-dialog.js';
import { createLegalSidebar } from '@/components/legal/legal-sidebar.js';
import { createLegalTopicList } from '@/components/legal/legal-topic-list.js';
import {
  findSubtema,
  findTema,
  flattenLegalPages,
  legalDocumentPath,
} from '@/features/legal/legal-model.js';
import { h } from '@/lib/dom.js';
import { getLegalDocument } from '@/services/legal.js';
import '@/components/legal/legal.css';

const documentCache = new Map();

async function loadDocument(slug) {
  if (documentCache.has(slug)) {
    return documentCache.get(slug);
  }

  const documento = await getLegalDocument(slug);
  documentCache.set(slug, documento);
  return documento;
}

function breadcrumb({ documento, tema, subtema }) {
  return h(
    'nav',
    {
      class: 'ps-legal__breadcrumb',
      attrs: { 'aria-label': 'Ruta de navegación' },
    },
    h('a', { href: legalDocumentPath(documento) }, documento.documento.titulo),
    h('span', { 'aria-hidden': 'true', text: '/' }),
    subtema
      ? h('a', { href: legalDocumentPath(documento, tema) }, tema.titulo)
      : h('span', { text: tema.titulo }),
    subtema ? h('span', { 'aria-hidden': 'true', text: '/' }) : null,
    subtema ? h('span', { text: subtema.titulo }) : null,
  );
}

function apartadoSection(apartado) {
  return h(
    'section',
    { class: 'ps-legal__section', id: apartado.slug },
    apartado.titulo ? h('h2', { class: 'ps-legal__h2', text: apartado.titulo }) : null,
    ...(apartado.parrafos || []).map((parrafo) => h('p', { text: parrafo })),
    ...(apartado.tablas || []).map(tablaMarkdown),
    apartado.lista?.length
      ? h(
          'ul',
          { class: 'ps-legal__list' },
          apartado.lista.map((item) => h('li', { text: item })),
        )
      : null,
    apartado.aviso
      ? h(
          'aside',
          { class: 'ps-legal__callout' },
          h(
            'span',
            { class: 'ps-legal__callout-icon', 'aria-hidden': 'true' },
            createIcon('shield', { size: 22 }),
          ),
          h(
            'div',
            {},
            h('p', { class: 'ps-legal__callout-title', text: apartado.aviso.titulo }),
            h('p', { class: 'ps-legal__callout-text', text: apartado.aviso.texto }),
          ),
        )
      : null,
  );
}

function article({ documento, tema, subtema }) {
  const content = subtema
    ? [
        h('p', { class: 'ps-legal__lead', text: subtema.lead }),
        ...subtema.apartados.map(apartadoSection),
      ]
    : [
        h('p', { class: 'ps-legal__lead', text: tema.intro }),
        ...(tema.apartados || []).map(apartadoSection),
        tema.subtemas?.length ? createLegalTopicList({ documento, tema }) : null,
      ];

  return h(
    'article',
    { class: 'ps-legal__article' },
    breadcrumb({ documento, tema, subtema }),
    h('h1', { class: 'ps-legal__h1', text: subtema ? subtema.titulo : tema.titulo }),
    ...content,
  );
}

/**
 * Tabla del Markdown: el contenido legal trae tablas de datos y plazos, y sin
 * esto se veían como líneas con tuberías.
 */
function tablaMarkdown(tabla) {
  const [cabecera, ...filas] = [tabla.cabecera || [], ...(tabla.filas || [])];

  return h(
    'div',
    { class: 'ps-legal__table-wrap' },
    h(
      'table',
      { class: 'ps-legal__table' },
      h(
        'thead',
        {},
        h(
          'tr',
          {},
          cabecera.map((celda) => h('th', { attrs: { scope: 'col' }, text: celda })),
        ),
      ),
      h(
        'tbody',
        {},
        filas.map((fila) =>
          h(
            'tr',
            {},
            fila.map((celda) => h('td', { text: celda })),
          ),
        ),
      ),
    ),
  );
}

function errorView(message) {
  return h(
    'main',
    { id: 'contenido', class: 'ps-legal__main ps-legal__main--error' },
    h('p', { class: 'ps-legal__error-code', text: 'Legal' }),
    h('h1', { class: 'ps-legal__h1', text: 'No encontramos este documento' }),
    h('p', { class: 'ps-legal__lead', text: message }),
    h(
      'div',
      { class: 'ps-legal__error-links' },
      h('a', { href: '/legal/terminos' }, 'Ir a Términos de uso'),
      h('a', { href: '/legal/privacidad' }, 'Ir a Aviso de privacidad'),
    ),
  );
}

function scrollToHash() {
  const id = window.location.hash.replace(/^#/, '');

  if (!id) {
    return;
  }

  const target = document.getElementById(id);

  if (!target) {
    return;
  }

  window.requestAnimationFrame(() => {
    target.scrollIntoView({ block: 'start' });
    target.setAttribute('tabindex', '-1');
    target.focus({ preventScroll: true });
  });
}

/**
 * Legal — Términos y Aviso de privacidad.
 * Se abre desde los enlaces de aceptación, en una pestaña nueva.
 */
export function createPage({ router, params } = {}) {
  const documentoSlug = params?.documento || 'terminos';
  const temaSlug = params?.tema || '';
  const subtemaSlug = params?.subtema || '';

  let search = null;
  let drawer = null;
  let resolveReady;
  const ready = new Promise((resolve) => {
    resolveReady = resolve;
  });

  const root = h(
    'div',
    { class: 'ps-legal' },
    h('a', { class: 'ps-skip-link', href: '#contenido' }, 'Saltar al contenido'),
    createLegalHeader({
      documentoSlug,
      onSearch: () => ready.then(() => search?.open()),
      onMenu: () => ready.then(() => drawer?.open()),
    }),
  );

  const body = h(
    'div',
    { class: 'ps-legal__body' },
    h(
      'main',
      { id: 'contenido', class: 'ps-legal__main' },
      h(
        'div',
        { class: 'ps-legal__loading' },
        createSpinner({ size: 'lg', label: 'Cargando documento' }),
        h('p', { text: 'Cargando documento…' }),
      ),
    ),
  );

  root.append(body);

  loadDocument(documentoSlug)
    .then((documento) => {
      if (!temaSlug) {
        const firstTema = documento.temas[0];

        if (firstTema) {
          router.navigate(legalDocumentPath(documento, firstTema), { replace: true });
        } else {
          body.replaceChildren(errorView('Este documento todavía no tiene contenido.'));
        }

        resolveReady();
        return;
      }

      const tema = findTema(documento, temaSlug);

      if (!tema) {
        body.replaceChildren(errorView('El tema que buscas no existe o cambió de nombre.'));
        resolveReady();
        return;
      }

      const subtema = findSubtema(tema, subtemaSlug);

      if (subtemaSlug && !subtema) {
        body.replaceChildren(errorView('El subtema que buscas no existe o cambió de nombre.'));
        resolveReady();
        return;
      }

      const sidebar = createLegalSidebar({
        documento,
        temaSlug: tema.slug,
        subtemaSlug: subtema?.slug || '',
      });

      const pages = flattenLegalPages(documento);
      const currentPath = subtema
        ? legalDocumentPath(documento, tema, subtema)
        : legalDocumentPath(documento, tema);
      const index = pages.findIndex((page) => page.path === currentPath);
      const pager = createLegalPager({
        prev: index > 0 ? pages[index - 1] : null,
        next: index >= 0 && index < pages.length - 1 ? pages[index + 1] : null,
        position: index + 1,
        total: pages.length,
        onNavigate: (path) => router.navigate(path),
      });

      const main = h(
        'main',
        { id: 'contenido', class: 'ps-legal__main' },
        article({ documento, tema, subtema }),
        h(
          'footer',
          { class: 'ps-legal__footer' },
          h('span', { text: '© 2026 PawSpace' }),
          h('a', { href: '/' }, 'Volver a PawSpace'),
        ),
        pager,
      );

      body.replaceChildren(sidebar, main);
      main.setAttribute('tabindex', '-1');
      main.focus({ preventScroll: true });

      search = createLegalSearchDialog({
        documento,
        onNavigate: (path) => router.navigate(path),
      });
      drawer = createLegalDrawer({
        documento,
        temaSlug: tema.slug,
        subtemaSlug: subtema?.slug || '',
      });
      root.append(search.element, drawer.element);
      resolveReady();

      document.title = `${subtema ? subtema.titulo : tema.titulo} · ${documento.documento.titulo} · PawSpace`;
      scrollToHash();
    })
    .catch((error) => {
      resolveReady();
      body.replaceChildren(
        errorView(
          error?.status === 404
            ? 'El documento que buscas no existe.'
            : 'No pudimos cargar el documento. Intenta de nuevo.',
        ),
      );
    });

  return root;
}
