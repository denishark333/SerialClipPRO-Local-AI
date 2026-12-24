// @vitest-environment jsdom
import { useState } from 'react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { cleanup, fireEvent, screen, waitFor, within } from '@testing-library/react';
import { StepsTab } from '../src/components/tabs/StepsTab';
import { renderizar, simularNavegador, t } from './telas';

// O card da transcrição tem os testes dele em transcricaoNuvem.test.jsx.
vi.mock('../src/components/tabs/CartaoTranscricao', () => ({ CartaoTranscricao: () => null }));

// Primeiros Passos: conferir as dependências e escolher o modelo de IA da curadoria.

const LLAMA = { id: 'llama3.2:3b', nome: 'Llama 3.2 3B', perfil: 'Leve', memoria_gb: 2.5, tamanho_gb: 2, cabe_na_gpu: true,
  descricao: 'Rápido e leve.' };
const GEMMA = { id: 'gemma4:12b', nome: 'Gemma 4 12B', perfil: 'Recomendado', memoria_gb: 9.5, tamanho_gb: 8.1, cabe_na_gpu: false,
  descricao: 'Mais preciso.' };
const IA = { ollama_online: true, modelo_instalado: true, modelo: 'llama3.2:3b', modelo_id: 'llama3.2:3b',
  memoria_gpu_gb: 8, instalados: [LLAMA, GEMMA] };
const AMBIENTE = { dependencias: { ffmpeg: 'ok', ollama: 'ok' }, pasta_dados: 'C:\\Dados\\ClipPRO', observacao: 'Tudo pronto.' };

/** Backend falso: /ia com estado (o PUT troca o modelo) e /ambiente; `falhar` devolve erro 500 com detalhe. */
function backend({ ia = IA, falhar = {} } = {}) {
  let atual = { ...ia };
  const pedidos = [];
  const fetch = vi.fn(async (url, opcoes = {}) => {
    const caminho = String(url).replace(/^\/api/, '').split('?')[0];
    const metodo = opcoes.method || 'GET';
    pedidos.push({ caminho, metodo, corpo: opcoes.body });
    if (falhar[caminho]) return { ok: false, status: 500, statusText: '', json: async () => ({ detail: falhar[caminho] }) };
    if (caminho === '/ia' && metodo === 'PUT') {
      const { modelo } = JSON.parse(opcoes.body);
      atual = { ...atual, modelo, modelo_id: modelo };
    }
    if (caminho === '/ia/ollama') atual = { ...atual, abrir_ollama: JSON.parse(opcoes.body).ligado };
    const corpo = caminho === '/ambiente' ? AMBIENTE : atual;
    return { ok: true, status: 200, statusText: '', json: async () => corpo };
  });
  vi.stubGlobal('fetch', fetch);
  return { pedidos, mudar: novo => { atual = { ...atual, ...novo }; } };
}

// Lista aberta de modelos: uma linha (radio) por modelo; a marcada é a escolha atual.
const linhas = () => screen.getAllByRole('radio');
const marcada = () => linhas().find(l => l.getAttribute('aria-checked') === 'true');
const escolher = nome => fireEvent.click(screen.getByRole('radio', { name: new RegExp(nome) }));

beforeEach(() => simularNavegador());
afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

describe('Primeiros Passos: dependências', () => {
  it('mostra o resultado da verificação com a pasta dos arquivos', async () => {
    backend();
    renderizar(<StepsTab />);
    fireEvent.click(screen.getByRole('button', { name: t('passos.verificar') }));
    expect(await screen.findByText('ffmpeg: ok')).toBeTruthy();
    expect(screen.getByText('ollama: ok')).toBeTruthy();
    expect(screen.getByText(t('passos.seusArquivos', { pasta: AMBIENTE.pasta_dados }))).toBeTruthy();
    expect(screen.getByText('Tudo pronto.')).toBeTruthy();
  });

  it('mostra o erro do backend quando a verificação falha', async () => {
    backend({ falhar: { '/ambiente': 'Falha ao verificar' } });
    renderizar(<StepsTab />);
    fireEvent.click(screen.getByRole('button', { name: t('passos.verificar') }));
    expect(await screen.findByText('Falha ao verificar')).toBeTruthy();
    expect(screen.queryByText('ffmpeg: ok')).toBeNull();
  });
});

