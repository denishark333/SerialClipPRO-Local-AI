// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { cleanup, fireEvent, screen, waitFor, within } from '@testing-library/react';
import { criarRecorte, lerBloco, mascarasDoInstante } from '../src/components/studio/recorteDaPessoa';
import { ReviewTab } from '../src/components/tabs/ReviewTab';
import { renderizar, simularNavegador } from './telas';

// Texto animado que passa por trás da pessoa: o recorte dela começa sozinho, conta como está e entra na prévia.

/** Um bloco como o de core/pessoa.bloco_da_previa: ``quadros`` máscaras de 2 x 2, todas com o valor do número delas. */
function bloco(primeiro, quadros) {
  const cabecalho = new TextEncoder().encode(JSON.stringify([{ primeiro, quadros, largura: 2, altura: 2, area: { x: 34, y: 0, width: 32, height: 100 } }]));
  const conteudo = new Uint8Array(4 + cabecalho.length + quadros * 4);
  new DataView(conteudo.buffer).setUint32(0, cabecalho.length, true);
  conteudo.set(cabecalho, 4);
  for (let k = 0; k < quadros; k += 1) conteudo.fill(k, 4 + cabecalho.length + k * 4, 8 + cabecalho.length + k * 4);
  return conteudo.buffer;
}

describe('Recorte da pessoa na prévia', () => {
  it('lê o bloco e acha a máscara do instante, também com um quadro sim e um não', () => {
    const [faixa] = lerBloco(bloco(60, 15));
    expect([faixa.primeiro, faixa.quadros, faixa.pontos.length, faixa.area.width]).toEqual([60, 15, 60, 32]);
    const blocos = new Map([[1, [faixa]]]);   // vídeo de 60 quadros, um a cada quatro no recorte
    const qual = t => mascarasDoInstante(blocos, 60, 4, t).map(([, k]) => k);
    expect([qual(1), qual(1.05), qual(1.5), qual(1.99)]).toEqual([[0], [0], [7], [14]]);
    expect([qual(0.99), qual(2)]).toEqual([[], []]);
  });

  it('fora do trecho com pessoa não há recorte', () => {
    const recorte = criarRecorte({ blocos: new Map([[1, lerBloco(bloco(30, 30))]]), taxa: 30, passo: 1, janelas: [[1.2, 1.6]] });
    vi.spyOn(document, 'createElement').mockReturnValue({ getContext: () => ({ createImageData: () => ({ data: new Uint8ClampedArray(16) }), putImageData: () => {} }) });
    expect(recorte.mascaras(1.4)).toHaveLength(1);
    expect(recorte.mascaras(1.4)).toBe(recorte.mascaras(1.4));   // as partes da montagem usam a mesma
    expect(recorte.mascaras(1.8)).toEqual([]);
    vi.restoreAllMocks();
  });
});

const CORTE = {
  nome: 'corte_20261207_101500_ab12_1.mp4', id: 'c1', revisao: 3, duracao: 60, inicio_corte: 15, fim_corte: 45, inicio_inicial: 15, fim_inicial: 45,
  config: { modo_estudio_ativo: false, layout_estudio: 'webcam', foco_conteudo: 50 }, legendas: [],
};
const PRONTO = { pronto: true, progresso: 1, blocos: [15, 16, 17], pessoa: true, cabeca: { x: 40, y: 30 } };

