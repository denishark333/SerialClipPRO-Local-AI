// Conversão entre a config de enquadramento do backend (studio-config e bases de revisão)
// e o estado do EditorEnquadramento. Tudo em porcentagem da imagem original.

import { TEMPLATES_VERTICAL } from '../../templatesVertical';

// Cada pessoa do Modo Podcast (perfil 1) vira metade do corte: 1080 x 960, ou seja,
// altura = largura * 8/9 em pixels. A área é exatamente o que aparece na metade.
export const PROPORCAO_PESSOA = 8 / 9;

// Padrão do plano aberto: as duas metades do vídeo lado a lado, cada uma com a maior altura que a proporção permite, centralizada. Cobre a cena
// inteira sem uma área invadir a outra.
export function pessoasPadrao(aspecto = 16 / 9) {
  let width = 50;
  let height = width * PROPORCAO_PESSOA * aspecto;
  if (height > 100) {
    height = 100;
    width = height / PROPORCAO_PESSOA / aspecto;
  }
  const y = (100 - height) / 2;
  return [
    { x: 50 - width, y, width, height },
    { x: 50, y, width, height },
  ];
}

const [ESQUERDA_PADRAO, DIREITA_PADRAO] = pessoasPadrao();

export const ENQUADRAMENTO_PADRAO = {
  ativo: false, layout: 'webcam', webcam: { x: 60, y: 55, width: 35, height: 35 }, foco: 50,
  esquerda: ESQUERDA_PADRAO, direita: DIREITA_PADRAO, direitaEmCima: false, vertical: 'preencher', template: 'moldura_branca', fundo: 'desfocado',
  // Recorte da tela: uma parte do vídeo mostrada à parte na montagem, sem reconhecimento de rosto.
  recorteAtivo: false, recorte: { x: 2, y: 2, width: 25, height: 25 },
};

// Uma área salva, só se couber inteira entre ``minX`` e ``maxX`` (como o backend exige): a metade de cada
// lado do Podcast, ou o vídeo todo no recorte da tela.
function caixaLado(box, minX, maxX) {
  if (!(box?.w > 0 && box?.h > 0)) return null;
  if (box.x < minX - 0.001 || box.x + box.w > maxX + 0.001 || box.y < 0 || box.y + box.h > 100.001) return null;
  return { x: box.x, y: box.y, width: box.w, height: box.h };
}

function paraBox(valor) {
  return {
    x: Number(valor.x.toFixed(4)),
    y: Number(valor.y.toFixed(4)),
    w: Number(valor.width.toFixed(4)),
    h: Number(valor.height.toFixed(4)),
  };
}

export function configParaEnquadramento(config) {
  const resultado = { ...ENQUADRAMENTO_PADRAO, ativo: Boolean(config?.modo_estudio_ativo) };
  const foco = Number(config?.foco_conteudo);
  if (Number.isFinite(foco)) resultado.foco = Math.max(0, Math.min(100, foco));
  if (['podcast', 'react'].includes(config?.layout_estudio)) resultado.layout = config.layout_estudio;
  const box = config?.crop_webcam;
  if (box?.w > 0 && box?.h > 0) {
    // Presets muito antigos guardavam pixels de uma fonte 1920x1080.
    const pixels = box.w > 100 || box.h > 100;
    resultado.webcam = {
      x: pixels ? box.x / 1920 * 100 : box.x,
      y: pixels ? box.y / 1080 * 100 : box.y,
      width: pixels ? box.w / 1920 * 100 : box.w,
      height: pixels ? box.h / 1080 * 100 : box.h,
    };
  }
  resultado.esquerda = caixaLado(config?.crop_esquerda, 0, 50) || ESQUERDA_PADRAO;
  resultado.direita = caixaLado(config?.crop_direita, 50, 100) || DIREITA_PADRAO;
  resultado.direitaEmCima = Boolean(config?.podcast_direita_em_cima);
  resultado.vertical = ['inteiro', 'template'].includes(config?.enquadramento_vertical) ? config.enquadramento_vertical : 'preencher';
  resultado.template = TEMPLATES_VERTICAL.some(modelo => modelo.id === config?.template_vertical)
    ? config.template_vertical : TEMPLATES_VERTICAL[0].id;
  resultado.recorteAtivo = Boolean(config?.recorte_ativo);
  resultado.recorte = caixaLado(config?.crop_recorte, 0, 100) || ENQUADRAMENTO_PADRAO.recorte;
  resultado.fundo = config?.fundo_inteiro === 'preto' ? 'preto' : 'desfocado';
  return resultado;
}

export function enquadramentoParaConfig({
  ativo, layout = 'webcam', webcam, foco, esquerda, direita, direitaEmCima = false, vertical = 'preencher', template = 'moldura_branca', fundo = 'desfocado',
  recorteAtivo = false, recorte = ENQUADRAMENTO_PADRAO.recorte,
}) {
  return {
    modo_estudio_ativo: ativo,
    enquadramento_feito: ativo,
    foco_conteudo: Number(foco.toFixed(2)),
    crop_jogo: { x: 0, y: 0, w: 100, h: 100 },
    crop_webcam: paraBox(webcam),
    layout_estudio: layout,
    // O Podcast troca sozinho a cada plano, pelos rostos: close ou tela dividida.
    perfil_podcast: 'automatico',
    crop_esquerda: paraBox(esquerda || ESQUERDA_PADRAO),
    crop_direita: paraBox(direita || DIREITA_PADRAO),
    podcast_direita_em_cima: direitaEmCima,
    enquadramento_vertical: ['inteiro', 'template'].includes(vertical) ? vertical : 'preencher',
    template_vertical: template,
    recorte_ativo: recorteAtivo,
    crop_recorte: paraBox(recorte),
    fundo_inteiro: fundo === 'preto' ? 'preto' : 'desfocado',
  };
}

// Cores dos quadros do Podcast: as mesmas no vídeo e em volta de cada parte da montagem.
export const CORES_QUADRO = {
  esquerda: { borda: 'border-cyan-300', anel: 'ring-cyan-300', fundo: 'bg-cyan-400/5' },
  direita: { borda: 'border-amber-300', anel: 'ring-amber-300', fundo: 'bg-amber-400/5' },
  centro: { borda: 'border-fuchsia-400', anel: 'ring-fuchsia-400', fundo: 'bg-fuchsia-400/5' },
};
