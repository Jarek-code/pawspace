const KNOWN_NAMES = {
  'sofia.ramirez@example.com': 'Sofía Ramírez',
  'diego.torres@example.com': 'Diego Torres',
  'mariana.ortega@pawspace.com': 'Mariana Ortega',
};

export function nameFromEmail(email) {
  const normalized = String(email || '')
    .trim()
    .toLowerCase();

  if (!normalized) {
    return 'Persona';
  }

  if (KNOWN_NAMES[normalized]) {
    return KNOWN_NAMES[normalized];
  }

  const local = normalized.split('@')[0] || 'persona';

  return local
    .split(/[._-]+/)
    .filter(Boolean)
    .map((part) => part.charAt(0).toUpperCase() + part.slice(1))
    .join(' ');
}

export function shortPersonName(nombre) {
  const parts = String(nombre || '')
    .trim()
    .split(/\s+/)
    .filter(Boolean);

  if (parts.length === 0) {
    return '';
  }

  if (parts.length === 1) {
    return parts[0];
  }

  return `${parts[0]} ${parts[1].charAt(0).toUpperCase()}.`;
}
