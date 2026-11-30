// Nota de 0 a 10 de um corte avaliado pela IA: (2 × interesse + clareza + desfecho) / 2, arredondada.
// Sugestões automáticas e cortes antigos não têm as notas parciais e ficam sem nota.
export function notaDoCorte(curadoria) {
  if (!curadoria || !['recomendado', 'revisar'].includes(curadoria.avaliacao)) return null;
  const { interesse, clareza, desfecho } = curadoria;
  if (![interesse, clareza, desfecho].every(Number.isFinite)) return null;
  const bruta = 2 * interesse + clareza + desfecho;
  return { valor: Math.round(bruta / 2), bruta, interesse, clareza, desfecho };
}

// 0 a 3 vermelho, 4 a 7 amarelo, 8 a 10 verde (nos tons do app).
export const corDaNota = (valor) => (valor <= 3 ? 'border-rose-400 bg-rose-950/50 text-rose-200'
  : valor <= 7 ? 'border-amber-300 bg-amber-950/40 text-amber-200' : 'border-lime-300 bg-lime-950/40 text-lime-200');

// Mesma ordem na galeria e na Revisão de Legendas: pela nota da IA (sem nota vão para o fim, na ordem de geração).
export function ordenarPelaNota(itens, curadoriaDe) {
  const bruta = item => notaDoCorte(curadoriaDe(item))?.bruta ?? -1;
  return [...itens].sort((a, b) => bruta(b) - bruta(a));
}
