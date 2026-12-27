// Texto animado da Edição: as mesmas contas do vídeo (core/texto_animado.py), para a prévia se mexer igual. Os números vêm de
// efeitos.json e tests/dados/efeitos_contas.json confere os dois lados. As larguras entram em vezes a altura das maiúsculas.
import VALORES from '../../efeitos.json';
import { palavraDestacada } from './tituloEstilos';

const V = VALORES.animado;
export const { movimentos: MOVIMENTOS, limite: LIMITE_ANIMADO, contorno: CONTORNO_ANIMADO, altura: ALTURA_ANIMADO, padrao: MOVIMENTO_PADRAO } = V;
export const TAMANHOS_ANIMADO = Object.keys(V.tamanhos);
/** O movimento passa por trás da pessoa (com o recorte dela, de core/pessoa.py). */
export const porTras = movimento => V.atras.includes(movimento);
/** Os que andam letra por letra: o contorno de todas fica embaixo do miolo de todas. */
export const POR_LETRA = ['volta', 'anel'];
const [LARGURA, ALTURA] = [1080, 1920];
const QUADRO = 1 / 60;

const mola = (t, freio = 13, ritmo = 22) => (t <= 0 ? 0 : 1 - Math.exp(-freio * t) * Math.cos(ritmo * t));
const parte = (t, duracao) => Math.min(1, Math.max(0, t / duracao));
const freia = (t, duracao) => 1 - (1 - parte(t, duracao)) ** 4;
const macio = (t, duracao) => { const p = parte(t, duracao); return p * p * (3 - 2 * p); };
const somar = (itens, valor = item => item) => itens.reduce((total, item) => total + valor(item), 0);
const dentro = (valor, minimo, maximo) => (minimo > maximo ? (minimo + maximo) / 2 : Math.min(Math.max(valor, minimo), maximo));

/** Índices das palavras em cada linha, com no máximo ``maximo`` de largura. */
function quebrar(larguras, maximo) {
  const linhas = [];
  let atual = [];
  let soma = 0;
  larguras.forEach((largura, i) => {
    const nova = atual.length ? soma + V.espaco + largura : largura;
    if (atual.length && nova > maximo) { linhas.push(atual); atual = [i]; soma = largura; }
    else { atual = [...atual, i]; soma = nova; }
  });
  return atual.length ? [...linhas, atual] : linhas;
}

/** [[índice, x do meio]] das palavras de uma linha centralizada em x = 0. */
function ladoALado(linha, larguras, altura) {
  let x = -(somar(linha, i => larguras[i]) + V.espaco * (linha.length - 1)) * altura / 2;
  return linha.map(i => {
    const meio = x + larguras[i] * altura / 2;
    x += (larguras[i] + V.espaco) * altura;
    return [i, meio];
  });
}

const emLinhas = (larguras, tamanho) => emBloco(larguras, V.tamanhos[tamanho], V.largura, V.linhas);

function emBloco(larguras, comeca, largura, maximo) {
  let altura = comeca;
  while (altura > 8 && (Math.max(...larguras) * altura > largura || quebrar(larguras, largura / altura).length > maximo)) altura *= 0.95;
  const linhas = quebrar(larguras, largura / altura);
  const passo = altura * V.entrelinha;
  const lugares = [];
  linhas.forEach((linha, n) => ladoALado(linha, larguras, altura).forEach(([i, x]) => { lugares[i] = [x, (n - (linhas.length - 1) / 2) * passo, altura]; }));
  return { lugares, linhas, total: passo * (linhas.length - 1) + altura };
}

function emCartaz(larguras, letras, tamanho) {
  const largura = V.cartaz[tamanho];
  const alvo = Math.max(...letras, Math.round(Math.sqrt(somar(letras, q => q) * 1.9)));
  const linhas = [];
  let conta = 0;
  letras.forEach((quantas, i) => {
    if (linhas.length && conta + 1 + quantas <= alvo) { linhas.at(-1).push(i); conta += 1 + quantas; }
    else { linhas.push([i]); conta = quantas; }
  });
  const soltos = [];
  const meios = [];
  let y = 0;
  let altura = 0;
  for (const linha of linhas) {
    altura = Math.min(largura / (somar(linha, i => larguras[i]) + V.espaco * (linha.length - 1)), largura * V.cartaz_altura);
    for (const [i, x] of ladoALado(linha, larguras, altura)) soltos[i] = [x, y + altura / 2, altura];
    meios.push(y + altura / 2);
    y += altura * (1 + V.cartaz_vao);
  }
  const total = y - altura * V.cartaz_vao;
  return { lugares: soltos.map(([x, meio, a]) => [x, meio - total / 2, a]), linhas, total, meios: meios.map(meio => meio - total / 2) };
}

