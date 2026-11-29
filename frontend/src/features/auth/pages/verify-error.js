import { createVerificationCard } from '@/components/auth/verification-card.js';
import { createAuthLayout } from '@/components/layout/auth-layout.js';
import { createBrandPanel } from '@/components/layout/brand-panel.js';
import { createAlert } from '@/components/primitives/alert.js';
import { createButton } from '@/components/primitives/button.js';
import { createField } from '@/components/primitives/field.js';
import { h } from '@/lib/dom.js';
import { resendVerification } from '@/services/verification.js';

/**
 * D51 / M38 — Enlace inválido o vencido.
 * Permite pedir un enlace nuevo sin exponer si el correo existe.
 */
export function createPage() {
  let busy = false;

  const errorAlert = createAlert({ variant: 'error' });
  const successAlert = createAlert({ variant: 'success' });

  const emailField = createField({
    name: 'email',
    label: 'Correo electrónico',
    type: 'email',
    autocomplete: 'email',
    inputmode: 'email',
    placeholder: 'tu@correo.com',
    icon: 'mail',
    required: true,
    onInput: () => {
      emailField.clearError();
      errorAlert.hide();
    },
  });

  const submit = createButton({
    label: 'Reenviar enlace',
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
      attrs: { 'aria-label': 'Reenviar enlace de verificación' },
    },
    emailField.element,
    errorAlert.element,
    successAlert.element,
    submit.element,
  );

  const card = createVerificationCard({
    icon: 'warning',
    tone: 'warning',
    overline: 'Enlace no válido',
    title: 'Este enlace no es válido',
    children: [
      h('p', {
        text: 'Puede que haya vencido o que ya se haya usado. Ingresa tu correo y te enviamos uno nuevo.',
      }),
      form,
      h(
        'div',
        { class: 'ps-verification-card__actions' },
        h('a', { class: 'ps-verification-card__link', href: '/' }, 'Volver a iniciar sesión'),
      ),
    ],
  });

  function setBusy(next) {
    busy = next;
    emailField.setDisabled(next);
    submit.setLoading(next);
    submit.setDisabled(next);
    form.setAttribute('aria-busy', String(next));
  }

  form.addEventListener('submit', async (event) => {
    event.preventDefault();

    if (busy) {
      return;
    }

    const email = emailField.getValue().trim();

    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) {
      emailField.setError('Escribe un correo válido.');
      emailField.focus();
      return;
    }

    errorAlert.hide();
    successAlert.hide();
    setBusy(true);

    try {
      await resendVerification(email);
      successAlert.show(
        'Te enviamos un enlace nuevo',
        'Revisa tu correo y abre el enlace de verificación. Si no lo ves, revisa spam o promociones.',
      );
      successAlert.focus();
    } catch (error) {
      errorAlert.show(
        'No pudimos reenviar el enlace',
        error?.status === 0
          ? 'No pudimos conectar. Revisa tu conexión e intenta de nuevo.'
          : error?.message || 'Intenta de nuevo.',
      );
      errorAlert.focus();
    } finally {
      setBusy(false);
    }
  });

  return createAuthLayout({
    brand: createBrandPanel(),
    children: card,
  });
}
