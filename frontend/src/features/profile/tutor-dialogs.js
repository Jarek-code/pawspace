import { createButton } from '@/components/primitives/button.js';
import { createField } from '@/components/primitives/field.js';
import { createModal } from '@/components/primitives/modal.js';
import { showToast } from '@/components/primitives/toast.js';
import { openConfirm } from '@/features/settings/dialogs.js';
import { h } from '@/lib/dom.js';
import { inviteTutor, leavePet, removeTutor } from '@/services/tutors.js';

export function openInviteTutor({ pet, onDone = null } = {}) {
  const email = createField({
    label: 'Correo de la persona',
    type: 'email',
    inputmode: 'email',
    autocomplete: 'email',
    placeholder: 'persona@correo.com',
    requiredMark: true,
    onInput: () => email.clearError(),
  });

  const cancel = createButton({
    label: 'Cancelar',
    variant: 'secondary',
    onClick: () => modal.close(),
  });

  const send = createButton({
    label: 'Enviar invitación',
    type: 'submit',
    loadingLabel: 'Enviando…',
  });

  const form = h(
    'form',
    {
      class: 'ps-tutor-dialog',
      novalidate: true,
      onSubmit: async (event) => {
        event.preventDefault();
        email.clearError();
        send.setLoading(true);

        try {
          const invite = inviteTutor(pet.id, email.getValue());
          modal.close();
          showToast(`Invitación enviada a ${invite.email}.`);
          onDone?.();
        } catch (error) {
          const message = error?.message || 'No pudimos enviar la invitación.';

          if (/correo/i.test(message)) {
            email.setError(message);
            email.focus();
          } else {
            showToast(message, { variant: 'error' });
          }
        } finally {
          send.setLoading(false);
        }
      },
    },
    h('p', {
      class: 'ps-tutor-dialog__note',
      text: `La persona podrá aceptar y compartir la tutoría de ${pet.nombre} desde Ajustes > Cuenta.`,
    }),
    email.element,
    h('div', { class: 'ps-tutor-dialog__actions' }, cancel.element, send.element),
  );

  const modal = createModal({
    title: 'Invitar tutor',
    description: 'Solo el tutor principal puede invitar a otras personas.',
    children: form,
  });

  document.body.append(modal.element);
  modal.open();
  return modal;
}

export function openRemoveTutor({ pet, tutor, onDone = null } = {}) {
  return openConfirm({
    title: 'Quitar tutor',
    description: `${tutor.nombre} dejará de compartir la tutoría de ${pet.nombre}. Su cuenta no se elimina.`,
    confirmLabel: 'Quitar tutor',
    danger: true,
    onConfirm: async () => {
      removeTutor(pet.id, tutor.email);
      showToast(`${tutor.nombre} ya no es tutor de ${pet.nombre}.`);
      onDone?.();
    },
  });
}

export function openLeaveTutor({ pet, onDone = null } = {}) {
  return openConfirm({
    title: 'Salir de la tutoría',
    description: `Dejarás de administrar a ${pet.nombre}. Si quieres volver, necesitarás una nueva invitación.`,
    confirmLabel: 'Salir',
    danger: true,
    onConfirm: async () => {
      leavePet(pet.id);
      showToast(`Ya no eres tutor de ${pet.nombre}.`);
      onDone?.();
    },
  });
}
