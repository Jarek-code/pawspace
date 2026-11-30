import { h } from '@/lib/dom.js';
import { createAvatar } from '@/components/primitives/avatar.js';
import { createIcon } from '@/components/primitives/icon.js';
import { createMenu } from '@/components/primitives/menu.js';

/**
 * CMP-48 — PostCard.
 * Cabecera (avatar, nombre, handle, tiempo, menú), cuerpo, media opcional y
 * acciones. El cuerpo y la media abren el detalle; las acciones no propagan.
 */
export function createPostCard({
  post,
  onOpen = null,
  onLike = null,
  onComment = null,
  onShare = null,
  onSave = null,
  onEdit = null,
  onDelete = null,
  onReport = null,
  onCopyLink = null,
  esMia = false,
  onMenu = null,
} = {}) {
  // La foto y el nombre llevan al perfil del autor. El resto de la tarjeta
  // sigue abriendo la publicación.
  const perfil = `/mascota/${String(post.mascota.handle || '').replace(/^@/, '')}`;

  const header = h(
    'header',
    { class: 'ps-post-card__header' },
    h(
      'a',
      {
        class: 'ps-post-card__author-link',
        href: perfil,
        attrs: { 'aria-label': `Ver el perfil de ${post.mascota.nombre}` },
      },
      createAvatar({ name: post.mascota.nombre, src: post.mascota.avatar, size: 'md' }),
      h(
        'span',
        { class: 'ps-post-card__author' },
        h('span', { class: 'ps-post-card__name', text: post.mascota.nombre }),
        h('span', { class: 'ps-post-card__meta' }, `${post.mascota.handle} · ${post.tiempo}`),
      ),
    ),
  );

  // Menú de la publicación: guardar, compartir y copiar siempre; editar,
  // eliminar y reportar según quién mira. Antes el botón abría directamente el
  // diálogo de compartir, así que la etiqueta mentía.
  const menu = createMenu({
    label: `Más opciones de la publicación de ${post.mascota.nombre}`,
    items: [
      {
        label: post.guardado ? 'Quitar de guardados' : 'Guardar publicación',
        icon: 'bookmark',
        hidden: !onSave,
        onSelect: async () => {
          const guardado = onSave ? await onSave(post) : !post.guardado;
          save.setPressed(Boolean(guardado ?? post.guardado));
          save.setLabel(guardado ? 'Quitar de guardados' : 'Guardar');
        },
      },
      { label: 'Compartir publicación', icon: 'share-2', onSelect: () => onShare?.(post) },
      { label: 'Copiar enlace', icon: 'link', onSelect: () => onCopyLink?.(post) },
      {
        label: 'Editar publicación',
        icon: 'pencil',
        hidden: !esMia || !onEdit,
        onSelect: () => onEdit?.(post),
      },
      {
        label: 'Eliminar publicación',
        icon: 'trash-2',
        danger: true,
        hidden: !esMia || !onDelete,
        onSelect: () => onDelete?.(post),
      },
      {
        label: 'Reportar publicación',
        icon: 'flag',
        hidden: esMia || !onReport,
        onSelect: () => onReport?.(post),
      },
    ],
    onOpen: () => onMenu?.(post),
  });

  header.append(menu.element);

  // La API llama `republicacion` a la publicación citada; el mock la llamaba
  // `repostDe`. Sin aceptar las dos, una republicación se pintaba en blanco.
  const originalDe = post.repostDe || post.republicacion || null;

  const repostedBanner = originalDe
    ? h(
        'p',
        { class: 'ps-post-card__reposted' },
        createIcon('repeat-2', { size: 16 }),
        h('span', { text: `${post.mascota.nombre} republicó` }),
      )
    : null;

  const quote = originalDe
    ? h(
        'div',
        { class: 'ps-post-card__quote' },
        h(
          'div',
          { class: 'ps-post-card__quote-author' },
          createAvatar({
            name: originalDe.mascota?.nombre || '',
            src: originalDe.mascota?.avatar || null,
            size: 'sm',
          }),
          h('span', {
            class: 'ps-post-card__quote-name',
            text: `${originalDe.mascota?.nombre || ''} · ${originalDe.mascota?.handle || ''}`,
          }),
        ),
        originalDe.texto
          ? h('p', { class: 'ps-post-card__text', text: originalDe.texto })
          : null,
        // La foto del original: la API la manda en `media` como objeto suelto
        // y el mock como `{caption}`.
        originalDe.media?.url
          ? h('img', {
              class: 'ps-post-card__quote-image',
              src: originalDe.media.url,
              alt: originalDe.media.alt || `Publicación de ${originalDe.mascota?.nombre || ''}`,
              width: 640,
              height: 480,
              loading: 'lazy',
            })
          : originalDe.media?.caption
            ? h(
                'span',
                { class: 'ps-post-card__quote-media' },
                createIcon('image', { size: 18 }),
                h('span', { text: originalDe.media.caption }),
              )
            : null,
      )
    : null;

  const body = h(
    'button',
    { class: 'ps-post-card__body', type: 'button' },
    h('span', { class: 'ps-sr-only', text: `Abrir publicación de ${post.mascota.nombre}: ` }),
    post.texto ? h('p', { class: 'ps-post-card__text', text: post.texto }) : null,
    quote,
  );

  // La API entrega `media` como lista (varias fotos) y el diseño de la tarjeta
  // muestra la primera; también se acepta un objeto suelto.
  const adjunto = Array.isArray(post.media) ? post.media[0] : post.media;
  const esVideo = String(adjunto?.tipo || '').toUpperCase() === 'VIDEO';

  const media =
    !originalDe && adjunto?.url
      ? h(
          'button',
          {
            class: `ps-post-card__media${esVideo ? ' ps-post-card__media--video' : ''}`,
            type: 'button',
          },
          h('span', { class: 'ps-sr-only', text: `Abrir publicación de ${post.mascota.nombre}: ` }),
          esVideo
            ? h('video', {
                class: 'ps-post-card__image',
                src: adjunto.url,
                muted: true,
                playsinline: true,
                attrs: { 'aria-hidden': 'true' },
              })
            : h('img', {
                class: 'ps-post-card__image',
                src: adjunto.url,
                alt: adjunto.alt || `Publicación de ${post.mascota.nombre}`,
                // Proporción de reserva: el navegador aparta el hueco antes de
                // que llegue la foto y el feed no salta al cargar.
                width: 1024,
                height: 768,
                loading: 'lazy',
              }),
          adjunto.alt
            ? h('span', { class: 'ps-post-card__media-caption', text: adjunto.alt })
            : null,
        )
      : null;

  const like = createAction({
    icon: 'heart',
    label: 'Me gusta',
    count: post.likes,
    pressed: Boolean(post.meGusta),
    onClick: () => {
      const next = !like.isPressed();
      like.setPressed(next);
      like.setCount(Math.max(0, (Number(like.count()) || 0) + (next ? 1 : -1)));

      if (onLike) {
        onLike(next);
      }
    },
  });

  const comment = createAction({
    icon: 'message-square',
    label: 'Comentarios',
    count: post.comentarios,
    // Sin manejador propio (buscador, por ejemplo) abre la publicación, que es
    // donde se comenta.
    onClick: onComment || (onOpen ? () => onOpen(post) : null),
  });

  const share = createAction({
    icon: 'share-2',
    label: 'Compartir',
    onClick: onShare,
  });

  const save = createAction({
    icon: 'bookmark',
    label: post.guardado ? 'Quitar de guardados' : 'Guardar',
    align: 'end',
    pressed: Boolean(post.guardado),
    onClick: async () => {
      const siguiente = !save.isPressed();
      save.setPressed(siguiente);
      save.setLabel(siguiente ? 'Quitar de guardados' : 'Guardar');

      if (!onSave) {
        return;
      }

      // El servicio confirma con el estado final; si el guardado falla vuelve
      // al de antes en vez de dejar el marcador mintiendo.
      const guardado = Boolean((await onSave(post)) ?? siguiente);
      save.setPressed(guardado);
      save.setLabel(guardado ? 'Quitar de guardados' : 'Guardar');
    },
  });

  const actions = h(
    'footer',
    { class: 'ps-post-card__actions' },
    like.element,
    comment.element,
    share.element,
    save.element,
  );

  const element = h(
    'article',
    { class: 'ps-post-card', dataset: { postId: post.id || '' } },
    repostedBanner,
    header,
    body,
    media,
    actions,
  );

  if (onOpen) {
    for (const trigger of [body, media]) {
      if (trigger) {
        trigger.addEventListener('click', () => onOpen(post));
      }
    }
  }

  return { element, like, comment, save };
}

