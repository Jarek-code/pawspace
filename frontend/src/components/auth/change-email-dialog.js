import { createAlert } from '@/components/primitives/alert.js';
import { createButton } from '@/components/primitives/button.js';
import { createField } from '@/components/primitives/field.js';
import { createModal } from '@/components/primitives/modal.js';
import { ApiError } from '@/lib/errors.js';
import { h } from '@/lib/dom.js';
import { changeVerificationEmail } from '@/services/verification.js';

/**
 * CMP-116 — ChangeEmailDialog.
 * Corrige el correo pendiente de verificación y envía un enlace nuevo.
 */
export function createChangeEmailDialog({ email = '', onChanged = null } = {}) {
  let busy = false;

  const alert = createAlert({ variant: 'error' });
  const field = createField({
    name: 'email',
    label: 'Nuevo correo',
    type: 'email',
    autocomplete: 'email',
    inputmode: 'email',
    placeholder: 'tu@correo.com',
    icon: 'mail',
    required: true,
    onInput: () => {
      field.clearError();
      alert.hide();
    },
  });

  const submit = createButton({
    label: 'Enviar enlace',
    type: 'submit',
    size: 'lg',
    fullWidth: true,
    loadingLabel: 'Enviando…',
  });

  const form = h(
    'form',
    {
      class: 'ps-verification-card__form',
      novalidate: true,
      attrs: { 'aria-label': 'Cambiar correo de verificación' },
    },
    field.element,
    alert.element,
    submit.element,
  );

  const modal = createModal({
    title: 'Cambiar correo',
    description: 'Ingresa el correo correcto. Te enviaremos un nuevo enlace de verificación.',
    children: form,
    variant: window.matchMedia('(max-width: 640px)').matches ? 'sheet' : 'default',
  });

  function setBusy(next) {
    busy = next;
    field.setDisabled(next);
    submit.setLoading(next);
    submit.setDisabled(next);
    form.setAttribute('aria-busy', String(next));
  }

  form.addEventListener('submit', async (event) => {
    event.preventDefault();

    if (busy) {
      return;
    }

    const value = field.getValue().trim();

    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(value)) {
      field.setError('Escribe un correo válido.');
      field.focus();
      return;
    }

    if (value.toLowerCase() === email.toLowerCase()) {
      field.setError('Escribe un correo diferente al actual.');
      field.focus();
      return;
    }

    alert.hide();
    setBusy(true);

    try {
      const result = await changeVerificationEmail({
        emailActual: email,
        emailNuevo: value,
      });

      if (onChanged) {
        onChanged(result.email || value);
      }

      modal.close();
    } catch (error) {
      if (error instanceof ApiError && error.status === 422) {
        field.setError(error.message);
        field.focus();
      } else {
        alert.show(
          'No pudimos cambiar el correo',
          error instanceof ApiError && error.status === 0
            ? 'No pudimos conectar. Revisa tu conexión e intenta de nuevo.'
            : error.message || 'Intenta de nuevo.',
        );
        alert.focus();
      }
    } finally {
      setBusy(false);
    }
  });

  return {
    element: modal.element,
    open: modal.open,
    close: modal.close,
  };
}
