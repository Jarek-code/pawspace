import { ApiError } from '@/lib/errors.js';
import { getPendingVerification, setPendingVerification } from '@/lib/storage.js';

const LINK_TTL = 24 * 60 * 60 * 1000;

function normalizeEmail(value) {
  return String(value || '')
    .trim()
    .toLowerCase();
}

function isEmail(value) {
  return /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(value);
}

function newToken() {
  if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') {
    return crypto.randomUUID();
  }

  return `mock-${Date.now()}`;
}

function assertEmail(value, field = 'correo') {
  const email = normalizeEmail(value);

  if (!isEmail(email)) {
    throw new ApiError('Escribe un correo válido.', 422, {
      detail: `El ${field} no tiene un formato válido`,
    });
  }

  return email;
}

export function resendVerification({ email } = {}) {
  const normalized = assertEmail(email);
  const pending = getPendingVerification();

  if (pending) {
    setPendingVerification({
      ...pending,
      email: normalized,
      token: newToken(),
      sentAt: Date.now(),
    });
  }

  return {
    mensaje: 'Correo reenviado',
    reenviado_en: new Date().toISOString(),
  };
}

export function changeVerificationEmail({ email_actual, email_nuevo } = {}) {
  const actual = assertEmail(email_actual, 'correo actual');
  const nuevo = assertEmail(email_nuevo, 'correo nuevo');

  if (actual === nuevo) {
    throw new ApiError('El correo nuevo debe ser diferente.', 422, {
      detail: 'El correo no cambió',
    });
  }

  const pending = getPendingVerification();

  if (!pending) {
    throw new ApiError('No hay una verificación pendiente.', 400, {
      detail: 'Verificación inexistente',
    });
  }

  setPendingVerification({
    ...pending,
    email: nuevo,
    token: newToken(),
    sentAt: Date.now(),
  });

  return {
    mensaje: 'Correo actualizado',
    email: nuevo,
  };
}

export function confirmVerification(token) {
  const pending = getPendingVerification();

  if (!pending) {
    throw new ApiError('No hay una verificación pendiente.', 400, {
      detail: 'Verificación inexistente',
    });
  }

  if (!token || token !== pending.token) {
    throw new ApiError('El enlace no es válido.', 400, {
      detail: 'Token inválido',
    });
  }

  if (Date.now() - Number(pending.sentAt || 0) > LINK_TTL) {
    throw new ApiError('El enlace venció.', 410, {
      detail: 'Token vencido',
    });
  }

  const now = Date.now();

  return {
    nombre: pending.nombre || 'Sofía Ramírez',
    email: pending.email,
    verificado: true,
    token_acceso: `mock.verify.${now}`,
    token_tipo: 'bearer',
    sesion_id: `ses_verify_${now}`,
  };
}
