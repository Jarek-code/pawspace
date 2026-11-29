import { config } from '@/app/config.js';
import { createChangeEmailDialog } from '@/components/auth/change-email-dialog.js';
import { createVerificationCard } from '@/components/auth/verification-card.js';
import { createAuthLayout } from '@/components/layout/auth-layout.js';
import { createBrandPanel } from '@/components/layout/brand-panel.js';
import { createAlert } from '@/components/primitives/alert.js';
import { createButton } from '@/components/primitives/button.js';
import { h } from '@/lib/dom.js';
import { getPendingVerification } from '@/lib/storage.js';
import { resendVerification } from '@/services/verification.js';

const RESEND_SECONDS = 60;

function formatCountdown(seconds) {
  return `0:${String(Math.max(0, seconds)).padStart(2, '0')}`;
}

function remainingSeconds(sentAt) {
  return Math.max(0, RESEND_SECONDS - Math.floor((Date.now() - Number(sentAt || 0)) / 1000));
}

/**
 * D49 / M36 — Revisa tu correo.
 *
 * Vive fuera de la sesión: el registro crea la cuenta, guarda el correo
 * pendiente y envía aquí. El enlace real llega por correo; en mocks se muestra
 * un enlace de prueba solo en desarrollo.
 */
export function createPage({ router } = {}) {
  let pending = getPendingVerification();

  if (!pending) {
    router.navigate('/registro', { replace: true });
    return h('div');
  }

  let email = pending.email || '';
  let token = pending.token || '';
  let remaining = remainingSeconds(pending.sentAt);
  let timer = null;

  const alert = createAlert({ variant: 'error' });
  const emailText = h('p', { class: 'ps-verification-card__email', text: email });
  const helper = h('p', { class: 'ps-verification-card__helper' });
  const devLink = h('a', {
    class: 'ps-verification-card__dev',
    href: '#',
    hidden: true,
    text: 'Abrir enlace de prueba (solo desarrollo)',
  });

  function updateDevLink() {
    const visible = config.useMocks && Boolean(token);
    devLink.hidden = !visible;

    if (visible) {
      devLink.href = `/verificar-correo/exito?token=${encodeURIComponent(token)}`;
    }
  }

  function renderCooldown() {
    if (remaining > 0) {
      const label = `Reenviar en ${formatCountdown(remaining)}`;
      resend.setDisabled(true);
      resend.setLabel(label);
      helper.textContent = `Podrás reenviar ${formatCountdown(remaining)}.`;
      return;
    }

    resend.setDisabled(false);
    resend.setLabel('Reenviar correo');
    helper.textContent = '¿No lo ves? Revisa spam o promociones.';
  }

  function startTimer() {
    if (timer) {
      window.clearInterval(timer);
    }

    if (remaining <= 0) {
      return;
    }

    timer = window.setInterval(() => {
      if (!resend.element.isConnected) {
        window.clearInterval(timer);
        timer = null;
        return;
      }

      remaining = Math.max(0, remaining - 1);
      renderCooldown();

      if (remaining === 0) {
        window.clearInterval(timer);
        timer = null;
      }
    }, 1000);
  }

  async function handleResend() {
    if (remaining > 0) {
      return;
    }

    alert.hide();
    resend.setLoading(true);

    try {
      await resendVerification(email);
      pending = getPendingVerification();
      token = pending?.token || token;
      updateDevLink();
      remaining = RESEND_SECONDS;
      renderCooldown();
      startTimer();
    } catch (error) {
      alert.show(
        'No pudimos reenviar el correo',
        error?.status === 0
          ? 'No pudimos conectar. Revisa tu conexión e intenta de nuevo.'
          : error?.message || 'Intenta de nuevo.',
      );
      alert.focus();
    } finally {
      resend.setLoading(false);
      renderCooldown();
    }
  }

  const dialog = createChangeEmailDialog({
    email,
    onChanged: (nextEmail) => {
      pending = getPendingVerification();
      email = nextEmail;
      token = pending?.token || '';
      emailText.textContent = email;
      updateDevLink();
      remaining = RESEND_SECONDS;
      renderCooldown();
      startTimer();
    },
  });

  const resend = createButton({
    label: 'Reenviar correo',
    size: 'lg',
    fullWidth: true,
    loadingLabel: 'Reenviando…',
    onClick: handleResend,
  });

  const change = createButton({
    label: 'Cambiar correo',
    variant: 'secondary',
    size: 'lg',
    fullWidth: true,
    onClick: () => dialog.open(),
  });

  const card = createVerificationCard({
    icon: 'mail',
    overline: 'Verifica tu cuenta',
    title: 'Revisa tu correo',
    children: [
      h('p', { text: 'Enviamos un enlace de verificación a' }),
      emailText,
      h('p', {
        text: 'Ábrelo para verificar tu cuenta y continuar con el onboarding de tu mascota.',
      }),
      alert.element,
      h(
        'div',
        { class: 'ps-verification-card__actions' },
        resend.element,
        helper,
        change.element,
        h('a', { class: 'ps-verification-card__link', href: '/' }, 'Volver a iniciar sesión'),
        devLink,
      ),
    ],
  });

  const layout = createAuthLayout({
    brand: createBrandPanel(),
    children: card,
  });

  layout.append(dialog.element);
  updateDevLink();
  renderCooldown();
  startTimer();

  return layout;
}
