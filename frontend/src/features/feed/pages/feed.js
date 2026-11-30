import { createAppShell } from '@/components/layout/app-shell.js';
import { createRail } from '@/components/feed/rail.js';
import { createButton } from '@/components/primitives/button.js';
import { createEmptyState } from '@/components/primitives/empty-state.js';
import { showToast } from '@/components/primitives/toast.js';
import { h } from '@/lib/dom.js';
import { currentSession, logout } from '@/services/auth.js';
import { loadFeed } from '@/services/feed.js';
import { getCurrentPet, listPets } from '@/services/pets.js';
import {
  accountFromEmail,
  avisarSeguimiento,
  createFeedContent,
  createFeedLoading,
  normalizePet,
  seguirMascota,
} from '@/features/feed/feed-view.js';
import { crearAccionesDePublicacion } from '@/features/feed/post-actions.js';

/**
 * D13 / M06 — Feed principal.
 *
 * Lee el feed, las historias, las sugerencias y las tendencias contra mocks.
 * Tres estados: cargando (skeletons), vacío (D13b) y default. El compositor
 * abre D14/M07 y cada publicación abre D15/M08.
 */
export function createPage({ router } = {}) {
  const pet = normalizePet(getCurrentPet() || listPets(currentSession().email)[0] || null);
  const account = accountFromEmail(currentSession().email);

  const shell = createAppShell({
    activePath: '/inicio',
    title: 'Inicio',
    subtitle: 'Lo último de tus mascotas',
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
    children: createFeedLoading(),
  });

  const content = shell.querySelector('.ps-shell__content');
  const rail = shell.querySelector('.ps-rail');

  // Las dos pestañas las ordena el motor de recomendación; cambia el universo:
  // «Siguiendo», las mascotas que ya conoces; «Recomendados», todas.
  let tab = 'siguiendo';

  function cargar() {
    return loadFeed({ orden: 'relevancia', alcance: tab === 'recomendados' ? 'todas' : 'conocidas' });
  }

  cargar()
    .then((data) => {
      let acciones = null;

      const renderFeed = (feedData) => {
        acciones = crearAccionesDePublicacion({
          pet,
          onReposted: () => {
            cargar()
              .then(renderFeed)
              .catch(() => {});
          },
          onRemoved: (post) => {
            feedData.publicaciones = feedData.publicaciones.filter(
              (publicacion) => publicacion.id !== post.id,
            );
            renderFeed(feedData);
          },
        });

        rail.replaceChildren(
          ...createRail({
            pet,
            ...feedData,
            onChangePet: () => router.navigate('/elegir-mascota'),
            onFollow: seguirMascota,
            onFollowError: avisarSeguimiento,
          }),
        );
        content.replaceChildren(
          createFeedContent({
            pet,
            data: feedData,
            tab,
            onTabChange: (value) => {
              tab = value;
              cargar()
                .then(renderFeed)
                .catch(() => {});
            },
            onCompose: () => router.navigate('/publicar'),
            onExplore: () => router.navigate('/explorar'),
            onOpenPost: (post) => router.navigate(`/publicacion/${post.id}`),
            onOpenStory: (story) =>
              router.navigate(
                `/historias/${story.mascota.handle.replace(/^@/, '')}?desde=${encodeURIComponent('/inicio')}`,
              ),
            onCreateStory: () => router.navigate('/historias/nueva'),
            onReposted: () => {
              cargar()
                .then(renderFeed)
                .catch(() => {});
            },
            acciones,
          }),
        );
      };

      renderFeed(data);
    })
    .catch((error) => {
      rail.replaceChildren();

      // Sin mascota activa la API responde 403: el feed no está roto, falta
      // elegir con qué mascota entrar. Llevarla a elegir es más útil que un
      // «revisa tu conexión».
      if (error?.status === 403) {
        showToast('Elige una mascota para ver tu feed.');
        router.navigate('/elegir-mascota', { replace: true });
        return;
      }

      content.replaceChildren(
        createEmptyState({
          icon: 'alert',
          title: 'No pudimos cargar el feed',
          body: 'Revisa tu conexión e intenta de nuevo.',
          action: createButton({
            label: 'Reintentar',
            variant: 'secondary',
            onClick: () => router.navigate('/inicio'),
          }).element,
        }),
      );
    });

  return shell;
}