/** O que se move em cada movimento: as peças, na ordem das contas, quantas letras tem cada palavra e as do texto da frente. */
export function pecasDoAnimado({ movimento, texto, texto_frente: frente }) {
  const separar = valor => String(valor ?? '').toUpperCase().split(/\s+/).filter(Boolean);
  const palavras = separar(texto);
  const daFrente = movimento === 'espia' ? separar(frente) : [];
  let pecas = [...palavras, ...daFrente.flatMap(palavra => [...palavra])];
  if (POR_LETRA.includes(movimento)) pecas = [...palavras.flatMap(palavra => [...palavra]), ...(movimento === 'anel' ? ['•'] : [])];
  else if (['paredao', 'leque'].includes(movimento)) pecas = [palavras.join(' ')];
  return { pecas, letras: palavras.map(palavra => [...palavra].length), frente: daFrente.map(palavra => [...palavra].length) };
}

/** As letras no lugar de pouso, a partir do meio do bloco, a altura dele e as da palavra em destaque. */
function letraPorLetra(larguras, letras, tamanho) {
  let k = 0;
  const palavras = letras.map(quantas => larguras.slice(k, k += quantas));
  const larguraDa = palavra => somar(palavra) + V.folga * (palavra.length - 1);
  const { lugares, total } = emLinhas(palavras.map(larguraDa), tamanho);
  const soltas = palavras.flatMap((palavra, n) => {
    const [meio, y, altura] = lugares[n];
    let x = meio - larguraDa(palavra) * altura / 2;
    return palavra.map(largura => {
      const lugar = [x + largura * altura / 2, y, altura];
      x += (largura + V.folga) * altura;
      return lugar;
    });
  });
  const forte = palavraDestacada(letras.map(q => 'x'.repeat(q)));
  const primeira = somar(letras.slice(0, forte));
  return { lugares: soltas, bloco: total, fortes: Array.from({ length: letras[forte] }, (_, i) => primeira + i) };
}

/** Altura do meio do texto que pousa na frente: abaixo do rosto, sem descer até a legenda. */
const pousoDe = (cy, bloco) => Math.min(cy + V.pouso, V.pouso_maximo, V.pouso_fundo - bloco / 2);

