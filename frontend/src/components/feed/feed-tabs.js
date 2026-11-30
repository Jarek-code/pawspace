import { createTabs } from '@/components/primitives/tabs.js';

/**
 * CMP-54 — FeedTabs.
 *
 * «Siguiendo» es el feed de las mascotas que ya conoces y «Recomendados» el de
 * todas. Las dos páginas las ordena el motor de recomendación (lógica difusa);
 * lo único que cambia es de dónde salen las candidatas.
 */
export function createFeedTabs({ active = 'siguiendo', onChange = null } = {}) {
  // Devuelve `{element, select}` tal cual: el feed pedía `.element` sobre el
  // resultado, así que las pestañas existían pero no se pintaban.
  return createTabs({
    tabs: [
      { label: 'Siguiendo', value: 'siguiendo', active: active === 'siguiendo' },
      { label: 'Recomendados', value: 'recomendados', active: active === 'recomendados' },
    ],
    onChange,
  });
}
