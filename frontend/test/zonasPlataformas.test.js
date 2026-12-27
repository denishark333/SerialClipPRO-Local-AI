import { describe, expect, it } from 'vitest';
import { ZONAS_PLATAFORMAS, centroDaLegenda, conflitoDaLegenda } from '../src/zonasPlataformas';
import { margemLateralPct } from '../src/legendas';

describe('zonas das plataformas', () => {
  it('cada plataforma deixa uma faixa livre no meio do quadro', () => {
    for (const [id, zona] of Object.entries(ZONAS_PLATAFORMAS)) {
      expect(zona.topo + zona.base, id).toBeLessThan(50);
      expect(zona.coluna.inicio, id).toBeGreaterThan(zona.topo);
      expect(conflitoDaLegenda(zona, 31.6667), id).toBeNull();  // A Divisão fica livre nas três.
    }
  });

  it('a legenda embaixo cai no nome e na descrição; no topo, nos controles', () => {
    for (const zona of Object.values(ZONAS_PLATAFORMAS)) {
      expect(conflitoDaLegenda(zona, centroDaLegenda({ posicao_legenda: 'embaixo' }))).toBe('base');
      expect(conflitoDaLegenda(zona, centroDaLegenda({ posicao_legenda: 'topo' }))).toBe('topo');
    }
  });

  it('a Palavra forte é um bloco mais alto: fica mais longe da borda e esbarra antes na interface', () => {
    const [classica, forte] = ['classico', 'forte'].map(estilo_legenda => centroDaLegenda({ posicao_legenda: 'embaixo', estilo_legenda }));
    expect(forte).toBeLessThan(classica);
    expect(conflitoDaLegenda(ZONAS_PLATAFORMAS.tiktok, 76, { margem: 20 })).toBeNull();
    expect(conflitoDaLegenda(ZONAS_PLATAFORMAS.tiktok, 76, { margem: 20, forte: true })).toBe('base');
  });

  it('no TikTok, uma frase a 60% passa pelos botões', () => {
    expect(conflitoDaLegenda(ZONAS_PLATAFORMAS.tiktok, 60)).toBe('coluna');
    expect(conflitoDaLegenda(ZONAS_PLATAFORMAS.tiktok, 36)).toBeNull();
  });

  it('a 70% a legenda inteira encolhe e deixa de alcançar os botões', () => {
    for (const zona of Object.values(ZONAS_PLATAFORMAS)) {
      expect(conflitoDaLegenda(zona, 60, { tamanho: 100, margem: margemLateralPct(100) })).toBe('coluna');
      expect(conflitoDaLegenda(zona, 60, { tamanho: 70, margem: margemLateralPct(70) })).toBeNull();
    }
    expect(margemLateralPct(130)).toBeCloseTo(margemLateralPct(100));
    expect(margemLateralPct(50)).toBeCloseTo(101 / 384 * 100);
    expect(conflitoDaLegenda(undefined, 92)).toBeNull();
  });

  it('o Reels cobre também a barra de navegação que o Instagram põe sobre o vídeo', () => {
    expect(conflitoDaLegenda(ZONAS_PLATAFORMAS.reels, 79)).toBe('base');
    expect(conflitoDaLegenda(ZONAS_PLATAFORMAS.shorts, 79)).toBe('coluna');
  });

  it('a altura arrastada vale só na Personalizada', () => {
    expect(centroDaLegenda({ posicao_legenda: 'manual', altura_legenda: 62 })).toBe(62);
    expect(centroDaLegenda({ posicao_legenda: 'automatica', altura_legenda: 62 })).toBe(92);
    expect(centroDaLegenda(undefined)).toBe(92);
  });
});
