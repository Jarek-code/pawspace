import { config } from '@/app/config.js';
import { ApiError } from '@/lib/errors.js';
import { comprimirImagen, nombreDeArchivo } from '@/lib/imagen.js';
import { getToken } from '@/lib/storage.js';

/**
 * Subida de imágenes sueltas (foto de la persona, foto y portada de la
 * mascota). No cuelgan de ninguna fila: el backend las guarda en la OODB y
 * devuelve su URL pública, que es lo que se guarda en el perfil.
 *
 * La imagen se comprime antes de salir: una foto de móvil de 6 MB acaba en
 * unos pocos cientos de KB sin diferencia visible en pantalla.
 */
export async function subirImagen(archivo, { maxBytes = 1024 * 1024, maxLado = 1440 } = {}) {
  const comprimida = await comprimirImagen(archivo, { maxBytes, maxLado });
  const cuerpo = new FormData();
  cuerpo.append('archivo', comprimida, nombreDeArchivo(archivo));

  const token = getToken();
  const headers = { Accept: 'application/json' };

  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }

  const respuesta = await fetch(`${config.apiBase}/adjuntos/archivo`, {
    method: 'POST',
    headers,
    body: cuerpo,
    credentials: 'same-origin',
  });

  const datos = await respuesta.json().catch(() => null);

  if (!respuesta.ok) {
    throw new ApiError(
      datos?.detail || 'No pudimos subir la imagen.',
      respuesta.status,
      datos,
    );
  }

  return { url: datos.url, nombre: datos.nombre, bytes: datos.bytes, original: archivo.size };
}

/**
 * Sube un archivo que no es una imagen (un vídeo de historia).
 *
 * La compresión de `subirImagen` es para fotos: aplicar el mismo tratamiento a
 * un vídeo lo rompería. Aquí el archivo va tal cual y el backend decide el tipo
 * por la extensión.
 */
export async function subirArchivo(archivo) {
  const cuerpo = new FormData();
  cuerpo.append('archivo', archivo, nombreDeArchivo(archivo));

  const token = getToken();
  const headers = { Accept: 'application/json' };

  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }

  const respuesta = await fetch(`${config.apiBase}/adjuntos/archivo`, {
    method: 'POST',
    headers,
    body: cuerpo,
    credentials: 'same-origin',
  });

  const datos = await respuesta.json().catch(() => null);

  if (!respuesta.ok) {
    throw new ApiError(datos?.detail || 'No pudimos subir el archivo.', respuesta.status, datos);
  }

  return { url: datos.url, nombre: datos.nombre, bytes: datos.bytes };
}
