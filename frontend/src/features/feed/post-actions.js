import { createButton } from '@/components/primitives/button.js';
import { createModal } from '@/components/primitives/modal.js';
import { showToast } from '@/components/primitives/toast.js';
import { openShareDialog, postUrl } from '@/components/feed/share-dialog.js';
import { h } from '@/lib/dom.js';
import { deletePost, reportPost, toggleSave, updatePost } from '@/services/feed.js';

/**
 * Acciones de una publicación fuera de la tarjeta.
 *
 * El menú de la tarjeta y las acciones del pie comparten estos manejadores: qué
 * se puede hacer con una publicación (guardar, compartir, editar, eliminar,
 * reportar) se decide en un solo sitio, y cada pantalla sólo dice qué hacer
 * cuando algo cambia.
 *
 * `puedoEditar` se calcula comparando el autor con la mascota activa: la
 * pantalla no debe ofrecer editar ni eliminar lo ajeno.
 */
export function crearAccionesDePublicacion({
  pet = null,
  onReposted = null,
  onRemoved = null,
  onUpdated = null,
} = {}) {
  const mascotaId = pet?.id ?? null;
  const mascotaHandle = (pet?.handle || (pet?.usuario ? `@${pet.usuario}` : '') || '')
    .trim()
    .toLowerCase();

  function esMia(post) {
    if (!post?.mascota) {
      return false;
    }

    // Por identificador cuando las dos partes lo tienen, y por handle como
    // respaldo: la ficha guardada en el navegador no siempre trae el id.
    if (mascotaId && post.mascota.id) {
      return Number(post.mascota.id) === Number(mascotaId);
    }

    const handle = (post.mascota.handle || '').trim().toLowerCase();

    return Boolean(mascotaHandle && handle && handle === mascotaHandle);
  }

  function compartir(post) {
    openShareDialog({ post, pet, onReposted });
  }

  function guardar(post) {
    const antes = Boolean(post.guardado);
    post.guardado = !antes;

    toggleSave(post.id)
      .then((respuesta) => {
        post.guardado = Boolean(respuesta?.guardado);
        showToast(post.guardado ? 'Publicación guardada.' : 'Quitada de guardados.');
      })
      .catch((error) => {
        post.guardado = antes;
        showToast(error?.message || 'No pudimos guardar la publicación.', {
          variant: 'error',
        });
      });

    return !antes;
  }

  function copiarEnlace(post) {
    const enlace = postUrl(post);

    if (navigator.clipboard?.writeText) {
      navigator.clipboard
        .writeText(enlace)
        .then(() => showToast('Enlace copiado.'))
        .catch(() => showToast('No pudimos copiar el enlace.', { variant: 'error' }));
      return;
    }

    showToast(enlace);
  }

  function editar(post) {
    const campo = h('textarea', {
      class: 'ps-field__input ps-post-edit',
      attrs: { rows: '4', maxlength: '5000', 'aria-label': 'Texto de la publicación' },
    });

    campo.value = post.texto || '';

    const guardarBoton = createButton({
      label: 'Guardar cambios',
      variant: 'primary',
      onClick: () => {
        const texto = campo.value.trim();

        if (!texto) {
          showToast('El texto no puede quedar vacío.', { variant: 'error' });
          campo.focus();
          return;
        }

        guardarBoton.setLoading?.(true);

        updatePost(post.id, { texto })
          .then((datos) => {
            post.texto = datos?.publicacion?.texto ?? texto;
            modal.close();
            onUpdated?.(post);
            showToast('Publicación actualizada.');
          })
          .catch((error) => {
            showToast(error?.message || 'No pudimos editar la publicación.', {
              variant: 'error',
            });
          })
          .finally(() => guardarBoton.setLoading?.(false));
      },
    });

    const modal = createModal({
      title: 'Editar publicación',
      description: 'El cambio se ve al instante en tu muro y en el feed.',
      children: h('div', { class: 'ps-field' }, campo, h('div', { class: 'ps-modal__actions' }, guardarBoton.element)),
    });

    document.body.append(modal.element);
    modal.open();
    campo.focus();
  }

  function eliminar(post) {
    const confirmar = createButton({
      label: 'Eliminar',
      variant: 'primary',
      onClick: () => {
        confirmar.setLoading?.(true);

        deletePost(post.id)
          .then(() => {
            modal.close();
            onRemoved?.(post);
            showToast('Publicación eliminada.');
          })
          .catch((error) => {
            showToast(error?.message || 'No pudimos eliminar la publicación.', {
              variant: 'error',
            });
          })
          .finally(() => confirmar.setLoading?.(false));
      },
    });

    const modal = createModal({
      title: '¿Eliminar esta publicación?',
      description: 'Dejará de verse en tu perfil y en el feed. No se puede deshacer.',
      children: h(
        'div',
        { class: 'ps-modal__actions' },
        createButton({
          label: 'Cancelar',
          variant: 'ghost',
          onClick: () => modal.close(),
        }).element,
        confirmar.element,
      ),
    });

    document.body.append(modal.element);
    modal.open();
  }

  function reportar(post) {
    const categorias = [
      ['SPAM', 'Spam o publicidad'],
      ['ACOSO', 'Acoso'],
      ['CONTENIDO_INAPROPIADO', 'Contenido inapropiado'],
      ['VIOLENCIA', 'Violencia'],
      ['SUPLANTACION', 'Suplantación'],
      ['DERECHOS_AUTOR', 'Derechos de autor'],
      ['OTRO', 'Otro motivo'],
    ];

    const select = h(
      'select',
      { class: 'ps-field__input', attrs: { 'aria-label': 'Motivo del reporte' } },
      ...categorias.map(([valor, etiqueta]) => h('option', { value: valor, text: etiqueta })),
    );

    const detalle = h('textarea', {
      class: 'ps-field__input',
      attrs: { rows: '3', maxlength: '2000', 'aria-label': 'Detalle del reporte' },
    });

    const enviar = createButton({
      label: 'Enviar reporte',
      variant: 'primary',
      onClick: () => {
        enviar.setLoading?.(true);

        reportPost(post.id, { categoria: select.value, detalle: detalle.value })
          .then((datos) => {
            modal.close();
            showToast(datos?.mensaje || 'Recibimos tu reporte.');
          })
          .catch((error) => {
            showToast(error?.message || 'No pudimos enviar el reporte.', {
              variant: 'error',
            });
          })
          .finally(() => enviar.setLoading?.(false));
      },
    });

    const modal = createModal({
      title: 'Reportar publicación',
      description: 'El equipo de moderación revisará el caso.',
      children: h(
        'div',
        { class: 'ps-field' },
        select,
        detalle,
        h('div', { class: 'ps-modal__actions' }, enviar.element),
      ),
    });

    document.body.append(modal.element);
    modal.open();
  }

  return { esMia, compartir, guardar, copiarEnlace, editar, eliminar, reportar };
}
