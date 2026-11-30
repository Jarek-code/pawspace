import { get } from '@/services/http.js';

/**
 * Servicio de lectura legal.
 *
 * El contrato es provisional: cuando se fusione `origin/seguridad/u4` se
 * decidirá si la API entrega JSON estructurado o el texto con marcadores de
 * `documento_legal_version.contenido`.
 */
export function getLegalDocument(documento) {
  return get(`/legal/${encodeURIComponent(documento)}`, { auth: false });
}
