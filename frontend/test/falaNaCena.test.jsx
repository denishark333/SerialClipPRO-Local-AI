// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { blocoDaFrente, centroDaFala, fraseDaLegenda, frasesNaTela, naAltura, palavrasNoInstante, zoomNoInstante } from '../src/falaNaCena';
import { FonteDoVideo } from '../src/components/studio/fonteDoVideo';
import { MontagemCorte } from '../src/components/studio/MontagemCorte';
import { ZoomDaFala } from '../src/components/studio/zoomDaFala';
import { ReviewTab } from '../src/components/tabs/ReviewTab';
import { renderizar, simularNavegador } from './telas';

// Legenda Fala na cena: o app manda o plano pronto e a prévia só desenha, com a pessoa entre as palavras de trás e as da frente.

const peca = (texto, inicio, ate, y, atras = false) => ({ texto, fonte: 'anton', x: 540, y, altura: 200, giro: 0, atras, inicio, ate, corpo: 230 });
const ZOOM = { area: 'webcam', inicio: 15.6, ate: 17, acaba: 17.24, x: 540, y: 152, quanto: 0.3 };
const FRASES = [
  { lugar: 'atras', inicio: 15, ate: 17, meio: 170, indice: 0, zoom: ZOOM, do_app: { lugar: 'atras', zoom: true }, sem_atras: null, sem_zoom: null, pecas: [peca('só que', 15, 17, 40), peca('JUNTA', 15.6, 17, 190, true)] },
  { lugar: 'frente', inicio: 16, ate: 17, meio: 680, indice: 1, zoom: null, do_app: { lugar: 'frente', zoom: false }, sem_atras: null, sem_zoom: null, pecas: [peca('todas as', 16, 17, 540), peca('ASSINATURAS', 16.4, 17, 700)] },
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

describe('Fala na cena: o zoom na prévia', () => {
  afterEach(cleanup);

  it('aproxima só a parte da pessoa, a partir da cabeça dela, junto com o quadro do vídeo', () => {
    const telas = new Set();
    const fonte = { inscrever: tela => { telas.add(tela); return () => telas.delete(tela); } };
    const quadro = instante => telas.forEach(tela => tela({ videoWidth: 0, videoHeight: 0 }, instante));
    const montagem = (value, zooms) => <FonteDoVideo.Provider value={fonte}><ZoomDaFala.Provider value={zooms}><MontagemCorte value={value} aspecto={16 / 9} /></ZoomDaFala.Provider></FonteDoVideo.Provider>;
    const webcam = { ativo: true, layout: 'webcam', webcam: { x: 60, y: 50, width: 37, height: 37 }, foco: 50 };
    const { rerender } = render(montagem(webcam, [ZOOM]));
    const area = screen.getByTestId('area-webcam');
    quadro(16);
    expect(area.style.transform).toBe(`scale(${Number(zoomNoInstante(ZOOM, 16).toFixed(4))})`);
    expect(area.style.transformOrigin).toBe('50% 25%');
    // O conteúdo, embaixo, está fora da área que cresce.
    expect(screen.getByTestId('montagem-webcam').nextElementSibling.contains(area)).toBe(false);
    quadro(17.3);
    expect(area.style.transform).toBe('');
    // Tela cheia: o zoom da webcam não é dela.
    rerender(montagem({ ativo: false, foco: 50 }, [ZOOM]));
    quadro(16);
    expect(screen.getByTestId('area-cheia').style.transform).toBe('');
  });

  it('cada legenda acha o que o app decidiu para ela, mesmo com o plano anterior', () => {
    const legendas = [{ start: 15, end: 16, text: 'a' }, { start: 16, end: 16.2, text: ' ' }, { start: 16.2, end: 17, text: 'b' }];
    const plano = { pronto: true, pedidas: [legendas[0], legendas[2]], frases: FRASES };
    expect(legendas.map(g => fraseDaLegenda(plano, legendas, g)?.indice)).toEqual([0, undefined, 1]);
    // Uma foi excluída e o app ainda não respondeu.
    expect(fraseDaLegenda(plano, [legendas[2]], legendas[2]).indice).toBe(1);
    expect(fraseDaLegenda({ ...plano, pronto: false }, legendas, legendas[0])).toBeUndefined();
    expect(fraseDaLegenda(null, legendas, legendas[0])).toBeUndefined();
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

  it('Lugar e Zoom: mostram a escolha do app, trocam só aquela frase e dá para voltar', async () => {
    const { falas, aplicados } = backend();
    const janela = await abrir();
    const lugar = (n, nome) => within(janela.getByRole('radiogroup', { name: `Lugar da legenda ${n}` })).getByRole('radio', { name: nome });
    const zoom = n => janela.getByRole('button', { name: `Zoom na palavra forte da legenda ${n}` });
    await waitFor(() => expect(lugar(1, 'Atrás').getAttribute('aria-checked')).toBe('true'));
    expect([lugar(2, 'Na frente').getAttribute('aria-checked'), zoom(1).getAttribute('aria-pressed'), zoom(2).getAttribute('aria-pressed')]).toEqual(['true', 'true', 'false']);
    // A explicação só na legenda do instante.
    expect(janela.getAllByText('Escolhido pelo app · clique para trocar')).toHaveLength(1);
    fireEvent.click(lugar(1, 'Na frente'));
    fireEvent.click(zoom(1));
    fireEvent.click(zoom(2));
    expect([lugar(1, 'Na frente').getAttribute('aria-checked'), zoom(1).getAttribute('aria-pressed'), zoom(2).getAttribute('aria-pressed')]).toEqual(['true', 'false', 'true']);
    await waitFor(() => expect(falas.at(-1).legendas).toEqual([{ ...CORTE.legendas[0], lugar: 'frente', zoom: false }, { ...CORTE.legendas[1], zoom: true }]));
    // Escolher o mesmo que o app escolheria não fica guardado.
    fireEvent.click(zoom(2));
    fireEvent.click(lugar(1, 'Atrás'));
    await waitFor(() => expect(falas.at(-1).legendas).toEqual([{ ...CORTE.legendas[0], zoom: false }, CORTE.legendas[1]]));
    // O texto novo não perde a escolha, e o Aplicar leva tudo.
    fireEvent.change(janela.getByLabelText('Texto da legenda 1'), { target: { value: 'só que juntou' } });
    fireEvent.click(janela.getByRole('button', { name: 'Aplicar Correções' }));
    await waitFor(() => expect(aplicados).toHaveLength(1));
    expect(aplicados[0].legendas[0]).toMatchObject({ text: 'só que juntou', zoom: false });
  });

  it('o que não dá para fazer na frase fica apagado, com o motivo', async () => {
    const [atras, frente] = structuredClone(FRASES);
    const { falas } = backend({ planos: [{ ...PRONTO, frases: [{ ...atras, lugar: 'frente', zoom: null, do_app: { lugar: 'frente', zoom: false }, sem_atras: 'espaco', sem_zoom: 'espaco' }, frente] }] });
    const janela = await abrir();
    const atrasDa1 = () => within(janela.getByRole('radiogroup', { name: 'Lugar da legenda 1' })).getByRole('radio', { name: 'Atrás' });
    await waitFor(() => expect(atrasDa1().disabled).toBe(true));
    expect(janela.getByRole('button', { name: 'Zoom na palavra forte da legenda 1' }).disabled).toBe(true);
    expect(janela.getByText(/Não cabe atrás: falta espaço em cima da cabeça\. Sem zoom: a pessoa já está perto demais da câmera\./)).toBeTruthy();
    fireEvent.click(janela.getByRole('button', { name: /^Trocar a palavra forte da legenda 1/ }));
    fireEvent.click(within(janela.getByRole('radiogroup', { name: 'Palavra forte da legenda 1' })).getByRole('radio', { name: 'só' }));
    await waitFor(() => expect(falas.at(-1).legendas[0].forte).toBe(0));
    fireEvent.click(janela.getByRole('button', { name: 'Deixar o app escolher' }));
    await waitFor(() => expect(falas.at(-1).legendas).toEqual(CORTE.legendas));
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