/** ``respostas``: o que o app diz a cada pergunta sobre o recorte (a última se repete). */
function backend(respostas) {
  const [aplicados, pedidos, baixados] = [[], [], []];
  vi.stubGlobal('fetch', vi.fn(async (url, opcoes = {}) => {
    const caminho = String(url).replace(/^\/api/, '');
    const responder = (corpo, ok = true) => ({ ok, status: ok ? 200 : 404, statusText: '', json: async () => corpo });
    if (caminho === '/revisao/clips') return responder([{ nome: CORTE.nome, id: 'c1', efeitos: 0, origens: ['salvo'] }]);
    if (caminho === '/revisao/status') return responder({ executando: false });
    if (caminho === '/revisao/clips/c1/pessoa') {
      pedidos.push(JSON.parse(opcoes.body));
      const resposta = respostas[Math.min(pedidos.length, respostas.length) - 1];
      return responder({ recorte: 'a'.repeat(16), prontos: [], falhou: false, taxa: 30, passo: 1, ...resposta });
    }
    if (caminho.startsWith('/revisao/clips/c1/pessoa/')) {
      const n = Number(caminho.match(/\/(\d+)\?/)[1]);
      baixados.push(n);
      return { ok: true, status: 200, arrayBuffer: async () => bloco(n * 30, 30) };
    }
    if (caminho === '/revisao/clips/c1' && opcoes.method === 'POST') { aplicados.push(JSON.parse(opcoes.body)); return responder({}); }
    if (caminho === '/revisao/clips/c1/onda') return responder({ por_segundo: 20, picos: [] });
    if (caminho === '/revisao/clips/c1') return responder(structuredClone(CORTE));
    if (caminho === '/marca') return responder({ fonte_legenda: 'bangers' });
    return responder({}, false);
  }));
  return { aplicados, pedidos, baixados };
}

async function comTextoAnimado(movimento) {
  renderizar(<ReviewTab modo="edicao" />);
  fireEvent.click(await screen.findByRole('button', { name: `Editar corte de ${CORTE.nome}` }));
  const janela = await screen.findByRole('dialog');
  const painel = within(within(janela).getByRole('region', { name: 'Efeitos' }));
  fireEvent.click(painel.getByRole('button', { name: /^Texto animado/ }));
  fireEvent.click(painel.getByRole('radio', { name: movimento }));
  return { janela, painel };
}

