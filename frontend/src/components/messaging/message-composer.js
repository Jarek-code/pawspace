import { createIcon } from '@/components/primitives/icon.js';
import { h } from '@/lib/dom.js';

const MAX_LENGTH = 4000;
// La foto se comprime en el navegador antes de salir: el tope es sólo para no
// intentar abrir un archivo imposible.
const MAX_FILE_SIZE = 60 * 1024 * 1024;

function formatSize(bytes) {
  if (bytes >= 1024 * 1024) {
    return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  }

  return `${Math.max(1, Math.round(bytes / 1024))} KB`;
}

/**
 * CMP-81 — MessageComposer.
 * Campo que crece hasta cinco líneas, adjunto con vista previa, Enter para
 * enviar y Shift+Enter para salto de línea. Conserva el texto y el archivo si el
 * envío falla, y deshabilita el envío con el campo vacío.
 *
 * El compositor entrega el archivo tal cual (`archivo`): subirlo es trabajo de
 * la pantalla, que es la que habla con `/api/adjuntos`. Antes mandaba al backend
 * el objeto de la vista previa —un `{tipo: "image", url: blob:…}` con el nombre
 * y el tamaño del navegador— y el alta respondía 422: el backend espera una
 * lista de adjuntos con `tipo` (IMAGEN o VIDEO) y una URL servida por la API. Un
 * `blob:` no lo es, y «image» no es un tipo válido.
 */
export function createMessageComposer({
  recipientName = '',
  initialValue = '',
  disabled = false,
  onSubmit = null,
  onDraft = null,
} = {}) {
  const textarea = h('textarea', {
    class: 'ps-message-composer__input',
    rows: 1,
    maxlength: MAX_LENGTH,
    placeholder: `Escribe un mensaje${recipientName ? ` para ${recipientName}` : ''}…`,
    attrs: { 'aria-label': 'Escribe un mensaje' },
  });
  textarea.value = initialValue;

  const counter = h('span', {
    class: 'ps-message-composer__counter',
    attrs: { hidden: true, 'aria-live': 'polite' },
  });

  const error = h('p', {
    class: 'ps-message-composer__error',
    attrs: { role: 'alert', hidden: true },
  });

  const attachmentHost = h('div', {
    class: 'ps-message-composer__attachment',
    attrs: { hidden: true },
  });

  const fileInput = h('input', {
    type: 'file',
    accept: 'image/*',
    class: 'ps-sr-only',
    tabindex: '-1',
    attrs: { 'aria-hidden': 'true' },
  });

  const attachButton = h(
    'button',
    {
      class: 'ps-message-composer__icon-button',
      type: 'button',
      attrs: { 'aria-label': 'Adjuntar archivo' },
      onClick: () => fileInput.click(),
    },
    createIcon('paperclip', { size: 20 }),
  );

  const sendButton = h(
    'button',
    {
      class: 'ps-message-composer__send',
      type: 'submit',
      disabled: true,
      attrs: { 'aria-label': 'Enviar mensaje' },
    },
    createIcon('send', { size: 20 }),
  );

  let attachment = null;

  function clearAttachment() {
    if (attachment?.previewUrl) {
      URL.revokeObjectURL(attachment.previewUrl);
    }

    attachment = null;
    attachmentHost.hidden = true;
    attachmentHost.replaceChildren();
    fileInput.value = '';
  }

  function renderAttachment() {
    if (!attachment) {
      clearAttachment();
      return;
    }

    const preview = h('img', {
      class: 'ps-message-composer__thumb',
      src: attachment.previewUrl,
      alt: attachment.nombre,
      width: 48,
      height: 48,
    });

    attachmentHost.hidden = false;
    attachmentHost.replaceChildren(
      preview,
      h(
        'span',
        { class: 'ps-message-composer__file-info' },
        h('span', { class: 'ps-message-composer__file-name', text: attachment.nombre }),
        h('span', { class: 'ps-message-composer__file-size', text: attachment.tamano }),
      ),
      h(
        'button',
        {
          class: 'ps-message-composer__remove',
          type: 'button',
          attrs: { 'aria-label': `Quitar ${attachment.nombre}` },
          onClick: () => {
            clearAttachment();
            syncState();
          },
        },
        createIcon('x', { size: 16 }),
      ),
    );
  }

  fileInput.addEventListener('change', () => {
    const file = fileInput.files?.[0];
    error.hidden = true;
    error.textContent = '';

    if (!file) {
      return;
    }

    // Un mensaje lleva fotos: es lo que el backend sabe guardar (IMAGEN o
    // VIDEO). Ofrecer un PDF que nunca va a subir era prometer lo que no hay.
    if (!file.type.startsWith('image/')) {
      error.textContent = 'Los mensajes llevan fotos. Elige una imagen.';
      error.hidden = false;
      fileInput.value = '';
      return;
    }

    if (file.size > MAX_FILE_SIZE) {
      error.textContent = 'Esa foto es demasiado grande. Elige una de menos de 60 MB.';
      error.hidden = false;
      fileInput.value = '';
      return;
    }

    clearAttachment();

    attachment = {
      file,
      nombre: file.name,
      tamano: formatSize(file.size),
      previewUrl: URL.createObjectURL(file),
    };

    renderAttachment();
    syncState();
  });

  function currentText() {
    return textarea.value.trim();
  }

  function grow() {
    textarea.style.height = 'auto';
    textarea.style.height = `${Math.min(textarea.scrollHeight || 24, 120)}px`;
  }

  function syncState() {
    const length = textarea.value.length;
    sendButton.disabled = disabled || (!currentText() && !attachment);
    counter.hidden = length < 3600;
    counter.textContent = `${length}/${MAX_LENGTH}`;
    grow();
  }

  textarea.addEventListener('input', () => {
    error.hidden = true;
    syncState();
    onDraft?.(textarea.value);
  });

  textarea.addEventListener('keydown', (event) => {
    if (event.key === 'Enter' && !event.shiftKey && !event.isComposing) {
      event.preventDefault();
      submit();
    }
  });

  const form = h(
    'form',
    { class: 'ps-message-composer', novalidate: true },
    attachmentHost,
    error,
    h(
      'div',
      { class: 'ps-message-composer__field' },
      attachButton,
      h('div', { class: 'ps-message-composer__input-wrap' }, textarea, counter),
      sendButton,
    ),
    fileInput,
  );

  function submit() {
    if (sendButton.disabled) {
      return;
    }

    error.hidden = true;
    error.textContent = '';

    onSubmit?.({
      texto: currentText(),
      // El archivo va tal cual: la pantalla lo sube y manda la URL definitiva.
      archivo: attachment ? attachment.file : null,
      nombreArchivo: attachment ? attachment.nombre : '',
    });
  }

  form.addEventListener('submit', (event) => {
    event.preventDefault();
    submit();
  });

  function setDisabled(next) {
    disabled = next;
    textarea.disabled = next;
    attachButton.disabled = next;
    sendButton.disabled = next || (!currentText() && !attachment);
  }

  setDisabled(disabled);
  syncState();

  return {
    element: form,
    textarea,
    setError(message = '') {
      error.textContent = message;
      error.hidden = !message;
    },
    setLoading(next) {
      form.classList.toggle('is-loading', next);
      setDisabled(next);
    },
    setDisabled,
    focus: () => textarea.focus(),
    reset() {
      textarea.value = '';
      clearAttachment();
      error.hidden = true;
      error.textContent = '';
      syncState();
      onDraft?.('');
    },
    getValue: () => textarea.value,
  };
}
