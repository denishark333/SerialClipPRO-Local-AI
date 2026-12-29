// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { act, cleanup, fireEvent, renderHook, screen } from '@testing-library/react';
import { BarraLateral } from '../src/components/layout/BarraLateral';
import { LivreTab } from '../src/components/tabs/LivreTab';
import { useLivre } from '../src/livre';
import { fetchFalso, renderizar, simularNavegador } from './telas';

// Modo Livre no navegador do celular: a tela apaga e o Wi-Fi cai no meio de um envio, e o take não pode se perder nem se repetir.
vi.mock('../src/noCelular', () => ({ NO_CELULAR: true, NO_IPHONE: false }));

const PARADO = { situacao: 'parado', takes: [], andamento: null, pronto: null, erro: '', maximo: 30 };
const CAIU = 'O envio parou: a tela apagou ou o Wi-Fi caiu.';
let pedidos, cabe;

const escondida = valor => {
  Object.defineProperty(document, 'hidden', { value: valor, configurable: true });
  document.dispatchEvent(new Event('visibilitychange'));
};
const passar = ms => act(() => vi.advanceTimersByTimeAsync(ms));

beforeEach(() => {
  vi.useFakeTimers();
  window.localStorage.setItem('clippro_idioma_interface', 'pt-BR');
  simularNavegador();
  pedidos = [];
  cabe = vi.fn(() => ({ recebido: false }));
  vi.stubGlobal('fetch', fetchFalso({ '/livre/cabe': url => cabe(url), '/transcricao/estado': {} }));
  vi.stubGlobal('XMLHttpRequest', class {
    upload = {};
    open(metodo, url) { this.url = url; pedidos.push(this); }
    setRequestHeader() {}
    send() {}
    abort() { this.onabort(); }
    responder(status, dados) { Object.assign(this, { status, responseText: JSON.stringify(dados) }); this.onload(); }
  });
});
afterEach(() => {
  delete document.hidden;
  cleanup(); vi.useRealTimers(); vi.restoreAllMocks(); vi.unstubAllGlobals();
});

async function comecar(...nomes) {
  const { result } = renderHook(() => useLivre(false));
  await act(async () => { result.current.enviar(nomes.map(nome => new File(['x'], nome))); });
  return result;
}
const situacao = result => result.current.envios.map(({ nome, erro, deNovo }) => [nome, erro, deNovo]);

describe('Modo Livre no celular', () => {
  it('a aba aparece no menu, e a escolha abre só vídeos', () => {
    renderizar(<BarraLateral abaAtiva="pipeline" setAbaAtiva={vi.fn()} limparCache={vi.fn()} menuAberto fecharMenu={vi.fn()} />);
    expect(screen.getByRole('button', { name: 'Modo Livre' })).toBeTruthy();
    cleanup();
    const livre = { estado: PARADO, envios: [{ chave: '1', nome: 'IMG_1.MOV', pct: 40, erro: '', deNovo: false }], enviarDeNovo: vi.fn() };
    renderizar(<LivreTab livre={livre} idioma="pt" setIdioma={vi.fn()} />);
    expect(document.querySelector('input[type=file]').accept).toBe('video/*');
    expect(screen.getByText(/Deixe esta tela aberta e acesa/)).toBeTruthy();
    cleanup();
    renderizar(<LivreTab livre={{ ...livre, envios: [{ ...livre.envios[0], erro: CAIU, deNovo: true }] }} idioma="pt" setIdioma={vi.fn()} />);
    expect(screen.queryByText(/Deixe esta tela aberta e acesa/)).toBeNull();
    fireEvent.click(screen.getByRole('button', { name: 'Enviar de novo' }));
    expect(livre.enviarDeNovo).toHaveBeenCalled();
  });

  it('o Wi-Fi cai: tenta de novo sozinho, com a mesma chave, antes de passar para o próximo', async () => {
    const result = await comecar('a.mov', 'b.mov');
    await act(async () => pedidos[0].onerror());
    expect(situacao(result)).toEqual([['a.mov', '', false], ['b.mov', '', false]]);
    expect(pedidos).toHaveLength(1);
    await passar(1500);
    expect(pedidos.map(({ url }) => url)).toEqual([pedidos[0].url, pedidos[0].url]);
    await act(async () => pedidos[1].responder(200, PARADO));
    expect(pedidos[2].url).toContain('nome=b.mov');
  });

  it('sem voltar, desiste depois de três vezes e deixa o botão', async () => {
    const result = await comecar('a.mov');
    for (const espera of [1500, 4000, 8000]) {
      await act(async () => pedidos.at(-1).onerror());
      await passar(espera);
    }
    await act(async () => pedidos.at(-1).responder(400, { detail: 'O envio parou no meio.' }));
    await passar(60000);
    expect([pedidos.length, situacao(result)]).toEqual([4, [['a.mov', CAIU, true]]]);
    await act(async () => { result.current.enviarDeNovo(); });
    expect([pedidos.length, situacao(result)]).toEqual([5, [['a.mov', '', false]]]);
  });

  it('com a tela apagada, espera a pessoa voltar', async () => {
    const result = await comecar('a.mov', 'b.mov');
    escondida(true);
    await act(async () => pedidos[0].onerror());
    await passar(60000);
    // O segundo nem tenta: sem conexão, ele passaria na frente do primeiro ou cairia também.
    expect([pedidos.length, situacao(result)]).toEqual([1, [['a.mov', CAIU, true], ['b.mov', CAIU, true]]]);
    await act(async () => escondida(false));
    expect([pedidos[1].url, situacao(result)]).toEqual([pedidos[0].url, [['a.mov', '', false], ['b.mov', '', false]]]);
    await act(async () => pedidos[1].responder(200, PARADO));
    expect(pedidos[2].url).toContain('nome=b.mov');
  });

  it('se o take já tinha chegado e só a resposta se perdeu, não manda outro', async () => {
    const result = await comecar('a.mov');
    cabe.mockReturnValue({ recebido: true });
    await act(async () => pedidos[0].onerror());
    await passar(1500);
    expect([pedidos.length, result.current.envios]).toEqual([1, []]);
  });

  it('uma recusa do app não se repete, e o take tirado no meio da espera não volta', async () => {
    const result = await comecar('a.mov');
    await act(async () => pedidos[0].responder(422, { detail: 'Não é um vídeo.' }));
    await passar(60000);
    expect([pedidos.length, situacao(result)]).toEqual([1, [['a.mov', 'Não é um vídeo.', false]]]);
    await act(async () => { result.current.enviar([new File(['x'], 'b.mov')]); });
    await act(async () => pedidos[1].onerror());
    act(() => result.current.tirarEnvio(result.current.envios.at(-1).chave));
    await passar(60000);
    expect([pedidos.length, result.current.envios.length]).toEqual([2, 1]);
  });
});
