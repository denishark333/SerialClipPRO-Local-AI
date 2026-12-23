// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { act, cleanup, fireEvent, screen, waitFor } from '@testing-library/react';
import { CelularTab } from '../src/components/tabs/CelularTab';
import { BarraLateral } from '../src/components/layout/BarraLateral';
import { renderizar, simularNavegador } from './telas';

const CABO = { ip: '192.168.0.10', tipo: 'cabo' }, WIFI = { ip: '192.168.0.11', tipo: 'wifi' };
const APARELHO = { id: 'a1', nome: 'iPhone · Safari', criado: 1766400000, visto: 1766400000, agora: true };

/** Backend de mentira com estado: liga, dá um código por pedido e desconecta. */
function backend(inicial = {}) {
  const estado = { ligado: false, no_ar: false, erro: null, endereco: null, enderecos: [CABO], link: 'http://192.168.0.10:8770', codigo_segundos: 0, aparelhos: [], ...inicial };
  const pedidos = [];
  let codigos = 0;
  const responder = async (url, { method = 'GET', body } = {}) => {
    const rota = String(url).replace(/^\/api/, '');
    pedidos.push(`${method} ${rota}`);
    if (method === 'PUT' && rota === '/celular') {
      const { ligado } = JSON.parse(body);
      Object.assign(estado, { ligado, no_ar: ligado, endereco: ligado ? CABO.ip : null });
    }
    if (rota === '/celular/endereco') estado.endereco = JSON.parse(body).ip;
    if (method === 'DELETE') estado.aparelhos = estado.aparelhos.filter(({ id }) => !rota.endsWith(id));
    const corpo = rota === '/celular/codigo' ? { qr: `data:image/svg+xml,codigo${++codigos}`, segundos: 120 } : structuredClone(estado);
    return { ok: true, status: 200, json: async () => corpo };
  };
  vi.stubGlobal('fetch', vi.fn(responder));
  return { estado, pedidos };
}
const passar = ms => act(() => vi.advanceTimersByTimeAsync(ms));