const MONTAR = {
  volta({ saida, duracao }, tamanho, larguras, letras, cx, cy) {
    const util = duracao - saida;
    const { lugares, bloco, fortes } = letraPorLetra(larguras, letras, tamanho);
    return { lugares, fortes, cx, cy, pouso: pousoDe(cy, bloco), viagem: Math.min(V.volta.viagem, util * 0.5), passo: Math.min(V.volta.passo, util * 0.2 / larguras.length) };
  },
  anel({ duracao }, tamanho, larguras, letras, cx, cy) {
    const v = V.anel;
    const [raio, altura] = [v.raios[tamanho], v.alturas[tamanho]];
    const meios = [];
    let x = 0;
    let k = 0;
    for (const quantas of [...letras, 1]) {   // a última "palavra" é o ponto, entre o fim da frase e o começo da próxima
      for (const largura of larguras.slice(k, k += quantas)) { meios.push(x + largura / 2); x += largura + V.folga; }
      x += V.espaco - V.folga;
    }
    const volta = 2 * Math.PI * raio;
    const vezes = Math.max(1, Math.floor(volta / (x * altura) + 0.5));
    return { meios: meios.map(meio => 2 * Math.PI * meio / x / vezes), vezes, altura: altura * Math.min(1.05, volta / (x * altura * vezes)), raio,
      fortes: larguras.slice(1).map((_, i) => i), ritmo: Math.max(1, 2 / duracao),
      cx: dentro(cx, raio + 40, LARGURA - raio - 40), cy: dentro(cy + v.abaixo, 250, 1500) };
  },
  espia({ saida, duracao }, tamanho, larguras, letras, cx, cy, frente) {
    const v = V.espia;
    const n = letras.length;
    const palavras = larguras.slice(0, n);
    // Metade de cada lado da cabeça, com as larguras o mais parecidas possível; uma palavra só vai para o lado mais livre.
    let corte = 1;
    const diferenca = k => Math.abs(somar(palavras.slice(0, k)) - somar(palavras.slice(k)));
    for (let k = 2; k < n; k += 1) if (diferenca(k) < diferenca(corte)) corte = k;
    const livre = { [-1]: cx - v.cabeca, 1: LARGURA - cx - v.cabeca };
    const lados = (n > 1 ? [-1, 1] : [cx >= LARGURA / 2 ? -1 : 1]).map(lado => (livre[lado] >= v.sobra ? lado : livre[1] >= livre[-1] ? 1 : -1));
    const juntos = lados.length === 2 && lados[0] === lados[1];
    const grupos = lados.map((lado, k) => {
      const de = k ? corte : 0;
      const dele = palavras.slice(de, k ? n : corte);
      const { lugares, linhas, total: bloco } = emBloco(dele, v.alturas[tamanho], v.largura, 3);
      const meia = Math.max(...linhas.map(linha => somar(linha, i => dele[i]) + V.espaco * (linha.length - 1))) * lugares[0][2] / 2;
      // Com os dois do mesmo lado, um fica em cima do outro.
      const y = cy + (juntos ? [-bloco / 2 - 70, bloco / 2 + 20] : [-140, 0])[k];
      return { de, lugares, giro: lado < 0 ? 9 : -8, x: dentro(cx + lado * v.afasta, 30 + meia, LARGURA - 30 - meia), y: dentro(y, bloco / 2 + 40, ALTURA - 40 - bloco / 2), entra: k * Math.min(0.32, duracao * 0.08) };
    });
    const fortes = [palavraDestacada(letras.map(q => 'x'.repeat(q)))];
    const util = duracao - saida;
    if (!frente.length) return { grupos, cx, volta: util - 0.22, soltas: [], fortes };
    const { lugares, bloco, fortes: daFrente } = letraPorLetra(larguras.slice(n), frente, tamanho);
    const volta = duracao * 0.44;
    const cai = volta + 0.25;
    return { grupos, cx, volta, soltas: lugares, pouso: pousoDe(cy, bloco), cai, passo: Math.min(0.035, (util - cai) * 0.4 / lugares.length), fortes: [...fortes, ...daFrente.map(i => n + i)] };
  },
  paredao(_, tamanho, [largura], letras, cx, cy) {
    const v = V.paredao;
    const altura = Math.min(v.alturas[tamanho], v.largura / largura);
    const entre = altura * v.entrelinha;
    const lados = Math.min(3, Math.max(1, Math.ceil((v.cobre / entre - 1) / 2)));
    return { altura, entre, lados, vao: (largura + 0.4) * altura, meia: largura * altura / 2, fortes: [0], cy: Math.max(cy + v.abaixo, lados * entre + altura / 2 + 20) };
  },
  leque(_, tamanho, [largura], letras, cx, cy) {
    const v = V.leque;
    const altura = Math.min(v.alturas[tamanho], v.largura / largura);
    const entre = altura * v.entrelinha;
    const lados = Math.min(3, Math.max(1, Math.floor(v.cobre / entre)));
    return { altura, entre, lados, fortes: [0], cy: Math.max(cy, lados * entre + altura / 2 + 20) };
  },
};

/** O plano do texto: onde cada peça (de ``pecasDoAnimado``) fica e quando entra. ``x`` e ``y`` (% da tela): o meio do texto na altura
 *  ou, nos que passam por trás da pessoa, o meio da cabeça dela. */
