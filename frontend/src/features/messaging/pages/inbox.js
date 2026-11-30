import { createAppShell, cargarAvisos } from '@/components/layout/app-shell.js';
import { createButton } from '@/components/primitives/button.js';
import { createEmptyState } from '@/components/primitives/empty-state.js';
import { createIcon } from '@/components/primitives/icon.js';
import { createModal } from '@/components/primitives/modal.js';
import { createSkeleton } from '@/components/primitives/skeleton.js';
import { showToast } from '@/components/primitives/toast.js';
import {
  createConversationList,
  createSegmentNav,
} from '@/components/messaging/conversation-list.js';
import {
  createActivePetCard,
  createConversationPreview,
  createPetSuggestions,
  createRequestsRailCard,
} from '@/components/messaging/messaging-rail.js';
import { h } from '@/lib/dom.js';
import { currentSession, logout } from '@/services/auth.js';
import { getCurrentPet, listPets } from '@/services/pets.js';
import {
  acceptRequest,
  ignoreRequest,
  loadInbox,
  onMensajeNuevo,
} from '@/services/messages.js';
import { normalizePet, accountFromEmail } from '@/features/feed/feed-view.js';

/**
 * D26 / M19 — Bandeja de mensajes.
 * Búsqueda, pestañas Todos / No leídos / Solicitudes, aceptar o ignorar
 * solicitudes y conversación seleccionada en el riel.
 */