describe('Primeiros Passos: modelo de IA', () => {
  it('lista os modelos instalados com memória em vírgula e avisa o que não cabe na placa', async () => {
    backend();
    renderizar(<StepsTab />);
    expect(screen.getByText(t('passos.consultandoOllama'))).toBeTruthy();
    await waitFor(() => expect(marcada().textContent).toContain(LLAMA.nome));
    expect(linhas().map(l => l.textContent)).toEqual([
      `Llama 3.2 3BLeve${t('passos.emUsoCurto')}${t('passos.gbVideo', { gb: '2,5' })}`,
      `Gemma 4 12BRecomendado${t('passos.naoCabe')}${t('passos.gbVideo', { gb: '9,5' })}`,
    ]);
    expect(screen.queryByText(t('passos.memoriaInsuficiente', { gb: '8' }))).toBeNull();
    escolher(GEMMA.nome);
    expect(screen.getByText(t('passos.memoriaInsuficiente', { gb: '8' }))).toBeTruthy();
  });

  it('um modelo da nuvem do Ollama não se passa por local', async () => {
    const NUVEM = { id: 'nemotron:cloud', nome: 'nemotron:cloud', perfil: '', memoria_gb: null, tamanho_gb: 0, cabe_na_gpu: null,
      nuvem: true, descricao: 'Roda na nuvem.' };
    backend({ ia: { ...IA, instalados: [LLAMA, NUVEM] } });
    renderizar(<StepsTab />);
    await waitFor(() => expect(marcada().textContent).toContain(LLAMA.nome));
    expect(linhas()[1].textContent).toBe(`nemotron:cloud${t('passos.nuvem')}`);
    expect(screen.queryByText(t('passos.avisoNuvem'))).toBeNull();
    escolher('nemotron');
    expect(screen.getByText(t('passos.avisoNuvem'))).toBeTruthy();
  });

  it('em inglês os decimais usam ponto', async () => {
    backend();
    renderizar(<StepsTab />, { idioma: 'en' });
    await waitFor(() => expect(marcada().textContent).toContain(LLAMA.nome));
    expect(linhas()[0].textContent).toContain('2.5');
  });

  it('o modelo em uso aparece como Selecionado e o botão só libera ao escolher outro', async () => {
    const { pedidos } = backend();
    renderizar(<StepsTab />);
    await waitFor(() => expect(marcada().textContent).toContain(LLAMA.nome));
    const botao = screen.getByRole('button', { name: t('passos.selecionado') });
    expect(botao.disabled).toBe(true);
    escolher(GEMMA.nome);
    fireEvent.click(screen.getByRole('button', { name: t('passos.selecionar') }));
    expect(await screen.findByText(t('passos.modeloSalvo', { nome: GEMMA.nome }))).toBeTruthy();
    expect(pedidos.filter(p => p.metodo === 'PUT')).toEqual([{ caminho: '/ia', metodo: 'PUT', corpo: JSON.stringify({ modelo: GEMMA.id }) }]);
    expect(screen.getByRole('button', { name: t('passos.selecionado') }).disabled).toBe(true);
  });

  it('erro ao salvar aparece e mantém a escolha para tentar de novo', async () => {
    backend({ falhar: {} });
    renderizar(<StepsTab />);
    await waitFor(() => expect(marcada().textContent).toContain(LLAMA.nome));
    // A partir daqui o PUT falha.
    const fetchOriginal = globalThis.fetch;
    vi.stubGlobal('fetch', vi.fn(async (url, opcoes = {}) => (opcoes.method === 'PUT'
      ? { ok: false, status: 500, statusText: '', json: async () => ({ detail: 'Ollama não respondeu' }) }
      : fetchOriginal(url, opcoes))));
    escolher(GEMMA.nome);
    fireEvent.click(screen.getByRole('button', { name: t('passos.selecionar') }));
    expect(await screen.findByText('Ollama não respondeu')).toBeTruthy();
    expect(marcada().textContent).toContain(GEMMA.nome);
    expect(screen.getByRole('button', { name: t('passos.selecionar') }).disabled).toBe(false);
  });

  it('explica que o Ollama não pede conta e pode ficar só na bandeja, nos dois layouts', async () => {
    backend();
    renderizar(<StepsTab />);
    expect(screen.getByText(t('passos.ollamaSemConta'))).toBeTruthy();
    await waitFor(() => expect(marcada()).toBeTruthy());
    cleanup();
    renderizar(<StepsTab />);
    expect(screen.getByText(t('passos.ollamaSemConta'))).toBeTruthy();
    await waitFor(() => expect(marcada()).toBeTruthy());
  });

  it('Ollama fechado: avisa e o botão de atualizar consulta de novo', async () => {
    const { pedidos } = backend({ ia: { ...IA, ollama_online: false, instalados: [] } });
    renderizar(<StepsTab />);
    expect(await screen.findByText(t('passos.ollamaOffline'))).toBeTruthy();
    expect(screen.queryByRole('radio')).toBeNull();
    // O painel Hardware & Pastas, ao lado, também consulta /ia ao abrir: conta só o que o botão acrescenta.
    const consultas = () => pedidos.filter(p => p.caminho === '/ia').length;
    await waitFor(() => expect(consultas()).toBe(2));
    fireEvent.click(screen.getByRole('button', { name: t('passos.atualizarModelos') }));
    await waitFor(() => expect(consultas()).toBe(3));
  });

  it('o app abrindo o Ollama: não reclama, e a lista chega sozinha quando ele responde', async () => {
    const { mudar } = backend({ ia: { ...IA, ollama_online: false, instalados: [] } });
    // O botão faz o papel do cabeçalho, que confere o Ollama e passa o estado para a página.
    function Tela() {
      const [estado, setEstado] = useState('abrindo');
      return <><button onClick={() => setEstado('ativo')}>respondeu</button><StepsTab estadoOllama={estado} /></>;
    }
    renderizar(<Tela />);
    expect(await screen.findByText(t('passos.ollamaAbrindo'))).toBeTruthy();
    expect(screen.queryByText(t('passos.ollamaOffline'))).toBeNull();
    expect(screen.getByText(t('pipeline.ollamaEstado.abrindo'))).toBeTruthy();
    mudar(IA);
    fireEvent.click(screen.getByText('respondeu'));
    await waitFor(() => expect(marcada()).toBeTruthy());
    expect(screen.queryByText(t('passos.ollamaAbrindo'))).toBeNull();
  });

  it('abrir e fechar o Ollama junto com o app: a opção salva na hora', async () => {
    const { pedidos } = backend({ ia: { ...IA, abrir_ollama: true } });
    renderizar(<StepsTab />);
    const opcao = await screen.findByRole('switch', { name: t('passos.ollamaJunto') });
    expect(opcao.getAttribute('aria-checked')).toBe('true');
    fireEvent.click(opcao);
    await waitFor(() => expect(opcao.getAttribute('aria-checked')).toBe('false'));
    expect(pedidos.find(p => p.caminho === '/ia/ollama')).toMatchObject({ metodo: 'PUT', corpo: '{"ligado":false}' });
  });

  it('onde o app não abre o Ollama, a opção não aparece', async () => {
    backend({ ia: { ...IA, abrir_ollama: null } });
    renderizar(<StepsTab />);
    await waitFor(() => expect(marcada()).toBeTruthy());
    expect(screen.queryByRole('switch', { name: t('passos.ollamaJunto') })).toBeNull();
  });

  it('modelo configurado ausente: avisa e mantém o nome dele na lista', async () => {
    backend({ ia: { ...IA, modelo_instalado: false, modelo: 'qwen3:8b', modelo_id: 'qwen3:8b' } });
    renderizar(<StepsTab />);
    expect(await screen.findByText(t('passos.modeloAusente', { modelo: 'qwen3:8b' }))).toBeTruthy();
    expect(marcada().textContent).toBe(`qwen3:8b${t('passos.naoInstalado')}`);
    expect(screen.getByRole('button', { name: t('passos.selecionado') }).disabled).toBe(true);
  });
});

