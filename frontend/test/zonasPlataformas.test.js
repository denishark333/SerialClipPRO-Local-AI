import { describe, expect, it } from 'vitest';
import { ZONAS_PLATAFORMAS, centroDaLegenda, conflitoDaLegenda } from '../src/zonasPlataformas';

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

  it('no TikTok, uma frase a 60% passa pelos botões', () => {
    expect(conflitoDaLegenda(ZONAS_PLATAFORMAS.tiktok, 60)).toBe('coluna');
    expect(conflitoDaLegenda(ZONAS_PLATAFORMAS.tiktok, 36)).toBeNull();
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
