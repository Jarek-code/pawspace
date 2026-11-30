import { createComposer } from '@/components/feed/composer.js';
import { createFeedTabs } from '@/components/feed/feed-tabs.js';
import { createPostCard } from '@/components/feed/post-card.js';
import { createStoryRow } from '@/components/feed/story-ring.js';
import { createButton } from '@/components/primitives/button.js';
import { createEmptyState } from '@/components/primitives/empty-state.js';
import { createSkeleton } from '@/components/primitives/skeleton.js';
import { showToast } from '@/components/primitives/toast.js';
import { openShareDialog } from '@/components/feed/share-dialog.js';
import { h } from '@/lib/dom.js';
import { toggleLike } from '@/services/feed.js';
import { getSession } from '@/lib/storage.js';
import { toggleFollow } from '@/services/profiles.js';

export function accountFromEmail(email) {
  const local = (email || '').split('@')[0] || 'cuenta';
  const derivado = local
    .split(/[._-]+/)
    .filter(Boolean)
    .map((part) => part.charAt(0).toUpperCase() + part.slice(1))
    .join(' ');

  // La foto y el handle de la persona viven en la sesión: se pidieron al
  // entrar («GET /usuarios/yo»). Sin sesión, se deriva el nombre del correo.
  const session = getSession();
  const mismoCorreo = !email || !session.email || session.email === email;
  const nombre = (mismoCorreo && session.nombre) || derivado;

  return {
    nombre: nombre || 'Tu cuenta',
    email,
    handle: (mismoCorreo && session.handle) || '',
    avatar: (mismoCorreo && session.avatar) || null,
  };
}

export function seguirMascota(pet) {
  return toggleFollow(pet?.handle);
}

export function avisarSeguimiento(error) {
  showToast(error?.message || 'No pudimos actualizar el seguimiento.', { variant: 'error' });
}

export function petHandle(pet) {
  if (!pet) {
    return '@mascota';
  }

  return pet.handle || `@${pet.usuario || 'mascota'}`;
}

export function normalizePet(pet) {
  return pet ? { ...pet, handle: petHandle(pet) } : null;
}

export function createFeedContent({
  pet,
  data,
  tab = 'para-ti',
  onTabChange = null,
  onOpenPost = null,
  onCompose = null,
  onExplore = null,
  onOpenStory = null,
  onCreateStory = null,
  onReposted = null,
  acciones = null,
} = {}) {
  if (!data.publicaciones.length) {
    // En «Siguiendo» lo más útil es pasar a recomendados; en recomendados, salir
    // a explorar.
    const enSiguiendo = tab !== 'recomendados';

    return createEmptyState({
      icon: 'paw-print',
      title: enSiguiendo ? 'Todavía no sigues a nadie' : 'No hay recomendaciones ahora',
      body: enSiguiendo
        ? 'En «Recomendados» tienes mascotas de toda la comunidad para descubrir.'
        : 'Vuelve en un rato o busca mascotas por su nombre.',
      action: createButton({
        label: enSiguiendo ? 'Ver recomendados' : 'Explorar mascotas',
        variant: 'primary',
        onClick: enSiguiendo ? () => onTabChange?.('recomendados') : onExplore,
      }).element,
    });
  }

  const feedTabs = createFeedTabs({ active: tab, onChange: onTabChange }).element;
  const composer = pet ? createComposer({ pet, onCompose }).element : null;

  // Si la mascota activa todavía no publicó una historia, la fila empieza con
  // «Tu historia» para poder crear la primera. Sin esto las historias sólo se
  // veían cuando ya había alguna.
  const historias = [...(data.historias || [])];

  if (pet && !historias.some((historia) => historia.estado === 'propia')) {
    historias.unshift({
      mascota: { nombre: pet.nombre, handle: pet.handle, avatar: pet.avatar || null },
      estado: 'nueva',
    });
  }

  const stories = createStoryRow({
    stories: historias,
    onOpen: onOpenStory,
    onCreate: onCreateStory,
  }).element;
  const posts = data.publicaciones.map(
    (post) =>
      createPostCard({
        post,
        onOpen: onOpenPost,
        onComment: onOpenPost ? () => onOpenPost(post) : null,
        onLike: () => {
          toggleLike(post.id).catch(() => {});
        },
        // Las acciones viven en un módulo aparte y las comparten el feed, el
        // perfil, la búsqueda y el detalle.
        esMia: acciones ? acciones.esMia(post) : false,
        onSave: acciones ? acciones.guardar : null,
        onShare: acciones ? acciones.compartir : () => openShareDialog({ post, pet, onReposted }),
        onCopyLink: acciones ? acciones.copiarEnlace : null,
        onEdit: acciones ? acciones.editar : null,
        onDelete: acciones ? acciones.eliminar : null,
        onReport: acciones ? acciones.reportar : null,
      }).element,
  );

  return h(
    'div',
    { class: 'ps-feed' },
    stories,
    h('div', { class: 'ps-feed-tabs' }, feedTabs),
    composer,
    ...posts,
  );
}

export function createFeedLoading() {
  const status = h('span', {
    class: 'ps-sr-only',
    role: 'status',
    text: 'Cargando publicaciones…',
  });

  return h(
    'div',
    { class: 'ps-feed' },
    status,
    h(
      'div',
      { class: 'ps-story-row' },
      createSkeleton({ width: '60px', height: '60px', radius: 'var(--ps-radius-full)' }),
      createSkeleton({ width: '60px', height: '60px', radius: 'var(--ps-radius-full)' }),
      createSkeleton({ width: '60px', height: '60px', radius: 'var(--ps-radius-full)' }),
    ),
    createPostSkeleton(),
    createPostSkeleton(),
  );
}

function createPostSkeleton() {
  return h(
    'article',
    { class: 'ps-post-card', attrs: { 'aria-hidden': 'true' } },
    h(
      'div',
      { class: 'ps-post-card__header' },
      createSkeleton({ width: '48px', height: '48px', radius: 'var(--ps-radius-full)' }),
      h(
        'div',
        { class: 'ps-post-card__author' },
        createSkeleton({ width: '40%', height: '14px' }),
        createSkeleton({ width: '60%', height: '12px' }),
      ),
    ),
    createSkeleton({ width: '90%', height: '16px', className: 'ps-post-skeleton__line' }),
    createSkeleton({ width: '70%', height: '16px', className: 'ps-post-skeleton__line' }),
    createSkeleton({
      width: '100%',
      height: '168px',
      radius: 'var(--ps-radius-md)',
      className: 'ps-post-skeleton__media',
    }),
  );
}
