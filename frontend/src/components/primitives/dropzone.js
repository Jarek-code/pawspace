import { h } from '@/lib/dom.js';
import { createIcon } from './icon.js';

let dropzoneCounter = 0;

function formatSize(bytes) {
  if (bytes >= 1024 * 1024) {
    return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  }

  return `${Math.ceil(bytes / 1024)} KB`;
}

/**
 * CMP-20 — FileUpload.
 * Dropzone con vista previa, validación de tipo y tamaño, y limpieza de la URL
 * temporal. El input es real y se mantiene accesible.
 */
export function createDropzone({
  label = 'Foto de perfil',
  help = 'JPEG o PNG. Si pesa mucho, se comprime antes de subirla.',
  accept = 'image/png,image/jpeg',
  // Tope sólo de cordura: la foto se comprime antes de subirla, así que un
  // archivo de 20 MB de un móvil entra sin problema. El límite real lo pone la
  // compresión, no el tamaño de origen.
  maxSize = 60 * 1024 * 1024,
  onChange = null,
} = {}) {
  dropzoneCounter += 1;
  const id = `ps-dropzone-${dropzoneCounter}`;
  const messageId = `${id}-message`;
  const helpId = `${id}-help`;

  let file = null;
  let previewUrl = '';

  const input = h('input', {
    class: 'ps-dropzone__input',
    type: 'file',
    id,
    accept,
    attrs: {
      'aria-describedby': `${messageId} ${helpId}`,
    },
  });

  const prompt = h(
    'span',
    { class: 'ps-dropzone__prompt' },
    h(
      'span',
      { class: 'ps-dropzone__icon', 'aria-hidden': 'true' },
      createIcon('upload', { size: 24 }),
    ),
    h('span', {
      class: 'ps-dropzone__title',
      text: 'Arrastra una imagen o haz clic para elegirla',
    }),
  );

  const preview = h(
    'span',
    { class: 'ps-dropzone__preview' },
    h('span', { class: 'ps-dropzone__file' }),
    h(
      'button',
      {
        class: 'ps-dropzone__remove',
        type: 'button',
        attrs: { 'aria-label': 'Quitar imagen' },
        onClick: (event) => {
          event.preventDefault();
          reset();
        },
      },
      createIcon('x', { size: 16 }),
    ),
  );
  preview.hidden = true;

  const message = h('p', {
    class: 'ps-field__message',
    id: messageId,
    attrs: { role: 'alert' },
  });

  const zone = h('label', { class: 'ps-dropzone__zone', for: id }, input, prompt, preview);

  const element = h(
    'div',
    { class: 'ps-dropzone' },
    label ? h('p', { class: 'ps-field__label', text: label }) : null,
    zone,
    h('p', { class: 'ps-field__help', id: helpId, text: help }),
    message,
  );

  function setError(text) {
    element.classList.add('is-invalid');
    zone.classList.add('is-invalid');
    message.textContent = text;
  }

  function clearError() {
    element.classList.remove('is-invalid');
    zone.classList.remove('is-invalid');
    message.textContent = '';
  }

  function clearPreview() {
    if (previewUrl) {
      URL.revokeObjectURL(previewUrl);
      previewUrl = '';
    }

    // Sin `src` la imagen queda como recurso roto: se retira del documento y se
    // vuelve a crear cuando hay algo que mostrar.
    preview.querySelector('img')?.remove();
    preview.querySelector('.ps-dropzone__file').textContent = '';
  }

  function reset() {
    file = null;
    input.value = '';
    clearPreview();
    preview.hidden = true;
    prompt.hidden = false;
    clearError();

    if (onChange) {
      onChange(null);
    }
  }

  function acceptFile(nextFile) {
    clearError();

    if (!nextFile) {
      return;
    }

    const allowed = accept.split(',').map((type) => type.trim());

    if (!allowed.includes(nextFile.type)) {
      setError('Elige una imagen JPG o PNG.');
      input.value = '';
      return;
    }

    if (nextFile.size > maxSize) {
      setError(
        `La imagen pesa ${formatSize(nextFile.size)}. El máximo es ${formatSize(maxSize)}; ` +
          'las fotos grandes se comprimen al subirlas.',
      );
      input.value = '';
      return;
    }

    clearPreview();
    file = nextFile;
    previewUrl = URL.createObjectURL(nextFile);

    const imagen = h('img', {
      class: 'ps-dropzone__image',
      src: previewUrl,
      alt: '',
      width: 96,
      height: 96,
    });
    preview.prepend(imagen);
    preview.querySelector('.ps-dropzone__file').textContent = nextFile.name;
    preview.hidden = false;
    prompt.hidden = true;

    if (onChange) {
      onChange(nextFile);
    }
  }

  input.addEventListener('change', () => acceptFile(input.files?.[0] || null));

  zone.addEventListener('dragover', (event) => {
    event.preventDefault();
    zone.classList.add('is-dragging');
  });

  zone.addEventListener('dragleave', () => zone.classList.remove('is-dragging'));

  zone.addEventListener('drop', (event) => {
    event.preventDefault();
    zone.classList.remove('is-dragging');
    acceptFile(event.dataTransfer?.files?.[0] || null);
  });

  return {
    element,
    input,
    getFile: () => file,
    getPreviewUrl: () => previewUrl,
    reset,
    setError,
    clearError,
  };
}
