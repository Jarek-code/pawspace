import { currentSession } from '@/services/auth.js';
import { get, post } from '@/services/http.js';
import { nameFromEmail } from '@/lib/people.js';
import { getActivePet, setActivePet as persistActivePet } from '@/lib/storage.js';

const PETS_KEY = 'pawspace.pets';
const SEED_OWNER = 'sofia.ramirez@example.com';
const SEED_TUTOR_AT = '2025-03-01T10:00:00.000Z';

const seedPets = [
  {
    id: 'pet_luna',
    propietario: SEED_OWNER,
    nombre: 'Luna',
    usuario: 'luna',
    especie: 'Gato',
    raza: 'Siamés',
    sexo: 'Hembra',
    fechaNacimiento: '2022-05-12',
    bio: 'Amante de las siestas al sol y de los tejados. Vivimos juntas desde 2022.',
    privacidad: 'publico',
    avatar: null,
    portada: null,
    tutores: [{ email: SEED_OWNER, nombre: 'Sofía Ramírez', creadoEn: SEED_TUTOR_AT }],
  },
  {
    id: 'pet_tobias',
    propietario: SEED_OWNER,
    nombre: 'Tobias',
    usuario: 'tobias',
    especie: 'Perro',
    raza: 'Golden retriever',
    sexo: 'Macho',
    fechaNacimiento: '2019-09-03',
    bio: 'Leal, activo y siempre con hambre.',
    privacidad: 'publico',
    avatar: null,
    portada: null,
    tutores: [{ email: SEED_OWNER, nombre: 'Sofía Ramírez', creadoEn: SEED_TUTOR_AT }],
  },
];

function readAll() {
  try {
    const value = localStorage.getItem(PETS_KEY);
    return value ? JSON.parse(value) : null;
  } catch {
    return null;
  }
}

function writeAll(pets) {
  try {
    localStorage.setItem(PETS_KEY, JSON.stringify(pets));
  } catch {
    // Sin almacenamiento, las mascotas duran lo que la pestaña.
  }
}

const LEGACY_HANDLES = {
  'luna.paws': 'luna',
  'tobias.golden': 'tobias',
};

function migrateHandles(pets) {
  let changed = false;
  const migrated = pets.map((pet) => {
    const next = LEGACY_HANDLES[pet.usuario];

    if (!next) {
      return pet;
    }

    changed = true;
    return { ...pet, usuario: next };
  });

  return { pets: migrated, changed };
}

function legacyTutor(pet) {
  const email = String(pet.propietario || '')
    .trim()
    .toLowerCase();

  if (!email) {
    return null;
  }

  return {
    email,
    nombre: nameFromEmail(email),
    creadoEn: pet.creadoEn || SEED_TUTOR_AT,
  };
}

function migrateTutors(pets) {
  let changed = false;
  const migrated = pets.map((pet) => {
    if (Array.isArray(pet.tutores) && pet.tutores.length > 0) {
      return pet;
    }

    const tutor = legacyTutor(pet);

    changed = true;
    return { ...pet, tutores: tutor ? [tutor] : [] };
  });

  return { pets: migrated, changed };
}

function normalizePets(pets) {
  const handles = migrateHandles(pets);
  const tutors = migrateTutors(handles.pets);
  return { pets: tutors.pets, changed: handles.changed || tutors.changed };
}

function ensureSeed() {
  const current = readAll();

  if (!current) {
    writeAll(seedPets);
    return seedPets;
  }

  const { pets, changed } = normalizePets(current);

  if (changed) {
    writeAll(pets);
  }

  return pets;
}

function handleFrom(name) {
  return String(name || 'mascota')
    .toLowerCase()
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .replace(/[^a-z0-9]+/g, '.')
    .replace(/^\.+|\.+$/g, '')
    .slice(0, 30);
}

function isTutor(pet, email) {
  const target = String(email || '')
    .trim()
    .toLowerCase();

  if (!target) {
    return false;
  }

  if (
    String(pet.propietario || '')
      .trim()
      .toLowerCase() === target
  ) {
    return true;
  }

  return (pet.tutores || []).some(
    (tutor) =>
      String(tutor.email || '')
        .trim()
        .toLowerCase() === target,
  );
}

export function listPets(email = currentSession().email) {
  if (!email) {
    return [];
  }

  return ensureSeed().filter((pet) => isTutor(pet, email));
}

export function getPetById(id) {
  return ensureSeed().find((pet) => pet.id === id) || null;
}

export function listTutors(pet) {
  if (!pet) {
    return [];
  }

  return [...(pet.tutores || [])].sort((a, b) => {
    const left = Date.parse(a.creadoEn || '');
    const right = Date.parse(b.creadoEn || '');
    return (Number.isNaN(left) ? 0 : left) - (Number.isNaN(right) ? 0 : right);
  });
}

