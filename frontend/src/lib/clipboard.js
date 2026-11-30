/**
 * Copia texto al portapapeles con lo que haya.
 *
 * La API moderna (`navigator.clipboard`) sólo existe en contexto seguro y puede
 * fallar por permisos; el respaldo con un `textarea` fuera de pantalla funciona
 * en cualquier navegador y es lo que evita el «No pudimos copiar el enlace» de
 * un navegador de pruebas o de una página servida por http.
 */
export async function copiarTexto(texto) {
  const contenido = String(texto ?? '');

  if (!contenido) {
    return false;
  }

  if (navigator.clipboard?.writeText && window.isSecureContext) {
    try {
      await navigator.clipboard.writeText(contenido);
      return true;
    } catch {
      // Se intenta el respaldo.
    }
  }

  try {
    const campo = document.createElement('textarea');
    campo.value = contenido;
    campo.setAttribute('readonly', '');
    campo.style.position = 'fixed';
    campo.style.top = '-1000px';
    campo.style.opacity = '0';
    document.body.append(campo);
    campo.select();
    const copiado = document.execCommand('copy');
    campo.remove();

    return copiado;
  } catch {
    return false;
  }
}
