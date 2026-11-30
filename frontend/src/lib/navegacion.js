/**
 * Volver a la pantalla anterior.
 *
 * El botón de volver no puede llevar siempre a la misma ruta: si entraste al
 * perfil desde una publicación, volver tiene que devolverte a esa publicación.
 * El router marca cada entrada del historial con un índice, así que aquí se sabe
 * si hay algo detrás dentro de la aplicación; si no lo hay (un enlace directo),
 * se usa la ruta de respaldo que declara cada pantalla.
 */

const CLAVE_INDICE = 'idx';

export function indiceActual() {
  if (typeof window === 'undefined') {
    return 0;
  }

  return Number(window.history.state?.[CLAVE_INDICE] ?? 0);
}

export function marcarEntrada({ reemplazar = false } = {}) {
  if (typeof window === 'undefined') {
    return;
  }

  const previo = indiceActual();
  const indice = reemplazar ? previo : previo + 1;

  window.history.replaceState({ ...(window.history.state || {}), [CLAVE_INDICE]: indice }, '');
}

/** ¿Hay una pantalla anterior dentro de la aplicación? */
export function puedeVolver() {
  return indiceActual() > 0;
}

/**
 * Vuelve atrás. `respuesta` es la ruta que se usa cuando no hay historial (un
 * enlace directo, una pestaña nueva o una recarga).
 */
export function volver(router, respuesta = '/inicio') {
  if (puedeVolver()) {
    window.history.back();
    return;
  }

  if (router?.navigate) {
    router.navigate(respuesta, { replace: true });
    return;
  }

  // Sin router a mano (el shell se usa desde muchas pantallas): una navegación
  // normal. El router arranca igual al cargar la página.
  window.location.assign(respuesta);
}
