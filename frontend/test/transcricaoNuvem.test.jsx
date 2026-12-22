// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { cleanup, fireEvent, screen, waitFor, within } from '@testing-library/react';
import { AvisoForaDoPc } from '../src/components/pipeline/AvisoForaDoPc';
import { PainelHardware } from '../src/components/pipeline/PainelHardware';
import { CartaoTranscricao } from '../src/components/tabs/CartaoTranscricao';
import { StepsTab } from '../src/components/tabs/StepsTab';
import { renderizar, simularNavegador, t } from './telas';

// Quem transcreve: o PC (padrão) ou um serviço na nuvem com a chave da pessoa, e o aviso do que sai do PC.

const CHAVE = 'gsk_chave-falsa-1234567890';
const GROQ = { id: 'groq', nome: 'Groq', chave_final: null, modelo: 'turbo', modelos: [
  { id: 'turbo', nome: 'Whisper Turbo', perfil: 'Mais rápido', descricao: 'O ponto de partida.' },
  { id: 'completo', nome: 'Whisper Completo', perfil: 'Mais preciso', descricao: 'Para fala difícil.' }] };

/** Backend falso da transcrição: o PUT guarda a chave, o DELETE apaga; `erro` recusa. O resto dá 404. */
function backend({ guardada = null, emUso = false, erro = null } = {}) {
  let atual = { provedor: emUso ? 'groq' : 'local', servicos: [{ ...GROQ, chave_final: guardada }] };
  const pedidos = [];
  vi.stubGlobal('fetch', vi.fn(async (url, { method = 'GET', body } = {}) => {
    const caminho = String(url).replace(/^\/api/, '');
    if (!caminho.startsWith('/transcricao')) return { ok: false, status: 404, statusText: '', json: async () => ({}) };
    const corpo = body && JSON.parse(body);
    if (method !== 'GET') pedidos.push([method, caminho, ...(corpo ? [corpo] : [])]);
    if (method !== 'GET' && erro) return { ok: false, status: 422, json: async () => ({ detail: erro }) };
    if (caminho === '/transcricao/estado') return { ok: true, status: 200, json: async () => ({ servico: atual.provedor === 'local' ? null : 'Groq', pronto: true }) };
    if (caminho === '/transcricao/provedor') atual = { ...atual, provedor: corpo.provedor };
    else if (method === 'PUT') atual = { provedor: 'groq', servicos: [{ ...GROQ, modelo: corpo.modelo, chave_final: corpo.chave?.slice(-4) || guardada }] };
    if (method === 'DELETE') atual = { provedor: 'local', servicos: [GROQ] };
    return { ok: true, status: 200, json: async () => atual };
  }));
  return pedidos;
}
const aba = id => screen.getByRole('tab', { name: new RegExp(t(`passos.transcricao.abas.${id}`).replace(/[()]/g, '\\$&')) });
const emUso = id => aba(id).textContent.includes(t('passos.emUsoCurto'));

beforeEach(() => simularNavegador());
afterEach(() => { cleanup(); vi.restoreAllMocks(); vi.unstubAllGlobals(); });