export function montarAnimado({ movimento, tamanho, x = 50, y = porTras(movimento) ? V.cabeca : V.altura }, larguras, letras, duracao, frente = []) {
  const saida = Math.min(V.saida, duracao * 0.2);
  if (porTras(movimento)) {
    const plano = { movimento, duracao, saida };
    const resto = MONTAR[movimento](plano, tamanho, larguras, letras, LARGURA * x / 100, ALTURA * y / 100, frente);
    return { ...plano, ...resto, fortes: new Set(resto.fortes) };
  }
  const passo = Math.min(V.passo, (duracao - saida) * 0.6 / larguras.length);
  const quando = larguras.map((_, i) => i * passo);
  const plano = { movimento, duracao, saida, ritmo: passo / V.passo, quando };
  let bloco;
  let fortes;
  if (movimento === 'montada') {
    const { total, ...cartaz } = emCartaz(larguras, letras, tamanho);
    const zoom = Math.min(1, V.cartaz_total / total);
    Object.assign(plano, cartaz, { zoom, abre: quando.at(-1) + (cartaz.linhas.length > 1 ? V.abre * plano.ritmo : 0) });
    // As linhas de cor alternam de baixo para cima: a última, que bate, é sempre colorida.
    fortes = cartaz.linhas.filter((_, k) => (cartaz.linhas.length - 1 - k) % 2 === 0).flat();
    bloco = total * zoom;
  } else {
    const { total, ...linhas } = emLinhas(larguras, tamanho);
    Object.assign(plano, linhas);
    fortes = [palavraDestacada(letras.map(q => 'x'.repeat(q)))];
    bloco = total;
  }
  return { ...plano, fortes: new Set(fortes),
    centro: Math.min(Math.max(ALTURA * y / 100, bloco / 2 + V.margem), ALTURA - bloco / 2 - V.margem) };
}

/** ``volta``: giro em torno do próprio eixo vertical, em graus; ``luz``: a cor escurece com a distância; ``atras``: vai na camada de trás da
 *  pessoa; ``vazado``: só o contorno, em branco; ``copia``: qual das repetições da mesma peça. */
const estado = (i, x, y, altura, escala = 1, giro = 0, alfa = 1, janela = null, { volta = 0, luz = 1, atras = false, vazado = false, copia = 0 } = {}) =>
  ({ i, x, y, altura, escala, giro, alfa, janela, volta, luz, atras, vazado, copia });
const saindo = (plano, t) => macio(t - (plano.duracao - plano.saida), plano.saida);

function quique(plano, t) {
  return plano.lugares.map(([x, y, altura], i) =>
    estado(i, LARGURA / 2 + x, plano.centro + y, altura, mola(t - plano.quando[i] + 2 * QUADRO) * (1 - saindo(plano, t))));
}

function subindo(plano, t) {
  return plano.lugares.map(([x, y, altura], i) => {
    const meio = plano.centro + y;
    const curso = altura * V.curso;
    return estado(i, LARGURA / 2 + x, meio + (1 - freia(t - plano.quando[i], 0.38)) * curso - saindo(plano, t) * curso, altura,
      1, 0, 1, [meio - altura * 0.8, meio + altura * 0.58]);
  });
}

function camera(plano, t) {
  const uma = plano.linhas.length === 1;
  let [y, zoom, giro] = [plano.meios[0], uma ? plano.zoom : V.cartaz_perto, 0];
  const paradas = plano.linhas.slice(1).map((linha, k) => [plano.quando[linha[0]] - 0.04, plano.meios[k + 1], V.cartaz_perto, [0, -3, 3][(k + 1) % 3], 0.42]);
  if (!uma) paradas.push([plano.abre, 0, plano.zoom, 0, 0.75]);
  for (const [quando, paraY, paraZoom, paraGiro, dura] of paradas) {
    if (t < quando) continue;
    const k = freia(t - quando, dura * Math.max(0.35, plano.ritmo));
    y += (paraY - y) * k;
    zoom += (paraZoom - zoom) * k;
    giro += (paraGiro - giro) * k;
  }
  const bate = t - plano.quando.at(-1) - 0.13;
  const treme = bate > 0 ? 26 * Math.exp(-11 * bate) : 0;
  return [treme * Math.sin(bate * 95), y + treme * Math.cos(bate * 80) * 0.8, zoom, giro];
}

