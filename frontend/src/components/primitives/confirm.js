import { createButton } from '@/components/primitives/button.js';
import { createModal } from '@/components/primitives/modal.js';
import { showToast } from '@/components/primitives/toast.js';
import { h } from '@/lib/dom.js';

/**
 * Confirmación de borrado, en un solo sitio.
 *
 * Toda acción destructiva de la aplicación —publicación, comentario, mensaje—
 * pregunta antes y dice qué se va a perder. `onConfirm` devuelve una promesa: el
 * botón se queda cargando hasta que el servidor responde y el diálogo sólo se
 * cierra si salió bien; si falla, el aviso queda a la vista.
 */
export function confirmarBorrado({
  title = '¿Eliminar?',
  description = 'No se puede deshacer.',
  confirmLabel = 'Eliminar',
  successMessage = 'Eliminado.',
  errorMessage = 'No pudimos eliminarlo.',
  onConfirm,
  container = document.body,
} = {}) {
  const cancelar = createButton({
    label: 'Cancelar',
    variant: 'ghost',
  });

  const eliminar = createButton({
    label: confirmLabel,
    variant: 'danger',
  });

  const modal = createModal({
    title,
    description,
    children: h('div', { class: 'ps-modal__actions' }, cancelar.element, eliminar.element),
    onClose: () => modal.element.remove(),
  });

  cancelar.element.addEventListener('click', () => modal.close());

  eliminar.element.addEventListener('click', async () => {
    eliminar.setLoading(true);

    try {
      await onConfirm?.();
      modal.close();

      if (successMessage) {
        showToast(successMessage);
      }
    } catch (error) {
      showToast(error?.message || errorMessage, { variant: 'error' });
    } finally {
      eliminar.setLoading(false);
    }
  });

  container.append(modal.element);
  modal.open();
  cancelar.focus();

  return modal;
}