export function principalTutorOf(pet) {
  return listTutors(pet)[0] || null;
}

export function isPrincipalTutor(pet, email) {
  const principal = principalTutorOf(pet);
  return Boolean(
    principal && email && principal.email.toLowerCase() === String(email).trim().toLowerCase(),
  );
}

export function addTutorToPet(id, tutor) {
  const pets = ensureSeed();
  const index = pets.findIndex((pet) => pet.id === id);

  if (index === -1) {
    throw new Error('Esa mascota ya no existe.');
  }

  const email = String(tutor.email || '')
    .trim()
    .toLowerCase();

  if (!email) {
    throw new Error('Escribe el correo de la persona.');
  }

  const current = pets[index];
  const existing = (current.tutores || []).some((item) => item.email.toLowerCase() === email);

  if (existing) {
    throw new Error('Esa persona ya es tutora de la mascota.');
  }

  if ((current.tutores || []).length >= 5) {
    throw new Error('Una mascota puede tener como máximo 5 tutores.');
  }

  const next = {
    ...current,
    tutores: [
      ...(current.tutores || []),
      {
        email,
        nombre: String(tutor.nombre || '').trim() || nameFromEmail(email),
        creadoEn: tutor.creadoEn || new Date().toISOString(),
      },
    ],
  };

  pets[index] = next;
  writeAll(pets);
  return next;
}

export function removeTutorFromPet(id, email) {
  const pets = ensureSeed();
  const index = pets.findIndex((pet) => pet.id === id);

  if (index === -1) {
    throw new Error('Esa mascota ya no existe.');
  }

  const target = String(email || '')
    .trim()
    .toLowerCase();
  const current = pets[index];
  const tutors = current.tutores || [];

  if (tutors.length <= 1) {
    throw new Error('La mascota necesita al menos un tutor.');
  }

  const nextTutors = tutors.filter((tutor) => tutor.email.toLowerCase() !== target);

  if (nextTutors.length === tutors.length) {
    throw new Error('Esa persona no es tutora de la mascota.');
  }

  const next = { ...current, tutores: nextTutors };
  pets[index] = next;
  writeAll(pets);
  return next;
}

export function createPet(email, data) {
  const pets = ensureSeed();
  const base = data.usuario || handleFrom(data.nombre);
  let usuario = base;
  let suffix = 2;

  while (pets.some((pet) => pet.usuario === usuario)) {
    usuario = `${base}${suffix}`;
    suffix += 1;
  }

  const tutorName = currentSession().nombre || data.tutorNombre || nameFromEmail(email);
  const pet = {
    id: `pet_${Date.now()}`,
    propietario: email,
    tutores: [
      {
        email: String(email).trim().toLowerCase(),
        nombre: tutorName,
        creadoEn: new Date().toISOString(),
      },
    ],
    nombre: data.nombre.trim(),
    usuario,
    especie: data.especie || '',
    raza: data.raza || '',
    sexo: data.sexo || '',
    fechaNacimiento: data.fechaNacimiento || '',
    bio: data.bio || '',
    privacidad: data.privacidad || 'publico',
    avatar: data.avatar || null,
    portada: data.portada || null,
  };

  pets.push(pet);
  writeAll(pets);
  return pet;
}

export function updatePet(id, data) {
  const pets = ensureSeed();
  const index = pets.findIndex((pet) => pet.id === id);

  if (index === -1) {
    return null;
  }

  const allowed = [
    'nombre',
    'usuario',
    'especie',
    'raza',
    'sexo',
    'fechaNacimiento',
    'bio',
    'privacidad',
    'avatar',
    'portada',
  ];
  const next = { ...pets[index] };

  for (const key of allowed) {
    if (data[key] !== undefined) {
      next[key] = data[key];
    }
  }

  const taken = pets.some(
    (pet) => pet.id !== id && pet.usuario.toLowerCase() === next.usuario.toLowerCase(),
  );

  if (taken) {
    throw new Error('Ese nombre de usuario ya está ocupado.');
  }

  pets[index] = next;
  writeAll(pets);

  const active = getActivePet();

  if (active?.id === id) {
    persistActivePet(next);
  }

  return next;
}

export function activatePet(pet) {
  persistActivePet(pet);
  return pet;
}

export function getCurrentPet() {
  const pet = getActivePet();

  if (!pet) {
    return null;
  }

  const legacy = LEGACY_HANDLES[pet.usuario];

  if (legacy) {
    const migrated = { ...pet, usuario: legacy };
    persistActivePet(migrated);
    return migrated;
  }

  return pet;
}


