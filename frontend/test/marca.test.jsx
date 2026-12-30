// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { act, cleanup, fireEvent, screen, waitFor, within } from '@testing-library/react';
import { FONTES_LEGENDA } from '../src/legendas';
import { BrandTab } from '../src/components/tabs/BrandTab';
import { reiniciarPainel } from '../src/painel';
import { renderizar, simularNavegador } from './telas';

// Marca do Canal: a marca só vale depois de Salvar; a legenda é salva a cada escolha.

const CONFIG = { ativo: true, tem_imagem: true, posicao: 'divisao', largura_pct: 35, x_pct: 90, y_pct: 5,
  fonte_legenda: 'bangers', estilo_legenda: 'destaque', cor_legenda: 'amarelo', tamanho_legenda: 100,
  posicao_legenda: 'automatica', altura_legenda: 50, mostrar_legenda: true };

/** Backend falso da Marca, com estado: cada PUT muda o que o próximo GET devolve. */
function backend(inicial = CONFIG) {
  let salvo = { ...inicial };
  const pedidos = [];
  const fetch = vi.fn(async (url, opcoes = {}) => {
    const caminho = String(url).replace(/^\/api/, '').split('?')[0];
    const metodo = opcoes.method || 'GET';
    const responder = corpo => ({ ok: true, status: 200, statusText: '', json: async () => corpo });
    if (caminho === '/painel') return responder({ sessao: 's', versao: 1, valores: { marca_salva: { ...salvo, imagem: 7 } } });
    if (metodo !== 'GET') pedidos.push({ caminho, metodo, corpo: opcoes.body });
    if (caminho === '/marca' && metodo === 'PUT') salvo = { ...salvo, ...JSON.parse(opcoes.body) };
    if (caminho === '/marca' && metodo === 'DELETE') salvo = { ...salvo, ativo: false, tem_imagem: false };
    if (caminho === '/marca/perfil') salvo = { ...salvo, tem_perfil: metodo === 'PUT' };
    if (caminho === '/marca/imagem' && metodo === 'PUT') salvo = { ...salvo, ativo: true, tem_imagem: true };
    return responder(salvo);
  });
  vi.stubGlobal('fetch', fetch);
  return { pedidos, salvo: () => salvo, salvarNaOutraTela: mudancas => { salvo = { ...salvo, ...mudancas }; } };
}

const radio = (grupo, nome) => screen.getByRole('radiogroup', { name: grupo }).querySelector(`[role="radio"][aria-label="${nome}"]`)
  ?? [...screen.getByRole('radiogroup', { name: grupo }).querySelectorAll('[role="radio"]')].find(b => b.textContent === nome);

/** Abre uma das subabas: a primeira é a do Canal. */
const abrir = async nome => fireEvent.click(await screen.findByRole('tab', { name: nome }));