function createAction({
  icon,
  label,
  count = null,
  align = '',
  pressed = null,
  onClick = null,
} = {}) {
  let currentCount = count;
  let currentPressed = pressed;

  const iconElement = h(
    'span',
    { class: 'ps-post-card__action-icon', 'aria-hidden': 'true' },
    createIcon(icon, { size: 20 }),
  );
  const countElement =
    count !== null ? h('span', { class: 'ps-post-card__action-count', text: String(count) }) : null;

  const element = h(
    'button',
    {
      class: 'ps-post-card__action',
      type: 'button',
      attrs: {
        'aria-label': count !== null ? `${label}: ${count}` : label,
        'aria-pressed': pressed === null ? null : String(Boolean(pressed)),
      },
    },
    iconElement,
    countElement,
    h('span', { class: 'ps-sr-only', text: label }),
  );

  if (align) {
    element.classList.add(`ps-post-card__action--${align}`);
  }

  if (pressed) {
    element.classList.add('is-active');
  }

  function setCount(next) {
    currentCount = next;

    if (countElement) {
      countElement.textContent = String(next);
      element.setAttribute('aria-label', `${label}: ${next}`);
    }
  }

  function setPressed(next) {
    currentPressed = next;
    element.setAttribute('aria-pressed', String(next));
    element.classList.toggle('is-active', next);
  }

  function setLabel(next) {
    // El texto accesible dice qué hará el botón: «Guardar» o «Quitar de
    // guardados». Sin esto seguía anunciando «Guardar» ya guardado.
    element.setAttribute('aria-label', count !== null ? `${next}: ${currentCount}` : next);
    element.querySelector('.ps-sr-only').textContent = next;
  }

  if (onClick) {
    element.addEventListener('click', onClick);
  }

  return {
    element,
    setCount,
    setPressed,
    setLabel,
    isPressed: () => Boolean(currentPressed),
    count: () => currentCount,
  };
}
