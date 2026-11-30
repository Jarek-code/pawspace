import { clearSession, getSession, setSession } from '@/lib/storage.js';
import { get, post } from '@/services/http.js';

/**
 * Trae de la API los datos de la persona que el shell necesita pintar (nombre,
 * handle y foto) y los guarda en la sesión. Sin esto, el icono de cuenta sólo
 * puede mostrar la inicial del correo.
 */
export async function refreshAccount() {
  const session = getSession();

  if (!session.token) {
    return null;
  }

  const recordar = (() => {
    try {
      return Boolean(localStorage.getItem('pawspace.token'));
    } catch {
      return false;
    }
  })();

  try {
    const yo = await get('/usuarios/yo');

    setSession(
      {
        token_acceso: session.token,
        token_tipo: session.tokenType,
        sesion_id: session.sessionId,
        email: yo.email || session.email,
        nombre: yo.nombre || session.nombre,
        handle: yo.handle || '',
        avatar: yo.avatar || '',
        es_admin: yo.es_admin,
      },
      // Se respeta dónde estaba el token: si vive en localStorage, la sesión
      // se mantiene; si no, sigue en la pestaña.
      recordar,
    );

    return yo;
  } catch {
    return null;
  }
}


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

  // La foto y el handle de la persona no vienen en el login: se piden aparte.
  await refreshAccount();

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

  // Al salir de la sesión se cierra el canal de avisos en vivo: sin sesión no
  // hay a quién avisar y el servidor no debe quedarse con la conexión abierta.
  import('@/services/messages.js')
    .then((modulo) => modulo.cerrarAvisos())
    .catch(() => {});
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
