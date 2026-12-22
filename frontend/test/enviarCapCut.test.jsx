// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { cleanup, fireEvent, screen, waitFor, within } from '@testing-library/react';
import { EnviarCapCut } from '../src/components/pipeline/EnviarCapCut';
import { renderizar, simularNavegador } from './telas';

// Enviar para o CapCut: nada é criado sem a pessoa ver antes o que vai e o que fica de fora.

const NOME = 'corte_20261222_120000_abcd1234_1.mp4';
const RESUMO = { capcut: true, base: true, versao_testada: true, vai: ['video', 'titulo', 'efeito_zoom'], fora: ['efeito_flash'], bytes: 0, projeto: null };
const PARADO = { executando: false, nome: null, etapa: null, erro: null, projeto: null, fora: [] };

function servidor({ resumo = RESUMO, estados = [PARADO], enviar = {} } = {}) {
  const pedidos = [];
  const fila = [...estados];
  vi.stubGlobal('fetch', vi.fn(async (url, opcoes = {}) => {
    const caminho = String(url).replace(/^\/api/, '').split('?')[0];
    pedidos.push({ caminho, url: String(url), corpo: opcoes.body ? JSON.parse(opcoes.body) : null });
    const { status = 200, corpo = {} } = caminho === '/capcut/enviar' ? enviar
      : { corpo: caminho === '/capcut/resumo' ? resumo : fila.length > 1 ? fila.shift() : fila[0] };
    return { ok: status < 400, status, json: async () => corpo };
  }));
  return pedidos;
}

async function abrir(props = {}) {
  renderizar(<EnviarCapCut nome={NOME} rotulo="Corte 1" {...props} />);
  fireEvent.click(screen.getByRole('button', { name: 'Enviar para o CapCut' }));
  return screen.findByRole('dialog', { name: 'Enviar para o CapCut' });
}

describe('Enviar para o CapCut', () => {
  beforeEach(simularNavegador);
  afterEach(() => { cleanup(); vi.restoreAllMocks(); vi.unstubAllGlobals(); localStorage.clear(); });

  it('mostra o que vai e o que fica de fora antes de criar', async () => {
    const pedidos = servidor();
    await abrir();
    expect(within(await screen.findByRole('region', { name: 'Vai para o projeto' })).getByText('Zoom de impacto')).toBeTruthy();
    expect(within(screen.getByRole('region', { name: 'Fica de fora' })).getByText('Flash')).toBeTruthy();
    expect(screen.getByText('Experimental')).toBeTruthy();
    expect(pedidos.find(p => p.caminho === '/capcut/resumo').corpo).toEqual({ nome: NOME });
    expect(pedidos.some(p => p.caminho === '/capcut/enviar')).toBe(false);
  });

  it('leva ao Como Usar, menos na Edição, onde a saída perderia o que não foi aplicado', async () => {
    servidor();
    const pedido = vi.fn();
    window.addEventListener('clippro:como-usar', pedido);
    fireEvent.click(within(await abrir()).getByRole('button', { name: /Como Funciona/ }));
    expect(pedido.mock.calls[0][0].detail).toBe('capcut');
    window.removeEventListener('clippro:como-usar', pedido);
    cleanup();
    expect(within(await abrir({ edicao: () => ({ efeitos: [], aplicar: null }) })).queryByRole('button', { name: /Como Funciona/ })).toBeNull();
  });

  it('cria o projeto e diz o nome dele', async () => {
    const pedidos = servidor({ estados: [PARADO, { ...PARADO, executando: true, nome: NOME, etapa: 'criando' },
      { ...PARADO, nome: NOME, projeto: 'Serial ClipPRO - Teste' }] });
    await abrir();
    fireEvent.click(await screen.findByRole('button', { name: 'Criar projeto' }));
    expect(await screen.findByText('Criando o projeto...')).toBeTruthy();
    expect(await screen.findByText('Serial ClipPRO - Teste', {}, { timeout: 3000 })).toBeTruthy();
    expect(pedidos.find(p => p.caminho === '/capcut/enviar').corpo).toEqual({ nome: NOME });
    expect(screen.queryByRole('button', { name: 'Criar projeto' })).toBeNull();
  });

  it('mostra o motivo da falha e deixa tentar de novo', async () => {
    servidor({ enviar: { status: 409, corpo: { detail: 'Aguarde o que está em andamento.' } } });
    await abrir();
    fireEvent.click(await screen.findByRole('button', { name: 'Criar projeto' }));
    expect((await screen.findByRole('alert')).textContent).toContain('Aguarde o que está em andamento.');
    await waitFor(() => expect(screen.getByRole('button', { name: 'Criar projeto' }).disabled).toBe(false));
  });

  it.each([
    ['sem o original', {}, { ...RESUMO, base: false, vai: [], fora: [] }, /não tem mais o vídeo original/],
    ['sem o CapCut', {}, { ...RESUMO, capcut: false }, /Não encontrei o CapCut/],
  ])('%s, explica e não oferece criar', async (_, props, resumo, frase) => {
    servidor({ resumo });
    await abrir(props);
    expect(await screen.findByText(frase)).toBeTruthy();
    expect(screen.queryByRole('button', { name: 'Criar projeto' })).toBeNull();
  });

  it('com mudança na Edição, aplica e envia num clique só, e o resumo usa o que está na tela', async () => {
    const pedidos = servidor({ estados: [PARADO, { ...PARADO, executando: true, nome: NOME, etapa: 'aplicando' }] });
    const ordem = [];
    const aplicar = vi.fn(async () => { ordem.push(pedidos.some(p => p.caminho === '/capcut/enviar')); });
    await abrir({ edicao: () => ({ efeitos: [{ tipo: 'zoom', inicio: 1, fim: 2 }], aplicar }) });
    expect(await screen.findByText(/ainda não aplicou/)).toBeTruthy();
    expect(pedidos.find(p => p.caminho === '/capcut/resumo').corpo.efeitos).toHaveLength(1);
    fireEvent.click(screen.getByRole('button', { name: 'Aplicar e criar projeto' }));
    expect(await screen.findByText('Aplicando a edição...')).toBeTruthy();
    await waitFor(() => expect(pedidos.some(p => p.caminho === '/capcut/enviar')).toBe(true));
    expect(ordem).toEqual([false]);
  });

  it('se a edição não pôde ser aplicada, não envia e diz o motivo', async () => {
    const pedidos = servidor();
    await abrir({ edicao: () => ({ efeitos: [], aplicar: async () => { throw new Error('Dois efeitos se cruzam.'); } }) });
    fireEvent.click(await screen.findByRole('button', { name: 'Aplicar e criar projeto' }));
    expect((await screen.findByRole('alert')).textContent).toContain('Dois efeitos se cruzam.');
    expect(pedidos.some(p => p.caminho === '/capcut/enviar')).toBe(false);
  });

  it('avisa antes que o corte já tem projeto e diz o nome do novo', async () => {
    servidor({ resumo: { ...RESUMO, projeto: 'Serial ClipPRO - Teste (2)' } });
    await abrir();
    expect(await screen.findByText(/Já existe um projeto deste corte no CapCut.*Teste \(2\)/)).toBeTruthy();
  });

  it('retoma o andamento ao reabrir durante o envio', async () => {
    servidor({ estados: [{ ...PARADO, executando: true, nome: NOME, etapa: 'criando' }] });
    await abrir();
    expect(await screen.findByText('Criando o projeto...')).toBeTruthy();
    expect(screen.getByRole('button', { name: 'Criar projeto' }).disabled).toBe(true);
  });
});