function montada(plano, t) {
  const [xCamera, yCamera, zoom, giro] = camera(plano, t);
  const a = giro * Math.PI / 180;
  const some = 1 - saindo(plano, t);
  return plano.lugares.flatMap(([x, y, altura], i) => {
    const s = t - plano.quando[i];
    if (s < 0) return [];
    let [escala, dx, alfa, torto] = [1, 0, 1, 0];
    const linha = plano.linhas.findIndex(indices => indices.includes(i));
    const entrada = i === plano.lugares.length - 1 ? 'bate' : ['mola', 'cai', 'esquerda', 'direita'][linha % 4];
    if (entrada === 'mola') escala = mola(s + 2 * QUADRO);
    else if (entrada === 'cai') { escala = 1.9 - 0.9 * freia(s, 0.3); alfa = parte(s, 0.08); }
    else if (entrada === 'bate') { const p = parte(s, 0.13); escala = 3.4 - 2.4 * p * p; alfa = parte(s, 0.06); torto = 9 * (1 - p); }
    else dx = (1 - freia(s, 0.4)) * (entrada === 'esquerda' ? -1250 : 1250);
    const [px, py] = [x + dx - xCamera, y - yCamera];
    return [estado(i, LARGURA / 2 + zoom * (px * Math.cos(a) + py * Math.sin(a)), plano.centro + zoom * (-px * Math.sin(a) + py * Math.cos(a)),
      altura, escala * zoom, giro + torto, alfa * some)];
  });
}

function volta(plano, t) {
  const v = V.volta;
  const fica = 1 - saindo(plano, t);
  return plano.lugares.flatMap(([dx, dy, altura], i) => {
    const s = t - i * plano.passo + QUADRO;
    if (s <= 0) return [];
    const k = macio(s, plano.viagem);
    const angulo = 285 * (1 - k) * Math.PI / 180;
    const pousa = macio(k - 0.68, 0.32);
    const d = s - plano.viagem;
    const x = plano.cx + 20 + v.raio * Math.sin(angulo);
    const y = plano.cy - v.sobe + v.desce * k;
    const onda = d > 0 ? altura * 0.092 * Math.sin(6 * d - i * 0.6) * macio(d - 0.3, 0.4) : 0;
    const perto = (Math.cos(angulo) + 1) / 2;
    const quica = d > 0 ? 1 + 0.28 * Math.exp(-8 * d) * Math.sin(22 * d) : 1;
    return [estado(i, x + (LARGURA / 2 + dx - x) * pousa, y + (plano.pouso + dy - y) * pousa + onda, altura, (0.62 + 0.38 * perto) * quica,
      (i % 2 ? 4 : -4) * pousa - 14 * Math.sin(angulo) * (1 - pousa), parte(s, 0.08) * fica, null, { luz: 0.75 + 0.25 * perto, atras: Math.cos(angulo) <= 0 })];
  });
}

function anel(plano, t) {
  const v = V.anel;
  const s = t * plano.ritmo;
  const some = saindo(plano, t);
  const abre = freia(s, 0.7);
  const raio = plano.raio * abre * (1 + 0.5 * some);
  const gira = v.gira * t + 2.4 * (1 - freia(s, 1.3));
  return Array.from({ length: plano.vezes }, (_, copia) => plano.meios.map((meio, i) => {
    const angulo = meio + 2 * Math.PI * copia / plano.vezes - gira;
    const [seno, cosseno] = [Math.sin(angulo), Math.cos(angulo)];
    const perto = (cosseno + 1) / 2;
    const graus = angulo * 180 / Math.PI;
    return estado(i, plano.cx + raio * seno, plano.cy + (v.fundo * cosseno + v.inclina * seno) * abre, plano.altura, abre * (0.7 + 0.42 * perto), -6, 1 - some, null,
      { volta: graus - 360 * Math.floor(graus / 360), luz: 0.45 + 0.55 * perto, atras: cosseno <= 0, copia });
  })).flat();
}

