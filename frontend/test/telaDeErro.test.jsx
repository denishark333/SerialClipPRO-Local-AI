import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import { TelaDeErro } from '../src/components/layout/TelaDeErro';

beforeEach(() => {
  vi.stubGlobal('window', { localStorage: { getItem: () => 'pt-BR' } });
});
afterEach(() => vi.unstubAllGlobals());

// Sem DOM nos testes: monta a tela como o React faria depois de pegar o erro.
function telaComErro(onde, erro = new Error('Cannot read properties of undefined')) {
  const tela = new TelaDeErro({ onde, children: <p>conteúdo</p> });
  tela.state = TelaDeErro.getDerivedStateFromError(erro);
  return renderToStaticMarkup(tela.render());
}

describe('TelaDeErro', () => {
  it('sem erro, mostra o conteúdo normal', () => {
    const tela = new TelaDeErro({ onde: 'app', children: <p>conteúdo</p> });
    expect(renderToStaticMarkup(tela.render())).toBe('<p>conteúdo</p>');
  });

  it('no app inteiro: o que aconteceu, o que fazer e o detalhe técnico, sem janela vazia', () => {
    const html = telaComErro('app');
    expect(html).toContain('role="alert"');
    expect(html).toContain('Algo deu errado nesta tela');
    expect(html).toContain('Recarregar a tela');
    expect(html).toContain('errors.log');
    expect(html).toContain('Cannot read properties of undefined');
    // Tentar de novo só na aba: no app inteiro, recarregar é o caminho.
    expect(html).not.toContain('Tentar de novo');
  });

  it('numa aba: avisa que as outras seguem funcionando e oferece tentar de novo', () => {
    const html = telaComErro('revisao');
    expect(html).toContain('Esta aba encontrou um erro');
    expect(html).toContain('As outras abas continuam funcionando');
    expect(html).toContain('Tentar de novo');
  });

  it('oferece relatar o problema, nas duas variações', () => {
    expect(telaComErro('app')).toContain('Relatar um problema');
    expect(telaComErro('revisao')).toContain('Relatar um problema');
  });

  it('no idioma da interface', () => {
    vi.stubGlobal('window', { localStorage: { getItem: () => 'en' } });
    expect(telaComErro('app')).toContain('Something went wrong on this screen');
  });

  it('manda a falha para o errors.log, com onde aconteceu e a pilha dos componentes', async () => {
    const fetch = vi.fn(async () => ({ ok: true }));
    vi.stubGlobal('fetch', fetch);
    const tela = new TelaDeErro({ onde: 'revisao' });
    const erro = new Error('quebrou');
    tela.componentDidCatch(erro, { componentStack: '\n    at ReviewTab' });
    const [url, opcoes] = fetch.mock.calls[0];
    expect(url).toBe('/api/interface/erro');
    const corpo = JSON.parse(opcoes.body);
    expect(corpo.mensagem).toBe('quebrou');
    expect(corpo.onde).toBe('revisao');
    expect(corpo.pilha).toContain('at ReviewTab');
  });

  it('o app fora do ar não quebra a tela de erro', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => { throw new TypeError('Failed to fetch'); }));
    expect(() => new TelaDeErro({ onde: 'app' }).componentDidCatch(new Error('x'), {})).not.toThrow();
  });
});
