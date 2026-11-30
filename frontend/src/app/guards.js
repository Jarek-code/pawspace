import {
  ensureActivePet,
  hasPendingTutorInvites,
  isOnboardingPath,
  needsOnboarding,
} from '@/app/landing.js';
import { getPendingVerification } from '@/lib/storage.js';
import { hasSession, isAdmin } from '@/services/auth.js';
import { syncActivePet } from '@/services/pets.js';

/**
 * Guards de navegación. Devuelven la ruta a la que hay que redirigir o null si
 * el acceso está permitido.
 */
export const guards = {
  guest() {
    if (!hasSession()) {
      return null;
    }

    if (isAdmin()) {
      return '/admin';
    }

    if (needsOnboarding()) {
      return hasPendingTutorInvites() ? '/ajustes/cuenta' : '/onboarding/especie';
    }

    return '/inicio';
  },
  auth() {
    // La mascota activa tiene que estar seleccionada en la sesión del servidor.
    // Se lanza sin esperar: la pantalla no debe quedarse en blanco por esto.
    syncActivePet().catch(() => {});
    if (!hasSession()) {
      const next = `${window.location.pathname}${window.location.search}`;
      return `/?next=${encodeURIComponent(next)}`;
    }

    ensureActivePet();

    if (needsOnboarding()) {
      const pathname = window.location.pathname.replace(/\/+$/, '') || '/';

      if (
        hasPendingTutorInvites() &&
        pathname !== '/ajustes/cuenta' &&
        !isOnboardingPath(pathname)
      ) {
        return '/ajustes/cuenta';
      }

      if (!hasPendingTutorInvites() && !isOnboardingPath(pathname)) {
        return '/onboarding/especie';
      }
    }

    return null;
  },
  admin() {
    if (!hasSession()) {
      const next = `${window.location.pathname}${window.location.search}`;
      return `/?next=${encodeURIComponent(next)}`;
    }

    return isAdmin() ? null : '/inicio';
  },
  pending() {
    return getPendingVerification() ? null : '/registro';
  },
};
