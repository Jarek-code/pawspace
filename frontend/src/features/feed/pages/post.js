import { createCommentItem } from '@/components/feed/comment-item.js';
import { createPostCard } from '@/components/feed/post-card.js';
import { createRail } from '@/components/feed/rail.js';
import { openShareDialog } from '@/components/feed/share-dialog.js';
import { createAppShell } from '@/components/layout/app-shell.js';
import { createButton } from '@/components/primitives/button.js';
import { createEmptyState } from '@/components/primitives/empty-state.js';
import { createIcon } from '@/components/primitives/icon.js';
import { createSkeleton } from '@/components/primitives/skeleton.js';
import { h } from '@/lib/dom.js';
import { currentSession, logout } from '@/services/auth.js';
import { subirImagen } from '@/services/attachments.js';
import { addComment, deleteComment, loadFeed, loadPost, toggleLike } from '@/services/feed.js';
import { confirmarBorrado } from '@/components/primitives/confirm.js';
import { crearAccionesDePublicacion } from '@/features/feed/post-actions.js';
import { getCurrentPet, listPets } from '@/services/pets.js';
import {
  accountFromEmail,
  avisarSeguimiento,
  normalizePet,
  seguirMascota,
} from '@/features/feed/feed-view.js';

/**
 * D15 / M08 — Detalle de una publicación.
 * Publicación, comentarios y formulario para comentar. En móvil la cabecera
 * lleva volver y la barra de comentario queda fija abajo.
 */
export function createPage({ router, params } = {}) {
  const pet = normalizePet(getCurrentPet() || listPets(currentSession().email)[0] || null) || {
    nombre: 'tu mascota',
    handle: '@mascota',
  };

  const shell = createAppShell({
    activePath: '/inicio',
    title: 'Publicación',
    subtitle: 'Conversación',
    pet,
    account: accountFromEmail(currentSession().email),
    notificationCount: 0,
    backTo: '/inicio',
    hideBottomNav: true,
    onCompose: () => router.navigate('/publicar'),
    onSearch: (value) =>
      router.navigate(value ? `/buscar?q=${encodeURIComponent(value)}` : '/buscar'),
    onLogout: () => {
      logout();
      router.navigate('/', { replace: true });
    },
    rail: h('span', { class: 'ps-sr-only', text: 'Cargando sugerencias…' }),
    children: createLoading(),
  });

  const content = shell.querySelector('.ps-shell__content');
  const rail = shell.querySelector('.ps-rail');

  loadPost(params.id)
    .then((detail) => {
      content.replaceChildren(createDetail({ detail, pet, router }));

      loadFeed()
        .then((data) => {
          rail.replaceChildren(
            ...createRail({
              pet,
              ...data,
              onChangePet: () => router.navigate('/elegir-mascota'),
              onFollow: seguirMascota,
              onFollowError: avisarSeguimiento,
            }),
          );
        })
        .catch(() => {
          rail.replaceChildren();
        });
    })
    .catch(() => {
      rail.replaceChildren();
      content.replaceChildren(
        createEmptyState({
          icon: 'alert',
          title: 'Esta publicación no está disponible',
          body: 'Puede que se haya eliminado o que ya no tengas acceso a ella.',
          action: createButton({
            label: 'Volver al feed',
            variant: 'primary',
            onClick: () => router.navigate('/inicio'),
          }).element,
        }),
      );
    });

  return shell;
}

