// Onde cada plataforma desenha a própria interface por cima do vídeo 9:16, em % do quadro.
// Medido em dezembro de 2026 em prints do app no celular (o TikTok, num print de referência),
// arredondado um pouco para cima. Se uma plataforma mudar a interface, é só ajustar aqui.
//   topo: faixa de cima (controles e abas); base: faixa de baixo (nome, descrição e, no Instagram,
//   a barra de navegação que flutua sobre o vídeo); coluna: botões da direita, com `largura` e a
//   altura em que começam (`inicio`, até a faixa de baixo).
// Reels vale para o Instagram e o Facebook, com a medida maior de cada lado: no Instagram a barra
// de navegação flutua sobre o vídeo (faixa de baixo maior); no Facebook ela fica abaixo dele.
//   rotulo: o nome curto do botão; nome: o usado nas frases de aviso.
export const ZONAS_PLATAFORMAS = {
  shorts: { rotulo: 'Shorts', nome: 'YouTube Shorts', topo: 13, base: 16, coluna: { largura: 15, inicio: 50 } },
  reels: { rotulo: 'Reels', nome: 'Reels', topo: 13, base: 23, coluna: { largura: 16, inicio: 40 } },
  tiktok: { rotulo: 'TikTok', nome: 'TikTok', topo: 12, base: 19, coluna: { largura: 16, inicio: 42 } },
};

// Centro aproximado da frase nas posições fixas, em % da altura (a Automática fora do Podcast fica embaixo).
const CENTRO_FIXO = { topo: 7, divisao: 31.6667, embaixo: 92, automatica: 92 };
// Meia altura de uma frase de duas linhas no tamanho padrão (encolhe junto com o tamanho).
const MEIA_FRASE = 4;

export function centroDaLegenda(config) {
  const posicao = config?.posicao_legenda || 'automatica';
  return posicao === 'manual' ? config.altura_legenda ?? 50 : CENTRO_FIXO[posicao] ?? CENTRO_FIXO.automatica;
}

/**
 * Que parte da interface da plataforma cobre a legenda: 'topo', 'base', 'coluna' ou null.
 * ``margem``: borda livre de cada lado da legenda, em % da largura (margemLateralPct).
 */
export function conflitoDaLegenda(zona, centro, { tamanho = 100, margem = 2.6 } = {}) {
  if (!zona) return null;
  const meia = MEIA_FRASE * Math.min(1, tamanho / 100);
  if (centro - meia < zona.topo) return 'topo';
  if (centro + meia > 100 - zona.base) return 'base';
  // A frase é centralizada, mas uma longa vai até a margem: passa por baixo dos botões se a
  // largura dela chegar à coluna.
  if (centro + meia > zona.coluna.inicio && margem < zona.coluna.largura) return 'coluna';
  return null;
}
