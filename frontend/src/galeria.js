import { nomeDoVideo } from './fila';
import { plataformaDoLink } from './opcoesPipeline';

// Galeria separada por vídeo: cada corte guarda de que vídeo veio (core/pipeline.py, ``video_origem``).

/** Os cortes juntos por vídeo de origem, na ordem da galeria. Os antigos, sem origem guardada (''), vão por último. */
export function separarPorVideo(urls, origens) {
  const grupos = new Map();
  for (const url of urls) {
    const origem = origens[url] || '';
    if (!grupos.has(origem)) grupos.set(origem, []);
    grupos.get(origem).push(url);
  }
  return [...grupos].map(([origem, videos]) => ({ origem, videos })).sort((a, b) => !a.origem - !b.origem);
}

/** O nome que cabe num botão ao lado do ícone da plataforma: só o código do vídeo, ou o nome do arquivo. */
export function nomeCurto(origem) {
  if (!plataformaDoLink(origem)) return nomeDoVideo(origem);
  try {
    const endereco = new URL(origem);
    return endereco.searchParams.get('v') || endereco.pathname.split('/').filter(Boolean).pop() || nomeDoVideo(origem);
  } catch { return nomeDoVideo(origem); }
}
