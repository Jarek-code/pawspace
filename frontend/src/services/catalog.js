import { get, post } from '@/services/http.js';

/** Catálogo de especies y razas, con alta para las que faltan. */
export function loadSpecies() {
  return get('/especies', { auth: false });
}

export async function addSpecies({ nombre, raza = null }) {
  const datos = await post('/especies', { nombre, raza });
  return datos.especie;
}