describe('Edição: texto por trás da pessoa', () => {
  beforeEach(() => simularNavegador());
  afterEach(() => { cleanup(); vi.restoreAllMocks(); vi.unstubAllGlobals(); });

  it('tem os oito movimentos, na ordem do desenho, e os três da frente não pedem recorte', async () => {
    const { pedidos } = backend([{ trechos: [PRONTO] }]);
    const { painel } = await comTextoAnimado('Subindo');
    const grade = within(painel.getByRole('radiogroup', { name: /^Movimento/ }));
    expect(grade.getAllByRole('radio').map(botao => botao.textContent)).toEqual(['Dá a volta', 'Anel', 'Espia', 'Paredão', 'Leque', 'Quique', 'Subindo', 'Montada']);
    await new Promise(pronto => { setTimeout(pronto, 450); });
    expect(pedidos).toEqual([]);
    expect(painel.queryByTestId('recorte-da-pessoa')).toBeNull();
  });

  it('o recorte começa sozinho, mostra o andamento e, pronto, a pessoa fica por cima do texto', async () => {
    const { pedidos, baixados, aplicados } = backend([{ trechos: [{ ...PRONTO, pronto: false, progresso: 0.62, pessoa: null, cabeca: null }] },
      { prontos: [15, 16, 17], trechos: [PRONTO] }]);
    const { janela, painel } = await comTextoAnimado('Leque');
    fireEvent.change(painel.getByRole('textbox', { name: 'Texto' }), { target: { value: 'perdeu' } });
    await waitFor(() => expect(painel.getByTestId('recorte-da-pessoa').textContent).toMatch(/^Recortando a pessoa: 62%/));
    expect(painel.getByRole('progressbar', { name: 'Recorte da pessoa' }).getAttribute('aria-valuenow')).toBe('62');
    // Enquanto isso, o texto já aparece, na frente.
    expect(await painel.findByTestId('previa-animado-atras')).toBeTruthy();
    expect(painel.queryByTestId('pessoa-na-frente')).toBeNull();
    await waitFor(() => expect(painel.getByTestId('recorte-da-pessoa').dataset.estado).toBe('pronta'), { timeout: 3000 });
    expect(await painel.findByTestId('pessoa-na-frente')).toBeTruthy();
    expect(pedidos[0]).toEqual({ trechos: [[15, 18]], de_novo: false });
    await waitFor(() => expect(baixados).toEqual([15, 16, 17]));
    // Sem clicar na tela, o lugar vai em branco: o app acha a cabeça sozinho também no vídeo final.
    fireEvent.click(within(janela).getByRole('button', { name: 'Aplicar Edição' }));
    await waitFor(() => expect(aplicados).toHaveLength(1));
    expect(aplicados[0].efeitos).toEqual([{ tipo: 'animado', inicio: 15, fim: 18, texto: 'perdeu', movimento: 'leque', fonte: 'bangers', tamanho: 'medio', cor: 'dourado' }]);
  });

  it('o clique na tela vertical marca a cabeça da pessoa e dá para voltar ao automático', async () => {
    const { aplicados } = backend([{ prontos: [15, 16, 17], trechos: [PRONTO] }]);
    const { janela, painel } = await comTextoAnimado('Espia');
    fireEvent.change(painel.getByRole('textbox', { name: 'Espia por trás' }), { target: { value: 'como assim?!' } });
    fireEvent.change(painel.getByRole('textbox', { name: 'Cai na frente' }), { target: { value: 'de {novo} não!' } });
    await waitFor(() => expect(painel.getByTestId('recorte-da-pessoa').dataset.estado).toBe('pronta'));
    const tela = painel.getByTestId('tela-vertical');
    tela.getBoundingClientRect = () => ({ left: 0, top: 0, width: 90, height: 160 });
    fireEvent.click(tela, { clientX: 45, clientY: 32 });
    fireEvent.click(painel.getByRole('button', { name: 'Voltar ao lugar automático' }));
    expect(painel.queryByRole('button', { name: 'Voltar ao lugar automático' })).toBeNull();
    fireEvent.click(tela, { clientX: 27, clientY: 40 });
    fireEvent.click(within(janela).getByRole('button', { name: 'Aplicar Edição' }));
    await waitFor(() => expect(aplicados).toHaveLength(1));
    expect(aplicados[0].efeitos[0]).toMatchObject({ movimento: 'espia', texto: 'como assim?!', texto_frente: 'de novo não!', x: 30, y: 25 });
  });

  it('trocar para um movimento só da frente recomeça o lugar do texto', async () => {
    const { aplicados } = backend([{ prontos: [15, 16, 17], trechos: [PRONTO] }]);
    const { janela, painel } = await comTextoAnimado('Leque');
    fireEvent.change(painel.getByRole('textbox', { name: 'Texto' }), { target: { value: 'oi' } });
    const tela = painel.getByTestId('tela-vertical');
    tela.getBoundingClientRect = () => ({ left: 0, top: 0, width: 90, height: 160 });
    fireEvent.click(tela, { clientX: 27, clientY: 40 });
    fireEvent.click(painel.getByRole('radio', { name: 'Quique' }));
    fireEvent.click(within(janela).getByRole('button', { name: 'Aplicar Edição' }));
    await waitFor(() => expect(aplicados).toHaveLength(1));
    expect(aplicados[0].efeitos[0].y).toBe(57);
    expect(aplicados[0].efeitos[0].x).toBeUndefined();
  });

  it('sem ninguém no trecho, a tela diz que o texto passa só na frente', async () => {
    const { pedidos } = backend([{ prontos: [15, 16, 17], trechos: [{ ...PRONTO, pessoa: false, cabeca: null }] }]);
    const { painel } = await comTextoAnimado('Anel');
    await waitFor(() => expect(painel.getByTestId('recorte-da-pessoa').textContent).toMatch(/^Nenhuma pessoa neste trecho.*só na frente/));
    expect(painel.queryByTestId('pessoa-na-frente')).toBeNull();
    await new Promise(pronto => { setTimeout(pronto, 800); });
    expect(pedidos).toHaveLength(1);   // acabou: a tela para de perguntar
  });

  it('quando o recorte falha, dá para tentar de novo', async () => {
    const { pedidos } = backend([{ falhou: true, trechos: [{ ...PRONTO, pronto: false, progresso: 0, pessoa: null }] }, { prontos: [15, 16, 17], trechos: [PRONTO] }]);
    const { painel } = await comTextoAnimado('Anel');
    fireEvent.click(await painel.findByRole('button', { name: 'Tentar de novo' }));
    await waitFor(() => expect(painel.getByTestId('recorte-da-pessoa').dataset.estado).toBe('pronta'));
    expect(pedidos.map(pedido => pedido.de_novo)).toEqual([false, true]);
  });
});
