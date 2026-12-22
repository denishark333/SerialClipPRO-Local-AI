// A faixa de papel rasgado do título, igual à do vídeo: as mesmas contas de core/titulo.py (_faixa_rasgada).
// O rasgo é sorteado com o texto como semente; por isso o sorteio repete o do Python (SHA-1 e Mersenne Twister).
// Se a forma mudar no render, mude aqui também: tests/test_previas.py e test/faixaRasgada.test.js comparam os dois.

const girar = (n, bits) => (n << bits) | (n >>> (32 - bits));

/** Os primeiros 32 bits do SHA-1 do texto em UTF-8. */
export function semente(texto) {
  const bytes = [...new TextEncoder().encode(texto)];
  const total = bytes.length * 8;
  bytes.push(0x80);
  while (bytes.length % 64 !== 56) bytes.push(0);
  bytes.push(0, 0, 0, 0, total >>> 24 & 255, total >>> 16 & 255, total >>> 8 & 255, total & 255);
  const h = [0x67452301, 0xefcdab89, 0x98badcfe, 0x10325476, 0xc3d2e1f0];
  for (let inicio = 0; inicio < bytes.length; inicio += 64) {
    const w = Array.from({ length: 16 }, (_, i) => bytes.slice(inicio + i * 4, inicio + i * 4 + 4).reduce((n, b) => (n << 8) | b, 0));
    for (let i = 16; i < 80; i++) w.push(girar(w[i - 3] ^ w[i - 8] ^ w[i - 14] ^ w[i - 16], 1));
    let [a, b, c, d, e] = h;
    w.forEach((palavra, i) => {
      const [f, k] = i < 20 ? [(b & c) | (~b & d), 0x5a827999] : i < 40 ? [b ^ c ^ d, 0x6ed9eba1]
        : i < 60 ? [(b & c) | (b & d) | (c & d), 0x8f1bbcdc] : [b ^ c ^ d, 0xca62c1d6];
      [a, b, c, d, e] = [(girar(a, 5) + f + e + k + palavra) | 0, a, girar(b, 30), c, d];
    });
    [a, b, c, d, e].forEach((valor, i) => { h[i] = (h[i] + valor) | 0; });
  }
  return h[0] >>> 0;
}

/** Um sorteador igual ao random.Random(numero) do Python; cada chamada devolve um número de 0 a 1. */
export function sorteador(numero) {
  const N = 624;
  const mt = new Uint32Array(N);
  mt[0] = 19650218;
  for (let i = 1; i < N; i++) mt[i] = Math.imul(1812433253, mt[i - 1] ^ (mt[i - 1] >>> 30)) + i;
  let i = 1;
  const proximo = () => { if (++i >= N) { mt[0] = mt[N - 1]; i = 1; } };
  for (let k = 0; k < N; k++) { mt[i] = (mt[i] ^ Math.imul(mt[i - 1] ^ (mt[i - 1] >>> 30), 1664525)) + numero; proximo(); }
  for (let k = 1; k < N; k++) { mt[i] = (mt[i] ^ Math.imul(mt[i - 1] ^ (mt[i - 1] >>> 30), 1566083941)) - i; proximo(); }
  mt[0] = 0x80000000;
  let posicao = N;
  const inteiro = () => {
    if (posicao === N) {
      for (let k = 0; k < N; k++) {
        const y = (mt[k] & 0x80000000) | (mt[(k + 1) % N] & 0x7fffffff);
        mt[k] = mt[(k + 397) % N] ^ (y >>> 1) ^ (y & 1 ? 0x9908b0df : 0);
      }
      posicao = 0;
    }
    let y = mt[posicao++];
    y ^= y >>> 11;
    y ^= (y << 7) & 0x9d2c5680;
    y ^= (y << 15) & 0xefc60000;
    return (y ^ (y >>> 18)) >>> 0;
  };
  return () => { const alto = inteiro() >>> 5; return (alto * 67108864 + (inteiro() >>> 6)) / 9007199254740992; };
}

/** Altura da faixa e a inclinação de cada linha (graus, sentido do CSS): uma para cada lado. */
export const ALTURA_FAIXA = 1.34;
export const inclinacaoDaFaixa = indice => (indice % 2 ? 1.5 : -2);

/** Os pontos do papel da linha ``indice`` do título ``texto``, com a ``largura`` dada (tudo em tamanhos de letra). */
export function pontosDaFaixa(texto, indice, largura) {
  const sorte = sorteador(semente(`${texto}|${indice}`));
  const altura = ALTURA_FAIXA;
  const borda = altura * 0.06;
  const dente = altura / 7 * 1.6;
  const passos = Math.max(4, Math.round(largura / (altura * 0.9)));
  const pontos = [];
  for (let i = 0; i <= passos; i++) pontos.push([largura * i / passos, sorte() * borda]);
  for (let i = 1; i < 8; i++) pontos.push([largura - sorte() * dente, altura * i / 8]);
  for (let i = passos; i >= 0; i--) pontos.push([largura * i / passos, altura - sorte() * borda]);
  for (let i = 7; i > 0; i--) pontos.push([sorte() * dente, altura * i / 8]);
  return pontos;
}

let tela;
/** Largura do texto em tamanhos de letra, na fonte da prévia; null se o navegador não souber medir. */
function largura(texto, fonte) {
  tela ??= document.createElement('canvas').getContext('2d');
  if (!tela) return null;
  tela.font = `${fonte.peso} 100px '${fonte.corte}'`;
  return tela.measureText(texto).width / 100;
}

/** As linhas do título, cada uma com a largura, quebradas entre palavras como no render. */
export function linhasDaFaixa(texto, fonte, maximo) {
  const linhas = [];
  for (const palavra of texto.split(' ')) {
    const junta = linhas.length ? `${linhas.at(-1)} ${palavra}` : palavra;
    if (linhas.length && largura(junta, fonte) <= maximo) linhas[linhas.length - 1] = junta;
    else linhas.push(palavra);
  }
  return linhas.map(linha => ({ texto: linha, largura: largura(linha, fonte) }));
}