describe('Primeiros Passos: IA por API Key', () => {
  const CHAVE = 'chave-falsa-1234567890';
  const GEMINI = { id: 'gemini', nome: 'Gemini', chave_final: null, modelo: 'g-31', modelos: [
    { id: 'g-31', nome: 'Gemini 3.1', perfil: 'Recomendado', descricao: 'Bons cortes.' },
    { id: 'g-35', nome: 'Gemini 3.5', perfil: 'Mais seletivo', descricao: 'Poucos cortes.' }] };
  const aba = id => screen.getByRole('tab', { name: new RegExp(t(`passos.abasIA.${id}`)) });

  /** Backend falso do serviço: guarda a chave no PUT e apaga no DELETE; `erro` recusa o teste. */
  function servico({ guardada = null, emUso = false, erro = null, outros = [], ultimo = '' } = {}) {
    let atual = { ...IA, provedor: emUso ? 'gemini' : 'ollama', servicos: [{ ...GEMINI, chave_final: guardada }, ...outros], servico_chave: ultimo };
    const pedidos = [];
    vi.stubGlobal('fetch', vi.fn(async (url, { method = 'GET', body } = {}) => {
      const caminho = String(url).replace(/^\/api/, '');
      if (method !== 'GET') pedidos.push({ metodo: method, caminho, corpo: body && JSON.parse(body) });
      if (method === 'PUT' && erro) return { ok: false, status: 422, json: async () => ({ detail: erro }) };
      if (caminho === '/ia/provedor') atual = { ...atual, provedor: JSON.parse(body).provedor };
      else if (method === 'PUT') {
        const { modelo, chave } = JSON.parse(body);
        atual = { ...atual, provedor: 'gemini', servicos: [{ ...GEMINI, modelo, chave_final: chave ? chave.slice(-4) : guardada }] };
      }
      if (method === 'DELETE') atual = { ...atual, provedor: 'ollama', servicos: [GEMINI] };
      return { ok: true, status: 200, json: async () => atual };
    }));
    return pedidos;
  }
  async function abrir(opcoes) {
    renderizar(<StepsTab />, opcoes);
    await waitFor(() => expect(marcada()).toBeTruthy());
    fireEvent.click(aba('chave'));
  }

  it('abre na IA local e mostra os passos da chave na outra aba, com o aviso de privacidade', async () => {
    servico();
    await abrir();
    expect(aba('local').textContent).toContain(t('passos.emUsoCurto'));
    expect(screen.getByText(t('passos.chave.servicos.gemini.aviso'))).toBeTruthy();
    expect(screen.getByRole('link', { name: new RegExp(t('passos.chave.criar', { nome: 'Gemini' })) }).href).toBe('https://aistudio.google.com/apikey');
    expect(screen.getByLabelText(t('passos.chave.passoColar')).type).toBe('password');
    expect(linhas().map(l => l.textContent)).toHaveLength(2);
  });

  it('testa, guarda e some com a chave digitada; o cabeçalho é avisado', async () => {
    const pedidos = servico();
    const avisado = vi.fn();
    window.addEventListener('clippro:ia-mudou', avisado);
    await abrir();
    fireEvent.change(screen.getByLabelText(t('passos.chave.passoColar')), { target: { value: ` ${CHAVE} ` } });
    fireEvent.click(screen.getByRole('button', { name: t('passos.chave.testar') }));
    expect(await screen.findByText(t('passos.chave.funcionou', { modelo: 'Gemini 3.1' }))).toBeTruthy();
    window.removeEventListener('clippro:ia-mudou', avisado);
    expect(pedidos).toEqual([{ metodo: 'PUT', caminho: '/ia/servico', corpo: { provedor: 'gemini', modelo: 'g-31', chave: CHAVE } }]);
    expect(avisado).toHaveBeenCalledTimes(1);
    expect(screen.getByText('••••7890')).toBeTruthy();
    expect(screen.queryByLabelText(t('passos.chave.passoColar'))).toBeNull();
    expect(aba('chave').textContent).toContain(t('passos.emUsoCurto'));
  });

  it('sem chave não chama o serviço; chave recusada mostra o motivo e continua no campo', async () => {
    const pedidos = servico({ erro: 'A chave não foi aceita' });
    await abrir();
    const testar = screen.getByRole('button', { name: t('passos.chave.testar') });
    fireEvent.click(testar);
    expect(screen.getByText(t('passos.chave.falta'))).toBeTruthy();
    expect(pedidos).toEqual([]);
    const campo = screen.getByLabelText(t('passos.chave.passoColar'));
    fireEvent.change(campo, { target: { value: CHAVE } });
    fireEvent.click(testar);
    expect(await screen.findByText('A chave não foi aceita')).toBeTruthy();
    expect(campo.value).toBe(CHAVE);
  });

  it('com a chave guardada, trocar de modelo não pede a chave de novo', async () => {
    const pedidos = servico({ guardada: '7890', emUso: true });
    renderizar(<StepsTab />);
    expect(await screen.findByText('••••7890')).toBeTruthy();
    escolher('Gemini 3.5');
    fireEvent.click(screen.getByRole('button', { name: t('passos.chave.testar') }));
    expect(await screen.findByText(t('passos.chave.funcionou', { modelo: 'Gemini 3.5' }))).toBeTruthy();
    expect(pedidos[0].corpo).toEqual({ provedor: 'gemini', modelo: 'g-35' });
  });

  it('remover pergunta antes e avisa que a curadoria volta para a IA local', async () => {
    const pedidos = servico({ guardada: '7890', emUso: true });
    const ask = vi.fn(async () => false);
    renderizar(<StepsTab />, { ask });
    fireEvent.click(await screen.findByRole('button', { name: t('passos.chave.remover') }));
    await waitFor(() => expect(ask).toHaveBeenCalledWith(t('passos.chave.removerEmUso', { nome: 'Gemini' }), t('passos.chave.remover')));
    expect(pedidos).toEqual([]);
    ask.mockResolvedValue(true);
    fireEvent.click(screen.getByRole('button', { name: t('passos.chave.remover') }));
    await waitFor(() => expect(pedidos).toEqual([{ metodo: 'DELETE', caminho: '/ia/servico/gemini', corpo: undefined }]));
    expect(await screen.findByText(t('passos.chave.removida'))).toBeTruthy();
  });

  it('as duas abas ficam montadas, para o card manter a altura, e só a aberta é alcançável', async () => {
    servico();
    await abrir();
    const painel = id => document.getElementById(`painel-ia-${id}`);
    expect([painel('local').style.visibility, painel('chave').style.visibility]).toEqual(['hidden', '']);
    expect(screen.getAllByRole('tabpanel')).toEqual([painel('chave')]);
    fireEvent.click(aba('local'));
    expect([painel('local').style.visibility, painel('chave').style.visibility]).toEqual(['', 'hidden']);
  });

  describe('com o Nemotron na lista', () => {
    const NVIDIA = { id: 'nvidia', nome: 'NVIDIA', chave_final: null, modelo: 'nemo', modelos: [
      { id: 'nemo', nome: 'Nemotron 3', perfil: 'Experimental', descricao: 'Para testar.' }] };
    const campo = () => screen.getByLabelText(t('passos.chave.passoColar'));

    it('um modelo só marcado por vez, com a página e o aviso do serviço dele', async () => {
      servico({ outros: [NVIDIA] });
      await abrir();
      expect(linhas().map(l => l.getAttribute('aria-checked'))).toEqual(['true', 'false', 'false']);
      escolher('Nemotron 3');
      expect(linhas().map(l => l.getAttribute('aria-checked'))).toEqual(['false', 'false', 'true']);
      expect(screen.getByText(t('passos.chave.servicos.nvidia.aviso'))).toBeTruthy();
      expect(screen.queryByText(t('passos.chave.servicos.gemini.aviso'))).toBeNull();
      expect(screen.getByRole('link', { name: new RegExp(t('passos.chave.criar', { nome: 'NVIDIA' })) }).href)
        .toBe('https://build.nvidia.com/settings/api-keys');
    });

    it('a chave digitada para um serviço não passa para o outro', async () => {
      const pedidos = servico({ outros: [NVIDIA] });
      await abrir();
      fireEvent.change(campo(), { target: { value: CHAVE } });
      escolher('Gemini 3.5');
      expect(campo().value).toBe(CHAVE);
      escolher('Nemotron 3');
      expect(campo().value).toBe('');
      fireEvent.click(screen.getByRole('button', { name: t('passos.chave.testar') }));
      expect(screen.getByText(t('passos.chave.falta'))).toBeTruthy();
      expect(pedidos).toEqual([]);
    });

    it('com chave nos dois, a aba volta para o último usado', async () => {
      const pedidos = servico({ guardada: '7890', outros: [{ ...NVIDIA, chave_final: '4321' }], ultimo: 'nvidia' });
      await abrir();
      await waitFor(() => expect(trocas(pedidos)).toEqual(['nvidia']));
      expect(marcada().textContent).toContain('Nemotron 3');
      expect(screen.getByText('••••4321')).toBeTruthy();
    });
  });

  const trocas = pedidos => pedidos.filter(p => p.caminho === '/ia/provedor').map(p => p.corpo.provedor);

  it('abrir a aba já usa aquela IA, sem precisar confirmar', async () => {
    const pedidos = servico({ guardada: '7890', emUso: true });
    renderizar(<StepsTab />);
    await screen.findByText('••••7890');
    fireEvent.click(aba('local'));
    await waitFor(() => expect(aba('local').textContent).toContain(t('passos.emUsoCurto')));
    expect(aba('chave').textContent).not.toContain(t('passos.emUsoCurto'));
    expect(screen.getByRole('button', { name: t('passos.selecionado') }).disabled).toBe(true);
    fireEvent.click(aba('chave'));
    await waitFor(() => expect(aba('chave').textContent).toContain(t('passos.emUsoCurto')));
    expect(trocas(pedidos)).toEqual(['ollama', 'gemini']);
  });

  it('cliques seguidos valem na ordem e o último fica; a aba já em uso não pede nada', async () => {
    const pedidos = servico({ guardada: '7890', emUso: true });
    renderizar(<StepsTab />);
    await screen.findByText('••••7890');
    fireEvent.click(aba('chave'));
    for (const id of ['local', 'chave', 'local']) fireEvent.click(aba(id));
    await waitFor(() => expect(trocas(pedidos)).toEqual(['ollama', 'gemini', 'ollama']));
    await waitFor(() => expect(aba('local').textContent).toContain(t('passos.emUsoCurto')));
  });

  it('sem chave guardada, abrir a API Key não tira a IA local de uso', async () => {
    const pedidos = servico();
    await abrir();
    await Promise.resolve();
    expect(trocas(pedidos)).toEqual([]);
    expect(aba('local').textContent).toContain(t('passos.emUsoCurto'));
  });

  it('se a troca é recusada, avisa e o selo continua na IA em uso; as setas não trocam', async () => {
    const pedidos = servico({ guardada: '7890', emUso: true, erro: 'Há uma geração em andamento' });
    renderizar(<StepsTab />);
    await screen.findByText('••••7890');
    aba('chave').focus();
    fireEvent.keyDown(aba('chave'), { key: 'ArrowRight' });
    expect(document.activeElement).toBe(aba('conta'));
    fireEvent.keyDown(aba('conta'), { key: 'ArrowRight' });
    expect(document.activeElement).toBe(aba('avancado'));
    fireEvent.keyDown(aba('avancado'), { key: 'ArrowRight' });
    expect(document.activeElement).toBe(aba('local'));
    fireEvent.keyDown(aba('local'), { key: 'ArrowLeft' });
    expect(document.activeElement).toBe(aba('avancado'));
    expect(trocas(pedidos)).toEqual([]);
    fireEvent.click(aba('local'));
    expect((await screen.findByRole('alert')).textContent).toBe('Há uma geração em andamento');
    expect(aba('chave').textContent).toContain(t('passos.emUsoCurto'));
  });
});

