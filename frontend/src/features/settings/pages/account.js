import { createButton } from '@/components/primitives/button.js';
import { createField, createTextareaField } from '@/components/primitives/field.js';
import { createAvatar } from '@/components/primitives/avatar.js';
import { subirImagen } from '@/services/attachments.js';
import { createIcon } from '@/components/primitives/icon.js';
import { showToast } from '@/components/primitives/toast.js';
import { createSettingsSection } from '@/components/settings/settings-section.js';
import { h } from '@/lib/dom.js';
import { currentSession } from '@/services/auth.js';
import { closeAllSessions, closeSession, updateAccount } from '@/services/settings.js';
import { acceptTutorInvite, listPendingInvites, rejectTutorInvite } from '@/services/tutors.js';
import { mountSettingsPage } from '@/features/settings/settings-page.js';
import { createSettingsRail } from '@/components/settings/settings-rail.js';
import { openConfirm, openDeleteAccount } from '@/features/settings/dialogs.js';

/**
 * D28 / M21 — Configuración, cuenta.
 * Formulario con validación al salir y al guardar, sesiones y zona de peligro
 * separada. En móvil las sesiones viven bajo el formulario.
 */
export function createPage({ router } = {}) {
  return mountSettingsPage({
    active: 'cuenta',
    subtitle: 'Cuenta, privacidad y seguridad',
    router,
    createContent: ({ data, refresh, onDeleted, onLoggedOut }) =>
      createAccountContent({ data, refresh, router, onDeleted, onLoggedOut }),
    createRail: ({ data, refresh, onLoggedOut }) =>
      createSettingsRail({
        section: 'cuenta',
        data,
        onCloseSession: (session) => requestCloseSession({ session, onLoggedOut, refresh }),
        onCloseAll: () => requestCloseAll({ onLoggedOut }),
        onUnblock: null,
      }),
  });
}

