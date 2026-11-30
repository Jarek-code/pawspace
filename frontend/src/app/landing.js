import { currentSession, isAdmin } from '@/services/auth.js';
import { activatePet, getCurrentPet, listPets } from '@/services/pets.js';
import { listPendingInvites } from '@/services/tutors.js';

function sessionEmail() {
  return currentSession().email;
}

export function petsForSession() {
  const email = sessionEmail();
  return email ? listPets(email) : [];
}

export function ensureActivePet(email = sessionEmail()) {
  if (!email) {
    return null;
  }

  const active = getCurrentPet();

  if (active) {
    return active;
  }

  const [first] = listPets(email);

  if (!first) {
    return null;
  }

  activatePet(first);
  return first;
}

export function hasPendingTutorInvites(email = sessionEmail()) {
  return Boolean(email) && listPendingInvites(email).length > 0;
}

export function needsOnboarding(email = sessionEmail()) {
  return Boolean(email) && !isAdmin() && listPets(email).length === 0;
}

export function needsTutorInbox(email = sessionEmail()) {
  return needsOnboarding(email) && hasPendingTutorInvites(email);
}

/**
 * Destino después de iniciar sesión. El admin entra siempre al panel; una
 * cuenta normal sin mascotas va al onboarding y, si ya tiene mascotas pero
 * ninguna activa, se activa la primera y entra al feed.
 */
export function resolveLoginDestination({ next = null } = {}) {
  const session = currentSession();

  if (!session.token) {
    return '/';
  }

  if (isAdmin()) {
    return next || '/admin';
  }

  const pets = petsForSession();

  if (pets.length === 0) {
    return hasPendingTutorInvites(session.email) ? '/ajustes/cuenta' : '/onboarding/especie';
  }

  ensureActivePet();

  return next || '/inicio';
}

export function isOnboardingPath(pathname) {
  const clean = String(pathname || '').replace(/\/+$/, '') || '/';
  return clean === '/elegir-mascota' || clean.startsWith('/onboarding');
}