describe('Primeiros Passos: endereço próprio (avançado)', () => {
  const GEMINI = { id: 'gemini', nome: 'Gemini', chave_final: null, modelo: 'g-31', modelos: [
    { id: 'g-31', nome: 'Gemini 3.1', perfil: 'Recomendado', descricao: 'Bons cortes.' }] };
  const VAZIO = { id: 'personalizado', nome: 'Endpoint', personalizado: true, endereco: '', modelo: '', chave_final: null, modelos: [] };
  const aba = id => screen.getByRole('tab', { name: new RegExp(t(`passos.abasIA.${id}`)) });
  const campo = nome => screen.getByLabelText(t(`passos.chave.proprio.${nome}`));

  /** Backend falso: o PUT grava o endereço, o POST lista os modelos e o DELETE esquece tudo. */
  function backendProprio({ guardado = null, emUso = false, erro = null } = {}) {
    let atual = { ...IA, provedor: emUso ? 'personalizado' : 'ollama', servicos: [GEMINI, guardado || VAZIO],
      servico_chave: emUso ? 'personalizado' : '' };
    const pedidos = [];
    vi.stubGlobal('fetch', vi.fn(async (url, { method = 'GET', body } = {}) => {
      const caminho = String(url).replace(/^\/api/, '');
      if (method !== 'GET') pedidos.push({ metodo: method, caminho, corpo: body && JSON.parse(body) });
      if (method !== 'GET' && erro) return { ok: false, status: 503, json: async () => ({ detail: erro }) };
      if (caminho === '/ia/personalizado/modelos') return { ok: true, status: 200, json: async () => ({ modelos: ['cc/claude', 'kr/minimax'] }) };
      if (caminho === '/ia/provedor') atual = { ...atual, provedor: JSON.parse(body).provedor };
      else if (method === 'PUT') {
        const { modelo, endereco, chave } = JSON.parse(body);
        atual = { ...atual, provedor: 'personalizado', servicos: [GEMINI, { ...VAZIO, nome: 'localhost:20128', endereco, modelo, chave_final: chave ? chave.slice(-4) : null }] };
      }
      if (method === 'DELETE') atual = { ...atual, provedor: 'ollama', servicos: [GEMINI, VAZIO] };
      return { ok: true, status: 200, json: async () => atual };
    }));
    return pedidos;
  }

  it('fica numa aba própria, a última, e a API Key continua só com os serviços', async () => {
    const pedidos = backendProprio();
    renderizar(<StepsTab />);
    await waitFor(() => expect(marcada()).toBeTruthy());
    expect(screen.getAllByRole('tab').map(a => a.id)).toEqual(['aba-ia-local', 'aba-ia-chave', 'aba-ia-conta', 'aba-ia-avancado']);
    fireEvent.click(aba('chave'));
    expect(screen.queryByRole('radio', { name: new RegExp(t('passos.chave.proprio.nome')) })).toBeNull();
    fireEvent.click(aba('avancado'));
    expect(campo('endereco')).toBeTruthy();
    expect(screen.getByText(t('passos.chave.proprio.aviso'))).toBeTruthy();
    await Promise.resolve();
    expect(pedidos, 'sem endereço guardado, abrir a aba não troca a IA').toEqual([]);
  });

  it('busca os modelos, testa sem chave e passa a valer', async () => {
    const pedidos = backendProprio();
    renderizar(<StepsTab />);
    await waitFor(() => expect(marcada()).toBeTruthy());
    fireEvent.click(aba('avancado'));
    const testar = () => fireEvent.click(within(document.getElementById('painel-ia-avancado')).getByRole('button', { name: t('passos.chave.testar') }));
    testar();
    expect(screen.getByText(t('passos.chave.proprio.falta.endereco'))).toBeTruthy();
    fireEvent.change(campo('endereco'), { target: { value: 'http://localhost:20128/v1' } });
    fireEvent.click(screen.getByRole('button', { name: t('passos.chave.proprio.buscar') }));
    expect(await screen.findByText(t('passos.chave.proprio.achados', { n: 2 }))).toBeTruthy();
    const opcoes = () => screen.queryAllByRole('option').map(o => o.textContent);
    expect(opcoes()).toEqual(['cc/claude', 'kr/minimax']);
    fireEvent.click(screen.getByRole('option', { name: 'kr/minimax' }));
    expect((campo('modelo').value)).toBe('kr/minimax');
    expect(opcoes()).toEqual([]);
    fireEvent.change(campo('modelo'), { target: { value: 'cla' } });
    expect(opcoes(), 'digitar filtra a lista').toEqual(['cc/claude']);
    fireEvent.keyDown(campo('modelo'), { key: 'ArrowDown' });
    fireEvent.keyDown(campo('modelo'), { key: 'Enter' });
    expect(campo('modelo').value).toBe('cc/claude');
    expect(opcoes()).toEqual([]);
    testar();
    expect(await screen.findByText(t('passos.chave.funcionou', { modelo: 'cc/claude' }))).toBeTruthy();
    expect(pedidos).toEqual([
      { metodo: 'POST', caminho: '/ia/personalizado/modelos', corpo: { endereco: 'http://localhost:20128/v1' } },
      { metodo: 'PUT', caminho: '/ia/servico', corpo: { provedor: 'personalizado', modelo: 'cc/claude', endereco: 'http://localhost:20128/v1' } }]);
    expect(aba('avancado').textContent).toContain(t('passos.emUsoCurto'));
  });

  it('guardado, abre com o endereço e a chave mascarada; remover pergunta antes', async () => {
    const guardado = { ...VAZIO, nome: 'localhost:20128', endereco: 'http://localhost:20128/v1', modelo: 'cc/claude', chave_final: '7890' };
    const pedidos = backendProprio({ guardado, emUso: true });
    const ask = vi.fn(async () => true);
    renderizar(<StepsTab />, { ask });
    await waitFor(() => expect(campo('endereco').value).toBe('http://localhost:20128/v1'));
    expect(campo('modelo').value).toBe('cc/claude');
    expect(campo('chave').placeholder).toBe(t('passos.chave.proprio.chaveGuardada', { final: '7890' }));
    fireEvent.change(campo('endereco'), { target: { value: 'http://127.0.0.1:1234/v1' } });
    expect(campo('chave').placeholder).toBe('');
    fireEvent.click(screen.getByRole('button', { name: t('passos.chave.remover') }));
    await waitFor(() => expect(ask).toHaveBeenCalledWith(t('passos.chave.proprio.removerEmUso'), t('passos.chave.remover')));
    expect(await screen.findByText(t('passos.chave.proprio.removido'))).toBeTruthy();
    expect(pedidos.at(-1)).toEqual({ metodo: 'DELETE', caminho: '/ia/servico/personalizado', corpo: undefined });
    expect(campo('endereco').value).toBe('');
  });

  it('com o endereço guardado, abrir a aba Avançado passa a usá-lo mesmo sem chave', async () => {
    const guardado = { ...VAZIO, nome: 'localhost:20128', endereco: 'http://localhost:20128/v1', modelo: 'cc/claude' };
    const pedidos = backendProprio({ guardado });
    renderizar(<StepsTab />);
    await waitFor(() => expect(marcada()).toBeTruthy());
    fireEvent.click(aba('chave'));
    await Promise.resolve();
    expect(pedidos, 'a API Key sem chave guardada não usa o endereço próprio').toEqual([]);
    fireEvent.click(aba('avancado'));
    await waitFor(() => expect(pedidos).toEqual([{ metodo: 'PUT', caminho: '/ia/provedor', corpo: { provedor: 'personalizado' } }]));
  });
});

