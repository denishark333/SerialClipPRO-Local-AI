// Desenhos do Editor por cima da imagem (seta, círculo, To Be Continued), com as mesmas contas de
// core/sobreposicoes.py, para a prévia da tela vertical. Medidas em px do corte 1080 x 1920, de efeitos.json.
import VALORES from '../../efeitos.json';

export const LARGURA = 1080;
export const ALTURA = 1920;
const SETA = VALORES.seta;

/** Ângulo (radianos) para onde a seta aponta: ela vem do lado do meio da tela; com o alvo no meio, de cima
 *  e da direita. */
export function direcaoDaSeta(alvoX, alvoY) {
  let vx = LARGURA / 2 - alvoX;
  let vy = ALTURA / 2 - alvoY;
  if (Math.hypot(vx, vy) < 160) { vx = 1; vy = -1; }
  return Math.atan2(-vy, -vx);
}

/** Pontos da seta ("x,y x,y ...") com a ponta a ``distancia`` px do alvo, apontando em ``angulo``. */
export function formaDaSeta(alvoX, alvoY, angulo, distancia) {
  const { comprimento: c, cabeca: k } = SETA;
  const h = SETA.haste / 2;
  const p = SETA.ponta / 2;
  const local = [[0, 0], [-k, -p], [-k, -h], [-c, -h], [-c, h], [-k, h], [-k, p]];
  const ux = Math.cos(angulo);
  const uy = Math.sin(angulo);
  const tx = alvoX - ux * distancia;
  const ty = alvoY - uy * distancia;
  return local.map(([x, y]) => `${(tx + x * ux - y * uy).toFixed(1)},${(ty + x * uy + y * ux).toFixed(1)}`).join(' ');
}

/** A seta ``t`` segundos depois de aparecer: entra rápido e fica rondando o alvo, com a ponta sempre virada para ele,
 *  como core/sobreposicoes.pontos_da_seta. */
export function setaNoTempo(alvoX, alvoY, t) {
  const entrada = Math.min(1, t / SETA.entrada);
  const angulo = direcaoDaSeta(alvoX, alvoY) + SETA.balanco * Math.sin(2 * Math.PI * t / SETA.periodo_balanco);
  const distancia = SETA.distancia + SETA.ronda * (1 + Math.sin(2 * Math.PI * t / SETA.periodo_ronda)) / 2 + (1 - entrada) ** 2 * SETA.chegada;
  return formaDaSeta(alvoX, alvoY, angulo, distancia);
}

/** O traço do círculo à mão (um pouco mais de uma volta, ondulando e abrindo no fim), como caminho SVG. */
export function caminhoDoCirculo(centroX, centroY, raio) {
  const pontos = [];
  const total = 84;
  for (let k = 0; k <= total; k++) {
    const f = k / total;
    const angulo = -110 * Math.PI / 180 - 2 * Math.PI * 1.1 * f;
    const onda = 1 + 0.05 * Math.sin(3 * angulo + 1.3) + 0.03 * Math.sin(5 * angulo) + 0.07 * f;
    pontos.push([centroX + raio * onda * Math.cos(angulo), centroY + raio * 0.82 * onda * Math.sin(angulo)]);
  }
  return pontos.map(([x, y], i) => `${i ? 'L' : 'M'}${x.toFixed(1)} ${y.toFixed(1)}`).join('');
}

/** A seta do To Be Continued como no meme (core/sobreposicoes.formas_continua): ponta em (0, 0), o corpo e
 *  os dois recortes inclinados depois dele. */
export const FORMAS_CONTINUA = VALORES.continua.formas.map(forma => forma.map(ponto => ponto.join(',')).join(' '));
export const PONTA_CONTINUA = VALORES.continua.ponta;
/** A seta termina de entrar neste tempo (s); a virada da música cai aí. */
export const ENTRADA_CONTINUA = VALORES.continua.entrada;

export const LEMBRAR_AUDIO = 'serialclippro.audioContinua';

/** O último áudio usado no To Be Continued ({audio, nome_audio, duracao}), para os próximos começarem com ele. */
export function audioLembrado() {
  try {
    const salvo = JSON.parse(localStorage.getItem(LEMBRAR_AUDIO) || 'null');
    return salvo?.audio ? salvo : null;
  } catch {
    return null;
  }
}