export function createPage({ router, query } = {}) {
  const pet = normalizePet(getCurrentPet() || listPets(currentSession().email)[0] || null);
  const account = accountFromEmail(currentSession().email);

  let data = null;
  let mode = 'todos';
  let search = '';
  let selected = String(query?.get('conversacion') || '').replace(/^@/, '');

  const shell = createAppShell({
    activePath: '/mensajes',
    layout: 'wide',
    title: 'Mensajes',
    subtitle: 'Cargando conversaciones…',
    pet,
    account,
    notificationCount: 0,
    onCompose: () => router.navigate('/publicar'),
    onSearch: (value) =>
      router.navigate(value ? `/buscar?q=${encodeURIComponent(value)}` : '/buscar'),
    onLogout: () => {
      logout();
      router.navigate('/', { replace: true });
    },
    rail: h('span', { class: 'ps-sr-only', text: 'Cargando conversaciones…' }),
    children: inboxLoading(),
  });

  const content = shell.querySelector('.ps-shell__content');
  const rail = shell.querySelector('.ps-rail');
  const subtitle = shell.querySelector('.ps-topbar__subtitle');

  function cargar() {
    return loadInbox().then((payload) => {
      data = payload;
      cargarAvisos(shell);
      render();
    });
  }

  // Sin recargar: cuando entra un mensaje se vuelve a leer la bandeja.
  onMensajeNuevo(() => {
    if (!document.contains(shell)) {
      return;
    }

    cargar().catch(() => {});
  });

  cargar()
    .catch(() => {
      rail.replaceChildren();
      content.replaceChildren(
        createEmptyState({
          icon: 'alert',
          title: 'No pudimos cargar los mensajes',
          body: 'Revisa tu conexión e intenta de nuevo.',
          action: createButton({
            label: 'Reintentar',
            variant: 'secondary',
            onClick: () => router.navigate('/mensajes', { replace: true }),
          }).element,
        }),
      );
    });

  function render() {
    const { totales } = data;

    subtitle.textContent = totales.conversaciones
      ? `${totales.conversaciones} ${totales.conversaciones === 1 ? 'conversación' : 'conversaciones'} · ${totales.sinLeer} sin leer`
      : 'Sin conversaciones';

    rail.replaceChildren(...createRail());

    const activeConversation =
      data.conversaciones.find(
        (conversation) =>
          conversation.mascota.handle.toLowerCase() === `@${selected.toLowerCase()}`,
      ) || data.conversaciones[0];

    const searchInput = h('input', {
      class: 'ps-inbox__search-input',
      type: 'search',
      placeholder: 'Buscar conversaciones',
      value: search,
      attrs: { 'aria-label': 'Buscar conversaciones' },
      onInput: () => {
        search = searchInput.value;
        paintList();
      },
    });

    const listHost = h('div', { class: 'ps-inbox__list' });
    const tabs = buildTabs();

    const mobileHead = h(
      'header',
      { class: 'ps-messaging-head ps-messaging-head--mobile' },
      h(
        'div',
        { class: 'ps-messaging-head__info' },
        h('h2', { class: 'ps-messaging-head__title', text: 'Mensajes' }),
        h('p', {
          class: 'ps-messaging-head__subtitle',
          text: subtitle.textContent,
        }),
      ),
    );

    content.replaceChildren(
      h(
        'div',
        { class: 'ps-inbox' },
        mobileHead,
        createSegmentNav({ active: 'mensajes' }),
        h(
          'div',
          { class: 'ps-inbox__heading' },
          h('h2', { class: 'ps-inbox__title', text: 'Bandeja de entrada' }),
          createButton({
            label: 'Nuevo mensaje',
            onClick: openNewMessage,
          }).element,
        ),
        h(
          'div',
          { class: 'ps-inbox__search' },
          h(
            'span',
            { class: 'ps-inbox__search-icon', 'aria-hidden': 'true' },
            createIcon('search', { size: 20 }),
          ),
          searchInput,
        ),
        tabs.element,
        listHost,
      ),
    );

    function buildTabs() {
      const items = [
        { value: 'todos', label: 'Todos' },
        { value: 'noLeidos', label: 'No leídos' },
        { value: 'solicitudes', label: 'Solicitudes', count: data.solicitudes.length },
      ];

      return {
        element: h(
          'div',
          {
            class: 'ps-inbox-tabs',
            role: 'tablist',
            attrs: { 'aria-label': 'Filtrar conversaciones' },
          },
          items.map((item) => {
            const button = h(
              'button',
              {
                class: `ps-inbox-tabs__tab${mode === item.value ? ' is-active' : ''}`,
                type: 'button',
                role: 'tab',
                attrs: { 'aria-selected': String(mode === item.value) },
                onClick: () => {
                  mode = item.value;
                  syncTabs();
                  paintList();
                },
              },
              h('span', { text: item.label }),
              item.count
                ? h('span', {
                    class: 'ps-inbox-tabs__count',
                    attrs: { 'aria-label': `${item.count} solicitudes` },
                    text: String(item.count),
                  })
                : null,
            );

            button.dataset.value = item.value;
            return button;
          }),
        ),
        sync() {
          syncTabs();
        },
      };

      function syncTabs() {
        for (const button of tabs.element.querySelectorAll('[role="tab"]')) {
          const active = button.dataset.value === mode;
          button.classList.toggle('is-active', active);
          button.setAttribute('aria-selected', String(active));
        }
      }
    }

    function paintList() {
      const term = search.trim().toLowerCase();
      const conversationList = data.conversaciones.filter((conversation) => {
        if (mode === 'noLeidos' && Number(conversation.noLeidos || 0) === 0) {
          return false;
        }

        if (!term) {
          return true;
        }

        return [
          conversation.mascota.nombre,
          conversation.mascota.handle,
          conversation.ultimoMensaje,
        ]
          .join(' ')
          .toLowerCase()
          .includes(term);
      });

      listHost.replaceChildren(
        createConversationList({
          conversations: conversationList,
          solicitudes: data.solicitudes.filter((solicitud) => {
            if (!term) {
              return true;
            }

            return [solicitud.mascota.nombre, solicitud.mascota.handle]
              .join(' ')
              .toLowerCase()
              .includes(term);
          }),
          mode,
          searching: Boolean(term),
          activeHandle: activeConversation?.mascota.handle || '',
          emptyAction: createButton({
            label: 'Explorar mascotas',
            onClick: () => router.navigate('/explorar'),
          }).element,
          onOpen: openConversation,
          onAccept: handleAccept,
          onIgnore: handleIgnore,
        }),
      );
    }

    paintList();

    function openNewMessage() {
      const modal = createModal({
        title: 'Nuevo mensaje',
        description: 'Elige una mascota para empezar una conversación.',
        onClose: () => modal.element.remove(),
      });

      // Dos listas: a quien ya sigues y a quien se te sugiere. Con el buscador
      // se filtra por nombre o handle, así se encuentra a cualquiera que sigas.
      const buscador = h('input', {
        class: 'ps-inbox__search-input',
        type: 'search',
        placeholder: 'Buscar por nombre o @handle',
        attrs: { 'aria-label': 'Buscar una mascota para escribirle' },
      });

      const listado = h('div', { class: 'ps-new-message-host' });
      const seguidos = data.seguidos || [];
      const sugeridas = data.sugerencias || [];

      function fila(persona) {
        return h(
          'li',
          { class: 'ps-new-message-list__row' },
          h(
            'span',
            { class: 'ps-new-message-list__info' },
            h('span', { class: 'ps-new-message-list__name', text: persona.nombre }),
            h('span', { class: 'ps-new-message-list__handle', text: persona.handle }),
          ),
          createButton({
            label: 'Mensaje',
            size: 'sm',
            variant: 'secondary',
            onClick: () => {
              modal.close();
              openConversation(persona);
            },
          }).element,
        );
      }

      function pintar() {
        const termino = buscador.value.trim().toLowerCase().replace(/^@/, '');
        const coincide = (persona) =>
          !termino ||
          `${persona.nombre || ''} ${persona.handle || ''}`.toLowerCase().includes(termino);

        const misSeguidos = seguidos.filter(coincide);
        const misSugerencias = sugeridas.filter(coincide);
        const bloques = [];

        if (misSeguidos.length) {
          bloques.push(
            h('p', { class: 'ps-new-message-list__title', text: 'A quien sigues' }),
            h('ul', { class: 'ps-new-message-list' }, misSeguidos.map(fila)),
          );
        }

        if (misSugerencias.length) {
          bloques.push(
            h('p', { class: 'ps-new-message-list__title', text: 'Sugerencias' }),
            h('ul', { class: 'ps-new-message-list' }, misSugerencias.map(fila)),
          );
        }

        if (!bloques.length) {
          bloques.push(
            h('p', {
              class: 'ps-chat-empty',
              text: termino
                ? 'No encontramos esa mascota entre tus seguidas ni en las sugerencias.'
                : 'Todavía no hay mascotas para escribirles.',
            }),
          );
        }

        listado.replaceChildren(...bloques);
      }

      buscador.addEventListener('input', pintar);
      pintar();

      modal.body.append(buscador, listado);

      shell.append(modal.element);
      modal.open();
    }

    function openConversation(person) {
      const handle = String(person.mascota?.handle || person.handle || '').replace(/^@/, '');
      router.navigate(`/mensajes/${encodeURIComponent(handle)}`);
    }

    function handleAccept(solicitud) {
      return acceptRequest(solicitud.mascota.handle)
        .then(() => {
          showToast(`Conversación con ${solicitud.mascota.nombre} creada.`);
          router.navigate(`/mensajes/${solicitud.mascota.handle.replace(/^@/, '')}`);
        })
        .catch((error) => {
          showToast(error?.message || 'No pudimos aceptar la solicitud.', { variant: 'error' });
          throw error;
        });
    }

    function handleIgnore(solicitud) {
      return ignoreRequest(solicitud.mascota.handle)
        .then(() => {
          data.solicitudes = data.solicitudes.filter(
            (item) => item.mascota.handle !== solicitud.mascota.handle,
          );
          data.totales.solicitudes = data.solicitudes.length;
          showToast(`Solicitud de ${solicitud.mascota.nombre} ignorada.`);
          render();
        })
        .catch((error) => {
          showToast(error?.message || 'No pudimos ignorar la solicitud.', { variant: 'error' });
          throw error;
        });
    }
  }

  function createRail() {
    const selectedConversation =
      data.conversaciones.find(
        (conversation) =>
          conversation.mascota.handle.toLowerCase() === `@${selected.toLowerCase()}`,
      ) || data.conversaciones[0];

    return [
      createActivePetCard(pet, () => router.navigate('/elegir-mascota')),
      createConversationPreview({
        conversation: selectedConversation,
        onOpen: (conversation) => openFromRail(conversation),
      }),
      createRequestsRailCard({
        solicitudes: data.solicitudes,
        onAccept: handleAcceptFromRail,
        onIgnore: handleIgnoreFromRail,
      }),
      createPetSuggestions({
        title: 'Sugerencias',
        sugerencias: data.sugerencias || [],
        actionLabel: 'Mensaje',
        onAction: (suggestion) =>
          router.navigate(`/mensajes/${suggestion.handle.replace(/^@/, '')}`),
      }),
    ].filter(Boolean);
  }

  function openFromRail(conversation) {
    router.navigate(`/mensajes/${conversation.mascota.handle.replace(/^@/, '')}`);
  }

  function handleAcceptFromRail(solicitud) {
    return acceptRequest(solicitud.mascota.handle)
      .then(() => {
        showToast(`Conversación con ${solicitud.mascota.nombre} creada.`);
        router.navigate(`/mensajes/${solicitud.mascota.handle.replace(/^@/, '')}`);
      })
      .catch((error) => {
        showToast(error?.message || 'No pudimos aceptar la solicitud.', { variant: 'error' });
        throw error;
      });
  }

  function handleIgnoreFromRail(solicitud) {
    return ignoreRequest(solicitud.mascota.handle)
      .then(() => {
        data.solicitudes = data.solicitudes.filter(
          (item) => item.mascota.handle !== solicitud.mascota.handle,
        );
        data.totales.solicitudes = data.solicitudes.length;
        showToast(`Solicitud de ${solicitud.mascota.nombre} ignorada.`);
        render();
      })
      .catch((error) => {
        showToast(error?.message || 'No pudimos ignorar la solicitud.', { variant: 'error' });
        throw error;
      });
  }

  return shell;
}

function inboxLoading() {
  return h(
    'div',
    { class: 'ps-inbox', attrs: { 'aria-busy': 'true' } },
    createSkeleton({ width: '200px', height: '32px' }),
    createSkeleton({ height: '48px', radius: 'var(--ps-radius-md)' }),
    h(
      'div',
      { class: 'ps-conversation-list' },
      ...Array.from({ length: 5 }, () =>
        h(
          'div',
          { class: 'ps-conversation' },
          createSkeleton({ width: '48px', height: '48px', radius: 'var(--ps-radius-full)' }),
          createSkeleton({ width: '60%', height: '18px' }),
        ),
      ),
    ),
  );
}