describe('Card da transcrição', () => {
  it('fica em Primeiros Passos, começa no PC e abrir a nuvem sem chave só mostra como começar', async () => {
    const pedidos = backend();
    renderizar(<StepsTab />);
    const card = screen.getByRole('region', { name: t('passos.transcricao.titulo') });
    await waitFor(() => expect(emUso('local')).toBe(true));
    expect(within(card).getByText(t('passos.transcricao.noPc'))).toBeTruthy();
    const abrirGuia = vi.fn(evento => evento.detail);
    window.addEventListener('clippro:como-usar', abrirGuia, { once: true });
    fireEvent.click(within(card).getByRole('button', { name: new RegExp(t('estudio.comoFuncionaPodcast')) }));
    expect(abrirGuia).toHaveReturnedWith('transcricao');
    fireEvent.click(aba('nuvem'));
    expect(within(card).getByRole('link', { name: new RegExp(t('passos.chave.criar', { nome: 'Groq' })) }).href).toBe('https://console.groq.com/keys');
    expect(within(card).getByText(t('passos.chave.servicos.groq.aviso'))).toBeTruthy();
    expect(within(card).getByText(t('passos.transcricao.paraQuem'))).toBeTruthy();
    expect(within(card).getByLabelText(t('passos.chave.passoColar')).type).toBe('password');
    expect(emUso('local')).toBe(true);
    expect(pedidos).toEqual([]);
  });

  it('com chave guardada, a aba aberta é a que vale; cliques seguidos valem na ordem e o último fica', async () => {
    const pedidos = backend({ guardada: '7890' });
    renderizar(<CartaoTranscricao />);
    await waitFor(() => expect(emUso('local')).toBe(true));
    fireEvent.click(aba('nuvem'));
    await waitFor(() => expect(emUso('nuvem')).toBe(true));
    fireEvent.click(aba('local'));
    fireEvent.click(aba('nuvem'));
    fireEvent.click(aba('local'));
    await waitFor(() => expect(pedidos).toHaveLength(4));
    await waitFor(() => expect(emUso('local')).toBe(true));
    expect(pedidos.map(([, , corpo]) => corpo.provedor)).toEqual(['groq', 'local', 'groq', 'local']);
  });

  it('testa a chave, guarda e passa a valer; as outras telas são avisadas', async () => {
    const pedidos = backend();
    const avisado = vi.fn();
    window.addEventListener('clippro:ia-mudou', avisado);
    renderizar(<CartaoTranscricao />);
    await waitFor(() => expect(emUso('local')).toBe(true));
    fireEvent.click(aba('nuvem'));
    fireEvent.click(screen.getByRole('radio', { name: /Whisper Completo/ }));
    fireEvent.change(screen.getByLabelText(t('passos.chave.passoColar')), { target: { value: ` ${CHAVE} ` } });
    fireEvent.click(screen.getByRole('button', { name: t('passos.chave.testar') }));
    expect(await screen.findByText(t('passos.transcricao.funcionou', { modelo: 'Whisper Completo' }))).toBeTruthy();
    window.removeEventListener('clippro:ia-mudou', avisado);
    expect(pedidos).toEqual([['PUT', '/transcricao/servico', { provedor: 'groq', modelo: 'completo', chave: CHAVE }]]);
    expect(avisado).toHaveBeenCalledTimes(1);
    expect(emUso('nuvem')).toBe(true);
    expect(screen.getByText('••••7890')).toBeTruthy();
    expect(document.body.innerHTML).not.toContain(CHAVE);
  });

  it('chave recusada: mostra o motivo e continua no PC', async () => {
    backend({ erro: 'A Groq não aceitou a chave.' });
    renderizar(<CartaoTranscricao />);
    await waitFor(() => expect(emUso('local')).toBe(true));
    fireEvent.click(aba('nuvem'));
    fireEvent.change(screen.getByLabelText(t('passos.chave.passoColar')), { target: { value: CHAVE } });
    fireEvent.click(screen.getByRole('button', { name: t('passos.chave.testar') }));
    expect(await screen.findByText('A Groq não aceitou a chave.')).toBeTruthy();
    expect(emUso('local')).toBe(true);
  });

  it('com a chave guardada, abrir uma aba já troca quem transcreve', async () => {
    const pedidos = backend({ guardada: '7890', emUso: true });
    renderizar(<CartaoTranscricao />);
    await waitFor(() => expect(emUso('nuvem')).toBe(true));
    fireEvent.click(aba('local'));
    await waitFor(() => expect(emUso('local')).toBe(true));
    fireEvent.click(aba('nuvem'));
    await waitFor(() => expect(emUso('nuvem')).toBe(true));
    expect(pedidos).toEqual([['PUT', '/transcricao/provedor', { provedor: 'local' }], ['PUT', '/transcricao/provedor', { provedor: 'groq' }]]);
  });

  it('remover a chave em uso pergunta antes, dizendo que volta para o PC', async () => {
    const pedidos = backend({ guardada: '7890', emUso: true });
    const ask = vi.fn(async () => true);
    renderizar(<CartaoTranscricao />, { ask });
    fireEvent.click(await screen.findByRole('button', { name: t('passos.chave.remover') }));
    await waitFor(() => expect(pedidos).toEqual([['DELETE', '/transcricao/servico/groq']]));
    expect(ask).toHaveBeenCalledWith(t('passos.transcricao.removerEmUso', { nome: 'Groq' }), t('passos.chave.remover'));
    await waitFor(() => expect(emUso('local')).toBe(true));
  });
});

describe('O que sai do PC', () => {
  const so = () => t('pipeline.transcricaoForaDoPc.so', { nome: 'Groq' });
  const comIa = () => t('pipeline.transcricaoForaDoPc.comIa', { nome: 'Groq' });

  it('no PC, o aviso é só o da IA; sem IA fora, nada aparece', async () => {
    backend();
    const { container } = renderizar(<AvisoForaDoPc estadoOllama="ativo" />);
    await waitFor(() => expect(fetch).toHaveBeenCalled());
    expect(container.textContent).toBe('');
    cleanup();
    renderizar(<AvisoForaDoPc estadoOllama="chaveAtiva" />);
    expect(screen.getByText(t('pipeline.iaForaDoPc.chaveAtiva'))).toBeTruthy();
  });

  it('na nuvem, avisa do áudio, também em Meus trechos, e nunca diz que sai "só o texto"', async () => {
    backend({ guardada: '7890', emUso: true });
    renderizar(<AvisoForaDoPc estadoOllama="ativo" />);
    expect(await screen.findByText(so())).toBeTruthy();
    cleanup();
    renderizar(<AvisoForaDoPc estadoOllama="chaveAtiva" />);
    expect(await screen.findByText(comIa())).toBeTruthy();
    expect(screen.queryByText(t('pipeline.iaForaDoPc.chaveAtiva'))).toBeNull();
    cleanup();
    renderizar(<AvisoForaDoPc estadoOllama="chaveAtiva" usaIa={false} guardarLugar />);
    expect((await screen.findByText(so())).className).not.toContain('invisible');
  });

  it('o painel de hardware diz quem transcreve só quando é a nuvem', async () => {
    backend({ guardada: '7890', emUso: true });
    renderizar(<PainelHardware statusInfo={{}} estadoOllama="ativo" />);
    expect(await screen.findByText(t('pipeline.transcricao'))).toBeTruthy();
    cleanup();
    backend();
    renderizar(<PainelHardware statusInfo={{}} estadoOllama="ativo" />);
    await waitFor(() => expect(fetch).toHaveBeenCalled());
    expect(screen.queryByText(t('pipeline.transcricao'))).toBeNull();
  });
});
