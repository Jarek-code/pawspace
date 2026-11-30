import { createAvatar } from '@/components/primitives/avatar.js';
import { h } from '@/lib/dom.js';
import { formatAge } from '@/lib/format.js';

/**
 * Vista previa de D18/M11. Refleja los campos editables sin guardar.
 */
export function createProfilePreview(profile) {
  // La portada se crea sólo cuando hay imagen: un <img> sin src queda como
  // recurso roto en el documento.
  const coverHost = h('div', { class: 'ps-preview__cover' });
  coverHost.hidden = true;
  const avatarHost = h('div', { class: 'ps-preview__avatar' });
  const name = h('h2', { class: 'ps-preview__name' });
  const handle = h('p', { class: 'ps-preview__handle' });
  const meta = h('p', { class: 'ps-preview__meta' });
  const bio = h('p', { class: 'ps-preview__bio' });

  const element = h(
    'section',
    { class: 'ps-rail__card ps-preview', attrs: { 'aria-label': 'Vista previa del perfil' } },
    h('h2', { class: 'ps-rail__title', text: 'Vista previa' }),
    coverHost,
    avatarHost,
    name,
    handle,
    meta,
    bio,
  );

  function update(next) {
    const portada = next.portada || profile.portada || null;

    const imagen = coverHost.querySelector('img');

    if (portada) {
      if (imagen) {
        imagen.src = portada;
      } else {
        coverHost.prepend(
          h('img', {
            class: 'ps-preview__cover-img',
            src: portada,
            alt: '',
            width: 1200,
            height: 300,
          }),
        );
      }

      coverHost.hidden = false;
    } else {
      imagen?.remove();
      coverHost.hidden = true;
    }

    avatarHost.replaceChildren(
      createAvatar({ name: next.nombre || profile.nombre, src: next.avatar, size: 'lg' }),
    );
    name.textContent = next.nombre || profile.nombre;
    handle.textContent = next.usuario ? `@${next.usuario}` : profile.handle;
    meta.textContent = [next.especie || profile.especie, next.raza || profile.raza]
      .filter(Boolean)
      .join(' · ');
    bio.textContent = next.bio || 'Tu biografía aparecerá aquí.';
    bio.classList.toggle('is-empty', !next.bio);
    const age = formatAge(next.fechaNacimiento || profile.fechaNacimiento);

    if (age !== 'Edad no indicada') {
      meta.textContent = `${meta.textContent}${meta.textContent ? ' · ' : ''}${age}`;
    }
  }

  update(profile);

  return { element, update };
}
