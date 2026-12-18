// Templates do corte vertical: o vídeo inteiro, menor, sobre um fundo liso ou desfocado, com o título na faixa de
// cima e a legenda na de baixo. Mesmas contas de core/composition.py (TEMPLATES e opcoes_no_template).

export const TEMPLATES_VERTICAL = [
  { id: 'moldura_branca', fundo: '#ffffff', largura: 0.92, texto: '#111111' },
  { id: 'moldura_preta', fundo: '#000000', largura: 0.92, texto: '#ffffff' },
  // Sem cor: o próprio vídeo desfocado. O título mantém a cor e o contorno da Marca do Canal.
  { id: 'fundo_desfocado', fundo: null, largura: 1, texto: null },
];

// Altura máxima do vídeo (fração da tela): um vídeo alto ainda deixa faixas para o título e a legenda.
const ALTURA_MAXIMA = 0.6;

export const templateVertical = id => TEMPLATES_VERTICAL.find(modelo => modelo.id === id) || TEMPLATES_VERTICAL[0];

// Recorte da tela, acima do vídeo: altura máxima e o espaço entre os dois (px de 1080 x 1920).
const ALTURA_RECORTE = 480;
const ESPACO_RECORTE = 24;

/** Onde cada parte fica no template, em % da tela 9:16: ``video``, ``recorte`` (ou null) e ``faixa``, a
 *  altura livre em cima e embaixo. Mesmas contas de medidas_do_template. ``aspecto``: largura / altura
 *  do vídeo; ``recorte``: a área escolhida, em % do vídeo, ou null com ele desligado. */
export function medidasDoTemplate(modelo, aspecto, recorte = null) {
  const larguraUtil = 1080 * modelo.largura;
  const caixa = (largura, altura, topo) => ({
    left: (1080 - largura) / 2 / 1080 * 100, top: topo / 1920 * 100, width: largura / 1080 * 100, height: altura / 1920 * 100,
  });
  let ocupado = 0;
  let alturaUtil = 1920 * ALTURA_MAXIMA;
  let larguraRecorte = 0;
  if (recorte) {
    const formato = recorte.width / recorte.height * aspecto;
    larguraRecorte = Math.min(larguraUtil, ALTURA_RECORTE * formato);
    ocupado = larguraRecorte / formato + ESPACO_RECORTE;
    alturaUtil -= ALTURA_RECORTE + ESPACO_RECORTE;
  }
  const largura = Math.min(larguraUtil, alturaUtil * aspecto);
  const altura = largura / aspecto;
  const faixa = (1920 - ocupado - altura) / 2;
  return {
    video: caixa(largura, altura, faixa + ocupado),
    recorte: recorte && caixa(larguraRecorte, ocupado - ESPACO_RECORTE, faixa),
    faixa: faixa / 1920 * 100,
  };
}

export const usaTemplate = enquadramento => !enquadramento?.ativo && enquadramento?.vertical === 'template';

/** O recorte da tela em uso (em % do vídeo), ou null com a chave desligada. */
export const recorteEmUso = enquadramento => (enquadramento?.recorteAtivo ? enquadramento.recorte : null);

/** A aparência do título e da legenda ajustada ao template, como o render faz: o título no meio da faixa
 *  de cima (no Simples, na cor que aparece sobre o fundo) e a legenda automática no meio da de baixo. */
export function aparenciaNoTemplate(aparencia, enquadramento, aspecto) {
  if (!aparencia || !usaTemplate(enquadramento)) return aparencia;
  const modelo = templateVertical(enquadramento.template);
  const { faixa } = medidasDoTemplate(modelo, aspecto, recorteEmUso(enquadramento));
  const nova = { ...aparencia, altura_titulo: faixa / 2 };
  if (modelo.texto && (aparencia.estilo_titulo || 'simples') === 'simples') nova.cor_titulo_rgb = modelo.texto;
  if ((aparencia.posicao_legenda || 'automatica') === 'automatica') {
    Object.assign(nova, { posicao_legenda: 'manual', altura_legenda: 100 - faixa / 2 });
  }
  return nova;
}
