import { createAlert } from '@/components/primitives/alert.js';
import { createAvatar } from '@/components/primitives/avatar.js';
import { subirImagen } from '@/services/attachments.js';
import { createButton } from '@/components/primitives/button.js';
import { createCombobox } from '@/components/primitives/combobox.js';
import { createDropzone } from '@/components/primitives/dropzone.js';
import {
  createField,
  createSelectField,
  createTextareaField,
} from '@/components/primitives/field.js';
import { h } from '@/lib/dom.js';
import { breedsForSpecies } from '@/features/onboarding/breeds.js';
import { OTHER_SPECIES, SPECIES } from '@/features/onboarding/species.js';
import { messages, validatePetName, validateUsername } from '@/features/auth/validation.js';

const SPECIES_VALUES = [
  ...SPECIES.map((item) => item.value).filter((value) => value !== 'Otra'),
  ...OTHER_SPECIES.map((item) => item.value),
];

/**
 * CMP-61 — EditProfileForm.
 * Edita identidad, portada, biografía y privacidad. La portada usa el mock
 * mientras el backend no expone `foto_portada_url`.
 */
export function createEditProfileForm({
  profile,
  onSubmit = null,
  onCancel = null,
  onPreview = null,
} = {}) {
  const alert = createAlert();

  const coverDropzone = createDropzone({
    label: 'Foto de portada',
    help: 'JPEG o PNG, máximo 5 MB. Se muestra como banner en tu perfil.',
    onChange: () => emitPreview(),
  });

  const dropzone = createDropzone({
    label: 'Foto de perfil',
    help: 'JPEG o PNG, máximo 5 MB. Se recorta en círculo.',
    onChange: () => emitPreview(),
  });

  const nombreField = createField({
    name: 'nombre',
    label: 'Nombre',
    value: profile.nombre,
    required: true,
    requiredMark: true,
    onInput: () => nombreField.clearError(),
  });

  const usuarioField = createField({
    name: 'usuario',
    label: 'Nombre de usuario',
    value: profile.handle.replace(/^@/, ''),
    maxlength: 30,
    required: true,
    requiredMark: true,
    help: 'Así te encuentran. Letras, números, punto o guion bajo.',
    onInput: () => usuarioField.clearError(),
  });

  const speciesOptions = [...new Set([...SPECIES_VALUES, profile.especie].filter(Boolean))].map(
    (value) => ({ value, label: value }),
  );

  // La especie también se puede escribir: el backend la crea si no existe.
  const especieField = createCombobox({
    id: 'especie',
    label: 'Especie',
    placeholder: 'Busca una especie o escríbela',
    options: speciesOptions,
    value: profile.especie || '',
    emptyText: 'No está en el catálogo: se agrega al guardar.',
    allowCustom: true,
    toggleLabel: 'Mostrar especies',
  });

  const razaField = createCombobox({
    id: 'raza',
    label: 'Raza',
    placeholder: 'Busca una raza o escríbela',
    options: breedsForSpecies(profile.especie || ''),
    value: profile.raza || '',
    emptyText: 'No está en el catálogo: se agrega al guardar.',
    optional: true,
    allowCustom: true,
    toggleLabel: 'Mostrar razas',
  });

  function syncBreeds(species, current = '') {
    razaField.setValue(current);
  }

  syncBreeds(profile.especie, profile.raza);
  especieField.input.addEventListener('input', () => syncBreeds(especieField.getValue(), ''));

  const sexoField = createSelectField({
    name: 'sexo',
    label: 'Sexo',
    value: profile.sexo,
    options: [
      { value: 'Hembra', label: 'Hembra' },
      { value: 'Macho', label: 'Macho' },
      { value: 'No especificado', label: 'No especificado' },
    ],
    placeholder: 'Sin especificar',
    optional: true,
  });

  const birthField = createField({
    name: 'fechaNacimiento',
    label: 'Fecha de nacimiento',
    type: 'date',
    value: profile.fechaNacimiento || '',
    optional: true,
  });
  birthField.input.max = new Date().toISOString().slice(0, 10);

  const bioField = createTextareaField({
    name: 'bio',
    label: 'Biografía',
    value: profile.bio || '',
    placeholder: 'Cuenta algo sobre tu mascota.',
    rows: 4,
    maxlength: 1000,
    optional: true,
    help: 'Máximo 1000 caracteres.',
  });

  const privacyField = createSelectField({
    name: 'privacidad',
    label: 'Privacidad del perfil',
    value: profile.privacidad || 'publico',
    options: [
      { value: 'publico', label: 'Público: cualquiera puede ver el perfil' },
      { value: 'privado', label: 'Privado: solo seguidores aprobados' },
    ],
  });

  const cancel = createButton({
    label: 'Cancelar',
    variant: 'ghost',
    size: 'md',
    onClick: onCancel,
  });

  const save = createButton({
    label: 'Guardar cambios',
    type: 'submit',
    size: 'md',
  });

  function emitPreview(extra = {}) {
    onPreview?.({
      nombre: nombreField.getValue().trim() || profile.nombre,
      usuario: usuarioField.getValue().trim() || profile.handle.replace(/^@/, ''),
      bio: bioField.getValue().trim(),
      especie: especieField.getValue(),
      raza: razaField.getValue(),
      fechaNacimiento: birthField.getValue(),
      avatar: dropzone.getPreviewUrl() || profile.avatar || null,
      portada: coverDropzone.getPreviewUrl() || profile.portada || null,
      ...extra,
    });
  }

  nombreField.input.addEventListener('input', () => emitPreview());
  usuarioField.input.addEventListener('input', () => emitPreview());
  bioField.input.addEventListener('input', () => emitPreview());
  especieField.input.addEventListener('input', () => emitPreview());
  razaField.input.addEventListener('input', () => emitPreview());
  birthField.input.addEventListener('change', () => emitPreview());

  const form = h(
    'form',
    {
      class: 'ps-edit-profile',
      novalidate: true,
      onSubmit: async (event) => {
        event.preventDefault();
        alert.hide();
        nombreField.clearError();
        usuarioField.clearError();

        const nombre = nombreField.getValue().trim();
        const usuario = usuarioField.getValue().trim();
        const nameError = validatePetName(nombre);
        const usernameError = validateUsername(usuario);

        if (nameError) {
          nombreField.setError(nameError);
        }

        if (usernameError) {
          usuarioField.setError(usernameError);
        }

        if (nameError || usernameError) {
          (nameError ? nombreField : usuarioField).focus();
          return;
        }

        save.setLoading(true);

        try {
          const file = dropzone.getFile();
          const coverFile = coverDropzone.getFile();
          // La imagen se comprime y se sube: en el perfil queda su URL.
          const avatar = file
            ? (await subirImagen(file, { maxLado: 512, maxBytes: 400 * 1024 })).url
            : profile.avatar || null;
          const portada = coverFile
            ? (await subirImagen(coverFile, { maxLado: 1440, maxBytes: 1024 * 1024 })).url
            : profile.portada || null;

          await onSubmit?.({
            nombre,
            usuario,
            especie: especieField.getValue(),
            raza: razaField.getValue(),
            sexo: sexoField.getValue(),
            fechaNacimiento: birthField.getValue(),
            bio: bioField.getValue().trim(),
            privacidad: privacyField.getValue(),
            avatar,
            portada,
          });
        } catch (error) {
          alert.show('No pudimos guardar los cambios', error?.message || messages.network);
          alert.focus();
        } finally {
          save.setLoading(false);
        }
      },
    },
    alert.element,
    h(
      'section',
      { class: 'ps-edit-profile__section' },
      h('h2', { class: 'ps-edit-profile__title', text: 'Portada' }),
      h(
        'p',
        { class: 'ps-edit-profile__section-copy' },
        'La portada es la imagen grande que aparece detrás del avatar.',
      ),
      coverDropzone.element,
    ),
    h(
      'section',
      { class: 'ps-edit-profile__section' },
      h('h2', { class: 'ps-edit-profile__title', text: 'Identidad' }),
      h(
        'div',
        { class: 'ps-edit-profile__avatar' },
        createAvatar({
          name: profile.nombre,
          src: profile.avatar,
          size: 'lg',
        }),
        h(
          'div',
          { class: 'ps-edit-profile__avatar-copy' },
          h('p', { class: 'ps-edit-profile__avatar-title', text: 'Foto de tu mascota' }),
          h('p', {
            class: 'ps-edit-profile__avatar-help',
            text: 'Una foto clara y reciente ayuda a que la reconozcan.',
          }),
        ),
      ),
      dropzone.element,
      h('div', { class: 'ps-edit-profile__grid' }, nombreField.element, usuarioField.element),
    ),
    h(
      'section',
      { class: 'ps-edit-profile__section' },
      h('h2', { class: 'ps-edit-profile__title', text: 'Sobre tu mascota' }),
      h(
        'div',
        { class: 'ps-edit-profile__grid' },
        especieField.element,
        razaField.element,
        sexoField.element,
        birthField.element,
      ),
      bioField.element,
    ),
    h(
      'section',
      { class: 'ps-edit-profile__section' },
      h('h2', { class: 'ps-edit-profile__title', text: 'Privacidad' }),
      privacyField.element,
    ),
    h('div', { class: 'ps-edit-profile__actions' }, cancel.element, save.element),
  );

  return { element: form, save };
}