describe('Primeiros Passos: conta do ChatGPT', () => {
  const MODELOS = [{ id: 'gpt-a', nome: 'GPT A' }, { id: 'gpt-b', nome: 'GPT B' }];
  const FORA = { id: 'chatgpt', nome: 'ChatGPT', conectado: false, modelos: [], modelo: '', entrando: false };
  const DENTRO = { ...FORA, conectado: true, modelos: MODELOS, modelo: 'gpt-a' };
  const aba = id => screen.getByRole('tab', { name: new RegExp(t(`passos.abasIA.${id}`)) });

  /** Backend falso: o login termina quando o teste chama `terminar`. */
  function conta({ conectado = false, emUso = false } = {}) {
    let atual = { ...IA, provedor: emUso ? 'chatgpt' : 'ollama', servicos: [], chatgpt: conectado ? DENTRO : FORA };
    let login = { situacao: 'parado', mensagem: '' };
    const pedidos = [];
    vi.stubGlobal('fetch', vi.fn(async (url, { method = 'GET', body } = {}) => {
      const caminho = String(url).replace(/^\/api/, '');
      if (method !== 'GET') pedidos.push([method, caminho, body && JSON.parse(body)].filter(Boolean));
      if (caminho === '/ia/chatgpt/login') {
        if (method !== 'GET') login = { situacao: method === 'POST' ? 'esperando' : 'parado', mensagem: '' };
        return { ok: true, status: 200, json: async () => login };
      }
      if (caminho === '/ia/provedor') atual = { ...atual, provedor: JSON.parse(body).provedor };
      else if (method === 'PUT') atual = { ...atual, provedor: 'chatgpt', chatgpt: { ...DENTRO, modelo: JSON.parse(body).modelo } };
      if (method === 'DELETE') atual = { ...atual, provedor: 'ollama', chatgpt: FORA };
      return { ok: true, status: 200, json: async () => atual };
    }));
    return { pedidos, terminar: (situacao, mensagem = '') => {
      login = { situacao, mensagem };
      if (situacao === 'pronto') atual = { ...atual, chatgpt: DENTRO };
    } };
  }
  async function abrir(opcoes) {
    renderizar(<StepsTab />, opcoes);
    await waitFor(() => expect(marcada()).toBeTruthy());
    fireEvent.click(aba('conta'));
  }
  const ENTRAR = { name: t('passos.conta.entrar') };
  const depois = { timeout: 4000 };

  it('sem login mostra os passos e o aviso, e a IA local continua em uso', async () => {
    const { pedidos } = conta();
    await abrir();
    expect(screen.getByText(t('passos.conta.aviso'))).toBeTruthy();
    expect(screen.getByRole('button', ENTRAR)).toBeTruthy();
    expect(aba('local').textContent).toContain(t('passos.emUsoCurto'));
    expect(pedidos).toEqual([]);
  });

  it('depois do login testa o primeiro modelo, passa a usar a conta e explica o plano', async () => {
    const { pedidos, terminar } = conta();
    const notify = vi.fn();
    await abrir({ notify });
    fireEvent.click(screen.getByRole('button', ENTRAR));
    expect(await screen.findByText(t('passos.conta.esperando'))).toBeTruthy();
    expect(screen.getByRole('button', ENTRAR).disabled).toBe(true);
    terminar('pronto');
    expect(await screen.findByText(t('passos.chave.funcionou', { modelo: 'GPT A' }), {}, depois)).toBeTruthy();
    expect(pedidos).toEqual([['POST', '/ia/chatgpt/login'], ['PUT', '/ia/chatgpt', { modelo: 'gpt-a' }]]);
    expect(aba('conta').textContent).toContain(t('passos.emUsoCurto'));
    await waitFor(() => expect(notify).toHaveBeenCalledWith(t('passos.conta.bemVindo')));
    expect(screen.getByRole('link', { name: new RegExp(t('passos.conta.gerenciar')) }).href).toBe('https://chatgpt.com/settings/usage');
  });

  it('login recusado mostra o motivo e deixa tentar de novo', async () => {
    const { pedidos, terminar } = conta();
    await abrir();
    fireEvent.click(screen.getByRole('button', ENTRAR));
    await screen.findByText(t('passos.conta.esperando'));
    terminar('erro', 'A OpenAI não liberou esta conta');
    expect(await screen.findByText('A OpenAI não liberou esta conta', {}, depois)).toBeTruthy();
    expect(screen.getByRole('button', ENTRAR).disabled).toBe(false);
    expect(pedidos).toHaveLength(1);
  });

  it('cancelar para de esperar', async () => {
    const { pedidos } = conta();
    await abrir();
    fireEvent.click(screen.getByRole('button', ENTRAR));
    fireEvent.click(await screen.findByRole('button', { name: t('passos.chave.cancelar') }));
    await waitFor(() => expect(pedidos.at(-1)).toEqual(['DELETE', '/ia/chatgpt/login']));
    expect(screen.queryByText(t('passos.conta.esperando'))).toBeNull();
  });

  it('conectado: abrir a aba já usa a conta, e outro modelo é testado antes de valer', async () => {
    const { pedidos } = conta({ conectado: true });
    await abrir();
    await waitFor(() => expect(aba('conta').textContent).toContain(t('passos.emUsoCurto')));
    escolher('GPT B');
    fireEvent.click(screen.getByRole('button', { name: t('passos.chave.testar') }));
    expect(await screen.findByText(t('passos.chave.funcionou', { modelo: 'GPT B' }))).toBeTruthy();
    expect(pedidos).toEqual([['PUT', '/ia/provedor', { provedor: 'chatgpt' }], ['PUT', '/ia/chatgpt', { modelo: 'gpt-b' }]]);
  });

  it('sair pergunta antes e volta para a IA local', async () => {
    const { pedidos } = conta({ conectado: true, emUso: true });
    const ask = vi.fn(async () => false);
    renderizar(<StepsTab />, { ask });
    const sair = await screen.findByRole('button', { name: t('passos.conta.sair') });
    fireEvent.click(sair);
    await waitFor(() => expect(ask).toHaveBeenCalledWith(t('passos.conta.sairEmUso'), t('passos.conta.sair')));
    expect(pedidos).toEqual([]);
    ask.mockResolvedValue(true);
    fireEvent.click(sair);
    expect(await screen.findByText(t('passos.conta.saiu'))).toBeTruthy();
    expect(pedidos).toEqual([['DELETE', '/ia/chatgpt']]);
    expect(aba('local').textContent).toContain(t('passos.emUsoCurto'));
  });
});

it('o botão do próximo passo abre o Como Usar na Curadoria', () => {
  backend();
  const ouvinte = vi.fn();
  window.addEventListener('clippro:como-usar', ouvinte);
  renderizar(<StepsTab />);
  fireEvent.click(screen.getByRole('button', { name: new RegExp(t('passos.proximoBotao')) }));
  window.removeEventListener('clippro:como-usar', ouvinte);
  expect(ouvinte).toHaveBeenCalledTimes(1);
  expect(ouvinte.mock.calls[0][0].detail).toBe('curadoria');
});