describe('Página Celular', () => {
  beforeEach(() => { vi.useFakeTimers(); simularNavegador(); });
  afterEach(() => { cleanup(); vi.useRealTimers(); vi.restoreAllMocks(); vi.unstubAllGlobals(); });

  it('vem desligada e só mostra o QR Code depois de ligar', async () => {
    const { pedidos } = backend();
    renderizar(<CelularTab />);
    await passar(10);
    const chave = screen.getByRole('switch', { name: 'Acesso pelo celular' });
    expect(chave.getAttribute('aria-checked')).toBe('false');
    expect(screen.queryByRole('img')).toBeNull();
    expect(pedidos).not.toContain('POST /celular/codigo');
    fireEvent.click(chave);
    await passar(10);
    await passar(10); // ligou; agora vem o código
    expect(chave.getAttribute('aria-checked')).toBe('true');
    expect(screen.getByRole('img', { name: 'QR Code para conectar o celular' }).getAttribute('src')).toContain('codigo1');
    expect(screen.getByText(/O PC pode estar no cabo/)).toBeTruthy();
  });

  it('renova o código sozinha quando ele vence', async () => {
    backend({ ligado: true, no_ar: true, endereco: CABO.ip });
    renderizar(<CelularTab />);
    await passar(10);
    await passar(30_000);
    expect(screen.getByText(/Vale por mais 1:30/)).toBeTruthy();
    await passar(90_000);
    expect(screen.getByRole('img').getAttribute('src')).toContain('codigo2');
  });

  it('quando o celular conecta, avisa, esconde o QR Code e só mostra outro se a pessoa pedir', async () => {
    const { estado } = backend({ ligado: true, no_ar: true, endereco: CABO.ip });
    renderizar(<CelularTab />);
    await passar(10);
    estado.aparelhos = [APARELHO];
    await passar(2100);
    expect(screen.getByRole('status').textContent).toBe('iPhone · Safari: conectado!');
    expect(screen.queryByRole('img')).toBeNull();
    fireEvent.click(screen.getByRole('button', { name: 'Conectar outro celular' }));
    await passar(10);
    expect(screen.getByRole('img').getAttribute('src')).toContain('codigo2');
  });

  it('o celular saiu (navegador fechado, tela bloqueada): mostra que saiu e o QR Code volta sozinho; ao voltar, some', async () => {
    const { estado } = backend({ ligado: true, no_ar: true, endereco: CABO.ip, aparelhos: [APARELHO] });
    renderizar(<CelularTab />);
    await passar(10);
    expect(screen.getByText('Conectado agora')).toBeTruthy();
    expect(screen.queryByRole('img')).toBeNull();
    estado.aparelhos = [{ ...APARELHO, agora: false }];
    await passar(2100);
    await passar(10);
    expect(screen.getByText(/^Fora do app · último uso/)).toBeTruthy();
    expect(screen.getByRole('img')).toBeTruthy();
    expect(screen.getByText(/leia o QR Code de novo ou abra http:\/\/192.168.0.10:8770/)).toBeTruthy();
    expect(screen.queryByRole('button', { name: 'Conectar outro celular' })).toBeNull();
    estado.aparelhos = [APARELHO];
    await passar(2100);
    expect(screen.getByRole('status').textContent).toBe('iPhone · Safari: conectado!');
    expect(screen.queryByRole('img')).toBeNull();
  });

  it('desconecta o aparelho certo', async () => {
    const { pedidos } = backend({ ligado: true, no_ar: true, endereco: CABO.ip, aparelhos: [APARELHO, { ...APARELHO, id: 'b2', nome: '', agora: false }] });
    renderizar(<CelularTab />);
    await passar(10);
    fireEvent.click(screen.getByRole('button', { name: 'Desconectar iPhone · Safari' }));
    await passar(10);
    expect(pedidos).toContain('DELETE /celular/aparelhos/a1');
    expect(screen.queryByText('iPhone · Safari')).toBeNull();
    expect(screen.getByRole('button', { name: 'Remover Celular' })).toBeTruthy();
  });

  it('com cabo e Wi-Fi ao mesmo tempo, deixa trocar a conexão; com uma só, não pergunta', async () => {
    backend({ ligado: true, no_ar: true, endereco: CABO.ip });
    const { unmount } = renderizar(<CelularTab />);
    await passar(10);
    expect(screen.queryByRole('combobox')).toBeNull();
    unmount();
    const { estado } = backend({ ligado: true, no_ar: true, endereco: CABO.ip, enderecos: [CABO, WIFI] });
    renderizar(<CelularTab />);
    await passar(10);
    fireEvent.change(screen.getByRole('combobox', { name: 'Conexão do PC:' }), { target: { value: WIFI.ip } });
    await passar(10);
    expect(estado.endereco).toBe(WIFI.ip);
    expect(screen.getByRole('option', { name: `Wi-Fi · ${WIFI.ip}` }).selected).toBe(true);
  });

  it('sem rede, mostra a frase do backend', async () => {
    backend({ ligado: true, erro: 'Este PC não está em nenhuma rede local.', enderecos: [] });
    renderizar(<CelularTab />);
    await passar(10);
    expect(screen.getByRole('alert').textContent).toBe('Este PC não está em nenhuma rede local.');
    expect(screen.queryByRole('img')).toBeNull();
  });
});