function espia(plano, t) {
  const fica = 1 - macio(t - plano.volta, 0.22);
  const palavras = plano.grupos.flatMap(grupo => {
    const s = t - grupo.entra;
    if (s <= 0 || fica <= 0) return [];
    const fora = mola(s, 9, 15) * fica;
    const escala = 0.55 + 0.45 * fora;
    const giro = grupo.giro * fora;
    const a = giro * Math.PI / 180;
    return grupo.lugares.map(([x, y, altura], k) => {
      const [dx, dy] = [x * escala, y * escala];
      return estado(grupo.de + k, plano.cx + (grupo.x - plano.cx) * fora + dx * Math.cos(a) + dy * Math.sin(a), grupo.y + 60 * (1 - fora) - dx * Math.sin(a) + dy * Math.cos(a),
        altura, escala, giro, parte(s, 0.05), null, { atras: true });
    });
  });
  const n = somar(plano.grupos, grupo => grupo.lugares.length);
  return [...palavras, ...plano.soltas.flatMap(([dx, dy, altura], i) => {
    const s = t - plano.cai - i * plano.passo;
    if (s <= 0) return [];
    const pulo = altura * 0.1 * Math.sin(7 * s + i * 0.7) * macio(s - 0.5, 0.4);
    return [estado(n + i, LARGURA / 2 + dx, plano.pouso + dy - 0.06 * dx - 90 * (1 - freia(s, 0.3)) + pulo, altura, mola(s + QUADRO, 11, 20), (i % 2 ? 5 : -5) + 3.4, 1 - saindo(plano, t))];
  })];
}

const linhasDe = lados => Array.from({ length: 2 * lados + 1 }, (_, k) => k - lados);

function paredao(plano, t) {
  const v = V.paredao;
  const { vao, meia, lados } = plano;
  return linhasDe(lados).flatMap(linha => {
    const lado = linha % 2 ? 1 : -1;
    const s = t - 0.07 * (linha + lados) + QUADRO;
    if (s <= 0) return [];
    const chega = (1 - freia(s, 0.5)) * 1500 * -lado;
    // Cada linha começa num ponto da frase, e as cópias cobrem a tela de ponta a ponta.
    const comeca = LARGURA / 2 + lado * (v.corre * t - 330) + linha * vao * 0.37;
    const estados = [];
    let copia = 0;
    for (let x = comeca - vao * Math.floor(comeca / vao) - vao; x < LARGURA + meia; x += vao) {
      if (x > -meia) {
        estados.push(estado(0, x + chega, plano.cy + linha * plano.entre, plano.altura, 1, 0, 1 - saindo(plano, t), null,
          { atras: true, vazado: linha % 2 !== 0, copia: 100 * (linha + lados) + copia }));
      }
      copia += 1;
    }
    return estados;
  });
}

function leque(plano, t) {
  const s = t + QUADRO;
  const { lados } = plano;
  const abre = freia(s - 0.16, 0.6);
  // As cópias primeiro: a do meio, cheia, fica por cima delas.
  return linhasDe(lados).sort((a, b) => Math.abs(b) - Math.abs(a) || a - b).filter(linha => !linha || abre > 0.02).map(linha => {
    const onda = V.leque.onda * Math.sin(2.1 * s + linha * 0.9) * macio(s - 0.3, 1);
    return estado(0, LARGURA / 2 + onda, plano.cy + linha * plano.entre * abre, plano.altura, linha ? 1 : 2.4 - 1.4 * freia(s, 0.22), 0,
      (linha ? Math.min(1, abre * 3) : parte(s, 0.06)) * (1 - saindo(plano, t)), null, { atras: true, vazado: linha !== 0, copia: linha + lados });
  });
}

const DESENHAR = { quique, subindo, montada, volta, anel, espia, paredao, leque };

/** O que aparece ``t`` segundos depois do começo: um estado por peça à vista (o meio dela na tela, a altura das
 *  maiúsculas, a escala, o giro anti-horário em graus, a opacidade, a janela que a corta e o resto de ``estado``). */
export function animadoNoInstante(plano, t) {
  return DESENHAR[plano.movimento](plano, t).filter(({ escala, alfa, y, altura, janela }) => {
    const [cima, baixo] = janela ?? [-Infinity, Infinity];
    const meia = altura * escala * 0.8;
    return escala > 0.02 && alfa > 0.01 && y + meia > cima && y - meia < baixo;
  });
}

/** A frase inteira e parada: é o que a prévia mostra com a agulha no começo do bloco. No Espia, os dois textos juntos. */
export function animadoEmDescanso(plano) {
  const inteiro = animadoNoInstante(plano, plano.duracao - plano.saida);
  return plano.movimento === 'espia' ? [...animadoNoInstante(plano, plano.volta), ...inteiro.filter(e => !e.atras)] : inteiro;
}
