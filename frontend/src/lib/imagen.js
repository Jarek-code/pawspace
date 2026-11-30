/**
 * Imágenes: comprimir en el navegador antes de subirlas.
 *
 * Las fotos que llegan de un móvil pesan varios megas y traen más píxeles de
 * los que la pantalla necesita. Aquí se reducen a un lado máximo y se
 * recomprimen hasta caber en el presupuesto, así la subida es rápida y el
 * archivo que queda en la OODB es razonable.
 *
 * Se usa `canvas.toBlob`, que ya respeta la orientación EXIF en los navegadores
 * actuales.
 */

const TIPOS = ['image/jpeg', 'image/png', 'image/webp'];

export function esImagen(valor) {
  return valor instanceof File || valor instanceof Blob;
}

function leerComoImagen(blob) {
  return new Promise((resolve, reject) => {
    const url = URL.createObjectURL(blob);
    const imagen = new Image();

    imagen.onload = () => {
      URL.revokeObjectURL(url);
      resolve(imagen);
    };
    imagen.onerror = () => {
      URL.revokeObjectURL(url);
      reject(new Error('No pudimos leer la imagen.'));
    };
    imagen.src = url;
  });
}

function aBlob(canvas, tipo, calidad) {
  return new Promise((resolve, reject) => {
    canvas.toBlob(
      (blob) => (blob ? resolve(blob) : reject(new Error('No pudimos comprimir la imagen.'))),
      tipo,
      calidad,
    );
  });
}

/**
 * Devuelve un Blob con la imagen reducida.
 *
 * `maxBytes` es el objetivo (por defecto 1 MB, de sobra para un avatar o una
 * portada); `maxLado`, el lado mayor en píxeles. Si con ese lado no cabe, se
 * baja la calidad y, si aún no, se reduce el tamaño por pasos.
 */
export async function comprimirImagen(
  archivo,
  { maxBytes = 1024 * 1024, maxLado = 1440, tipo = 'image/jpeg' } = {},
) {
  if (!esImagen(archivo)) {
    throw new Error('Eso no es una imagen.');
  }

  if (!TIPOS.includes(archivo.type) && archivo.type !== '') {
    throw new Error('Sólo se admiten imágenes JPEG, PNG o WebP.');
  }

  const imagen = await leerComoImagen(archivo);
  let lado = Math.max(imagen.naturalWidth || imagen.width, imagen.naturalHeight || imagen.height);

  if (!lado) {
    throw new Error('La imagen no tiene tamaño.');
  }

  for (let intento = 0; intento < 5; intento += 1) {
    const escala = Math.min(1, maxLado / lado);
    const ancho = Math.max(1, Math.round((imagen.naturalWidth || imagen.width) * escala));
    const alto = Math.max(1, Math.round((imagen.naturalHeight || imagen.height) * escala));

    const canvas = document.createElement('canvas');
    canvas.width = ancho;
    canvas.height = alto;

    const contexto = canvas.getContext('2d');
    contexto.imageSmoothingQuality = 'high';

    // El PNG con transparencia se aplana sobre blanco al pasar a JPEG.
    if (tipo === 'image/jpeg') {
      contexto.fillStyle = '#FFFFFF';
      contexto.fillRect(0, 0, ancho, alto);
    }

    contexto.drawImage(imagen, 0, 0, ancho, alto);

    for (const calidad of [0.9, 0.82, 0.74, 0.66]) {
      const comprimido = await aBlob(canvas, tipo, calidad);

      if (comprimido.size <= maxBytes) {
        return comprimido;
      }
    }

    // Ni con la calidad más baja: se reduce el lado y se vuelve a probar.
    lado = Math.round(lado * 0.75);
  }

  throw new Error('No pudimos dejar la imagen por debajo del límite de peso.');
}

/** Un nombre de archivo estable a partir del original. */
export function nombreDeArchivo(archivo, extension = 'jpg') {
  const base = String(archivo?.name || 'imagen')
    .replace(/\.[^.]+$/, '')
    .replace(/[^a-zA-Z0-9._-]+/g, '-')
    .slice(0, 40);

  return `${base || 'imagen'}.${extension}`;
}