describe('A mesma interface no celular', () => {
  afterEach(() => { cleanup(); vi.unstubAllGlobals(); vi.resetModules(); vi.doUnmock('../src/noCelular'); });

  it('no PC, a barra tem Celular e Limpar cache', () => {
    renderizar(<BarraLateral abaAtiva="pipeline" setAbaAtiva={vi.fn()} limparCache={vi.fn()} />);
    expect(screen.getByRole('button', { name: 'Celular' })).toBeTruthy();
    expect(screen.getByRole('button', { name: /Limpar cache/ })).toBeTruthy();
  });

  it('no celular, a barra abre recolhida e sem o que é só do PC', async () => {
    window.localStorage.clear();
    vi.resetModules();
    vi.doMock('../src/noCelular', () => ({ NO_CELULAR: true }));
    const { BarraLateral: Barra } = await import('../src/components/layout/BarraLateral');
    const telas = await import('./telas');
    telas.renderizar(<Barra abaAtiva="pipeline" setAbaAtiva={vi.fn()} limparCache={vi.fn()} />);
    expect(screen.getByRole('button', { name: 'Abrir a barra' }).getAttribute('aria-expanded')).toBe('false');
    expect(screen.queryByRole('button', { name: 'Celular' })).toBeNull();
    expect(screen.queryByRole('button', { name: /Limpar cache/ })).toBeNull();
    expect(screen.getByRole('button', { name: 'Fila de Vídeos' })).toBeTruthy();
  });

  it.each([[true, '/videos/corte_1.mp4#t=0.1'], [false, '/videos/corte_1.mp4']])('miniatura da Galeria sem precisar do play (celular: %s)', async (noCelular, fonte) => {
    vi.resetModules();
    vi.doMock('../src/noCelular', () => ({ NO_CELULAR: noCelular }));
    const { CartaoCorte } = await import('../src/components/pipeline/CartaoCorte');
    const telas = await import('./telas');
    const { container } = telas.renderizar(<CartaoCorte vidUrl="/videos/corte_1.mp4" detalhesClips={{}} selecionados={{}} />);
    expect(container.querySelector('video source').getAttribute('src')).toBe(fonte);
    // Baixar continua com o endereço puro.
    expect(container.querySelector('a[download]').getAttribute('href')).toBe('/videos/corte_1.mp4');
  });

  it.each([[true, '?leve=1'], [false, '']])('abrir um corte: o celular usa o vídeo leve que o PC prepara (celular: %s)', async (noCelular, leve) => {
    vi.resetModules();
    vi.doMock('../src/noCelular', () => ({ NO_CELULAR: noCelular }));
    let entregar;
    const corte = { id: 'c1', nome: 'corte_1.mp4', revisao: 0, duracao: 30, inicio_corte: 5, fim_corte: 25, config: {}, legendas: [], efeitos: [] };
    const responder = corpo => ({ ok: true, status: 200, json: async () => corpo });
    const fetch = vi.fn(async url => {
      if (url.includes('/revisao/clips/c1?') || url.endsWith('/revisao/clips/c1')) return new Promise(pronto => { entregar = () => pronto(responder(corte)); });
      return responder(url.endsWith('/revisao/clips') ? [{ nome: 'corte_1.mp4', id: 'c1', origens: ['salvo'] }] : url.endsWith('/onda') ? { picos: [] } : {});
    });
    const telas = await import('./telas');
    telas.simularNavegador();
    vi.stubGlobal('fetch', fetch);
    const { ReviewTab } = await import('../src/components/tabs/ReviewTab');
    telas.renderizar(<ReviewTab modo="edicao" />);
    fireEvent.click(await screen.findByRole('button', { name: 'Editar corte de corte_1.mp4' }));
    await waitFor(() => expect(fetch.mock.calls.some(([url]) => url === `/api/revisao/clips/c1${leve}`)).toBe(true));
    expect(screen.queryAllByText('Preparando o vídeo…').length).toBe(noCelular ? 1 : 0);
    entregar();
    const video = await screen.findByLabelText('Prévia dos efeitos do corte');
    expect(video.getAttribute('src')).toBe(`/api/revisao/clips/c1/original${leve}`);
    expect(screen.queryByText('Preparando o vídeo…')).toBeNull();
  });

  it('no celular com a tela bloqueada, os pedidos avisam que ninguém está olhando', async () => {
    const fetch = vi.fn(async () => ({ ok: true, status: 200, json: async () => ({}) }));
    vi.stubGlobal('fetch', fetch);
    vi.stubGlobal('location', { hostname: '192.168.0.10' });
    vi.resetModules();
    const { apiFetch } = await import('../src/api');
    await apiFetch('/status');
    expect(fetch.mock.calls[0][1]?.headers).toBeUndefined();
    const oculta = vi.spyOn(document, 'hidden', 'get').mockReturnValue(true);
    await apiFetch('/status', { headers: { a: 'b' } });
    expect(fetch.mock.calls[1][1].headers).toEqual({ a: 'b', 'X-Fora-Da-Tela': '1' });
    oculta.mockRestore();
  });

  it('desconectado no PC, recarrega para mostrar como conectar de novo; no PC, só dá o erro', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => ({ ok: false, status: 401, json: async () => ({ detail: 'x' }) })));
    const reload = vi.fn();
    vi.stubGlobal('location', { hostname: '192.168.0.10', reload });
    vi.resetModules();
    await expect((await import('../src/api')).apiFetch('/status')).rejects.toThrow('x');
    expect(reload).toHaveBeenCalledTimes(1);
    vi.stubGlobal('location', { hostname: '127.0.0.1', reload });
    vi.resetModules();
    await expect((await import('../src/api')).apiFetch('/status')).rejects.toThrow('x');
    expect(reload).toHaveBeenCalledTimes(1);
  });
});
