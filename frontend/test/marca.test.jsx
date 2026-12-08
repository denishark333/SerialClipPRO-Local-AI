// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { cleanup, fireEvent, screen, waitFor } from '@testing-library/react';
import { BrandTab } from '../src/components/tabs/BrandTab';
import { renderizar, simularNavegador } from './telas';

// Marca do Canal: a marca só vale depois de Salvar; a legenda é salva a cada escolha.

const CONFIG = { ativo: true, tem_imagem: true, posicao: 'divisao', largura_pct: 35, x_pct: 90, y_pct: 5,
  fonte_legenda: 'bangers', estilo_legenda: 'destaque', cor_legenda: 'amarelo', tamanho_legenda: 100,
  posicao_legenda: 'automatica' };

/** Backend falso da Marca, com estado: cada PUT muda o que o próximo GET devolve. */
function backend(inicial = CONFIG) {
  let salvo = { ...inicial };
  const pedidos = [];
  const fetch = vi.fn(async (url, opcoes = {}) => {
    const caminho = String(url).replace(/^\/api/, '').split('?')[0];
    const metodo = opcoes.method || 'GET';
    const responder = corpo => ({ ok: true, status: 200, statusText: '', json: async () => corpo });
    if (metodo !== 'GET') pedidos.push({ caminho, metodo, corpo: opcoes.body });
    if (caminho === '/marca' && metodo === 'PUT') salvo = { ...salvo, ...JSON.parse(opcoes.body) };
    if (caminho === '/marca' && metodo === 'DELETE') salvo = { ...salvo, ativo: false, tem_imagem: false };
    if (caminho === '/marca/imagem' && metodo === 'PUT') salvo = { ...salvo, ativo: true, tem_imagem: true };
    return responder(salvo);
  });
  vi.stubGlobal('fetch', fetch);
  return { pedidos, salvo: () => salvo };
}

const radio = (grupo, nome) => screen.getByRole('radiogroup', { name: grupo }).querySelector(`[role="radio"][aria-label="${nome}"]`)
  ?? [...screen.getByRole('radiogroup', { name: grupo }).querySelectorAll('[role="radio"]')].find(b => b.textContent === nome);

beforeEach(() => simularNavegador());
afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

