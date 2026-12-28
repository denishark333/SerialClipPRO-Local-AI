// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { cleanup, fireEvent, screen, waitFor, within } from '@testing-library/react';
import { blocoDaFrente, centroDaFala, frasesNaTela, naAltura, palavrasNoInstante } from '../src/falaNaCena';
import { ReviewTab } from '../src/components/tabs/ReviewTab';
import { renderizar, simularNavegador } from './telas';

// Legenda Fala na cena: o app manda o plano pronto e a prévia só desenha, com a pessoa entre as palavras de trás e as da frente.

const peca = (texto, inicio, ate, y, atras = false) => ({ texto, fonte: 'anton', x: 540, y, altura: 200, giro: 0, atras, inicio, ate, corpo: 230 });
const FRASES = [
  { lugar: 'atras', inicio: 15, ate: 17, meio: 170, indice: 0, pecas: [peca('só que', 15, 17, 40), peca('JUNTA', 15.6, 17, 190, true)] },
  { lugar: 'frente', inicio: 16, ate: 17, meio: 680, indice: 1, pecas: [peca('todas as', 16, 17, 540), peca('ASSINATURAS', 16.4, 17, 700)] },
];
const textos = palavras => palavras.map(p => p.texto);

describe('Fala na cena: o que está na tela', () => {
  it('em pausa a frase aparece inteira e parada; tocando, só o que já foi dito', () => {
    expect(textos(palavrasNoInstante(frasesNaTela(FRASES, 15.1)))).toEqual(['só que', 'JUNTA']);
    expect(palavrasNoInstante(frasesNaTela(FRASES, 15.1)).every(p => p.dy === 0 && p.alfa === 1 && p.rastro === 0)).toBe(true);
    expect(textos(palavrasNoInstante(frasesNaTela(FRASES, 15.1, true), 15.1))).toEqual(['só que']);
    expect(textos(palavrasNoInstante(frasesNaTela(FRASES, 16.6, true), 16.6))).toEqual(['só que', 'JUNTA', 'todas as', 'ASSINATURAS']);
    // Tocando, as palavras ainda saem por um instante depois da hora; em pausa, não.
    expect(frasesNaTela(FRASES, 17.05, true)).toHaveLength(2);
    expect(frasesNaTela(FRASES, 17.05)).toHaveLength(0);
  });

  it('arrastar leva só o bloco da frente', () => {
    const [atras, frente] = naAltura(FRASES, 60);
    expect(atras).toBe(FRASES[0]);
    expect([frente.meio, ...frente.pecas.map(p => p.y)]).toEqual([1152, 1012, 1172]);
  });

  it('a simulação da Marca do Canal: a palavra cabe na tela e o bloco fica na divisão, embaixo da marca ou onde a pessoa pôs', () => {
    const bloco = blocoDaFrente(3, 6);
    expect(bloco.grande).toBeCloseTo(1000 / 6);
    expect(blocoDaFrente(3, 2).grande).toBe(250);
    expect(bloco.yPequena + bloco.pequena / 2).toBeLessThan(bloco.yGrande - bloco.grande / 2);
    const centro = (posicao_legenda, marca) => centroDaFala({ posicao_legenda, altura_legenda: 62 }, bloco, marca);
    expect(centro('manual')).toBe(62);
    expect(centro('automatica')).toBe(centro('divisao'));
    expect(centro('automatica', 40)).toBeGreaterThan(centro('automatica'));
    expect(centro('topo')).toBeLessThan(centro('automatica'));
    expect(centro('embaixo')).toBeGreaterThan(80);
  });
});

