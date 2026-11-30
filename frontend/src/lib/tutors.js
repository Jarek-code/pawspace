import { shortPersonName } from '@/lib/people.js';

function createdAt(tutor) {
  const value = Date.parse(tutor?.creadoEn || '');
  return Number.isNaN(value) ? 0 : value;
}

/**
 * Normaliza la lista de tutores de un perfil. Acepta el formato nuevo
 * (`tutores: []`) y el campo único antiguo (`tutor`). El orden es por
 * `creadoEn`: el primero es el tutor principal.
 */
export function normalizeTutors(profileOrTutors) {
  const raw = Array.isArray(profileOrTutors) ? profileOrTutors : profileOrTutors?.tutores;

  if (Array.isArray(raw) && raw.length > 0) {
    return [...raw]
      .map((tutor) => ({
        email: String(tutor?.email || '').toLowerCase(),
        nombre: String(tutor?.nombre || '').trim() || 'Persona',
        creadoEn: tutor?.creadoEn || '',
      }))
      .sort((a, b) => createdAt(a) - createdAt(b));
  }

  const legacy = profileOrTutors?.tutor;

  if (legacy?.nombre) {
    return [
      {
        email: String(legacy.email || '').toLowerCase(),
        nombre: String(legacy.nombre),
        creadoEn: '',
      },
    ];
  }

  return [];
}

export function principalTutor(tutors) {
  return normalizeTutors(tutors)[0] || null;
}

/**
 * Texto compacto para cabecera y ficha: principal + cuántos hay además.
 * Ejemplo: «Sofía R. · 2 tutores más».
 */
export function tutorSummary(profileOrTutors) {
  const tutors = normalizeTutors(profileOrTutors);
  const principal = tutors[0];

  if (!principal) {
    return '';
  }

  const name = shortPersonName(principal.nombre);
  const extra = tutors.length - 1;

  if (extra <= 0) {
    return name;
  }

  return `${name} · ${extra} ${extra === 1 ? 'tutor más' : 'tutores más'}`;
}
