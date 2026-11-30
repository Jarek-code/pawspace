import { currentSession } from '@/services/auth.js';
import { nameFromEmail } from '@/lib/people.js';
import { setActivePet } from '@/lib/storage.js';
import {
  addTutorToPet,
  getPetById,
  isPrincipalTutor,
  listTutors,
  removeTutorFromPet,
} from '@/services/pets.js';

const INVITES_KEY = 'pawspace.tutorInvites';
const MAX_TUTORS = 5;
const INVITE_TTL = 7 * 24 * 60 * 60 * 1000;

function readInvites() {
  try {
    const value = localStorage.getItem(INVITES_KEY);
    return value ? JSON.parse(value) : [];
  } catch {
    return [];
  }
}

function writeInvites(invites) {
  try {
    localStorage.setItem(INVITES_KEY, JSON.stringify(invites));
  } catch {
    // Sin almacenamiento, la invitación dura lo que la pestaña.
  }
}

function normalizeEmail(value) {
  return String(value || '')
    .trim()
    .toLowerCase();
}

function isEmail(value) {
  return /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(value);
}

function currentEmail() {
  return normalizeEmail(currentSession().email);
}

function currentName() {
  return currentSession().nombre || nameFromEmail(currentEmail());
}

function isExpired(invite) {
  const expires = Date.parse(invite.expiraEn || '');
  return Number.isNaN(expires) ? true : expires <= Date.now();
}

function petOf(invite) {
  return getPetById(invite.mascotaId);
}

/**
 * Invita a una persona por correo. Solo el tutor principal puede invitar.
 * La invitación queda pendiente 7 días y no agrega a nadie hasta que se acepte.
 */
export function inviteTutor(petId, rawEmail) {
  const email = normalizeEmail(rawEmail);
  const pet = getPetById(petId);
  const from = currentEmail();

  if (!pet) {
    throw new Error('Esa mascota ya no existe.');
  }

  if (!isPrincipalTutor(pet, from)) {
    throw new Error('Solo el tutor principal puede invitar a otras personas.');
  }

  if (!isEmail(email)) {
    throw new Error('Escribe un correo electrónico válido.');
  }

  if (email === from) {
    throw new Error('Tú ya eres tutor de esta mascota.');
  }

  if (listTutors(pet).some((tutor) => normalizeEmail(tutor.email) === email)) {
    throw new Error('Esa persona ya es tutora de la mascota.');
  }

  if (listTutors(pet).length >= MAX_TUTORS) {
    throw new Error(`Una mascota puede tener como máximo ${MAX_TUTORS} tutores.`);
  }

  const invites = readInvites();
  const duplicate = invites.find(
    (invite) =>
      invite.estado === 'PENDIENTE' &&
      invite.mascotaId === petId &&
      normalizeEmail(invite.email) === email &&
      !isExpired(invite),
  );

  if (duplicate) {
    throw new Error('Ya hay una invitación pendiente para ese correo.');
  }

  const invite = {
    id: `inv_${Date.now()}_${Math.random().toString(36).slice(2, 8)}`,
    mascotaId: pet.id,
    mascotaNombre: pet.nombre,
    mascotaHandle: `@${pet.usuario}`,
    email,
    invitadorEmail: from,
    invitadorNombre: currentName(),
    estado: 'PENDIENTE',
    creadoEn: new Date().toISOString(),
    expiraEn: new Date(Date.now() + INVITE_TTL).toISOString(),
  };

  invites.push(invite);
  writeInvites(invites);
  return invite;
}

export function listPendingInvites(email = currentEmail()) {
  const target = normalizeEmail(email);

  if (!target) {
    return [];
  }

  return readInvites().filter(
    (invite) =>
      invite.estado === 'PENDIENTE' &&
      normalizeEmail(invite.email) === target &&
      !isExpired(invite),
  );
}

export function acceptTutorInvite(id) {
  const invites = readInvites();
  const index = invites.findIndex((invite) => invite.id === id);
  const invite = invites[index];

  if (!invite || normalizeEmail(invite.email) !== currentEmail()) {
    throw new Error('Esa invitación ya no está disponible.');
  }

  if (invite.estado !== 'PENDIENTE' || isExpired(invite)) {
    throw new Error('Esa invitación ya venció.');
  }

  const pet = petOf(invite);

  if (!pet) {
    throw new Error('La mascota de esa invitación ya no existe.');
  }

  addTutorToPet(pet.id, {
    email: invite.email,
    nombre: currentName(),
  });

  invites[index] = {
    ...invite,
    estado: 'ACEPTADA',
    respondidoEn: new Date().toISOString(),
  };
  writeInvites(invites);
  return invites[index];
}

export function rejectTutorInvite(id) {
  const invites = readInvites();
  const index = invites.findIndex((invite) => invite.id === id);
  const invite = invites[index];

  if (!invite || normalizeEmail(invite.email) !== currentEmail()) {
    throw new Error('Esa invitación ya no está disponible.');
  }

  invites[index] = {
    ...invite,
    estado: 'RECHAZADA',
    respondidoEn: new Date().toISOString(),
  };
  writeInvites(invites);
  return invites[index];
}

export function removeTutor(petId, tutorEmail) {
  const pet = getPetById(petId);
  const from = currentEmail();
  const target = normalizeEmail(tutorEmail);

  if (!pet) {
    throw new Error('Esa mascota ya no existe.');
  }

  if (!isPrincipalTutor(pet, from)) {
    throw new Error('Solo el tutor principal puede quitar a otros tutores.');
  }

  if (target === from) {
    throw new Error('Para salir de la tutoría usa la opción «Salir».');
  }

  const next = removeTutorFromPet(petId, target);
  setActivePet(null, target);
  return next;
}

export function leavePet(petId) {
  const pet = getPetById(petId);
  const from = currentEmail();

  if (!pet) {
    throw new Error('Esa mascota ya no existe.');
  }

  if (!listTutors(pet).some((tutor) => normalizeEmail(tutor.email) === from)) {
    throw new Error('No eres tutor de esta mascota.');
  }

  const next = removeTutorFromPet(petId, from);
  setActivePet(null, from);
  return next;
}

export { MAX_TUTORS };