const CORTE = {
  nome: 'corte_20261207_101500_ab12_1.mp4', id: 'c1', revisao: 3, duracao: 60, inicio_corte: 15, fim_corte: 45, inicio_inicial: 15, fim_inicial: 45,
  config: { modo_estudio_ativo: false, layout_estudio: 'webcam', foco_conteudo: 50 },
  legendas: [{ start: 15, end: 16, text: 'só que junta' }, { start: 16, end: 17, text: 'todas as assinaturas' }],
};
const PRONTO = { pronto: true, progresso: 1, falhou: false, frases: FRASES, janelas: [[15, 17.1]] };
const RECORTE = { recorte: 'a'.repeat(16), prontos: [], falhou: false, taxa: 30, passo: 1 };

/** Um bloco do recorte com uma máscara de 2 x 2 por quadro (como core/pessoa.bloco_da_previa). */
function bloco(n) {
  const cabecalho = new TextEncoder().encode(JSON.stringify([{ primeiro: n * 30, quadros: 30, largura: 2, altura: 2, area: { x: 34, y: 0, width: 32, height: 100 } }]));
  const conteudo = new Uint8Array(4 + cabecalho.length + 120);
  new DataView(conteudo.buffer).setUint32(0, cabecalho.length, true);
  conteudo.set(cabecalho, 4);
  return conteudo.buffer;
}

function backend({ planos = [PRONTO], recortes = [{ prontos: [15, 16, 17], trechos: [{ pronto: true, progresso: 1, blocos: [15, 16, 17], pessoa: true }] }] } = {}) {
  const [aplicados, falas, pedidos] = [[], [], []];
  const daVez = (lista, feitos) => lista[Math.min(feitos.length, lista.length) - 1];
  vi.stubGlobal('fetch', vi.fn(async (url, opcoes = {}) => {
    const caminho = String(url).replace(/^\/api/, '');
    const responder = (corpo, ok = true) => ({ ok, status: ok ? 200 : 404, statusText: '', json: async () => corpo });
    if (caminho === '/revisao/clips') return responder([{ nome: CORTE.nome, id: 'c1', efeitos: 0, origens: ['salvo'] }]);
    if (caminho === '/revisao/status') return responder({ executando: false });
    if (caminho === '/revisao/clips/c1/fala') { falas.push(JSON.parse(opcoes.body)); return responder(structuredClone(daVez(planos, falas))); }
    if (caminho === '/revisao/clips/c1/pessoa') { pedidos.push(JSON.parse(opcoes.body)); return responder({ ...RECORTE, ...daVez(recortes, pedidos) }); }
    if (caminho.startsWith('/revisao/clips/c1/pessoa/')) return { ok: true, status: 200, arrayBuffer: async () => bloco(Number(caminho.match(/\/(\d+)\?/)[1])) };
    if (caminho === '/revisao/clips/c1' && opcoes.method === 'POST') { aplicados.push(JSON.parse(opcoes.body)); return responder({}); }
    if (caminho === '/revisao/clips/c1') return responder(structuredClone(CORTE));
    if (caminho === '/marca') return responder({ estilo_legenda: 'cena', fonte_legenda: 'anton', cor_legenda: 'ciano', posicao_legenda: 'automatica', mostrar_legenda: true });
    return responder({}, false);
  }));
  return { aplicados, falas, pedidos };
}

async function abrir() {
  renderizar(<ReviewTab />, { ask: vi.fn(async () => true) });
  fireEvent.click(await screen.findByRole('button', { name: `Revisar corte de ${CORTE.nome}` }));
  return within(await screen.findByRole('dialog'));
}

