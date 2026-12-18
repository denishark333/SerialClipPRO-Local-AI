// Templates do corte vertical: o vídeo inteiro, menor, sobre um fundo liso, com o título na faixa de
// cima e a legenda na de baixo. Mesmas contas de core/composition.py (TEMPLATES e opcoes_no_template).

export const TEMPLATES_VERTICAL = [
  { id: 'moldura_branca', fundo: '#ffffff', largura: 0.92, texto: '#111111' },
  { id: 'moldura_preta', fundo: '#000000', largura: 0.92, texto: '#ffffff' },
];

// Altura máxima do vídeo (fração da tela): um vídeo alto ainda deixa faixas para o título e a legenda.
const ALTURA_MAXIMA = 0.6;

export const templateVertical = id => TEMPLATES_VERTICAL.find(modelo => modelo.id === id) || TEMPLATES_VERTICAL[0];

/** Tamanho do vídeo no template, em % da largura e da altura da tela 9:16. ``aspecto``: largura / altura do vídeo. */
export function videoNoTemplate(modelo, aspecto) {
  const largura = Math.min(1080 * modelo.largura, 1920 * ALTURA_MAXIMA * aspecto);
  return { largura: largura / 1080 * 100, altura: largura / aspecto / 1920 * 100 };
}

export const usaTemplate = enquadramento => !enquadramento?.ativo && enquadramento?.vertical === 'template';

/** A aparência do título e da legenda ajustada ao template, como o render faz: o título no meio da faixa
 *  de cima (no Simples, na cor que aparece sobre o fundo) e a legenda automática no meio da de baixo. */
export function aparenciaNoTemplate(aparencia, enquadramento, aspecto) {
  if (!aparencia || !usaTemplate(enquadramento)) return aparencia;
  const modelo = templateVertical(enquadramento.template);
  const faixa = (100 - videoNoTemplate(modelo, aspecto).altura) / 2;
  const nova = { ...aparencia, altura_titulo: faixa / 2 };
  if ((aparencia.estilo_titulo || 'simples') === 'simples') nova.cor_titulo_rgb = modelo.texto;
  if ((aparencia.posicao_legenda || 'automatica') === 'automatica') {
    Object.assign(nova, { posicao_legenda: 'manual', altura_legenda: 100 - faixa / 2 });
  }
  return nova;
}
