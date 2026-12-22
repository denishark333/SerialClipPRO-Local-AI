import { describe, expect, it } from 'vitest';
import { pontosDaFaixa } from '../src/faixaRasgada';
import exemplos from './faixaRasgada.json';

describe('faixa rasgada da prévia', () => {
  // Os pontos vêm do render: tests/test_previas.py confere o mesmo arquivo com core/titulo.py.
  it.each(exemplos)('tem o mesmo rasgo do vídeo em "$texto"', ({ texto, indice, largura, pontos }) => {
    const desenhados = pontosDaFaixa(texto, indice, largura);
    expect(desenhados).toHaveLength(pontos.length);
    desenhados.flat().forEach((valor, i) => expect(Math.abs(valor - pontos.flat()[i])).toBeLessThan(0.002));
  });
});
