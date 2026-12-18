// Regras do título estilizado, as mesmas do render (core/titulo.py).

/** Estilos do título no vídeo, na ordem do seletor (os mesmos de core/titulo.py). */
export const ESTILOS_TITULO = ['simples', 'adesivo', 'caixa', 'faixa', 'tarja'];

/** Texto preto sobre essa cor (fundo claro)? Mesma conta do render. */
export function textoEscuro(hex) {
  const [r, g, b] = [1, 3, 5].map(i => parseInt(hex.slice(i, i + 2), 16) / 255);
  return 0.2126 * r + 0.7152 * g + 0.0722 * b > 0.55;
}

/** Índice da palavra em destaque na tarja: a escolhida ou, sem escolha, a mais longa (a última, no empate). */
export function palavraDestacada(palavras, escolhida) {
  if (!palavras.length) return null;
  if (Number.isInteger(escolhida) && escolhida >= 0 && escolhida < palavras.length) return escolhida;
  return palavras.reduce((melhor, palavra, i) => (palavra.length >= palavras[melhor].length ? i : melhor), 0);
}
