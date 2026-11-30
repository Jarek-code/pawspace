import { createAppShell } from '@/components/layout/app-shell.js';
import { createPostCard } from '@/components/feed/post-card.js';
import { createRail } from '@/components/feed/rail.js';
import { createButton } from '@/components/primitives/button.js';
import { createEmptyState } from '@/components/primitives/empty-state.js';
import { createSkeleton } from '@/components/primitives/skeleton.js';
import { formatCountNoun } from '@/lib/format.js';
import { h } from '@/lib/dom.js';
import { currentSession, logout } from '@/services/auth.js';
import { loadFeed, loadSaved, toggleLike } from '@/services/feed.js';
import { getCurrentPet, listPets } from '@/services/pets.js';
import {
  accountFromEmail,
  avisarSeguimiento,
  normalizePet,
  seguirMascota,
} from '@/features/feed/feed-view.js';
import { crearAccionesDePublicacion } from '@/features/feed/post-actions.js';

/**
 * D13b / M07 — Guardados.
 *
 * Las publicaciones que la cuenta guardó con el marcador de la tarjeta. El
 * guardado vive en `PUBLICACION_GUARDADA`, así que la lista es la misma con
 * cualquier mascota activa.
 */
export function createPage({ router } = {}) {
  const pet = normalizePet(getCurrentPet() || listPets(currentSession().email)[0] || null);
  const account = accountFromEmail(currentSession().email);

  const shell = createAppShell({
    activePath: '/guardados',
    title: 'Guardados',
    subtitle: 'Lo que guardaste para volver a verlo',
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
    rail: h('span', { class: 'ps-sr-only', text: 'Cargando sugerencias…' }),
    children: guardadosLoading(),
  });

  const content = shell.querySelector('.ps-shell__content');
  const rail = shell.querySelector('.ps-rail');

  function pintar(publicaciones) {
    const acciones = crearAccionesDePublicacion({
      pet,
      onRemoved: (post) => {
        pintar(publicaciones.filter((item) => item.id !== post.id));
      },
    });

    if (!publicaciones.length) {
      content.replaceChildren(
        createEmptyState({
          icon: 'bookmark',
          title: 'Todavía no guardas nada',
          body: 'Toca el marcador de una publicación para encontrarla aquí.',
          action: createButton({
            label: 'Ver el feed',
            variant: 'primary',
            onClick: () => router.navigate('/inicio'),
          }).element,
        }),
      );
      return;
    }

    content.replaceChildren(
      h(
        'div',
        { class: 'ps-feed' },
        h('p', {
          class: 'ps-saved__count',
          text: formatCountNoun(publicaciones.length, 'publicación', 'publicaciones'),
        }),
        ...publicaciones.map(
          (post) =>
            createPostCard({
              post,
              onOpen: () => router.navigate(`/publicacion/${post.id}`),
              onLike: () => toggleLike(post.id).catch(() => {}),
              esMia: acciones.esMia(post),
              // Quitar el guardado desde aquí recarga la lista: la tarjeta ya no
              // pinta `guardado` a mano, así que se vuelve a pedir.
              onSave: async (item) => {
                const guardado = await acciones.guardar(item);

                if (!guardado) {
                  pintar(publicaciones.filter((otro) => otro.id !== item.id));
                }

                return guardado;
              },
              onShare: acciones.compartir,
              onCopyLink: acciones.copiarEnlace,
              onEdit: acciones.editar,
              onDelete: acciones.eliminar,
              onReport: acciones.reportar,
            }).element,
        ),
      ),
    );
  }

  Promise.all([loadSaved(), loadFeed().catch(() => null)])
    .then(([guardados, feed]) => {
      if (feed) {
        rail.replaceChildren(
          ...createRail({
            pet,
            ...feed,
            onChangePet: () => router.navigate('/elegir-mascota'),
            onFollow: seguirMascota,
            onFollowError: avisarSeguimiento,
          }),
        );
      }

      pintar(guardados.publicaciones || []);
    })
    .catch((error) => {
      rail.replaceChildren();

      content.replaceChildren(
        createEmptyState({
          icon: 'alert',
          title: 'No pudimos cargar tus guardados',
          body: error?.message || 'Revisa tu conexión e intenta de nuevo.',
          action: createButton({
            label: 'Reintentar',
            variant: 'secondary',
            onClick: () => router.navigate('/guardados', { replace: true }),
          }).element,
        }),
      );
    });

  return shell;
}

function guardadosLoading() {
  const status = h('span', {
    class: 'ps-sr-only',
    role: 'status',
    text: 'Cargando guardados…',
  });

  return h(
    'div',
    { class: 'ps-feed' },
    status,
    ...Array.from({ length: 2 }, () =>
      h(
        'div',
        { class: 'ps-post-card ps-post-card--skeleton' },
        createSkeleton({ width: '48px', height: '48px', radius: 'var(--ps-radius-full)' }),
        createSkeleton({ width: '70%', height: '16px' }),
        createSkeleton({ width: '100%', height: '120px' }),
      ),
    ),
  );
}