describe('Fala na cena na Revisão', () => {
  beforeEach(() => simularNavegador());
  afterEach(() => { cleanup(); vi.restoreAllMocks(); vi.unstubAllGlobals(); });

  it('pede o plano, recorta só os trechos com palavras atrás e põe a pessoa entre as duas camadas', async () => {
    const { falas, pedidos } = backend({ planos: [{ ...PRONTO, pronto: false, janelas: [], frases: [] }, PRONTO],
      recortes: [{ trechos: [{ pronto: false, progresso: 0.5, blocos: [15, 16, 17], pessoa: null }] },
        { prontos: [15, 16, 17], trechos: [{ pronto: true, progresso: 1, blocos: [15, 16, 17], pessoa: true }] }] });
    const janela = await abrir();
    expect(await janela.findByText('Vendo onde a pessoa está...')).toBeTruthy();
    expect(falas[0]).toEqual({ legendas: CORTE.legendas, inicio: 15, fim: 45, altura_legenda: null, enquadramento: null });
    expect(await janela.findByText('Recortando a pessoa: 50%', {}, { timeout: 3000 })).toBeTruthy();
    expect(pedidos[0]).toEqual({ trechos: [[15, 17.1]], de_novo: false });
    const pessoa = await janela.findByTestId('pessoa-na-frente', {}, { timeout: 3000 });
    const camadas = [...janela.getByTestId('previa-corte').querySelectorAll('[data-testid]')].map(x => x.dataset.testid);
    expect(camadas.indexOf('fala-atras')).toBeLessThan(camadas.indexOf('pessoa-na-frente'));
    const cores = [...janela.getByTestId('fala-atras').querySelectorAll('text')].map(x => [x.textContent, x.getAttribute('fill')]);
    expect(cores).toEqual([['JUNTA', '#000'], ['JUNTA', '#000'], ['JUNTA', '#00ffff']]);
    // As pequenas da frase de trás ficam na camada da frente.
    expect(janela.getByTestId('fala-frente').textContent).toContain('só que');
    expect(pessoa.compareDocumentPosition(janela.getByTestId('fala-frente')) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(janela.queryByText(/^Recortando a pessoa/)).toBeNull();
  });

  it('o bloco da frente é arrastado, anda na hora e vai no Aplicar; a palavra forte se troca na lista', async () => {
    const { falas, aplicados } = backend();
    const janela = await abrir();
    fireEvent.change(janela.getByLabelText('Posição no vídeo'), { target: { value: '16.5' } });
    const bloco = await janela.findByRole('slider', { name: 'Altura da legenda neste corte' });
    expect(bloco.getAttribute('aria-valuenow')).toBe(String(Math.round(680 / 19.2)));
    const antes = parseFloat(bloco.style.top);
    fireEvent.keyDown(bloco, { key: 'ArrowDown', shiftKey: true });
    expect(parseFloat(janela.getByRole('slider', { name: 'Altura da legenda neste corte' }).style.top) - antes).toBeCloseTo(5, 0);
    await waitFor(() => expect(falas.at(-1).altura_legenda).toBeCloseTo(40.4, 1));
    fireEvent.click(janela.getByRole('button', { name: /^Trocar a palavra forte da legenda 2/ }));
    fireEvent.click(within(janela.getByRole('radiogroup', { name: 'Palavra forte da legenda 2' })).getByRole('radio', { name: 'todas' }));
    await waitFor(() => expect(falas.at(-1).legendas[1].forte).toBe(0));
    fireEvent.click(janela.getByRole('button', { name: 'Aplicar Correções' }));
    await waitFor(() => expect(aplicados).toHaveLength(1));
    expect(aplicados[0]).toMatchObject({ altura_legenda: 40.4, legendas: [{ text: 'só que junta' }, { text: 'todas as assinaturas', forte: 0 }] });
  });

  it('uma legenda vazia não apaga a prévia, e sem o recorte dá para tentar de novo', async () => {
    const { falas, pedidos } = backend({ recortes: [{ falhou: true, trechos: [{ pronto: false, progresso: 0, blocos: [15], pessoa: null }] }] });
    const janela = await abrir();
    fireEvent.click(await janela.findByRole('button', { name: /Tentar de novo/ }, { timeout: 3000 }));
    await waitFor(() => expect(pedidos.at(-1).de_novo).toBe(true));
    fireEvent.change(janela.getByLabelText('Texto da legenda 2'), { target: { value: '' } });
    await waitFor(() => expect(falas.at(-1).legendas).toHaveLength(1));
    expect(janela.getByTestId('fala-atras')).toBeTruthy();
  });
});
