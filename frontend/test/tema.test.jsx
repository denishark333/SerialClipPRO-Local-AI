// @vitest-environment jsdom
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { act, cleanup, fireEvent, render as desenhar, screen } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { SeletorTema } from '../src/components/layout/SeletorTema';
import { I18nContext } from '../src/i18n/useI18n';
import { traduzir } from '../src/i18n/traduzir';
import { CHAVE_TEMA } from '../src/tema';

const t = (chave, variaveis) => traduzir('pt-BR', chave, variaveis);
const render = tela => desenhar(<I18nContext.Provider value={{ idioma: 'pt-BR', setIdioma: vi.fn(), t }}>{tela}</I18nContext.Provider>);

const raiz = document.documentElement;
const ler = arquivo => readFileSync(join(import.meta.dirname, '..', arquivo), 'utf-8');

/** O Windows de mentira: ``claro`` muda como se a pessoa trocasse o tema do sistema. */
function windows(claro) {
  const ouvintes = new Set();
  const consulta = { matches: claro, addEventListener: (_, f) => ouvintes.add(f), removeEventListener: (_, f) => ouvintes.delete(f) };
  vi.stubGlobal('matchMedia', () => consulta);
  return { mudar: valor => act(() => { consulta.matches = valor; ouvintes.forEach(f => f()); }), ouvintes };
}
const escolher = nome => fireEvent.click(screen.getByRole('button', { name: new RegExp(nome) }));

beforeEach(() => { localStorage.clear(); delete raiz.dataset.tema; });
afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

describe('tema do app', () => {
  it('começa no escuro, mesmo com o Windows no claro', () => {
    windows(true);
    render(<SeletorTema />);
    expect(raiz.dataset.tema).toBe('escuro');
  });

  it('troca para o claro e lembra a escolha', () => {
    windows(false);
    const { unmount } = render(<SeletorTema />);
    escolher('Tema claro');
    expect(raiz.dataset.tema).toBe('claro');
    expect(localStorage.getItem(CHAVE_TEMA)).toBe('claro');
    unmount();
    render(<SeletorTema />);
    expect(screen.getByRole('button', { name: 'Tema claro' }).getAttribute('aria-pressed')).toBe('true');
  });

  it('em Sistema acompanha o Windows na hora; com tema escolhido, não', () => {
    const sistema = windows(false);
    render(<SeletorTema />);
    escolher('Tema do sistema');
    expect(raiz.dataset.tema).toBe('escuro');
    sistema.mudar(true);
    expect(raiz.dataset.tema).toBe('claro');
    escolher('Tema escuro');
    expect(sistema.ouvintes.size).toBe(0);
    sistema.mudar(true);
    expect(raiz.dataset.tema).toBe('escuro');
  });

  it('valor estranho guardado volta ao padrão', () => {
    windows(true);
    localStorage.setItem(CHAVE_TEMA, 'neon');
    render(<SeletorTema />);
    expect(raiz.dataset.tema).toBe('escuro');
  });
});

describe('antes da primeira pintura (index.html)', () => {
  const script = ler('index.html').match(/<script>([\s\S]*?)<\/script>/)[1];
  it.each([[null, true, 'escuro'], ['claro', false, 'claro'], ['escuro', true, 'escuro'], ['sistema', true, 'claro'], ['sistema', false, 'escuro'], ['neon', true, 'escuro']])(
    'guardado %s, Windows claro %s: %s', (guardado, claro, esperado) => {
      windows(claro);
      if (guardado) localStorage.setItem(CHAVE_TEMA, guardado);
      new Function(script)();
      expect(raiz.dataset.tema).toBe(esperado);
    });
});

describe('temas.css', () => {
  const css = ler('src/temas.css');
  const nomes = bloco => [...bloco.matchAll(/^\s*(--color-[\w-]+):/gm)].map(m => m[1]);
  const [, , claro, sempreEscuro] = css.split(/@theme static \{|:root\[data-tema="claro"\] \{|\.sempre-escuro \{/);

  it('toda cor que muda no claro volta no sempre-escuro', () => {
    expect(nomes(claro).length).toBeGreaterThan(100);
    expect(nomes(sempreEscuro).sort()).toEqual(nomes(claro).sort());
  });

  it('no claro, os textos têm contraste de leitura no fundo do app', () => {
    const cor = nome => claro.match(new RegExp(`--color-${nome}: (#\\w{6});`))[1];
    const luz = hex => [1, 3, 5].map(i => parseInt(hex.slice(i, i + 2), 16) / 255)
      .map(v => (v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4))
      .reduce((soma, v, i) => soma + v * [0.2126, 0.7152, 0.0722][i], 0);
    for (const nome of ['texto', 'forte', 'lima', 'ciano', 'kick', 'twitch', 'youtube', 'dourado', 'violeta', 'controle', 'controle-rotulo', 'modo-hibrido', 'modo-contexto', 'modo-picos', 'modo-manual']) {
      const contraste = (luz(cor('fundo')) + 0.05) / (luz(cor(nome)) + 0.05);
      expect(contraste, nome).toBeGreaterThanOrEqual(4.5);
    }
  });
});
