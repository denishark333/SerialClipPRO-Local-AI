// Legenda "Palavra forte": as mesmas contas do vídeo (core/legenda_forte.py), para a prévia se mexer igual. Os números vêm de
// efeitos.json e tests/dados/efeitos_contas.json confere os dois lados. As larguras entram em vezes a altura das maiúsculas.
import VALORES from '../../efeitos.json';

const V = VALORES.legenda_forte;
export const FICA_NA_TELA = V.fica;
const COMUNS = new Set(V.comuns.split(' '));
const QUADRO = 1 / 60;

const somar = itens => itens.reduce((total, item) => total + item, 0);
const separar = texto => String(texto ?? '').trim().split(/\s+/).filter(Boolean);

/** Quanto a palavra serve para ser a forte: o número de letras, ou zero nas comuns e nas muito curtas. */
function forca(palavra) {
  const letras = palavra.toLowerCase().normalize('NFD').replace(/[^\p{L}\p{N}]/gu, '');
  const total = [...letras].length;
  return COMUNS.has(letras) || total < 3 ? 0 : total;
}

/** Os índices das palavras que andam juntas: cada uma sozinha, ou dois ou três nomes próprios seguidos ("Pirate Bay"). */
export function unidades(textos) {
  const maiuscula = letra => letra !== letra.toLowerCase() && letra === letra.toUpperCase();
  const nome = i => maiuscula([...textos[i]][0]) && forca(textos[i]) > 0;
  const saida = [];
  for (let i = 0; i < textos.length;) {
    let fim = i + 1;
    while (nome(i) && fim < textos.length && nome(fim) && !'.!?,;:'.includes(textos[fim - 1].at(-1))) fim += 1;
    const indices = Array.from({ length: fim - i }, (_, n) => i + n);
    // Uma fileira maior que isso é um título com iniciais maiúsculas, não um nome.
    if (indices.length <= V.nomes) saida.push(indices); else saida.push(...indices.map(n => [n]));
    i = fim;
  }
  return saida;
}

/** Posição, em ``unidades(textos)``, da palavra forte: a escolhida ou, sem escolha, a mais longa fora das comuns (a última, no empate). */
export function palavraForte(textos, escolhida) {
  const grupos = unidades(textos);
  if (Number.isInteger(escolhida) && escolhida >= 0 && escolhida < textos.length) return grupos.findIndex(grupo => grupo.includes(escolhida));
  const forcas = grupos.map(grupo => somar(grupo.map(i => forca(textos[i]))));
  return forcas.reduce((melhor, valor, k) => (valor >= forcas[melhor] ? k : melhor), 0);
}

/** O que se move, na ordem da fala: [texto, índice da primeira palavra, 'antes' | 'forte' | 'depois']. */
export function pecasDaLegenda(textos, escolhida) {
  const grupo = unidades(textos)[palavraForte(textos, escolhida)];
  const [primeira, ultima] = [grupo[0], grupo.at(-1)];
  const semPonto = texto => texto.replace(/[.,;:]+$/, '') || texto;
  return [
    ...textos.slice(0, primeira).map((texto, i) => [i === primeira - 1 ? semPonto(texto) : texto, i, 'antes']),
    [semPonto(grupo.map(i => textos[i]).join(' ')), primeira, 'forte'],
    ...textos.slice(ultima + 1).map((texto, n) => [ultima + 1 + n === textos.length - 1 ? semPonto(texto) : texto, ultima + 1 + n, 'depois']),
  ];
}

function quebrar(larguras, maximo) {
  const linhas = [];
  let soma = 0;
  larguras.forEach((largura, i) => {
    if (linhas.length && soma + V.espaco + largura <= maximo) { linhas.at(-1).push(i); soma += V.espaco + largura; }
    else { linhas.push([i]); soma = largura; }
  });
  return linhas;
}

/** Linhas e altura da letra da frase pequena: numa linha só, se couber apertando um pouco; senão, em linhas parecidas. */
function emLinhas(larguras, pequena, maximo) {
  if (!larguras.length) return [[], pequena];
  const total = somar(larguras) + V.espaco * (larguras.length - 1);
  if (total * pequena <= maximo / V.aperta) return [[larguras.map((_, i) => i)], Math.min(pequena, maximo / total)];
  const maior = Math.max(...larguras);
  const altura = Math.min(pequena, maximo / maior);
  let cabe = maximo / altura;
  let linhas = quebrar(larguras, cabe);
  while (cabe * 0.97 >= maior && quebrar(larguras, cabe * 0.97).length === linhas.length) {
    cabe *= 0.97;
    linhas = quebrar(larguras, cabe);
  }
  return [linhas, altura];
}

/** Onde cada peça fica, em pixels do corte a partir do meio do bloco: lugares [x, y, altura das maiúsculas] e a altura do bloco.
 *  ``maiuscula``: a altura das maiúsculas da legenda em 100%. */
