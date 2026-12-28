// Legenda "Fala na cena": o app decide as palavras, o lugar e o tamanho (core/fala_na_cena.py) e manda o plano pronto. Aqui fica só
// o movimento, com as mesmas contas e os mesmos números do vídeo (efeitos.json; tests/dados/efeitos_contas.json confere os dois).
import VALORES from '../../efeitos.json';
import { CORES_LEGENDA, FONTES_LEGENDA } from './legendas';

const V = VALORES.fala_na_cena;
export const fonteDe = id => FONTES_LEGENDA.find(f => f.id === id) || FONTES_LEGENDA[0];
export const corDe = aparencia => CORES_LEGENDA[aparencia?.cor_legenda] || CORES_LEGENDA.amarelo;
/** As palavras pequenas são sempre de pincel. */
export const FONTE_PINCEL = fonteDe(V.pincel);
export const SOMBRA = V.sombra;
/** Quanto uma palavra ainda aparece depois da hora de sair (s). */
export const SAI = V.sai;
const QUADRO = 1 / 60;

/** O movimento de uma palavra, ``t`` segundos depois de entrar e a ``falta`` segundos de sair: { dy, alfa, rastro }; null fora da tela. */
export function falaNoInstante(t, falta) {
  if (t < 0 || falta <= -V.sai) return null;
  const entrou = 1 - (1 - Math.min(1, t / V.entra)) ** 4;
  const sai = Math.max(0, -falta / V.sai);
  return { dy: (1 - entrou) * V.sobe - sai * sai * V.sai_sobe, alfa: Math.min(1, t / V.aparece) * (1 - sai),
    rastro: (1 - entrou) * V.borrao + sai * V.sai_borrao };
}

/** Quantas vezes a imagem está ampliada em ``t``; a mesma conta do vídeo (core/fala_na_cena.zoom_no_instante). */
export function zoomNoInstante(zoom, t) {
  if (!(t >= zoom.inicio && t < zoom.acaba)) return 1;
  const v = V.zoom;
  const passou = t - zoom.inicio;
  const volta = Math.min(1, Math.max(0, (t - zoom.ate) / v.sai));
  return 1 + (zoom.quanto * (1 - (1 - Math.min(1, passou / v.entra)) ** 4) + v.avanca * Math.min(v.avanca_ate, passou)) * (1 - volta * volta * (3 - 2 * volta));
}

const valida = g => g.text.trim() && g.end > g.start;

/** As legendas que vão para o plano, com as escolhas da pessoa em cada uma. */
export const legendasDoPlano = legendas => legendas.filter(valida).map(({ start, end, text, forte, lugar, zoom }) => ({ start, end, text, forte, lugar, zoom }));

/** O que o app decidiu para uma legenda, ou undefined: ela está fora do corte, ou o plano ainda não chegou. */
export function fraseDaLegenda(plano, legendas, legenda) {
  if (!plano?.pronto) return undefined;
  const validas = legendas.filter(valida);
  const n = validas.length === plano.pedidas.length ? validas.indexOf(legenda) : plano.pedidas.findIndex(g => g.start === legenda.start && g.end === legenda.end);
  return plano.frases.find(frase => frase.indice === n);
}

const PARADA = { dy: 0, alfa: 1, rastro: 0 };
const naTela = (frase, instante) => instante >= frase.inicio && instante < frase.ate;

/** As frases do plano em ``instante``: tocando, também as que ainda estão saindo. */
export const frasesNaTela = (frases, instante, tocando) => frases.filter(frase => (tocando
  ? instante >= frase.inicio && instante < frase.ate + V.sai : naTela(frase, instante)));

/** As palavras das frases dadas, como estão em ``instante``; sem ele, paradas e completas (o vídeo em pausa). */
export const palavrasNoInstante = (frases, instante) => frases.flatMap(frase => frase.pecas.map((peca, k) => {
  const estado = instante == null ? PARADA : falaNoInstante(instante + QUADRO - peca.inicio, peca.ate - instante);
  return estado && { ...peca, ...estado, chave: `${frase.indice}-${k}` };
}).filter(Boolean));

/** O bloco da frente levado para outra ``altura`` (% da tela), enquanto o app não refaz o plano com ela. */
export function naAltura(frases, altura) {
  return frases.map(frase => {
    const desce = frase.lugar === 'frente' ? altura * 19.2 - frase.meio : 0;
    return desce ? { ...frase, meio: frase.meio + desce, pecas: frase.pecas.map(peca => ({ ...peca, y: peca.y + desce })) } : frase;
  });
}

/** O bloco da frente em uma linha de pequenas e a palavra grande, para a simulação da Marca do Canal. As larguras entram em vezes a
 *  altura das maiúsculas. Devolve { pequena, grande, meia, total }: as alturas, onde ficam (a partir do meio do bloco) e a do bloco. */
export function blocoDaFrente(larguraPequenas, larguraGrande, escala = 1, tipo = 'webcam') {
  const [maxima, pequena] = V.na_frente[tipo].map(valor => valor * escala);
  const grande = Math.min(maxima, V.cabe * Math.min(1, escala) / larguraGrande);
  const vao = V.vao + Math.tan(V.giro * Math.PI / 180) * larguraPequenas * pequena / 2;
  const total = pequena + vao + grande;
  return { pequena, grande, total, yPequena: (pequena - total) / 2, yGrande: (total - grande) / 2, giro: V.giro };
}

/** A palavra de trás na simulação: a altura das maiúsculas. */
export const alturaDeTras = (larguraGrande, escala = 1) => Math.min(V.por_tras.webcam[0] * escala, V.cabe * Math.min(1, escala) / larguraGrande);

/** O meio do bloco da frente na simulação, em % da altura: na divisão da webcam (``marcaAte``: embaixo da marca do canal, se ela
 *  estiver ali; em % da altura) ou no lugar escolhido. */
export function centroDaFala(config, { total, pequena }, marcaAte = null) {
  const meia = total / 38.4;
  const lugares = { topo: 3.4722 + meia, embaixo: 96.5278 - meia, manual: config?.altura_legenda ?? 50 };
  return lugares[config?.posicao_legenda] ?? (marcaAte === null ? (576 - pequena) / 19.2 : marcaAte + 0.73) + meia;
}
