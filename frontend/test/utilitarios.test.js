import { describe, expect, it } from 'vitest';
import { tamanho } from '../src/tamanho';
import { clipIdentity } from '../src/clipIdentity';
import { traduzir, DICIONARIOS } from '../src/i18n/traduzir';

describe('tamanho', () => {
  it('GB com uma casa, MB inteiros e KB abaixo de 1 MB', () => {
    expect(tamanho(3.25 * 1024 ** 3)).toBe('3.3 GB');
    expect(tamanho(1024 ** 3)).toBe('1.0 GB');
    expect(tamanho(412 * 1024 ** 2)).toBe('412 MB');
    expect(tamanho(1024 ** 2)).toBe('1 MB');
    // Abaixo de 1 MB, "0 MB" esconderia o que vai sair (as cópias antigas dos registros).
    expect(tamanho(385000)).toBe('376 KB');
    expect(tamanho(10)).toBe('1 KB');
  });
});

describe('clipIdentity', () => {
  const t = (chave, v = {}) => `${chave}:${JSON.stringify(v)}`;

  it('número e data vêm do nome do arquivo, com o id da sessão quando existe', () => {
    const corte = clipIdentity('/videos/corte_20261201_143022_ab12cd34_7.mp4', t);
    expect(corte.numero).toBe(7);
    expect(corte.titulo).toBe('corte.titulo:{"numero":7}');
    expect(corte.sessao).toContain('"dia":"01","mes":"12","ano":"2026","hora":"14","minuto":"30","segundo":"22"');
    expect(corte.sessao).toContain(' · ab12cd34');
    expect(clipIdentity('corte_20261201_143022_3.mp4', t).sessao).not.toContain('·');
  });

  it('arquivo fora do padrão mostra o nome, sem número', () => {
    expect(clipIdentity('/exportados/meu video.mp4', t)).toEqual({ titulo: 'meu video.mp4', quando: 'corte.arquivoSalvo:{}', sessao: 'corte.arquivoSalvo:{}', numero: null });
  });
});

describe('traduzir', () => {
  it('texto do idioma pedido, com variáveis', () => {
    expect(traduzir('pt-BR', 'app.limparCacheRegistros', { tamanho: '2 MB' })).toBe('\n• Registros de atividade antigos (2 MB)');
    expect(traduzir('en', 'app.limparCacheRegistros', { tamanho: '2 MB' })).toBe('\n• Old activity logs (2 MB)');
  });

  it('variável vazia some do texto (as linhas opcionais do Limpar cache)', () => {
    const texto = traduzir('pt-BR', 'app.limparCachePergunta', { total: '2 MB', mantidas: 0, itens: '' });
    expect(texto).toMatch(/^Liberar 2 MB\?\n\n\nFicam/);
    expect(texto).not.toContain('{itens}');
  });

  it('variável que não veio fica visível, para o buraco aparecer na tela', () => {
    expect(traduzir('pt-BR', 'app.limparCacheRegistros', {})).toContain('{tamanho}');
  });

  it('sem tradução cai no português e, por fim, na própria chave', () => {
    const original = DICIONARIOS.en.app.limparCacheTitulo;
    delete DICIONARIOS.en.app.limparCacheTitulo;
    try {
      expect(traduzir('en', 'app.limparCacheTitulo')).toBe('Limpar cache');
    } finally {
      DICIONARIOS.en.app.limparCacheTitulo = original;
    }
    expect(traduzir('en', 'chave.que.nao.existe')).toBe('chave.que.nao.existe');
  });
});