export function montarLegenda(papeis, larguras, maiuscula, escala = 1) {
  const pequena = V.pequena * maiuscula * escala;
  const maximo = V.largura * Math.min(1, escala);
  const k = papeis.indexOf('forte');
  const grande = Math.min(V.forte * maiuscula * escala, maximo / larguras[k]);
  const blocos = [emLinhas(larguras.slice(0, k), pequena, maximo), emLinhas(larguras.slice(k + 1), pequena, maximo)];
  const total = grande + somar(blocos.map(([linhas, altura]) => linhas.length * altura * V.entrelinha));
  const lugares = [];
  let y = -total / 2;
  blocos.forEach(([linhas, altura], n) => {
    const passo = altura * V.entrelinha;
    const primeira = n ? k + 1 : 0;
    for (const linha of linhas) {
      const meio = y + (n ? passo - altura / 2 : altura / 2);
      let x = -(somar(linha.map(i => larguras[primeira + i])) + V.espaco * (linha.length - 1)) * altura / 2;
      for (const i of linha) {
        const largura = larguras[primeira + i];
        lugares[primeira + i] = [x + largura * altura / 2, meio, altura];
        x += (largura + V.espaco) * altura;
      }
      y += passo;
    }
    if (!n) { lugares[k] = [0, y + grande / 2, grande]; y += grande; }
  });
  return { lugares, total, escala };
}

/** Como a peça ``i`` está em ``t`` (s desde o começo da frase); null antes de ela ser falada ou depois de ``ate``. */
export function legendaNoInstante({ lugares, escala }, i, forte, entrada, ate, t) {
  const s = t - entrada + QUADRO;
  if (s <= 0 || t > ate) return null;
  const [x, y, altura] = lugares[i];
  const tipo = forte ? 1 : 0;
  const entrou = 1 - (1 - Math.min(1, s / V.entra[tipo])) ** 3;
  const some = Math.max(0, 1 - (ate - t) / V.sai);
  return { x, y: y + (V.comeca - V.sobe * (1 - Math.exp(-t / V.ritmo)) + (1 - entrou) * V.vem[tipo]) * escala, altura,
    escala: forte ? V.cresce + (1 - V.cresce) * entrou : 1, alfa: Math.min(1, s / V.aparece[tipo]) * (1 - some),
    brilho: 0.5 + 0.5 * Math.exp(-3 * Math.max(0, s - 0.1)) };
}

/** A frase inteira, no meio do lugar dela: para o vídeo em pausa e a simulação da Marca do Canal. */
export const legendaParada = ({ lugares }, i) => ({ x: lugares[i][0], y: lugares[i][1], altura: lugares[i][2], escala: 1, alfa: 1, brilho: 0.75 });

/** Quando cada palavra da frase começa (s): o tempo real, se o texto e os limites não mudaram; senão, pelo tamanho de cada palavra
 *  (como subtitles.palavras_da_frase). */
export function temposDaFrase({ text, start, end, palavras }) {
  const termos = separar(text);
  const reais = palavras?.length === termos.length && palavras.every((p, i) => p.word.trim() === termos[i])
    && Math.abs(palavras[0].start - start) < 0.01 && Math.abs(Math.max(...palavras.map(p => p.end)) - end) < 0.01;
  if (reais) return palavras.map(p => p.start);
  const total = somar(termos.map(termo => termo.length + 1));
  let antes = 0;
  return termos.map(termo => {
    const inicio = start + (end - start) * antes / total;
    antes += termo.length + 1;
    return inicio;
  });
}

/** A frase que está na tela em ``instante`` e até quando ela fica: um pouco além da fala, sem passar do começo da próxima. */
export function fraseNoInstante(legendas, instante) {
  const i = legendas.findLastIndex(g => g.start <= instante);
  if (i < 0) return null;
  const ate = Math.min(legendas[i].end + V.fica, legendas[i + 1]?.start ?? Infinity);
  return instante < ate ? { frase: legendas[i], ate } : null;
}

/** A escolha depois de o texto da legenda mudar: a mesma palavra, onde ela estiver; sem ela, volta a ser a do app. */
function escolhaDepoisDeEditar(antes, depois, escolhida) {
  if (!Number.isInteger(escolhida)) return undefined;
  const palavra = separar(antes)[escolhida];
  const textos = separar(depois);
  if (textos[escolhida] === palavra) return escolhida;
  // Trocou as letras dela sem mexer no número de palavras: continua sendo a mesma.
  if (textos.length === separar(antes).length) return escolhida;
  const lugar = textos.indexOf(palavra);
  return lugar < 0 ? undefined : lugar;
}

/** O texto novo de uma legenda, com a palavra forte escolhida acompanhando. */
export const comTextoNovo = (legenda, text) => ({ ...legenda, text, forte: escolhaDepoisDeEditar(legenda.text, text, legenda.forte) });

export const palavrasDoTexto = separar;