/**
 * Manda la mascota al servidor y la deja activa en la sesión.
 *
 * El registro vive en `localStorage` desde el esqueleto, pero la API tiene la
 * última palabra: sin una mascota creada y **seleccionada** en `SESION`, todas
 * las llamadas que actúan como mascota responden 403. Por eso, después de crear
 * la ficha local se sincroniza y se guarda el id del servidor.
 */
export async function syncPet(pet, email = currentSession().email) {
  const catalogo = await fetch('/api/especies').then((r) => r.json()).catch(() => null);
  const especies = catalogo?.especies || [];
  const buscada = String(pet.especie || '').toLowerCase();
  const especie = especies.find((e) => e.nombre.toLowerCase() === buscada);
  const raza = especie?.razas?.find(
    (nombre) => nombre.toLowerCase() === String(pet.raza || '').toLowerCase(),
  );

  const creada = await post('/mascotas', {
    nombre: pet.nombre,
    nombre_usuario: pet.usuario,
    // Si la especie no está en el catálogo, se toma la primera: la ficha real
    // puede corregirse en el perfil sin bloquear el onboarding.
    especie_id: especie?.id ?? especies[0]?.id ?? 1,
    raza_id: null,
    sexo: pet.sexo || null,
    fecha_nacimiento: pet.fechaNacimiento || null,
    biografia: pet.bio || null,
    // La foto ya está subida: aquí sólo viaja su URL.
    foto_perfil_url: pet.avatar || null,
    foto_portada_url: pet.portada || null,
  }).catch(() => null);

  const idServidor = creada?.mascota?.id;

  if (!idServidor) {
    return pet;
  }

  await post(`/mascotas/${idServidor}/seleccionar`).catch(() => null);

  const sincronizada = {
    ...pet,
    id: idServidor,
    raza: raza || pet.raza,
    especie: creada.mascota.especie || pet.especie,
  };

  const todas = readAll() || [];
  const indice = todas.findIndex((item) => item.id === pet.id);
  const siguientes = indice === -1 ? [...todas, sincronizada] : todas;

  if (indice !== -1) {
    siguientes[indice] = sincronizada;
  }

  writeAll(siguientes);

  return sincronizada;
}


/**
 * Deja la mascota activa **seleccionada en la sesión del servidor**.
 *
 * Cada inicio de sesión abre una `SESION` nueva con `mascota_id` vacío, así que
 * la mascota del navegador no basta: hay que decirle al backend cuál actúa. Si
 * la ficha local es de las antiguas (id de texto, creada cuando todo era mock),
 * se da de alta primero.
 *
 * Es idempotente y barata: se llama al entrar a cualquier pantalla protegida.
 */
let sincronizando = null;

export function syncActivePet() {
  const pet = getActivePet();

  if (!pet) {
    return Promise.resolve(null);
  }

  if (sincronizando) {
    return sincronizando;
  }

  sincronizando = (async () => {
    try {
      if (typeof pet.id === 'number') {
        await post(`/mascotas/${pet.id}/seleccionar`).catch(() => null);
        return pet;
      }

      const creada = await syncPet(pet);

      if (creada) {
        activatePet(creada);
      }

      return creada || pet;
    } finally {
      sincronizando = null;
    }
  })();

  return sincronizando;
}


/**
 * Trae del servidor las mascotas de la cuenta y las deja en el almacén local.
 *
 * Las pantallas leen con `listPets()` de forma síncrona, así que la lista tiene
 * que estar en el navegador. Pero la verdad es la del servidor: sin esto, una
 * cuenta con mascotas creadas antes se veía como si no tuviera ninguna y el
 * onboarding se abría en bucle.
 */
export async function hidratarMascotas(email = currentSession().email) {
  if (!email) {
    return [];
  }

  const datos = await get('/mascotas').catch(() => null);

  if (!datos?.mascotas) {
    return listPets(email);
  }

  const servidor = datos.mascotas.map((mascota) => ({
    id: mascota.id,
    propietario: email,
    nombre: mascota.nombre,
    usuario: mascota.usuario,
    especie: mascota.especie || '',
    raza: mascota.raza || '',
    sexo: mascota.sexo || '',
    fechaNacimiento: mascota.fechaNacimiento || '',
    bio: mascota.bio || '',
    privacidad: mascota.privacidad || 'publico',
    avatar: mascota.avatar || null,
    portada: mascota.portada || null,
  }));

  const locales = readAll() || [];
  const sueltas = locales.filter(
    (pet) => pet.propietario === email && typeof pet.id !== 'number',
  );
  const otras = locales.filter((pet) => pet.propietario !== email);

  writeAll([...otras, ...servidor, ...sueltas]);

  const activa = getActivePet();
  const sigue = activa && servidor.find((pet) => pet.id === activa.id);

  if (!sigue && servidor.length > 0) {
    activatePet(servidor[0]);
  }

  return listPets(email);
}
