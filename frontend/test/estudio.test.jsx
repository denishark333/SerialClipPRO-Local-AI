// @vitest-environment jsdom
import { createRef, useState } from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { cleanup, fireEvent, screen, waitFor } from '@testing-library/react';
import { EditorEnquadramento } from '../src/components/studio/EditorEnquadramento';
import { ENQUADRAMENTO_PADRAO } from '../src/components/studio/enquadramento';
import { StudioCropper } from '../src/components/studio/StudioCropper';
import { CelularVertical } from '../src/components/studio/VideoInteiro';
import { renderizar } from './telas';

// Pipeline: Modo Estúdio. O enquadramento vem do backend, é salvo nele e precisa estar salvo antes de gerar.

const CONFIG = { modo_estudio_ativo: true, layout_estudio: 'webcam', foco_conteudo: 50,
  crop_webcam: { x: 60, y: 55, w: 35, h: 35 } };

/** Backend falso do estúdio: guarda cada POST e pode recusar salvar. */
function backend({ config = CONFIG, recusarSalvar = false, frame = { tipo: 'imagem', url: '/serial-healer.png' } } = {}) {
  const salvos = [];
  const fetch = vi.fn(async (url, opcoes = {}) => {
    const caminho = String(url).replace(/^\/api/, '').split('?')[0];
    const responder = (corpo, status = 200) => ({ ok: status < 400, status, statusText: '', json: async () => corpo });
    if (caminho === '/studio-config' && opcoes.method === 'POST') {
      if (recusarSalvar) return responder({ detail: 'A área da webcam sai do vídeo.' }, 422);
      salvos.push(JSON.parse(opcoes.body));
      return responder({ mensagem: 'Enquadramento salvo.' });
    }
    if (caminho === '/studio-config') return responder(config);
    if (caminho === '/studio/frame-base') return responder(typeof frame === 'function' ? frame() : frame);
    return responder({}, 404);
  });
  vi.stubGlobal('fetch', fetch);
  return { fetch, salvos };
}

const chave = () => screen.getByRole('checkbox');
const salvar = () => screen.getByRole('button', { name: /SALVAR POSIÇÃO DO QUADRO|Salvando/ });

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

