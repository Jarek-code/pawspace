import { createAppShell } from '@/components/layout/app-shell.js';
import { createEmptyState } from '@/components/primitives/empty-state.js';
import { createButton } from '@/components/primitives/button.js';
import { showToast } from '@/components/primitives/toast.js';
import { createPostGrid } from '@/components/profile/post-grid.js';
import { abrirListaDePersonas } from '@/components/profile/people-dialog.js';
import { createProfileHeader } from '@/components/profile/profile-header.js';
import { createProfileRail } from '@/components/profile/profile-rail.js';
import { createProfileTabs } from '@/components/profile/profile-tabs.js';
import { createStoryCard } from '@/components/stories/story-card.js';
import { h } from '@/lib/dom.js';
import { currentSession, isAdmin, logout } from '@/services/auth.js';
import { getCurrentPet, listPets } from '@/services/pets.js';
import { loadOwnProfile } from '@/services/profiles.js';
import { loadStoryArchive } from '@/services/stories.js';
import { accountFromEmail } from '@/features/feed/feed-view.js';
import { createProfileLoading } from '@/features/profile/profile-view.js';
import { shareProfile } from '@/features/profile/share.js';
import {
  openInviteTutor,
  openLeaveTutor,
  openRemoveTutor,
} from '@/features/profile/tutor-dialogs.js';

/**
 * D16 / M09 — Perfil propio.
 * Cabecera, pestañas y rejilla contra mocks. La rejilla abre D15/M08.
 */
export function createPage({ router } = {}) {
  const stored = getCurrentPet() || listPets(currentSession().email)[0] || null;
  const pet = stored ? { ...stored, handle: `@${stored.usuario}` } : null;
  const account = accountFromEmail(currentSession().email);
  const readOnly = isAdmin();

  const shell = createAppShell({
    activePath: '/perfil',
    layout: 'wide',
    container: true,
    title: 'Mi perfil',
    subtitle: 'Así te ve la comunidad',
    pet,
    account,
    notificationCount: 0,
    onCompose: () => router.navigate('/publicar'),
    onSearch: (query) => goSearch(router, query),
    onLogout: () => {
      logout();
      router.navigate('/', { replace: true });
    },
    rail: h('span', { class: 'ps-sr-only', text: 'Cargando perfil…' }),
    children: createProfileLoading(),
  });

  const content = shell.querySelector('.ps-shell__content');
  const rail = shell.querySelector('.ps-rail');

  loadOwnProfile()
    .then((profile) => {
      render(profile);
    })
    .catch(() => {
      rail.replaceChildren();
      content.replaceChildren(
        createEmptyState({
          icon: 'alert',
          title: 'No pudimos cargar tu perfil',
          body: 'Revisa tu conexión e intenta de nuevo.',
          action: createButton({
            label: 'Reintentar',
            variant: 'secondary',
            onClick: () => router.navigate('/perfil', { replace: true }),
          }).element,
        }),
      );
    });

  function render(profile) {
    const header = createProfileHeader({
      onOpenPeople: (sentido, perfil) =>
        abrirListaDePersonas({ sentido, profile: perfil, router }),
      profile,
      variant: 'own',
      readOnly,
      onEdit: () => router.navigate('/perfil/editar'),
      onShare: async () => {
        const result = await shareProfile(profile);

        if (result === 'copied') {
          showToast('Enlace del perfil copiado.');
        } else if (result === 'shared') {
          showToast('Perfil compartido.');
        } else if (result === 'failed') {
          showToast('No pudimos copiar el enlace.', { variant: 'error' });
        }
      },
    });

    const gridHost = h('div', {
      class: 'ps-profile__panel',
      attrs: { role: 'tabpanel', 'aria-live': 'polite' },
    });

    const tabs = createProfileTabs({
      own: !readOnly,
      active: 'publicaciones',
      onChange: (value) => showTab(value, profile, gridHost, router, readOnly),
    });

    showTab('publicaciones', profile, gridHost, router, readOnly);

    content.replaceChildren(
      h(
        'div',
        { class: 'ps-profile' },
        header,
        h(
          'section',
          { class: 'ps-profile__feed', attrs: { 'aria-label': 'Contenido del perfil' } },
          tabs.element,
          gridHost,
        ),
      ),
    );

    const pet = { id: profile.id, nombre: profile.nombre };
    const reload = () => loadOwnProfile().then(render);

    rail.replaceChildren(
      ...createProfileRail({
        profile,
        own: !readOnly,
        currentEmail: currentSession().email,
        suggestions: readOnly ? [] : profile.sugerencias || [],
        onChangePet: () => router.navigate('/elegir-mascota'),
        onEdit: () => router.navigate('/perfil/editar'),
        onOpenProfile: (item) => router.navigate(`/mascota/${item.handle.replace(/^@/, '')}`),
        onInviteTutor: readOnly ? null : () => openInviteTutor({ pet, onDone: reload }),
        onRemoveTutor: readOnly ? null : (tutor) => openRemoveTutor({ pet, tutor, onDone: reload }),
        onLeaveTutor: readOnly ? null : () => openLeaveTutor({ pet, onDone: reload }),
      }),
    );
  }

  return shell;
}

