function normalize(value) {
  return String(value || '')
    .normalize('NFD')
    .replace(/\p{Diacritic}/gu, '')
    .toLowerCase();
}

export function legalDocumentPath(documento, tema = null, subtema = null) {
  const slug = documento.documento?.slug || documento.slug;
  const base = `/legal/${slug}`;

  if (!tema) {
    return base;
  }

  const temaPath = `${base}/${tema.slug}`;

  if (!subtema) {
    return temaPath;
  }

  return `${temaPath}/${subtema.slug}`;
}

export function findTema(documento, slug) {
  if (!slug) {
    return null;
  }

  return documento.temas.find((tema) => tema.slug === slug) || null;
}

export function findSubtema(tema, slug) {
  if (!tema || !slug) {
    return null;
  }

  return tema.subtemas.find((subtema) => subtema.slug === slug) || null;
}

export function flattenLegalPages(documento) {
  const pages = [];

  for (const tema of documento.temas) {
    pages.push({
      kind: 'tema',
      tema,
      path: legalDocumentPath(documento, tema),
      title: tema.titulo,
    });

    for (const subtema of tema.subtemas) {
      pages.push({
        kind: 'subtema',
        tema,
        subtema,
        path: legalDocumentPath(documento, tema, subtema),
        title: subtema.titulo,
      });
    }
  }

  return pages;
}

export function searchLegalDocument(documento, query) {
  const needle = normalize(query);

  if (needle.length < 2) {
    return [];
  }

  const results = [];

  for (const tema of documento.temas) {
    const temaPath = legalDocumentPath(documento, tema);
    const temaText = normalize(`${tema.titulo} ${tema.intro}`);

    if (temaText.includes(needle)) {
      results.push({
        kind: 'Tema',
        title: tema.titulo,
        context: documento.documento.titulo,
        snippet: tema.intro,
        path: temaPath,
      });
    }

    for (const subtema of tema.subtemas) {
      const subtemaPath = legalDocumentPath(documento, tema, subtema);
      const subtemaText = normalize(`${subtema.titulo} ${subtema.lead}`);

      if (subtemaText.includes(needle)) {
        results.push({
          kind: 'Subtema',
          title: subtema.titulo,
          context: `${documento.documento.titulo} / ${tema.titulo}`,
          snippet: subtema.lead,
          path: subtemaPath,
        });
      }

      for (const apartado of subtema.apartados) {
        const text = normalize(
          [
            apartado.titulo,
            ...(apartado.parrafos || []),
            ...(apartado.lista || []),
            ...(apartado.aviso ? [apartado.aviso.titulo, apartado.aviso.texto] : []),
          ].join(' '),
        );

        if (text.includes(needle)) {
          results.push({
            kind: 'Apartado',
            // Un apartado sin título propio se presenta con el del subtema.
            title: apartado.titulo || subtema.titulo,
            context: `${tema.titulo} / ${subtema.titulo}`,
            snippet: apartado.parrafos?.[0] || '',
            path: `${subtemaPath}#${apartado.slug}`,
          });
        }
      }
    }
  }

  return results.slice(0, 12);
}