function createAccountContent({ data, refresh, router, onDeleted, onLoggedOut }) {
  const { cuenta, sesiones } = data;
  const invitaciones = listPendingInvites(currentSession().email);
  const avatar = createAvatar({
    name: cuenta.nombre,
    src: cuenta.avatar,
    size: 'lg',
  });

  // `name` y `required` no son decorativos: las etiquetas dicen «(obligatorio)»
  // y los campos deben decirlo también al navegador y a quien los rellene con
  // gestores de contraseñas o lectores de pantalla.
  const nombre = createField({
    name: 'nombre',
    label: 'Nombre',
    value: cuenta.nombre,
    autocomplete: 'name',
    required: true,
    requiredMark: true,
  });
  const email = createField({
    name: 'email',
    label: 'Correo electrónico',
    type: 'email',
    value: cuenta.email,
    autocomplete: 'email',
    inputmode: 'email',
    required: true,
    requiredMark: true,
  });
  const telefono = createField({
    name: 'telefono',
    label: 'Teléfono',
    type: 'tel',
    value: cuenta.telefono,
    autocomplete: 'tel',
    inputmode: 'tel',
  });
  const ubicacion = createField({
    name: 'ubicacion',
    label: 'Ubicación',
    value: cuenta.ubicacion,
    autocomplete: 'address-level2',
  });
  const bio = createTextareaField({
    label: 'Biografía',
    value: cuenta.bio,
    rows: 3,
    maxlength: 300,
  });

  const file = h('input', {
    class: 'ps-settings-avatar__file',
    type: 'file',
    accept: 'image/png,image/jpeg,image/webp',
    attrs: { 'aria-label': 'Elegir foto de perfil' },
  });
  file.hidden = true;

  const avatarButton = createButton({
    label: 'Cambiar foto',
    variant: 'ghost',
    size: 'sm',
    onClick: () => file.click(),
  });

  file.addEventListener('change', async () => {
    const selected = file.files?.[0];

    if (!selected) {
      return;
    }

    if (selected.type && !selected.type.startsWith('image/')) {
      showToast('Elige una imagen.', { variant: 'error' });
      file.value = '';
      return;
    }

    try {
      // Se comprime en el navegador y se sube; el perfil guarda la URL, no la
      // imagen entera (que no cabía en la columna).
      const subida = await subirImagen(selected, { maxLado: 512, maxBytes: 400 * 1024 });
      await updateAccount({ avatar: subida.url });
      await refresh();
      showToast(`Foto actualizada (${Math.round(subida.bytes / 1024)} KB).`);
    } catch (error) {
      showToast(error?.message || 'No pudimos actualizar la foto.', { variant: 'error' });
    } finally {
      file.value = '';
    }
  });

  const save = createButton({
    label: 'Guardar cambios',
    onClick: async () => {
      clearErrors([nombre, email, bio]);

      if (!nombre.getValue().trim()) {
        nombre.setError('Escribe tu nombre.');
        nombre.focus();
        return;
      }

      if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email.getValue().trim())) {
        email.setError('Escribe un correo electrónico válido.');
        email.focus();
        return;
      }

      save.setLoading(true);

      try {
        await updateAccount({
          nombre: nombre.getValue().trim(),
          email: email.getValue().trim(),
          telefono: telefono.getValue().trim(),
          ubicacion: ubicacion.getValue().trim(),
          bio: bio.getValue().trim(),
        });
        await refresh();
        showToast('Cambios guardados.');
      } catch (error) {
        const message = error?.message || 'No pudimos guardar los cambios.';
        showToast(message, { variant: 'error' });

        if (/correo/i.test(message)) {
          email.setError(message);
          email.focus();
        }
      } finally {
        save.setLoading(false);
      }
    },
  });

  const cancel = createButton({
    label: 'Cancelar',
    variant: 'secondary',
    onClick: () => refresh(),
  });

  const summary = h(
    'div',
    { class: 'ps-settings-account-summary' },
    avatar,
    h(
      'span',
      { class: 'ps-settings-account-summary__text' },
      h('span', { class: 'ps-settings-account-summary__name', text: cuenta.nombre }),
      h('span', { class: 'ps-settings-account-summary__email', text: cuenta.email }),
      h('span', { class: 'ps-settings-account-summary__handle', text: cuenta.handle }),
    ),
    createButton({
      label: 'Editar',
      variant: 'ghost',
      size: 'sm',
      onClick: () => nombre.focus(),
    }).element,
  );

  const identity = h(
    'div',
    { class: 'ps-settings-identity' },
    avatar,
    h(
      'div',
      { class: 'ps-settings-identity__info' },
      h('span', { class: 'ps-settings-identity__name', text: cuenta.nombre }),
      h('span', { class: 'ps-settings-identity__email', text: cuenta.email }),
    ),
    h(
      'div',
      { class: 'ps-settings-identity__actions' },
      avatarButton.element,
      file,
      createButton({
        label: 'Editar nombre',
        variant: 'ghost',
        size: 'sm',
        onClick: () => nombre.focus(),
      }).element,
    ),
  );

  const personal = createSettingsSection({
    title: 'Datos personales',
    description: 'Esta información aparece en tu cuenta, no en el perfil de tu mascota.',
    children: h(
      'div',
      { class: 'ps-settings-form' },
      summary,
      identity,
      nombre.element,
      email.element,
      telefono.element,
      ubicacion.element,
      bio.element,
      h('div', { class: 'ps-settings-form__actions' }, save.element, cancel.element),
    ),
  });

  const sessionsSection = createSettingsSection({
    title: 'Sesiones activas',
    description: 'Cierra las sesiones que no reconozcas.',
    children: h(
      'ul',
      { class: 'ps-settings-sessions ps-settings-sessions--mobile' },
      sesiones.map((session) =>
        h(
          'li',
          { class: 'ps-settings-session' },
          h(
            'span',
            { class: 'ps-settings-session__text' },
            h('span', { class: 'ps-settings-session__device', text: session.dispositivo }),
            h('span', {
              class: 'ps-settings-session__meta',
              text: `${session.ubicacion} · ${session.tiempo}`,
            }),
          ),
          h(
            'button',
            {
              class: 'ps-settings-session__close',
              type: 'button',
              attrs: { 'aria-label': `Cerrar sesión de ${session.dispositivo}` },
              onClick: () => requestCloseSession({ session, onLoggedOut, refresh }),
            },
            'Cerrar',
          ),
        ),
      ),
      h(
        'li',
        { class: 'ps-settings-sessions__all' },
        h(
          'button',
          {
            class: 'ps-settings-rail__danger-link',
            type: 'button',
            onClick: () => requestCloseAll({ onLoggedOut }),
          },
          'Cerrar todas las sesiones',
        ),
      ),
    ),
  });

  const legal = createSettingsSection({
    title: 'Documentos legales',
    description: 'Consulta los documentos vigentes de PawSpace.',
    children: h(
      'div',
      { class: 'ps-settings-rows' },
      h(
        'a',
        {
          class: 'ps-settings-legal-link',
          href: '/legal/terminos',
          target: '_blank',
          rel: 'noopener noreferrer',
        },
        createIcon('book-open', { size: 18 }),
        h('span', { text: 'Términos de uso' }),
        createIcon('arrow-right', { size: 18 }),
      ),
      h(
        'a',
        {
          class: 'ps-settings-legal-link',
          href: '/legal/privacidad',
          target: '_blank',
          rel: 'noopener noreferrer',
        },
        createIcon('shield', { size: 18 }),
        h('span', { text: 'Aviso de privacidad' }),
        createIcon('arrow-right', { size: 18 }),
      ),
    ),
  });

  const danger = createSettingsSection({
    title: 'Cuenta',
    description: `Miembro desde ${cuenta.miembroDesde}.`,
    danger: true,
    children: h(
      'div',
      { class: 'ps-settings-rows' },
      h(
        'button',
        {
          class: 'ps-settings-danger-action',
          type: 'button',
          onClick: () => requestCloseAll({ onLoggedOut }),
        },
        createIcon('log-out', { size: 18 }),
        h('span', { text: 'Cerrar sesión en todos los dispositivos' }),
      ),
      h(
        'button',
        {
          class: 'ps-settings-danger-action',
          type: 'button',
          onClick: () =>
            openDeleteAccount({
              handle: cuenta.handle,
              onDeleted,
            }),
        },
        createIcon('trash-2', { size: 18 }),
        h('span', { text: 'Eliminar cuenta' }),
      ),
    ),
  });

  const invitationsSection = invitaciones.length
    ? createSettingsSection({
        title: 'Invitaciones de tutoría',
        description: 'Acepta para compartir el cuidado de una mascota.',
        children: h(
          'ul',
          { class: 'ps-settings-sessions ps-settings-sessions--mobile' },
          invitaciones.map((invite) => tutorInviteRow(invite, refresh, router)),
        ),
      })
    : null;

  return h(
    'div',
    { class: 'ps-settings-page' },
    personal,
    invitationsSection,
    h('div', { class: 'ps-settings-mobile-only' }, sessionsSection),
    legal,
    danger,
  );
}

