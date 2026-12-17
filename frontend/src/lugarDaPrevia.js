const MARGEM = 12;

// Ao lado do card, no lado em que couber; sem espaço dos dois lados, encosta na borda da tela.
export function lugarDaPrevia(card, previa, tela) {
  const direita = card.right + MARGEM;
  const esquerda = card.left - MARGEM - previa.width;
  const x = direita + previa.width + MARGEM <= tela.width ? direita : esquerda >= MARGEM ? esquerda : tela.width - previa.width - MARGEM;
  return { left: Math.max(MARGEM, x), top: Math.max(MARGEM, Math.min(card.top, tela.height - previa.height - MARGEM)) };
}