beforeEach(() => simularNavegador());
afterEach(() => {
  cleanup();
  localStorage.clear();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

describe('Marca do Canal: a ordem dos cartões e os nomes das fontes', () => {
  it('primeiro quem é o canal, depois o título; na subaba Legendas, cada fonte escreve o próprio nome', async () => {
    backend(CONFIG);
    const { container } = renderizar(<BrandTab />);
    await screen.findByRole('button', { name: 'Escolher foto' });
    expect([...container.querySelectorAll('fieldset > legend')].map(nome => nome.textContent)).toEqual(['Logo', 'Perfil do canal', 'Foto de perfil', 'Título no vídeo']);
    fireEvent.click(screen.getByRole('tab', { name: 'Legendas' }));
    for (const { nome, familia } of FONTES_LEGENDA) {
      const escrito = (await screen.findByRole('radio', { name: nome })).parentElement.querySelector('span');
      expect([escrito.textContent, escrito.style.fontFamily.includes(familia)]).toEqual([nome, true]);
    }
  });
});

describe('Marca do Canal: o perfil do canal', () => {
  const COM_FOTO = { ...CONFIG, tem_perfil: true, zoom_perfil: 200, x_perfil: 50, y_perfil: 50, fundo_perfil: '#ffffff' };
  const foto = tamanho => Object.defineProperty(new File(['x'], 'canal.png', { type: 'image/png' }), 'size', { value: tamanho });
  const escolher = arquivo => fireEvent.change(document.querySelector('input[type=file][accept*="webp"]'), { target: { files: [arquivo] } });

  it('sem foto, só dá para escolher uma; ela é enviada sem mexer no que ainda não foi salvo da logo', async () => {
    const { pedidos } = backend({ ...CONFIG, tem_perfil: false });
    renderizar(<BrandTab />);
    await screen.findByRole('button', { name: 'Escolher foto' });
    expect([screen.queryByRole('slider', { name: 'Tamanho da foto' }), screen.queryByRole('button', { name: 'Remover a foto' })]).toEqual([null, null]);
    fireEvent.click(radio('Posição', 'Topo'));
    escolher(foto(16 * 1024 * 1024));
    expect(screen.getByRole('status').textContent).toBe('A foto pode ter até 15 MB.');
    expect(pedidos).toEqual([]);
    const boa = foto(1000);
    escolher(boa);
    expect(await screen.findByRole('slider', { name: 'Tamanho da foto' })).toBeTruthy();
    expect(pedidos).toEqual([{ caminho: '/marca/perfil', metodo: 'PUT', corpo: boa }]);
    expect(radio('Posição', 'Topo').getAttribute('aria-checked')).toBe('true');
    expect(screen.getByText(/Foto de perfil salva/)).toBeTruthy();
  });

  it('arrastar e o tamanho ajustam o recorte, e cada ajuste é salvo', async () => {
    const { salvo } = backend(COM_FOTO);
    renderizar(<BrandTab />);
    const circulo = await screen.findByRole('group', { name: /Arraste a foto/ });
    circulo.getBoundingClientRect = () => ({ width: 100, height: 100 });
    // Com a foto no dobro do círculo, arrastar 25% para a direita mostra o que estava mais à esquerda.
    fireEvent(circulo, new MouseEvent('pointerdown', { bubbles: true, clientX: 50, clientY: 50 }));
    fireEvent(window, new MouseEvent('pointermove', { clientX: 75, clientY: 50 }));
    fireEvent(window, new MouseEvent('pointerup', { clientX: 75, clientY: 50 }));
    await waitFor(() => expect([salvo().x_perfil, salvo().y_perfil]).toEqual([25, 50]));
    fireEvent.keyDown(circulo, { key: 'ArrowDown' });
    await waitFor(() => expect(salvo().y_perfil).toBe(45));
    const tamanho = screen.getByRole('slider', { name: 'Tamanho da foto' });
    fireEvent.change(tamanho, { target: { value: '120' } });
    fireEvent.pointerUp(tamanho);
    await waitFor(() => expect(salvo().zoom_perfil).toBe(120));
  });

  it('os nomes são salvos quando a pessoa para de escrever, sai do campo ou troca de aba', async () => {
    const { salvo, pedidos } = backend({ ...CONFIG, nome_perfil: '', canal_perfil: '' });
    const tela = renderizar(<BrandTab />);
    const nome = await screen.findByRole('textbox', { name: 'Seu nome ou apelido' });
    fireEvent.click(radio('Posição', 'Topo'));   // um ajuste da logo ainda sem salvar
    fireEvent.change(nome, { target: { value: 'Den' } });
    fireEvent.change(nome, { target: { value: 'Denis' } });
    expect([nome.value, pedidos.length]).toEqual(['Denis', 0]);
    await waitFor(() => expect(salvo().nome_perfil).toBe('Denis'), { timeout: 2000 });
    expect([pedidos.length, nome.disabled, salvo().posicao]).toEqual([1, false, 'divisao']);
    const canal = screen.getByRole('textbox', { name: 'Nome do canal' });
    fireEvent.change(canal, { target: { value: 'Serial Healer' } });
    fireEvent.blur(canal);
    await waitFor(() => expect(salvo().canal_perfil).toBe('Serial Healer'));
    expect([salvo().nome_perfil, canal.value, pedidos.length]).toEqual(['Denis', 'Serial Healer', 2]);
    fireEvent.blur(canal);
    fireEvent.change(canal, { target: { value: 'Serial Healer TV' } });
    tela.unmount();
    await waitFor(() => expect(salvo().canal_perfil).toBe('Serial Healer TV'));
    expect(pedidos.length).toBe(3);
  });

  it('o logo liga a rede com o nome do canal, e o campo troca o nome só nela', async () => {
    const { salvo } = backend({ ...CONFIG, nome_perfil: 'Serial Healer', canal_perfil: 'serialhealer_', redes: { kick: 'SerialHealer' } });
    renderizar(<BrandTab />);
    const twitch = await screen.findByRole('switch', { name: 'Twitch' });
    expect(screen.getAllByRole('switch', { name: /Twitch|YouTube|Kick|Instagram|TikTok|Facebook/ }).map(logo => logo.getAttribute('aria-checked')))
      .toEqual(['false', 'false', 'true', 'false', 'false', 'false']);
    const campo = rede => screen.getByRole('textbox', { name: `Seu nome em ${rede}` });
    expect([campo('Twitch').placeholder, campo('Kick').value]).toEqual(['Desligada', 'SerialHealer']);
    fireEvent.click(twitch);
    await waitFor(() => expect(salvo().redes).toEqual({ kick: 'SerialHealer', twitch: '' }));
    expect(campo('Twitch').placeholder).toBe('serialhealer_');
    fireEvent.change(campo('YouTube'), { target: { value: '@serialhealer' } });   // escrever também liga
    fireEvent.blur(campo('YouTube'));
    await waitFor(() => expect(salvo().redes).toEqual({ kick: 'SerialHealer', twitch: '', youtube: '@serialhealer' }));
    fireEvent.click(screen.getByRole('switch', { name: 'Kick' }));
    await waitFor(() => expect(salvo().redes).toEqual({ twitch: '', youtube: '@serialhealer' }));
    expect(salvo()).toMatchObject({ nome_perfil: 'Serial Healer', canal_perfil: 'serialhealer_' });
  });

  it('remover pergunta antes', async () => {
    const { salvo } = backend(COM_FOTO);
    const ask = vi.fn(async () => false);
    renderizar(<BrandTab />, { ask });
    fireEvent.click(await screen.findByRole('button', { name: 'Remover a foto' }));
    await waitFor(() => expect(ask).toHaveBeenCalledWith(expect.stringContaining('Remover a foto de perfil?'), 'Foto de perfil'));
    expect(salvo().tem_perfil).toBe(true);
    ask.mockResolvedValue(true);
    fireEvent.click(screen.getByRole('button', { name: 'Remover a foto' }));
    expect(await screen.findByRole('button', { name: 'Escolher foto' })).toBeTruthy();
    expect(salvo().tem_perfil).toBe(false);
  });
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

  it('o que foi salvo na outra tela entra aqui, sem tirar o ajuste ainda não salvo', async () => {
    const { salvarNaOutraTela } = backend();
    const painel = reiniciarPainel();
    renderizar(<BrandTab />);
    const largura = await screen.findByRole('slider', { name: 'Largura' });
    fireEvent.change(largura, { target: { value: '60' } });
    salvarNaOutraTela({ largura_pct: 20, x_pct: 10, cor_legenda: 'ciano' });
    await act(async () => painel.conferir('s:1'));
    await waitFor(() => expect(screen.getByRole('slider', { name: 'Posição horizontal' }).value).toBe('10'));
    expect(largura.value).toBe('60');
    expect(document.querySelector('main img, section img').src).toContain('t=7');
    reiniciarPainel();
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
    await abrir('Legendas');
    fireEvent.click(radio('Cor', 'Rosa'));
    await waitFor(() => expect(salvo().cor_legenda).toBe('rosa'));
    fireEvent.click(radio('Legenda', 'Topo'));
    await waitFor(() => expect(salvo().posicao_legenda).toBe('topo'));
    expect(pedidos.every(p => JSON.parse(p.corpo).posicao === 'divisao')).toBe(true);
    expect(radio('Cor', 'Rosa').getAttribute('aria-checked')).toBe('true');
    // O ajuste da marca continua na outra subaba, esperando o Salvar.
    await abrir('Canal');
    expect(radio('Posição', 'Manual').getAttribute('aria-checked')).toBe('true');
  });

  it('o estilo e a fonte são escolhidos à parte e salvos na hora', async () => {
    const { salvo } = backend();
    renderizar(<BrandTab />);
    await abrir('Legendas');
    fireEvent.click(await screen.findByRole('radio', { name: 'Clássico' }));
    await waitFor(() => expect(salvo()).toMatchObject({ fonte_legenda: 'bangers', estilo_legenda: 'classico' }));
    const anton = () => within(screen.getByRole('radiogroup', { name: 'Fonte' })).getByRole('radio', { name: 'Anton' });
    fireEvent.click(anton());
    await waitFor(() => expect(salvo()).toMatchObject({ fonte_legenda: 'anton', estilo_legenda: 'classico' }));
    expect(anton().checked).toBe(true);
    expect(screen.getByRole('radio', { name: 'Clássico' }).checked).toBe(true);
  });

  it('Palavra forte: a chave do Brilho só aparece com ele, e a simulação mostra a legenda do vídeo', async () => {
    const { salvo } = backend();
    renderizar(<BrandTab />);
    await abrir('Legendas');
    fireEvent.click(await screen.findByRole('radio', { name: 'Clássico' }));
    await waitFor(() => expect(salvo().estilo_legenda).toBe('classico'));
    expect(screen.queryByRole('switch', { name: 'Brilho' })).toBeNull();
    fireEvent.click(screen.getByRole('radio', { name: 'Palavra forte' }));
    fireEvent.click(await screen.findByRole('switch', { name: 'Brilho' }));
    await waitFor(() => expect(salvo()).toMatchObject({ estilo_legenda: 'forte', brilho_legenda: true }));
    const legenda = await screen.findByTestId('legenda-forte');
    // Sombra e texto das três palavras pequenas; a forte tem ainda as duas camadas do brilho.
    const cores = [...legenda.querySelectorAll('text')].map(x => [x.textContent, x.getAttribute('fill')]);
    expect(cores.filter(([texto]) => texto === 'morrer').map(([, cor]) => cor)).toEqual(['#000', '#ffff00', '#ffff00', '#ffff00']);
    expect(cores.filter(([texto]) => texto === 'vou').map(([, cor]) => cor)).toEqual(['#000', '#fff']);
  });

  it('Fala na cena: a chave do Zoom só aparece com ele e começa ligada', async () => {
    const { salvo } = backend();
    renderizar(<BrandTab />);
    await abrir('Legendas');
    fireEvent.click(await screen.findByRole('radio', { name: 'Palavra forte' }));
    await waitFor(() => expect(salvo().estilo_legenda).toBe('forte'));
    expect(screen.queryByRole('switch', { name: 'Zoom' })).toBeNull();
    fireEvent.click(screen.getByRole('radio', { name: 'Fala na cena' }));
    const chave = await screen.findByRole('switch', { name: 'Zoom' });
    expect(chave.getAttribute('aria-checked')).toBe('true');
    expect(screen.queryByRole('switch', { name: 'Brilho' })).toBeNull();
    fireEvent.click(chave);
    await waitFor(() => expect(salvo()).toMatchObject({ estilo_legenda: 'cena', zoom_legenda: false }));
  });

  it('Fala na cena: a simulação tem alguém na frente da palavra, e a fonte escolhida vale para as grandes', async () => {
    const { salvo } = backend();
    renderizar(<BrandTab />);
    await abrir('Legendas');
    const cartao = await screen.findByRole('radio', { name: 'Fala na cena' });
    expect(screen.queryByTestId('pessoa-de-exemplo')).toBeNull();
    fireEvent.click(cartao);
    await waitFor(() => expect(salvo().estilo_legenda).toBe('cena'));
    const pessoa = await screen.findByTestId('pessoa-de-exemplo');
    await waitFor(() => expect(pessoa.querySelector('text')).toBeTruthy());
    // A palavra vem antes da pessoa no desenho: fica atrás dela.
    expect(pessoa.lastElementChild.tagName).toBe('path');
    expect(screen.getByTestId('fala-de-exemplo').textContent).toMatch(/^(mano eu)+(VOU)+/i);
    expect(screen.queryByRole('switch', { name: 'Brilho' })).toBeNull();
    expect(screen.getByText(/as pequenas são sempre de pincel/)).toBeTruthy();
    const altura = () => Number(screen.getByRole('slider', { name: 'Altura da legenda' }).getAttribute('aria-valuenow'));
    const naDivisao = altura();
    fireEvent.click(screen.getByRole('radio', { name: 'Embaixo' }));
    await waitFor(() => expect(altura()).toBeGreaterThan(naDivisao + 30));
    fireEvent.click(within(screen.getByRole('radiogroup', { name: 'Legenda' })).getByRole('radio', { name: 'Topo' }));
    await waitFor(() => expect(screen.getByTestId('pessoa-de-exemplo').querySelector('text')).toBeNull());
  });

  it('o tamanho é salvo só ao soltar a barra', async () => {
    const { pedidos, salvo } = backend();
    renderizar(<BrandTab />);
    await abrir('Legendas');
    const tamanho = await screen.findByRole('slider', { name: 'Tamanho' });
    fireEvent.change(tamanho, { target: { value: '120' } });
    expect(pedidos).toHaveLength(0);
    fireEvent.pointerUp(tamanho);
    await waitFor(() => expect(salvo().tamanho_legenda).toBe(120));
  });

  it('abaixo de 100%, a legenda da simulação encolhe também na largura', async () => {
    backend({ ...CONFIG, posicao_legenda: 'manual', altura_legenda: 60 });
    renderizar(<BrandTab />);
    await abrir('Legendas');
    const tamanho = await screen.findByRole('slider', { name: 'Tamanho' });
    expect(tamanho.min).toBe('50');
    const legenda = screen.getByRole('slider', { name: 'Altura da legenda' });
    expect(parseFloat(legenda.style.left)).toBeCloseTo(2.6, 1);
    fireEvent.change(tamanho, { target: { value: '50' } });
    expect(parseFloat(legenda.style.left)).toBeCloseTo(26.3, 1);
    expect(legenda.style.left).toBe(legenda.style.right);
    fireEvent.click(radio('Ver a interface de', 'TikTok'));
    expect(screen.getByText('A legenda fica livre da interface do TikTok.')).toBeTruthy();
    fireEvent.change(tamanho, { target: { value: '100' } });
    expect(screen.getByText(/podem passar por baixo dos botões do TikTok/)).toBeTruthy();
  });
});

describe('Marca do Canal: altura da legenda e interface das plataformas', () => {
  /** Simulação com 400 px de altura, para o arraste virar porcentagem. */
  async function legendaNaSimulacao() {
    const legenda = await screen.findByRole('slider', { name: 'Altura da legenda' });
    const simulacao = legenda.parentElement;
    simulacao.getBoundingClientRect = () => ({ top: 0, left: 0, width: 225, height: 400, right: 225, bottom: 400 });
    return legenda;
  }

  it('arrastar a legenda vira Personalizada e salva a altura ao soltar, sem mexer na chave', async () => {
    const { pedidos, salvo } = backend();
    renderizar(<BrandTab />);
    await abrir('Legendas');
    const legenda = await legendaNaSimulacao();
    expect(legenda.getAttribute('aria-valuenow')).toBe('92');  // Automática: embaixo.
    fireEvent.pointerDown(legenda, { clientY: 368, pointerId: 1, isPrimary: true });
    fireEvent.pointerMove(window, { clientY: 200, pointerId: 1 });
    expect(legenda.getAttribute('aria-valuenow')).toBe('50');
    expect(radio('Legenda', 'Personalizada').getAttribute('aria-checked')).toBe('true');
    expect(pedidos).toHaveLength(0);
    fireEvent.pointerUp(window, { pointerId: 1 });
    await waitFor(() => expect(salvo()).toMatchObject({ posicao_legenda: 'manual', altura_legenda: 50, mostrar_legenda: true }));
    expect(screen.getByRole('switch', { name: 'Legenda nos cortes' }).getAttribute('aria-checked')).toBe('true');
    // Arrastar para fora do quadro para no limite seguro.
    fireEvent.pointerDown(legenda, { clientY: 200, pointerId: 1, isPrimary: true });
    fireEvent.pointerMove(window, { clientY: -500, pointerId: 1 });
    fireEvent.pointerUp(window, { pointerId: 1 });
    await waitFor(() => expect(salvo().altura_legenda).toBe(5));
  });

  it('pelo teclado, as setas mudam a altura e salvam ao soltar a tecla', async () => {
    const { salvo } = backend({ ...CONFIG, posicao_legenda: 'manual', altura_legenda: 60 });
    renderizar(<BrandTab />);
    await abrir('Legendas');
    const legenda = await legendaNaSimulacao();
    fireEvent.keyDown(legenda, { key: 'ArrowUp' });
    fireEvent.keyDown(legenda, { key: 'ArrowUp', shiftKey: true });
    expect(legenda.getAttribute('aria-valuenow')).toBe('54');
    fireEvent.keyUp(legenda, { key: 'ArrowUp' });
    await waitFor(() => expect(salvo().altura_legenda).toBe(54));
  });

  it('a plataforma escolhida desenha a interface, avisa se a legenda fica coberta e é lembrada', async () => {
    backend();
    renderizar(<BrandTab />);
    await abrir('Legendas');
    await legendaNaSimulacao();
    expect(screen.queryByTestId('zonas-plataforma')).toBeNull();
    fireEvent.click(radio('Ver a interface de', 'TikTok'));
    const zonas = screen.getByTestId('zonas-plataforma');
    expect([...zonas.querySelectorAll('[data-zona]')].map(z => z.dataset.zona)).toEqual(['topo', 'base', 'coluna']);
    expect(zonas.querySelector('[data-zona="base"]').style.height).toBe('19%');
    expect(screen.getByText('A legenda fica embaixo do nome e da descrição do TikTok. Arraste para cima.')).toBeTruthy();
    expect(localStorage.getItem('clippro.zonaPlataforma')).toBe('tiktok');
    fireEvent.click(radio('Legenda', 'Divisão'));
    expect(await screen.findByText('A legenda fica livre da interface do TikTok.')).toBeTruthy();
    // Só para conferir: escolher a plataforma não salva nada no backend.
    cleanup();
    renderizar(<BrandTab />);
    await abrir('Legendas');
    await legendaNaSimulacao();
    expect(radio('Ver a interface de', 'TikTok').getAttribute('aria-checked')).toBe('true');
    fireEvent.click(radio('Ver a interface de', 'Nenhuma'));
    expect(screen.queryByTestId('zonas-plataforma')).toBeNull();
    expect(localStorage.getItem('clippro.zonaPlataforma')).toBeNull();
  });

  it('a chave Legenda nos cortes desliga e religa sem perder as escolhas', async () => {
    const { salvo } = backend({ ...CONFIG, cor_legenda: 'rosa' });
    renderizar(<BrandTab />);
    await abrir('Legendas');
    await legendaNaSimulacao();
    const chave = screen.getByRole('switch', { name: 'Legenda nos cortes' });
    fireEvent.click(chave);
    await waitFor(() => expect(salvo().mostrar_legenda).toBe(false));
    expect(salvo().cor_legenda).toBe('rosa');
    expect(screen.queryByRole('slider', { name: 'Altura da legenda' })).toBeNull();
    expect(screen.getByText(/Legenda desligada: os cortes novos/)).toBeTruthy();
    expect(radio('Legenda', 'Topo').closest('fieldset').disabled).toBe(true);
    expect(chave.disabled).toBe(false);
    fireEvent.click(chave);
    await waitFor(() => expect(salvo().mostrar_legenda).toBe(true));
    expect(await screen.findByRole('slider', { name: 'Altura da legenda' })).toBeTruthy();
  });
});

describe('Marca do Canal: título no vídeo', () => {
  it('começa desligado; a chave liga, e cor, tamanho e altura arrastada são salvos sem levar a marca', async () => {
    const { pedidos, salvo } = backend({ ...CONFIG, mostrar_titulo: false, cor_titulo: 'branco', tamanho_titulo: 100, altura_titulo: 20 });
    renderizar(<BrandTab />);
    const chave = await screen.findByRole('switch', { name: 'Título nos cortes' });
    expect(chave.getAttribute('aria-checked')).toBe('false');
    expect(screen.queryByRole('slider', { name: 'Altura do título' })).toBeNull();
    // Ajuste da marca ainda não salvo: não vai junto com o título.
    fireEvent.click(radio('Posição', 'Topo'));
    fireEvent.click(chave);
    await waitFor(() => expect(salvo().mostrar_titulo).toBe(true));
    expect(salvo().posicao).toBe('divisao');
    fireEvent.click(radio('Cor do título', 'Ciano'));
    await waitFor(() => expect(salvo().cor_titulo).toBe('ciano'));
    expect(salvo().cor_legenda).toBe('amarelo');
    const titulo = await screen.findByRole('slider', { name: 'Altura do título' });
    expect(titulo.getAttribute('aria-valuenow')).toBe('20');
    titulo.parentElement.getBoundingClientRect = () => ({ top: 0, left: 0, width: 225, height: 400, right: 225, bottom: 400 });
    const antes = pedidos.length;
    fireEvent.pointerDown(titulo, { clientY: 80, pointerId: 1, isPrimary: true });
    fireEvent.pointerMove(window, { clientY: 120, pointerId: 1 });
    expect(titulo.getAttribute('aria-valuenow')).toBe('30');
    expect(pedidos).toHaveLength(antes);
    fireEvent.pointerUp(window, { pointerId: 1 });
    await waitFor(() => expect(salvo().altura_titulo).toBe(30));
    // O título não muda a legenda.
    expect(salvo()).toMatchObject({ posicao_legenda: 'automatica', altura_legenda: 50 });
  });

  it('o título tem fonte própria, ou a da legenda no padrão, e a simulação mostra cada um na sua', async () => {
    const { salvo } = backend({ ...CONFIG, mostrar_titulo: true, cor_titulo: 'branco', tamanho_titulo: 100, altura_titulo: 22 });
    renderizar(<BrandTab />);
    const tituloNaSimulacao = () => screen.getByRole('slider', { name: 'Altura do título' });
    await screen.findByRole('radiogroup', { name: 'Fonte do título' });
    expect(radio('Fonte do título', 'Igual à legenda').getAttribute('aria-checked')).toBe('true');
    expect(tituloNaSimulacao().style.fontFamily).toContain('Bangers');
    fireEvent.click(radio('Fonte do título', 'Anton'));
    await waitFor(() => expect(salvo().fonte_titulo).toBe('anton'));
    await waitFor(() => expect(tituloNaSimulacao().style.fontFamily).toContain('Anton'));
    // A legenda da simulação não muda junto.
    expect(screen.getByText('MANO EU', { exact: false, selector: '[aria-hidden]' }).style.fontFamily).toContain('Bangers');
  });

  it('o estilo do título aparece na simulação, MAIÚSCULAS liga e a cor muda de nome', async () => {
    const { salvo } = backend({ ...CONFIG, mostrar_titulo: true, cor_titulo: 'branco', tamanho_titulo: 100, altura_titulo: 22 });
    renderizar(<BrandTab />);
    await screen.findByRole('radiogroup', { name: 'Estilo do título' });
    const estiloNaSimulacao = () => screen.getByRole('slider', { name: 'Altura do título' }).querySelector('[data-estilo]').dataset.estilo;
    expect(radio('Estilo do título', 'Simples').getAttribute('aria-checked')).toBe('true');
    expect(estiloNaSimulacao()).toBe('simples');
    fireEvent.click(radio('Estilo do título', 'Caixa'));
    await waitFor(() => expect(salvo().estilo_titulo).toBe('caixa'));
    await waitFor(() => expect(estiloNaSimulacao()).toBe('caixa'));
    expect(screen.getByText('Cor da caixa')).toBeTruthy();
    fireEvent.click(radio('Estilo do título', 'Tarja preta'));
    await waitFor(() => expect(screen.getByText('Cor da palavra em destaque')).toBeTruthy());
    expect(screen.getByText(/troque na Revisão de cada corte/)).toBeTruthy();
    fireEvent.click(screen.getByRole('switch', { name: 'Tudo em MAIÚSCULAS' }));
    await waitFor(() => expect(salvo().maiusculas_titulo).toBe(true));
  });

  it('avisa quando o título encosta na interface da plataforma escolhida', async () => {
    backend({ ...CONFIG, mostrar_titulo: true, cor_titulo: 'branco', tamanho_titulo: 100, altura_titulo: 8 });
    renderizar(<BrandTab />);
    fireEvent.click(await screen.findByRole('radio', { name: 'TikTok' }));
    expect(screen.getByText('O título encosta na interface do TikTok. Arraste para longe das áreas marcadas.')).toBeTruthy();
  });
});

describe('Marca do Canal: Canal e Legendas', () => {
  const COM_TITULO = { ...CONFIG, mostrar_titulo: true, cor_titulo: 'branco', tamanho_titulo: 100, altura_titulo: 22 };
  const ajustaveis = () => ['Altura da legenda', 'Altura do título'].map(name => !!screen.queryByRole('slider', { name }));

  it('a simulação mostra tudo nas duas, e cada uma só ajusta o que é dela', async () => {
    const { pedidos } = backend(COM_TITULO);
    renderizar(<BrandTab />);
    const marca = () => screen.getByRole('img', { name: 'Marca enviada' });
    await screen.findByRole('tab', { name: 'Canal', selected: true });
    expect([ajustaveis(), marca().title]).toEqual([[false, true], 'Arraste para posicionar']);
    expect(screen.queryByRole('radiogroup', { name: 'Fonte' })).toBeNull();
    expect(screen.getByRole('textbox', { name: 'Nome do canal' })).toBeTruthy();
    expect(screen.getByText('A legenda aparece aqui só para conferir. Ela se ajusta em Legendas.')).toBeTruthy();
    await abrir('Legendas');
    expect([ajustaveis(), marca().title]).toEqual([[true, false], '']);
    expect(screen.getByText('O título do corte aparece aqui')).toBeTruthy();
    expect([screen.queryByRole('button', { name: 'Salvar marca' }), screen.queryByRole('textbox', { name: 'Nome do canal' })]).toEqual([null, null]);
    // Arrastar a logo aqui não a tira do lugar.
    const antes = marca().style.left;
    fireEvent.pointerDown(marca(), { clientX: 200, clientY: 100, pointerId: 1, isPrimary: true });
    fireEvent.pointerMove(window, { clientX: 20, clientY: 100, pointerId: 1 });
    expect([marca().style.left, pedidos.length]).toEqual([antes, 0]);
  });

  it('a última aberta é lembrada, e trocar de subaba salva o nome que estava sendo escrito', async () => {
    const { salvo } = backend(COM_TITULO);
    renderizar(<BrandTab />);
    fireEvent.change(await screen.findByRole('textbox', { name: 'Nome do canal' }), { target: { value: 'Meu Canal' } });
    await abrir('Legendas');
    await waitFor(() => expect(salvo().canal_perfil).toBe('Meu Canal'));
    cleanup();
    renderizar(<BrandTab />);
    expect(await screen.findByRole('tab', { name: 'Legendas', selected: true })).toBeTruthy();
    await abrir('Canal');
    expect(screen.getByRole('textbox', { name: 'Nome do canal' }).value).toBe('Meu Canal');
  });
});
