import { get, post } from '@/services/http.js';

/**
 * Servicio de verificación de correo.
 *
 * El registro crea la cuenta sin sesión. Mientras el backend no exponga el
 * flujo real, estos endpoints se resuelven en mocks.
 */
export function resendVerification(email) {
  return post('/verificacion/reenviar', { email }, { auth: false });
}

export function changeVerificationEmail({ emailActual, emailNuevo }) {
  return post(
    '/verificacion/cambiar-correo',
    {
      email_actual: emailActual,
      email_nuevo: emailNuevo,
    },
    { auth: false },
  );
}

export function confirmVerification(token) {
  return get(`/verificacion/confirmar?token=${encodeURIComponent(token)}`, { auth: false });
}
