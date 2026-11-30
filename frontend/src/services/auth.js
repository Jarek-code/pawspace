import { clearSession, getSession, setSession } from '@/lib/storage.js';
import { post } from '@/services/http.js';

/**
 * Servicio de autenticación de la persona.
 * La mascota activa se elige después del login; no se maneja aquí.
 */
export async function login({ email, password, remember = false }) {
  const data = await post(
    '/usuarios/login',
    {
      email: email.trim(),
      contrasena: password,
    },
    { auth: false },
  );

  setSession({ ...data, email: email.trim() }, remember);

  // Cada inicio de sesión abre una SESION nueva con la mascota activa vacía: si
  // la persona ya tenía mascota, hay que volver a seleccionarla antes de que las
  // pantallas pidan datos, o responderán 403.
  try {
    const { hidratarMascotas, syncActivePet } = await import('@/services/pets.js');

    // La lista del servidor primero: si la cuenta ya tiene mascotas, no debe
    // volver a pedir el onboarding.
    await hidratarMascotas(email.trim());
    await syncActivePet();
  } catch {
    // Si falla, el guard lo reintenta; entrar no debe bloquearse por esto.
  }

  return data;
}

export async function register({ nombre, email, password }) {
  return post(
    '/usuarios/registro',
    {
      nombre: nombre.trim(),
      email: email.trim(),
      contrasena: password,
    },
    { auth: false },
  );
}

/**
 * La API de registro no devuelve tokens; después de crear la cuenta se inicia
 * sesión con las mismas credenciales para continuar al onboarding.
 */
export async function registerAndLogin({ nombre, email, password, remember = false }) {
  await register({ nombre, email, password });
  return login({ email, password, remember });
}

export function logout() {
  clearSession();
}

export function hasSession() {
  return Boolean(getSession().token);
}

/**
 * Marca local de administración. El backend sigue siendo la autoridad: este
 * dato solo decide qué shell mostrar y nunca sustituye la validación remota.
 */
export function isAdmin() {
  return Boolean(getSession().esAdmin);
}

export function currentSession() {
  return getSession();
}