function createDetail({ detail, pet, router }) {
  const { publicacion, comentarios } = detail;

  const acciones = crearAccionesDePublicacion({
    pet,
    // Editar cambia el texto de la tarjeta: se vuelve a pedir el detalle para
    // que la pantalla muestre lo guardado y no una copia vieja.
    onUpdated: () => router.navigate(`/publicacion/${publicacion.id}`, { replace: true }),
    onRemoved: () => router.navigate('/inicio'),
  });

  const input = h('input', {
    class: 'ps-comment-form__input',
    type: 'text',
    placeholder: 'Escribe un comentario…',
    attrs: { 'aria-label': 'Escribe un comentario' },
  });

  const send = createButton({
    label: 'Enviar',
    variant: 'primary',
    type: 'submit',
    disabled: true,
  });

  const error = h('p', {
    class: 'ps-comment-form__error',
    attrs: { role: 'alert', hidden: true },
  });

  const count = h('span', {
    class: 'ps-comments__count',
    text: String(comentarios.length),
  });

  const list = h('ul', { class: 'ps-comments__list' });

  // Sólo los comentarios de la mascota activa llevan botón de borrar. El id
  // manda cuando las dos partes lo tienen; el handle sirve de respaldo para las
  // fichas guardadas en el navegador.
  function esMio(comment) {
    const autor = comment.mascota || {};
    const handleActivo = (pet.handle || '').trim().toLowerCase();
    const handleAutor = (autor.handle || '').trim().toLowerCase();

    if (pet.id && autor.id) {
      return Number(autor.id) === Number(pet.id);
    }

    return Boolean(handleActivo && handleAutor && handleActivo === handleAutor);
  }

  function borrarComentario(comment) {
    confirmarBorrado({
      title: '¿Eliminar tu comentario?',
      description: 'Desaparecerá de la publicación. No se puede deshacer.',
      confirmLabel: 'Eliminar comentario',
      successMessage: 'Comentario eliminado.',
      errorMessage: 'No pudimos eliminar el comentario.',
      onConfirm: async () => {
        await deleteComment(comment.id);

        const restantes = comentarios.filter((item) => item.id !== comment.id);
        comentarios.length = 0;
        comentarios.push(...restantes);
        renderComments(comentarios);
        count.textContent = String(comentarios.length);
        publicacion.comentarios = comentarios.length;
        postCard.comment.setCount(comentarios.length);
      },
    });
  }

  function renderComments(items) {
    list.replaceChildren(
      ...items.map((comment) =>
        createCommentItem({
          comment,
          onDelete: esMio(comment) ? borrarComentario : null,
        }),
      ),
    );

    if (!items.length) {
      list.append(
        h(
          'li',
          { class: 'ps-comments__empty' },
          'Todavía no hay comentarios. Sé la primera mascota en comentar.',
        ),
      );
    }
  }

  renderComments(comentarios);

  input.addEventListener('input', () => {
    send.setDisabled(input.value.trim().length === 0);
  });

  const postCard = createPostCard({
    post: publicacion,
    onComment: () => input.focus(),
    onLike: () => {
      toggleLike(publicacion.id).catch(() => {});
    },
    esMia: acciones.esMia(publicacion),
    onSave: acciones.guardar,
    onShare: acciones.compartir,
    onCopyLink: acciones.copiarEnlace,
    onEdit: acciones.editar,
    onDelete: acciones.eliminar,
    onReport: acciones.reportar,
  });

  // Adjuntar una imagen al comentario: se comprime y se sube como en el resto
  // de la aplicación; del archivo sólo se guarda la URL.
  const adjunto = { url: '', tipo: 'IMAGEN' };
  const file = h('input', {
    class: 'ps-comment-form__file',
    type: 'file',
    accept: 'image/png,image/jpeg,image/webp',
    attrs: { 'aria-label': 'Adjuntar una imagen al comentario' },
  });
  file.hidden = true;

  const vistaAdjunto = h('span', { class: 'ps-comment-form__attachment', hidden: true });

  const adjuntar = createButton({
    label: 'Adjuntar',
    variant: 'ghost',
    size: 'sm',
    iconLeft: createIcon('paperclip', { size: 18 }),
    onClick: () => file.click(),
  });

  file.addEventListener('change', async () => {
    const elegida = file.files?.[0];

    if (!elegida) {
      return;
    }

    adjuntar.setLoading(true);

    try {
      const subida = await subirImagen(elegida, { maxLado: 1440, maxBytes: 1024 * 1024 });
      adjunto.url = subida.url;
      vistaAdjunto.hidden = false;
      vistaAdjunto.replaceChildren(
        h('img', {
          class: 'ps-comment-form__attachment-image',
          src: subida.url,
          alt: `Vista previa de ${elegida.name}`,
          width: 48,
          height: 48,
        }),
        h(
          'span',
          { class: 'ps-comment-form__attachment-info' },
          h('span', { class: 'ps-comment-form__attachment-name', text: elegida.name }),
          h('span', {
            class: 'ps-comment-form__attachment-hint',
            text: 'Se enviará con el comentario',
          }),
        ),
        h(
          'button',
          {
            class: 'ps-comment-form__attachment-remove',
            type: 'button',
            attrs: { 'aria-label': `Quitar ${elegida.name}` },
            text: 'Quitar',
            onClick: () => {
              adjunto.url = '';
              vistaAdjunto.hidden = true;
              vistaAdjunto.replaceChildren();
              send.setDisabled(input.value.trim().length === 0);
            },
          },
        ),
      );
      send.setDisabled(false);
    } catch (problem) {
      error.hidden = false;
      error.textContent = problem?.message || 'No pudimos subir la imagen.';
    } finally {
      adjuntar.setLoading(false);
      file.value = '';
    }
  });

  const form = h(
    'form',
    { class: 'ps-comment-form' },
    adjuntar.element,
    input,
    send.element,
    vistaAdjunto,
    // El campo va en el formulario, oculto: un input suelto no abre el diálogo
    // del sistema en todos los navegadores.
    file,
  );

  form.addEventListener('submit', async (event) => {
    event.preventDefault();
    const texto = input.value.trim();

    if ((!texto && !adjunto.url) || send.element.disabled) {
      return;
    }

    error.hidden = true;
    error.textContent = '';
    send.setLoading(true);
    input.disabled = true;

    try {
      const result = await addComment(publicacion.id, {
        texto,
        mascota: { nombre: pet.nombre, handle: pet.handle },
        media: adjunto.url ? [{ url: adjunto.url, tipo: adjunto.tipo }] : [],
      });

      if (!comentarios.length) {
        list.replaceChildren();
      }

      comentarios.push(result.comentario);
      // Se repinta la lista entera: el comentario recién creado también lleva su
      // botón de borrar (antes se añadía sin él y sólo se podía borrar tras
      // recargar).
      renderComments(comentarios);
      count.textContent = String(result.comentarios);
      publicacion.comentarios = result.comentarios;
      postCard.comment.setCount(result.comentarios);
      input.value = '';
      // El adjunto ya viajó con el comentario: se limpia para que el siguiente
      // no lo repita.
      adjunto.url = '';
      vistaAdjunto.hidden = true;
      vistaAdjunto.replaceChildren();
      send.setDisabled(true);
      input.focus();
    } catch (requestError) {
      error.textContent =
        requestError?.message || 'No pudimos enviar tu comentario. Intenta de nuevo.';
      error.hidden = false;
    } finally {
      send.setLoading(false);
      input.disabled = false;
    }
  });

  const back = h(
    'button',
    {
      class: 'ps-post-detail__back',
      type: 'button',
      onClick: () => router.navigate('/inicio'),
    },
    createIcon('arrow-left', { size: 18 }),
    'Volver al feed',
  );

  return h(
    'div',
    { class: 'ps-post-detail' },
    back,
    postCard.element,
    h(
      'section',
      { class: 'ps-comments', attrs: { 'aria-label': 'Comentarios' } },
      h(
        'header',
        { class: 'ps-comments__header' },
        h('h2', { class: 'ps-comments__title', text: 'Comentarios' }),
        count,
      ),
      list,
      h('div', {}, form, error),
    ),
  );
}

function createLoading() {
  return h(
    'div',
    { class: 'ps-post-detail' },
    createSkeleton({ width: '120px', height: '16px' }),
    h(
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
      createSkeleton({
        width: '100%',
        height: '168px',
        radius: 'var(--ps-radius-md)',
        className: 'ps-post-skeleton__media',
      }),
    ),
    h(
      'section',
      { class: 'ps-comments', attrs: { 'aria-hidden': 'true' } },
      createSkeleton({ width: '35%', height: '18px' }),
      createSkeleton({ width: '100%', height: '64px', className: 'ps-post-skeleton__line' }),
      createSkeleton({ width: '100%', height: '64px', className: 'ps-post-skeleton__line' }),
    ),
  );
}
