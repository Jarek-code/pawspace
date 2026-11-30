import { del, get, patch, post } from '@/services/http.js';

/**
 * Servicio del feed.
 *
 * Los endpoints de feed, publicaciones e historias todavía no existen en el
 * backend estable; mientras tanto estas funciones consumen los mocks locales
 * (ver docs/API.md). La forma de respuesta es provisional y se ajustará cuando
 * el backend publique su contrato.
 */
export async function loadFeed({ soloSeguidos = false, orden = '', alcance = '' } = {}) {
  const consulta = new URLSearchParams();

  if (soloSeguidos) {
    consulta.set('solo_seguidos', 'true');
  }

  if (orden) {
    consulta.set('orden', orden);
  }

  if (alcance) {
    consulta.set('alcance', alcance);
  }

  const query = consulta.toString();
  const [posts, stories, sugerencias, tendencias] = await Promise.all([
    get(`/feed${query ? `?${query}` : ''}`),
    get('/historias'),
    get('/sugerencias'),
    get('/tendencias'),
  ]);

  return {
    publicaciones: posts.publicaciones || [],
    historias: stories.historias || [],
    sugerencias: sugerencias.sugerencias || [],
    tendencias: tendencias.tendencias || [],
  };
}

export async function loadPost(id) {
  const data = await get(`/feed/${encodeURIComponent(id)}`);

  return {
    publicacion: data.publicacion,
    comentarios: data.comentarios || [],
  };
}

export async function createPost({ texto, media = [], mascota }) {
  // El backend recibe una lista de adjuntos; un `null` o un objeto suelto
  // devuelven 422 («Input should be a valid list»).
  const adjuntos = Array.isArray(media) ? media : media ? [media] : [];

  return post('/feed', {
    texto,
    media: adjuntos,
    mascota,
  });
}

export async function addComment(id, { texto, mascota, media = [] }) {
  return post(`/feed/${encodeURIComponent(id)}/comentarios`, { texto, mascota, media });
}

export async function toggleLike(id) {
  return post(`/feed/${encodeURIComponent(id)}/me-gusta`);
}

export async function repostPost(id, { mascota, texto = '' } = {}) {
  // `texto` es el comentario propio de la republicación; puede ir vacío.
  return post(`/feed/${encodeURIComponent(id)}/republicar`, { mascota, texto });
}

/** Las publicaciones que la cuenta guardó, de la más reciente a la más vieja. */
export async function loadSaved() {
  return get('/feed/guardados');
}

/** Guarda o quita de guardados la publicación. Devuelve el estado final. */
export async function toggleSave(id) {
  return post(`/feed/${encodeURIComponent(id)}/guardar`);
}

/** Edita el texto de una publicación propia. */
export async function updatePost(id, { texto }) {
  return patch(`/feed/${encodeURIComponent(id)}`, { texto });
}

/** Borrado lógico de una publicación propia. */
export async function deletePost(id) {
  return del(`/feed/${encodeURIComponent(id)}`);
}

/** Borrado lógico de un comentario propio. */
export async function deleteComment(id) {
  return del(`/comentarios/${encodeURIComponent(id)}/borrar`);
}

/** Levanta un reporte de moderación sobre la publicación. */
export async function reportPost(id, { categoria = 'OTRO', detalle = '' } = {}) {
  return post(`/feed/${encodeURIComponent(id)}/reportar`, { categoria, detalle });
}