describe('Pipeline: Modo Estúdio', () => {
  it('abre com o enquadramento salvo no backend', async () => {
    backend();
    renderizar(<StudioCropper source="" previewPronto={0} />);
    await waitFor(() => expect(chave().checked).toBe(true));
    expect(screen.getByText('Ativo: Aplicando Enquadramento')).toBeTruthy();
    expect(screen.getByRole('radio', { name: 'Webcam + Conteúdo' }).getAttribute('aria-checked')).toBe('true');
  });

  it('ligar ou desligar salva na hora', async () => {
    const { salvos } = backend();
    renderizar(<StudioCropper source="" previewPronto={0} />);
    await waitFor(() => expect(chave().checked).toBe(true));
    fireEvent.click(chave());
    await waitFor(() => expect(salvos).toHaveLength(1));
    expect(salvos[0].modo_estudio_ativo).toBe(false);
    expect(screen.getByText('Desativado: Ignorar enquadramento')).toBeTruthy();
  });

  it('se o backend recusar ao ligar, volta como estava e mostra o motivo', async () => {
    backend({ config: { ...CONFIG, modo_estudio_ativo: false }, recusarSalvar: true });
    renderizar(<StudioCropper source="" previewPronto={0} />);
    await waitFor(() => expect(salvar().disabled).toBe(false));
    fireEvent.click(chave());
    expect(await screen.findByText('A área da webcam sai do vídeo.')).toBeTruthy();
    expect(chave().checked).toBe(false);
  });

  it('trocar o tipo avisa que há algo não salvo; Salvar grava e confirma', async () => {
    const { salvos } = backend();
    const notify = vi.fn();
    renderizar(<StudioCropper source="" previewPronto={0} />, { notify });
    await waitFor(() => expect(chave().checked).toBe(true));
    fireEvent.click(screen.getByRole('radio', { name: 'Podcast' }));
    expect(screen.getByText(/Há alterações não salvas no enquadramento/)).toBeTruthy();
    fireEvent.click(salvar());
    await waitFor(() => expect(notify).toHaveBeenCalledWith('⚡ Enquadramento salvo.'));
    expect(salvos.at(-1).layout_estudio).toBe('podcast');
    expect(screen.queryByText(/Há alterações não salvas/)).toBeNull();
  });

  it('sem o estúdio, escolhe o vídeo inteiro e o fundo, e Salvar grava os dois', async () => {
    const { salvos } = backend({ config: { ...CONFIG, modo_estudio_ativo: false } });
    renderizar(<StudioCropper source="" previewPronto={0} />);
    await waitFor(() => expect(chave().checked).toBe(false));
    expect(screen.getByRole('radio', { name: 'Preencher a tela' }).getAttribute('aria-checked')).toBe('true');
    expect(screen.getByRole('radio', { name: 'Preto' }).disabled).toBe(true);
    fireEvent.click(screen.getByRole('radio', { name: 'Vídeo inteiro' }));
    expect(screen.getByRole('radio', { name: 'Preto' }).disabled).toBe(false);
    expect(screen.getByRole('radio', { name: 'Desfocado' }).getAttribute('aria-checked')).toBe('true');
    fireEvent.click(screen.getByRole('radio', { name: 'Preto' }));
    expect(screen.getByText(/Há alterações não salvas no enquadramento/)).toBeTruthy();
    fireEvent.click(salvar());
    await waitFor(() => expect(salvos).toHaveLength(1));
    expect(salvos[0]).toMatchObject({ modo_estudio_ativo: false, enquadramento_vertical: 'inteiro', fundo_inteiro: 'preto' });
  });

  it('Template é a terceira escolha: o fundo some e Salvar grava o template', async () => {
    const { salvos } = backend({ config: { ...CONFIG, modo_estudio_ativo: false } });
    renderizar(<StudioCropper source="" previewPronto={0} />);
    await waitFor(() => expect(chave().checked).toBe(false));
    fireEvent.click(screen.getByRole('radio', { name: 'Template' }));
    expect(screen.getByRole('radiogroup', { name: 'Fundo' }).getAttribute('aria-disabled')).toBe('true');
    fireEvent.click(salvar());
    await waitFor(() => expect(salvos).toHaveLength(1));
    expect(salvos[0]).toMatchObject({ modo_estudio_ativo: false, enquadramento_vertical: 'template', template_vertical: 'moldura_branca' });
  });

  it('a chave do recorte só vale no Template; ligada, mostra a lupa, o quadro no vídeo e a montagem', () => {
    // O jsdom não toca vídeo nem sabe o tamanho dele.
    vi.spyOn(HTMLMediaElement.prototype, 'play').mockResolvedValue();
    vi.spyOn(HTMLVideoElement.prototype, 'videoWidth', 'get').mockReturnValue(1920);
    vi.spyOn(HTMLVideoElement.prototype, 'videoHeight', 'get').mockReturnValue(1080);
    const mudancas = [];
    function Editor({ inicial }) {
      const [valor, setValor] = useState({ ...ENQUADRAMENTO_PADRAO, ...inicial });
      return <EditorEnquadramento value={valor} onChange={novo => { mudancas.push(novo); setValor(novo); }} isVideo mediaUrl="/v.mp4" />;
    }
    const { container } = renderizar(<Editor inicial={{ vertical: 'inteiro' }} />);
    const recorte = () => screen.getByRole('switch', { name: 'Recorte da tela' });
    expect(recorte().disabled).toBe(true);
    fireEvent.click(screen.getByRole('radio', { name: 'Template' }));
    fireEvent.loadedMetadata(container.querySelector('video[src="/v.mp4"].object-contain'));
    expect(recorte().disabled).toBe(false);
    expect(screen.queryByTestId('lupa-recorte')).toBeNull();
    expect(screen.queryByTestId('quadro-recorte')).toBeNull();
    fireEvent.click(recorte());
    expect(screen.getByTestId('lupa-recorte')).toBeTruthy();
    expect(screen.getByTestId('recorte-no-template')).toBeTruthy();
    const quadro = screen.getByTestId('quadro-recorte');
    quadro.parentElement.getBoundingClientRect = () => ({ width: 1000, height: 500 });
    const dedo = (tipo, onde, x, y, resto) => fireEvent[tipo](onde, { pointerId: 7, isPrimary: true, pointerType: 'touch', clientX: x, clientY: y, ...resto });
    dedo('pointerDown', quadro, 0, 0);
    dedo('pointerMove', window, 100, 50);
    // Um segundo dedo na tela não mexe no quadro.
    dedo('pointerMove', window, 900, 400, { pointerId: 8, isPrimary: false });
    dedo('pointerUp', window, 100, 50);
    expect(mudancas.at(-1).recorte).toEqual({ x: 12, y: 12, width: 25, height: 25 });
    expect(mudancas.at(-1).webcam).toEqual(ENQUADRAMENTO_PADRAO.webcam);
    // Depois de soltar, ou de o navegador assumir o gesto para rolar a página, o quadro não segue mais o dedo.
    const total = mudancas.length;
    dedo('pointerMove', window, 300, 300);
    dedo('pointerDown', quadro, 0, 0);
    dedo('pointerCancel', window, 0, 0);
    dedo('pointerMove', window, 300, 300);
    expect(mudancas).toHaveLength(total);
  });

  it('um vídeo só toca no editor: as prévias desenham os quadros dele, na área de cada uma, mesmo pausado', () => {
    vi.spyOn(HTMLMediaElement.prototype, 'play').mockResolvedValue();
    vi.spyOn(HTMLVideoElement.prototype, 'videoWidth', 'get').mockReturnValue(1920);
    vi.spyOn(HTMLVideoElement.prototype, 'videoHeight', 'get').mockReturnValue(1080);
    vi.spyOn(HTMLMediaElement.prototype, 'readyState', 'get').mockReturnValue(4);
    const desenhos = [];
    vi.spyOn(HTMLCanvasElement.prototype, 'getContext').mockReturnValue({ drawImage: (video, ...area) => desenhos.push([video, area.slice(0, 4)]) });
    function Editor({ inicial }) {
      const [valor, setValor] = useState({ ...ENQUADRAMENTO_PADRAO, ...inicial });
      return <EditorEnquadramento value={valor} onChange={setValor} isVideo mediaUrl="/v.mp4" />;
    }
    const abrir = inicial => {
      desenhos.length = 0;
      const { container } = renderizar(<Editor inicial={inicial} />);
      const videos = container.querySelectorAll('video');
      expect(videos).toHaveLength(1);
      fireEvent.loadedMetadata(videos[0]);
      expect(container.querySelectorAll('video')).toHaveLength(1);
      expect(desenhos.every(([video]) => video === videos[0])).toBe(true);
      const areas = desenhos.map(([, area]) => area);
      cleanup();
      return areas;
    };
    const tudo = [0, 0, 1920, 1080];
    expect(abrir({ vertical: 'preencher' })).toEqual([tudo]);
    expect(abrir({ vertical: 'inteiro', fundo: 'desfocado' })).toEqual([tudo, tudo]);
    expect(abrir({ vertical: 'inteiro', fundo: 'preto' })).toEqual([tudo]);
    expect(abrir({ ativo: true, webcam: { x: 50, y: 50, width: 25, height: 25 } })).toContainEqual([960, 540, 480, 270]);
    expect(abrir({ ativo: true, layout: 'podcast' }).length).toBeGreaterThanOrEqual(3);
  });

  it('o celular fica nos três modos; as setas, apagadas fora do template, passam entre os templates', () => {
    function Celular() {
      const [valor, setValor] = useState({ vertical: 'preencher', template: 'moldura_branca' });
      return <CelularVertical {...valor} mostrarMidia={false} aspecto={16 / 9} atualizar={parcial => setValor(atual => ({ ...atual, ...parcial }))} />;
    }
    renderizar(<Celular />);
    const nome = () => screen.getByTestId('nome-vertical').textContent;
    const proximo = () => screen.getByRole('button', { name: 'Próximo template' });
    expect(nome()).toBe('Preencher a tela');
    expect(proximo().disabled).toBe(true);
    expect(screen.queryByTestId('montagem-template')).toBeNull();
    cleanup();
    function Template() {
      const [valor, setValor] = useState({ vertical: 'template', template: 'moldura_branca' });
      return <CelularVertical {...valor} mostrarMidia={false} aspecto={16 / 9} atualizar={parcial => setValor(atual => ({ ...atual, ...parcial }))} />;
    }
    renderizar(<Template />);
    expect(nome()).toBe('Moldura branca');
    expect(screen.getByTestId('montagem-template').style.background).toBe('rgb(255, 255, 255)');
    fireEvent.click(proximo());
    expect(nome()).toBe('Moldura preta');
    expect(screen.getByTestId('montagem-template').style.background).toBe('rgb(0, 0, 0)');
    fireEvent.click(proximo());
    expect(nome()).toBe('Fundo desfocado');
    fireEvent.click(proximo());
    expect(nome()).toBe('Moldura branca');
    fireEvent.click(screen.getByRole('button', { name: 'Template anterior' }));
    expect(nome()).toBe('Fundo desfocado');
  });

  it('no Compacto (horizontal), a mesma escolha aparece ao lado do vídeo', async () => {
    backend({ config: { ...CONFIG, modo_estudio_ativo: false, enquadramento_vertical: 'inteiro', fundo_inteiro: 'preto' } });
    renderizar(<StudioCropper source="" previewPronto={0} horizontal />);
    await waitFor(() => expect(screen.getByRole('radio', { name: 'Vídeo inteiro' }).getAttribute('aria-checked')).toBe('true'));
    expect(screen.getByRole('radio', { name: 'Preto' }).getAttribute('aria-checked')).toBe('true');
    // O atalho para a seção Templates do Como Usar.
    expect(screen.getByRole('button', { name: /Como Funciona/ })).toBeTruthy();
  });

  it('com o estúdio ligado, a escolha do vídeo inteiro não aparece', async () => {
    backend();
    renderizar(<StudioCropper source="" previewPronto={0} />);
    await waitFor(() => expect(chave().checked).toBe(true));
    expect(screen.queryByRole('radio', { name: 'Vídeo inteiro' })).toBeNull();
  });

  it('se Salvar falhar, avisa com o motivo do backend', async () => {
    backend({ recusarSalvar: true });
    const notify = vi.fn();
    renderizar(<StudioCropper source="" previewPronto={0} />, { notify });
    await waitFor(() => expect(salvar().disabled).toBe(false));
    fireEvent.click(salvar());
    await waitFor(() => expect(notify).toHaveBeenCalledWith('O enquadramento não foi salvo.\n\nA área da webcam sai do vídeo.'));
  });

  it('Iniciar geração salva antes o que ficou pendente', async () => {
    const { salvos } = backend();
    const preparar = createRef();
    renderizar(<StudioCropper source="" previewPronto={0} prepararRef={preparar} />);
    await waitFor(() => expect(preparar.current).toBeTypeOf('function'));
    fireEvent.click(screen.getByRole('radio', { name: 'React' }));
    expect(await preparar.current()).toBe(true);
    expect(salvos.at(-1).layout_estudio).toBe('react');
  });

  it('se não conseguir salvar o pendente, a geração não começa', async () => {
    backend({ recusarSalvar: true });
    const preparar = createRef();
    const notify = vi.fn();
    renderizar(<StudioCropper source="" previewPronto={0} prepararRef={preparar} />, { notify });
    await waitFor(() => expect(preparar.current).toBeTypeOf('function'));
    fireEvent.click(screen.getByRole('radio', { name: 'React' }));
    expect(await preparar.current()).toBe(false);
    expect(notify).toHaveBeenCalledTimes(1);
  });

  it('sem nada pendente, a geração começa sem salvar de novo', async () => {
    const { salvos } = backend();
    const preparar = createRef();
    renderizar(<StudioCropper source="" previewPronto={0} prepararRef={preparar} />);
    await waitFor(() => expect(preparar.current).toBeTypeOf('function'));
    expect(await preparar.current()).toBe(true);
    expect(salvos).toHaveLength(0);
  });

  it('quando o preview não pode ser gerado, diz por quê e oferece tentar de novo', async () => {
    backend({ frame: { tipo: 'erro', mensagem: 'Link privado.' } });
    renderizar(<StudioCropper source="https://www.twitch.tv/videos/1" previewPronto={1} />);
    expect(await screen.findByText('Não foi possível gerar o preview. Link privado.')).toBeTruthy();
    expect(screen.getAllByRole('status')[0].textContent).toBe('Preview indisponível');
    expect(screen.getByRole('button', { name: 'Atualizar preview' })).toBeTruthy();
  });

  it('se o pedido do preview já falhou, mostra a frase sem esperar', async () => {
    const { fetch } = backend();
    renderizar(<StudioCropper source="https://www.twitch.tv/videos/1" previewPronto={0} erroPreview="O app não respondeu." />);
    expect(await screen.findByText('Não foi possível gerar o preview. O app não respondeu.')).toBeTruthy();
    expect(fetch.mock.calls.some(([url]) => String(url).includes('frame-base'))).toBe(false);
  });
});