describe('Marca do Canal: a marca', () => {
  it('sem imagem, não dá para ativar nem remover', async () => {
    backend({ ...CONFIG, ativo: false, tem_imagem: false });
    renderizar(<BrandTab />);
    expect((await screen.findByRole('checkbox', { name: /Aplicar marca aos cortes/ })).disabled).toBe(true);
    expect(screen.getByRole('button', { name: 'Remover imagem' }).disabled).toBe(true);
  });

  it('no Topo, a posição vertical não se aplica', async () => {
    backend();
    renderizar(<BrandTab />);
    await screen.findByRole('button', { name: 'Salvar marca' });
    expect(screen.getByRole('slider', { name: 'Posição vertical / sem webcam' }).disabled).toBe(false);
    fireEvent.click(radio('Posição', 'Topo'));
    expect(screen.getByRole('slider', { name: 'Posição vertical / sem webcam' }).disabled).toBe(true);
  });

  it('as mudanças da marca só vão para o backend ao clicar em Salvar', async () => {
    const { pedidos } = backend();
    renderizar(<BrandTab />);
    await screen.findByRole('button', { name: 'Salvar marca' });
    fireEvent.click(radio('Posição', 'Manual'));
    fireEvent.change(screen.getByRole('slider', { name: 'Largura' }), { target: { value: '50' } });
    expect(pedidos).toHaveLength(0);
    fireEvent.click(screen.getByRole('button', { name: 'Salvar marca' }));
    expect(await screen.findByText('Marca ativada e configuração salva para novas execuções.')).toBeTruthy();
    expect(JSON.parse(pedidos[0].corpo)).toMatchObject({ posicao: 'manual', largura_pct: 50 });
  });

  it('desativada, o aviso diz que ela está DESATIVADA', async () => {
    backend();
    renderizar(<BrandTab />);
    fireEvent.click(await screen.findByRole('checkbox', { name: /Aplicar marca aos cortes/ }));
    fireEvent.click(screen.getByRole('button', { name: 'Salvar marca' }));
    expect(await screen.findByText('Configuração salva. A marca está DESATIVADA.')).toBeTruthy();
  });

  it('imagem acima de 5 MB é recusada antes de enviar', async () => {
    const { pedidos } = backend();
    renderizar(<BrandTab />);
    const arquivo = new File(['x'], 'logo.png', { type: 'image/png' });
    Object.defineProperty(arquivo, 'size', { value: 6 * 1024 * 1024 });
    fireEvent.change(await screen.findByLabelText('Selecionar imagem PNG para a marca do canal'), { target: { files: [arquivo] } });
    expect(screen.getByText('O limite é 5 MB.')).toBeTruthy();
    expect(pedidos).toHaveLength(0);
  });

  it('enviar uma imagem válida ativa a marca', async () => {
    const { pedidos } = backend({ ...CONFIG, ativo: false, tem_imagem: false });
    renderizar(<BrandTab />);
    const arquivo = new File(['png'], 'logo.png', { type: 'image/png' });
    fireEvent.change(await screen.findByLabelText('Selecionar imagem PNG para a marca do canal'), { target: { files: [arquivo] } });
    expect(await screen.findByText(/Imagem enviada e marca ativada/)).toBeTruthy();
    expect(pedidos[0]).toMatchObject({ caminho: '/marca/imagem', metodo: 'PUT' });
    expect(screen.getByRole('checkbox', { name: /Aplicar marca aos cortes/ }).checked).toBe(true);
  });

  it('remover pergunta antes; dizer não mantém a imagem', async () => {
    const { pedidos } = backend();
    const ask = vi.fn(async () => false);
    renderizar(<BrandTab />, { ask });
    fireEvent.click(await screen.findByRole('button', { name: 'Remover imagem' }));
    await waitFor(() => expect(ask).toHaveBeenCalledWith('Remover a marca salva?', 'Marca do Canal'));
    expect(pedidos).toHaveLength(0);
    ask.mockResolvedValue(true);
    fireEvent.click(screen.getByRole('button', { name: 'Remover imagem' }));
    expect(await screen.findByText('Marca removida.')).toBeTruthy();
    expect(pedidos[0]).toMatchObject({ caminho: '/marca', metodo: 'DELETE' });
  });
});

describe('Marca do Canal: a legenda', () => {
  it('cor e posição são salvas ao clicar, sem levar ajustes da marca ainda não salvos', async () => {
    const { pedidos, salvo } = backend();
    renderizar(<BrandTab />);
    await screen.findByRole('button', { name: 'Salvar marca' });
    fireEvent.click(radio('Posição', 'Manual'));
    fireEvent.click(radio('Cor', 'Rosa'));
    await waitFor(() => expect(salvo().cor_legenda).toBe('rosa'));
    fireEvent.click(radio('Legenda', 'Topo'));
    await waitFor(() => expect(salvo().posicao_legenda).toBe('topo'));
    expect(pedidos.every(p => JSON.parse(p.corpo).posicao === 'divisao')).toBe(true);
    // O ajuste da marca continua na tela, esperando o Salvar.
    expect(radio('Posição', 'Manual').getAttribute('aria-checked')).toBe('true');
    expect(radio('Cor', 'Rosa').getAttribute('aria-checked')).toBe('true');
  });

  it('fonte e estilo são escolhidos juntos e salvos na hora', async () => {
    const { salvo } = backend();
    renderizar(<BrandTab />);
    fireEvent.click(await screen.findByRole('radio', { name: 'Anton · Clássico' }));
    await waitFor(() => expect(salvo()).toMatchObject({ fonte_legenda: 'anton', estilo_legenda: 'classico' }));
    expect(screen.getByRole('radio', { name: 'Anton · Clássico' }).checked).toBe(true);
  });

  it('o tamanho é salvo só ao soltar a barra', async () => {
    const { pedidos, salvo } = backend();
    renderizar(<BrandTab />);
    const tamanho = await screen.findByRole('slider', { name: 'Tamanho' });
    fireEvent.change(tamanho, { target: { value: '120' } });
    expect(pedidos).toHaveLength(0);
    fireEvent.pointerUp(tamanho);
    await waitFor(() => expect(salvo().tamanho_legenda).toBe(120));
  });
});