function tutorInviteRow(invite, refresh, router) {
  const reject = createButton({
    label: 'Rechazar',
    variant: 'ghost',
    size: 'sm',
    onClick: async () => {
      try {
        rejectTutorInvite(invite.id);
        showToast('Invitación rechazada.');
        await refresh();
      } catch (error) {
        showToast(error?.message || 'No pudimos rechazar la invitación.', {
          variant: 'error',
        });
      }
    },
  });

  const accept = createButton({
    label: 'Aceptar',
    size: 'sm',
    onClick: async () => {
      accept.setLoading(true);

      try {
        acceptTutorInvite(invite.id);
        showToast(`Ahora eres tutor de ${invite.mascotaNombre}.`);
        await refresh();
        router.navigate('/elegir-mascota');
      } catch (error) {
        showToast(error?.message || 'No pudimos aceptar la invitación.', {
          variant: 'error',
        });
        accept.setLoading(false);
      }
    },
  });

  return h(
    'li',
    { class: 'ps-settings-session ps-settings-invite' },
    h(
      'span',
      { class: 'ps-settings-session__text' },
      h('span', { class: 'ps-settings-session__device', text: invite.mascotaNombre }),
      h('span', {
        class: 'ps-settings-session__meta',
        text: `${invite.invitadorNombre} te invitó a cuidarla.`,
      }),
    ),
    h('div', { class: 'ps-settings-invite__actions' }, reject.element, accept.element),
  );
}

function requestCloseSession({ session, onLoggedOut, refresh }) {
  openConfirm({
    title: session.actual ? 'Cerrar tu sesión actual' : `Cerrar sesión de ${session.dispositivo}`,
    description: session.actual
      ? 'Se cerrará la sesión en este dispositivo y volverás al acceso.'
      : 'La sesión se cerrará en ese dispositivo. Puedes volver a iniciar sesión cuando quieras.',
    confirmLabel: session.actual ? 'Cerrar sesión' : 'Cerrar esa sesión',
    danger: session.actual,
    onConfirm: async () => {
      await closeSession(session.id);

      if (session.actual) {
        onLoggedOut?.();
      } else {
        await refresh();
        showToast('Sesión cerrada.');
      }
    },
  });
}

function requestCloseAll({ onLoggedOut }) {
  openConfirm({
    title: 'Cerrar todas las sesiones',
    description:
      'Se cerrará la sesión en todos los dispositivos, incluido este. Tendrás que volver a entrar.',
    confirmLabel: 'Cerrar todas',
    danger: true,
    onConfirm: async () => {
      await closeAllSessions();
      onLoggedOut?.();
    },
  });
}

function clearErrors(fields) {
  fields.forEach((field) => field.clearError());
}
