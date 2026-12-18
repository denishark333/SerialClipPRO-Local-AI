import { describe, expect, it } from 'vitest';
import { aparenciaNoTemplate, medidasDoTemplate, templateVertical } from '../src/templatesVertical';

const APARENCIA = { estilo_titulo: 'simples', posicao_legenda: 'automatica', altura_titulo: 22, cor_titulo: 'branco' };
const TEMPLATE = { ativo: false, vertical: 'template', template: 'moldura_branca' };

describe('templates do corte vertical', () => {
  it('o vídeo 16:9 ocupa 92% da largura, como no render (992 x 558 px)', () => {
    const { width: largura, height: altura } = medidasDoTemplate(templateVertical('moldura_branca'), 16 / 9).video;
    expect(largura).toBeCloseTo(92, 5);
    expect(altura * 19.2).toBeCloseTo(558.9, 0);
  });

  it('o título e a legenda automática vão para o meio das faixas; o título simples pega a cor do template', () => {
    const nova = aparenciaNoTemplate(APARENCIA, TEMPLATE, 16 / 9);
    const faixa = (100 - medidasDoTemplate(templateVertical('moldura_branca'), 16 / 9).video.height) / 2;
    expect(nova.altura_titulo).toBeCloseTo(faixa / 2, 5);
    expect(nova).toMatchObject({ posicao_legenda: 'manual', cor_titulo_rgb: '#111111' });
    expect(nova.altura_legenda).toBeCloseTo(100 - faixa / 2, 5);
  });

  it('a posição escolhida da legenda e os estilos com forma ficam; fora do template nada muda', () => {
    const nova = aparenciaNoTemplate({ ...APARENCIA, posicao_legenda: 'topo', estilo_titulo: 'caixa' }, TEMPLATE, 16 / 9);
    expect(nova.posicao_legenda).toBe('topo');
    expect(nova.cor_titulo_rgb).toBeUndefined();
    expect(aparenciaNoTemplate(APARENCIA, { ...TEMPLATE, ativo: true }, 16 / 9)).toBe(APARENCIA);
    expect(aparenciaNoTemplate(APARENCIA, { ativo: false, vertical: 'inteiro' }, 16 / 9)).toBe(APARENCIA);
  });

  it('com o recorte da tela, as medidas são as do render', () => {
    const recorte = { x: 2, y: 2, width: 15, height: 40 };
    const medidas = medidasDoTemplate(templateVertical('moldura_branca'), 16 / 9, recorte);
    // Os mesmos números de tests/test_template_vertical.py.
    const esperado = { video: [91.85, 29.06, 4.07, 48.44], recorte: [29.63, 25, 35.19, 22.19] };
    for (const [parte, valores] of Object.entries(esperado)) {
      const { width, height, left, top } = medidas[parte];
      [width, height, left, top].forEach((valor, i) => expect(Math.abs(valor - valores[i])).toBeLessThan(0.25));
    }
    const enquadramento = { ativo: false, vertical: 'template', template: 'moldura_branca', recorte };
    expect(aparenciaNoTemplate({}, { ...enquadramento, recorteAtivo: true }, 16 / 9).altura_titulo).toBeCloseTo(medidas.faixa / 2);
    expect(aparenciaNoTemplate({}, { ...enquadramento, recorteAtivo: false }, 16 / 9).altura_titulo).toBeGreaterThan(15);
  });
});
