import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { lerPreferencia, salvarPreferencia, so } from '../src/preferencias';
import { IDIOMAS_LIVE, LIMITE_AMOSTRAS, LIMITE_CORTES, MODOS_CURADORIA } from '../src/opcoesPipeline';

let guardado;
beforeEach(() => {
  guardado = {};
  vi.stubGlobal('window', { localStorage: {
    getItem: chave => (chave in guardado ? guardado[chave] : null),
    setItem: (chave, valor) => { guardado[chave] = String(valor); },
  } });
});
afterEach(() => vi.unstubAllGlobals());

const cortes = so.inteiro(LIMITE_CORTES.minimo, LIMITE_CORTES.maximo);

describe('preferências do pipeline', () => {
  it('sem nada guardado, vale o padrão', () => {
    expect(lerPreferencia('clippro_pipeline_max_cortes', 50, cortes)).toBe(50);
  });

  it('guarda e devolve no tipo certo', () => {
    salvarPreferencia('clippro_pipeline_max_cortes', 12);
    expect(lerPreferencia('clippro_pipeline_max_cortes', 50, cortes)).toBe(12);
    salvarPreferencia('clippro_pipeline_modo', 'picos');
    expect(lerPreferencia('clippro_pipeline_modo', 'hibrido', so.opcao(MODOS_CURADORIA))).toBe('picos');
  });

  it('valor fora do limite do backend volta ao padrão, em vez de o Iniciar ser recusado', () => {
    for (const bruto of ['0', '51', '12.5', 'abc', '', ' ']) {
      guardado.clippro_pipeline_max_cortes = bruto;
      expect(lerPreferencia('clippro_pipeline_max_cortes', 50, cortes)).toBe(50);
    }
    guardado.clippro_pipeline_amostras = '200';
    expect(lerPreferencia('clippro_pipeline_amostras', 40, so.inteiro(LIMITE_AMOSTRAS.minimo, LIMITE_AMOSTRAS.maximo))).toBe(40);
    guardado.clippro_pipeline_modo = 'modo-de-versao-antiga';
    expect(lerPreferencia('clippro_pipeline_modo', 'hibrido', so.opcao(MODOS_CURADORIA))).toBe('hibrido');
    guardado.clippro_idioma = 'xx';
    expect(lerPreferencia('clippro_idioma', 'pt', so.opcao(IDIOMAS_LIVE))).toBe('pt');
    guardado.clippro_pipeline_ignorar_inicio = '-5';
    expect(lerPreferencia('clippro_pipeline_ignorar_inicio', 0, so.numero(0))).toBe(0);
  });

  it('ignorar início aceita segundos quebrados; textos são cortados no limite', () => {
    guardado.clippro_pipeline_ignorar_inicio = '90.5';
    expect(lerPreferencia('clippro_pipeline_ignorar_inicio', 0, so.numero(0))).toBe(90.5);
    guardado.clippro_foco = 'x'.repeat(600);
    expect(lerPreferencia('clippro_foco', '', so.texto(500))).toHaveLength(500);
  });

  it('a ordem pela nota guardada por versões antigas ("1") continua valendo', () => {
    guardado.clippro_ordenar_nota = '1';
    expect(lerPreferencia('clippro_ordenar_nota', false, so.booleano)).toBe(true);
    salvarPreferencia('clippro_ordenar_nota', false);
    expect(lerPreferencia('clippro_ordenar_nota', false, so.booleano)).toBe(false);
  });

  it('sem armazenamento disponível, vale o padrão e salvar não quebra', () => {
    vi.stubGlobal('window', { localStorage: {
      getItem: () => { throw new Error('bloqueado'); }, setItem: () => { throw new Error('bloqueado'); },
    } });
    expect(lerPreferencia('clippro_pipeline_modo', 'hibrido', so.opcao(MODOS_CURADORIA))).toBe('hibrido');
    expect(() => salvarPreferencia('clippro_pipeline_modo', 'picos')).not.toThrow();
  });
});
