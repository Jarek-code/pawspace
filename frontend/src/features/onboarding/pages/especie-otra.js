import { createAuthCard } from '@/components/layout/auth-card.js';
import { createButton } from '@/components/primitives/button.js';
import { createCombobox } from '@/components/primitives/combobox.js';
import { createField } from '@/components/primitives/field.js';
import { createIcon } from '@/components/primitives/icon.js';
import { h } from '@/lib/dom.js';
import { getDraft, saveDraft } from '@/features/onboarding/draft.js';
import { OTHER_SPECIES } from '@/features/onboarding/species.js';
import { addSpecies } from '@/services/catalog.js';
import { createOnboardingLayout } from '@/features/onboarding/layout.js';

/**
 * D06b — Buscar otra especie en el catálogo.
 */
export function createPage({ router } = {}) {
  const draft = getDraft();
  let selected = OTHER_SPECIES.find((species) => species.value === draft.especie) || null;

  const combobox = createCombobox({
    label: 'Especie',
    placeholder: 'Busca otra especie',
    options: OTHER_SPECIES,
    value: selected?.value || '',
    emptyText: 'No encontramos esa especie en el catálogo.',
    toggleLabel: 'Mostrar especies',
    onChange: (option) => {
      selected = option;
      next.setDisabled(!option);
    },
  });

  // Si la especie no está en el catálogo se agrega aquí mismo: la persona no
  // puede quedarse sin terminar el registro esperando a soporte.
  const nombreNuevo = createField({
    label: 'Especie que falta',
    placeholder: 'Nombre de la especie',
    required: true,
  });

  const razaNueva = createField({
    label: 'Raza',
    placeholder: 'Opcional',
    optional: true,
  });

  const aviso = h('p', { class: 'ps-onboarding__support', role: 'status' });

  const agregar = createButton({
    label: 'Agregar especie',
    variant: 'secondary',
    size: 'lg',
    fullWidth: true,
    onClick: async () => {
      const nombre = nombreNuevo.input.value.trim();

      if (nombre.length < 2) {
        aviso.textContent = 'Escribe el nombre de la especie (dos letras o más).';
        return;
      }

      agregar.setDisabled(true);
      aviso.textContent = 'Agregando…';

      try {
        const creada = await addSpecies({ nombre, raza: razaNueva.input.value.trim() || null });
        selected = { value: creada.nombre, title: creada.nombre };
        // La raza escrita aquí viaja con el borrador: es la de la mascota.
        saveDraft({ especie: creada.nombre, raza: creada.raza || '' });
        next.setDisabled(false);
        aviso.textContent = `Agregamos ${creada.nombre}. Pulsa Continuar.`;
      } catch {
        aviso.textContent = 'No pudimos agregarla. Revisa el nombre e intenta de nuevo.';
      } finally {
        agregar.setDisabled(false);
      }
    },
  });

  const support = h(
    'div',
    { class: 'ps-onboarding__support' },
    h('p', { text: '¿No encuentras la especie? Agrégala al catálogo:' }),
    h(
      'div',
      { class: 'ps-onboarding__new-species' },
      nombreNuevo.element,
      razaNueva.element,
      agregar.element,
    ),
    aviso,
  );

  const back = createButton({
    label: 'Volver',
    variant: 'secondary',
    size: 'lg',
    iconLeft: createIcon('arrow-left', { size: 20 }),
    onClick: () => router.navigate('/onboarding/especie'),
  });

  const next = createButton({
    label: 'Continuar',
    size: 'lg',
    iconRight: createIcon('arrow-right', { size: 20 }),
    disabled: !selected,
    onClick: () => {
      if (!selected) {
        return;
      }

      saveDraft({ especie: selected.value });
      router.navigate('/onboarding/datos');
    },
  });

  const form = h(
    'form',
    {
      class: 'ps-onboarding__form',
      novalidate: true,
      onSubmit: (event) => {
        event.preventDefault();
        next.element.click();
      },
    },
    combobox.element,
    support,
    h(
      'div',
      { class: 'ps-onboarding__actions ps-onboarding__actions--split' },
      back.element,
      next.element,
    ),
  );

  const card = createAuthCard({
    title: '¿Qué especie es tu mascota?',
    subtitle: 'Busca en la lista o escribe el nombre.',
    children: form,
  });

  return createOnboardingLayout({ router, step: 1, card });
}
