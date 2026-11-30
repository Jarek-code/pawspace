/**
 * Almacenamiento de sesión, tema y mascota activa.
 *
 * La sesión vive en localStorage si la persona marcó "Mantener sesión
 * iniciada"; si no, en sessionStorage. Nunca se guarda la contraseña.
 * Los accesos se protegen con try/catch para navegadores con almacenamiento
 * restringido.
 */

const KEYS = {
  token: 'pawspace.token',
  tokenType: 'pawspace.token_tipo',
  sessionId: 'pawspace.sesion',
  email: 'pawspace.email',
  nombre: 'pawspace.nombre',
  handle: 'pawspace.handle',
  avatar: 'pawspace.avatar',
  admin: 'pawspace.es_admin',
  theme: 'pawspace.theme',
  activePet: 'pawspace.activePet',
  pendingVerification: 'pawspace.pendingVerification',
};

function safeGet(storage, key) {
  try {
    return storage.getItem(key);
  } catch {
    return null;
  }
}

function safeSet(storage, key, value) {
  try {
    storage.setItem(key, value);
  } catch {
    // Sin almacenamiento disponible la sesión dura lo que la pestaña.
  }
}

function safeRemove(storage, key) {
  try {
    storage.removeItem(key);
  } catch {
    // Nada que limpiar.
  }
}

function readFrom(storage, key) {
  return safeGet(storage, key);
}

function clearStorage(storage) {
  for (const key of Object.values(KEYS)) {
    safeRemove(storage, key);
  }
}

export function setSession(
  { token_acceso, token_tipo, sesion_id, email, nombre, handle, avatar, es_admin },
  remember = false,
) {
  const previousAdmin =
    safeGet(sessionStorage, KEYS.admin) || safeGet(localStorage, KEYS.admin) || '0';
  const destination = remember ? localStorage : sessionStorage;
  const other = remember ? sessionStorage : localStorage;
  const adminValue = es_admin === undefined ? previousAdmin : es_admin ? '1' : '0';

  clearStorage(other);

  safeSet(destination, KEYS.token, token_acceso || '');
  safeSet(destination, KEYS.tokenType, token_tipo || 'bearer');
  safeSet(destination, KEYS.sessionId, sesion_id || '');
  safeSet(destination, KEYS.email, email || '');
  safeSet(destination, KEYS.nombre, nombre || '');
  safeSet(destination, KEYS.handle, handle || '');
  safeSet(destination, KEYS.avatar, avatar || '');
  safeSet(destination, KEYS.admin, adminValue);
  safeRemove(destination, KEYS.pendingVerification);
}

export function getSession() {
  const token = readFrom(sessionStorage, KEYS.token) || readFrom(localStorage, KEYS.token);
  const storage = readFrom(sessionStorage, KEYS.token) ? sessionStorage : localStorage;

  return {
    token,
    tokenType: readFrom(storage, KEYS.tokenType) || 'bearer',
    sessionId: readFrom(storage, KEYS.sessionId),
    email: readFrom(storage, KEYS.email),
    nombre: readFrom(storage, KEYS.nombre) || '',
    handle: readFrom(storage, KEYS.handle) || '',
    avatar: readFrom(storage, KEYS.avatar) || '',
    esAdmin: readFrom(storage, KEYS.admin) === '1',
  };
}

export function getToken() {
  return getSession().token;
}

export function clearSession() {
  clearStorage(localStorage);
  clearStorage(sessionStorage);
}

export function setPendingVerification({ nombre = '', email = '', token = '', sentAt = 0 } = {}) {
  const value = JSON.stringify({
    nombre,
    email,
    token,
    sentAt: Number(sentAt) || Date.now(),
  });

  safeSet(sessionStorage, KEYS.pendingVerification, value);
}

export function getPendingVerification() {
  const value = safeGet(sessionStorage, KEYS.pendingVerification);

  if (!value) {
    return null;
  }

  try {
    return JSON.parse(value);
  } catch {
    return null;
  }
}

export function clearPendingVerification() {
  safeRemove(sessionStorage, KEYS.pendingVerification);
}

export function getTheme() {
  const theme = safeGet(localStorage, KEYS.theme);
  return theme === 'dark' ? 'dark' : 'light';
}

export function setTheme(theme) {
  safeSet(localStorage, KEYS.theme, theme === 'dark' ? 'dark' : 'light');
}

function activePetKey(email) {
  const normalized = String(email || '')
    .trim()
    .toLowerCase();

  return normalized ? `${KEYS.activePet}:${normalized}` : KEYS.activePet;
}

function petBelongsTo(pet, email) {
  const target = String(email || '')
    .trim()
    .toLowerCase();
  const owner = String(pet?.propietario || '')
    .trim()
    .toLowerCase();

  if (!target) {
    return false;
  }

  if (owner === target) {
    return true;
  }

  if (
    Array.isArray(pet?.tutores) &&
    pet.tutores.some(
      (tutor) =>
        String(tutor?.email || '')
          .trim()
          .toLowerCase() === target,
    )
  ) {
    return true;
  }

  return owner === '' && !Array.isArray(pet?.tutores);
}

function readActivePet(storage, key, email) {
  const value = safeGet(storage, key);

  if (!value) {
    return null;
  }

  try {
    const pet = JSON.parse(value);

    if (!petBelongsTo(pet, email)) {
      safeRemove(storage, key);
      return null;
    }

    return pet;
  } catch {
    return null;
  }
}

/**
 * La mascota activa se guarda por correo para que dos cuentas no compartan
 * sesión de mascota. La clave global anterior se migra la primera vez que se
 * lee y pertenece al correo de la sesión actual.
 */
export function getActivePet(email = getSession().email) {
  const normalized = String(email || '')
    .trim()
    .toLowerCase();

  if (!normalized) {
    return null;
  }

  const key = activePetKey(normalized);
  const current =
    readActivePet(localStorage, key, normalized) || readActivePet(sessionStorage, key, normalized);

  if (current) {
    return current;
  }

  const legacy =
    readActivePet(localStorage, KEYS.activePet, normalized) ||
    readActivePet(sessionStorage, KEYS.activePet, normalized);

  if (!legacy) {
    return null;
  }

  safeSet(localStorage, key, JSON.stringify(legacy));
  safeRemove(localStorage, KEYS.activePet);
  safeRemove(sessionStorage, KEYS.activePet);

  return legacy;
}

export function setActivePet(pet, email = pet?.propietario || getSession().email) {
  const normalized = String(email || '')
    .trim()
    .toLowerCase();

  if (!normalized) {
    return;
  }

  const key = activePetKey(normalized);

  if (pet) {
    safeSet(localStorage, key, JSON.stringify(pet));
    return;
  }

  safeRemove(localStorage, key);
  safeRemove(sessionStorage, key);
}
