// @vitest-environment jsdom
import { afterEach, describe, expect, it, vi } from 'vitest';
import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import { NovidadesTab } from '../src/components/tabs/NovidadesTab';
import { I18nContext } from '../src/i18n/useI18n';
import { traduzir } from '../src/i18n/traduzir';

// Novidades: as versões que o usuário ainda não tem vêm marcadas; as antigas ficam recolhidas.

const t = (chave, variaveis) => traduzir('pt-BR', chave, variaveis);

function resposta(dados) {
  vi.stubGlobal('fetch', vi.fn(async () => new Response(JSON.stringify(dados), { status: 200 })));
}

function Pagina() {
  return (
    <I18nContext.Provider value={{ idioma: 'pt-BR', setIdioma: vi.fn(), t }}>
      <NovidadesTab />
    </I18nContext.Provider>
  );
}

const versao = (v, nova = false) => ({ versao: v, texto: `- **Item** da ${v}`, nova });

describe('NovidadesTab', () => {
  afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

  it('marca as versões novas e a instalada, e avisa quantas faltam', async () => {
    resposta({ atual: '3.3.0', ultima: '3.4.0', fonte: 'github', versoes: [versao('3.4.0', true), versao('3.3.0'), versao('3.2.5')] });
    render(<Pagina />);
    expect(await screen.findByText(/Existe uma versão nova \(3\.4\.0\)/)).toBeTruthy();
    expect(screen.getByRole('region', { name: /3\.4\.0/ }).textContent).toContain('Nova');
    expect(screen.getByRole('region', { name: /3\.3\.0/ }).textContent).toContain('Instalada');
    expect(fetch.mock.calls[0][0]).toContain('/novidades?idioma=pt-BR');
  });

  it('sem resposta do backend, avisa na tela em vez de ficar em branco', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => new Response('{}', { status: 500 })));
    render(<Pagina />);
    expect((await screen.findByRole('alert')).textContent).toContain('500');
  });

  it('mostra as 4 mais recentes e abre as outras num clique', async () => {
    resposta({ atual: '3.3.0', ultima: '3.3.0', fonte: 'local',
      versoes: ['3.3.0', '3.2.5', '3.2.4', '3.2.3', '3.2.2'].map(v => versao(v)) });
    render(<Pagina />);
    expect(await screen.findByText(/Sem conexão com o GitHub/)).toBeTruthy();
    expect(screen.getAllByRole('region')).toHaveLength(4);
    fireEvent.click(screen.getAllByRole('button', { name: 'Mostrar todas (1 ocultas)' })[0]);
    expect(screen.getAllByRole('region')).toHaveLength(5);
  });

  it('instalada antiga: as 4 recentes, o aviso das do meio e a instalada', async () => {
    const lista = ['3.8.0', '3.7.0', '3.6.0', '3.5.0', '3.4.0', '3.3.1', '3.3.0'];
    resposta({ atual: '3.3.0', ultima: '3.8.0', fonte: 'github',
      versoes: lista.map(v => versao(v, v !== '3.3.0')) });
    render(<Pagina />);
    await screen.findByText(/Existem 6 versões novas/);
    const nav = screen.getByRole('navigation', { name: 'Versões' });
    const itens = [...nav.querySelectorAll('button')].map(b => b.textContent);
    expect(itens).toEqual(['Serial ClipPRO 3.8.0Nova', 'Serial ClipPRO 3.7.0Nova', 'Serial ClipPRO 3.6.0Nova',
      'Serial ClipPRO 3.5.0Nova', '⋯ 2 versões entre elas', 'Serial ClipPRO 3.3.0Instalada', 'Mostrar todas (2 ocultas)']);
    fireEvent.click(screen.getAllByRole('button', { name: '⋯ 2 versões entre elas' })[0]);
    expect(screen.getAllByRole('region')).toHaveLength(7);
  });
});