function showTab(tab, profile, host, router, readOnly = false) {
  host.dataset.tab = tab;
  host.replaceChildren();

  if (tab === 'publicaciones' || tab === 'fotos') {
    const posts =
      tab === 'fotos' ? profile.publicaciones.filter((post) => post.media) : profile.publicaciones;

    if (!posts.length) {
      host.append(
        createEmptyState({
          icon: 'image',
          title: tab === 'fotos' ? 'Aún no hay fotos' : 'Tu primera publicación te espera',
          body:
            tab === 'fotos'
              ? 'Cuando publiques una foto, aparecerá aquí.'
              : 'Comparte un momento de tu mascota con la comunidad.',
          action: readOnly
            ? null
            : createButton({
                label: 'Crear publicación',
                variant: 'primary',
                onClick: () => router.navigate('/publicar'),
              }).element,
        }),
      );
      return;
    }

    host.append(
      createPostGrid({
        posts,
        onOpen: (post) => router.navigate(`/publicacion/${post.id}`),
      }),
    );
    return;
  }

  if (tab === 'historias') {
    const loading = createEmptyState({
      icon: 'clock',
      title: 'Cargando tus historias',
      body: 'Estamos reuniendo lo que compartiste.',
    });
    host.append(loading);

    loadStoryArchive()
      .then((data) => {
        if (host.dataset.tab !== 'historias') {
          return;
        }

        const all = [...data.activas, ...data.archivadas];

        if (!all.length) {
          host.replaceChildren(
            createEmptyState({
              icon: 'image',
              title: 'Tus historias',
              body: 'Crea una historia o revisa las que ya compartiste.',
              action: h(
                'div',
                { class: 'ps-empty-state__actions' },
                createButton({
                  label: 'Ver historias',
                  variant: 'secondary',
                  onClick: () => router.navigate('/historias'),
                }).element,
                readOnly
                  ? null
                  : createButton({
                      label: 'Crear historia',
                      variant: 'primary',
                      onClick: () => router.navigate('/historias/nueva'),
                    }).element,
              ),
            }),
          );
          return;
        }

        const handle = profile.handle.replace(/^@/, '');
        host.replaceChildren(
          h('h2', {
            class: 'ps-profile__stories-title',
            text: readOnly ? 'Historias' : 'Tus historias',
          }),
          h(
            'div',
            { class: 'ps-story-grid' },
            all.map((story) =>
              createStoryCard({
                story,
                onOpen: data.activas.includes(story)
                  ? () => router.navigate(`/historias/${handle}?desde=/perfil`)
                  : null,
              }),
            ),
          ),
          readOnly
            ? null
            : h(
                'div',
                { class: 'ps-profile__stories-actions' },
                createButton({
                  label: 'Gestionar historias',
                  variant: 'secondary',
                  onClick: () => router.navigate('/historias'),
                }).element,
              ),
        );
      })
      .catch(() => {
        if (host.dataset.tab !== 'historias') {
          return;
        }

        host.replaceChildren(
          createEmptyState({
            icon: 'alert',
            title: 'No pudimos cargar tus historias',
            body: 'Revisa tu conexión e intenta de nuevo.',
          }),
        );
      });
    return;
  }

  host.append(
    createEmptyState({
      icon: 'bookmark',
      title: 'Aún no guardas publicaciones',
      body: 'Cuando guardes algo, lo encontrarás aquí.',
    }),
  );
}

function goSearch(router, query) {
  const clean = String(query || '').trim();
  router.navigate(clean ? `/buscar?q=${encodeURIComponent(clean)}` : '/buscar');
}
