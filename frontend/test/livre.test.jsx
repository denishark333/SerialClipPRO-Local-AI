// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { act, cleanup, fireEvent, renderHook, screen, waitFor } from '@testing-library/react';
import { LivreTab } from '../src/components/tabs/LivreTab';
import { SeparacaoPorVideo } from '../src/components/pipeline/SeparacaoPorVideo';
import { mover, tempoCurto, useLivre } from '../src/livre';
import { fetchFalso, renderizar, simularNavegador } from './telas';

// Modo Livre: subir os takes, pôr na ordem, montar e ver o vídeo pronto.

const TAKES = [{ id: 'a', nome: 'IMG_1.MOV', duracao: 9.4 }, { id: 'b', nome: 'IMG_2.MOV', duracao: 61 }, { id: 'c', nome: 'IMG_3.MOV', duracao: 5 }];
const PARADO = { situacao: 'parado', takes: [], andamento: null, pronto: null, erro: '', maximo: 30 };
const botao = nome => screen.getByRole('button', { name: nome });

function abrir({ estado = {}, envios = [], tela = {}, ...opcoes } = {}) {
  const livre = { estado: { ...PARADO, ...estado }, envios, enviar: vi.fn(), tirarEnvio: vi.fn(), ordenar: vi.fn(async () => {}), pedir: vi.fn(async () => {}),
    amostra: vi.fn(async (numero, { forma }) => forma), enviarFoto: vi.fn(async () => 'foto_1.jpg') };
  const setIdioma = vi.fn();
  renderizar(<LivreTab livre={livre} idioma="pt" setIdioma={setIdioma} {...tela} />, opcoes);
  return { ...livre, setIdioma };
}

beforeEach(() => {
  window.localStorage.clear();
  simularNavegador();
  vi.stubGlobal('fetch', fetchFalso({ '/transcricao/estado': {} }));
});
afterEach(() => { cleanup(); vi.restoreAllMocks(); vi.unstubAllGlobals(); });

describe('Contas do Modo Livre', () => {
  it('move um take sem perder nenhum', () => {
    expect(mover(['a', 'b', 'c'], 2, 0)).toEqual(['c', 'a', 'b']);
    expect(mover(['a', 'b', 'c'], 0, 9)).toEqual(['b', 'c', 'a']);
  });
  it('escreve tempos curtos', () => expect([.4, 21.4, 60, 75].map(tempoCurto)).toEqual(['0 s', '21 s', '1 min', '1 min 15 s']));
});

describe('Aba Modo Livre', () => {
  it('sem takes, explica como a fala vira o vídeo e não deixa montar', () => {
    const { enviar } = abrir();
    expect(botao('Montar meu vídeo').disabled).toBe(true);
    expect(screen.getByRole('region', { name: 'Você fala, o app monta' }).textContent).toContain('na hora exata da palavra');
    expect(screen.getByText('Teste falar “siga o canal” e veja o que acontece.')).toBeTruthy();
    expect(screen.getAllByRole('listitem').map(item => item.querySelector('b').textContent)).toEqual(['Grave falando', 'Suba os takes', 'Assista e descubra']);
    const arquivos = [new File(['x'], 'a.mov'), new File(['y'], 'b.mov')];
    const zona = screen.getByText('Escolher vídeos ou arrastar aqui').closest('label');
    fireEvent.change(zona.querySelector('input'), { target: { files: arquivos } });
    fireEvent.drop(zona, { dataTransfer: { files: arquivos } });
    expect(enviar.mock.calls.map(([lista]) => [...lista].map(f => f.name))).toEqual([['a.mov', 'b.mov'], ['a.mov', 'b.mov']]);
  });

  it('mostra os takes na ordem do vídeo; as setas e a alça trocam', async () => {
    const { ordenar, pedir } = abrir({ estado: { takes: TAKES } });
    expect(screen.getAllByTestId('take').map(item => item.textContent)).toEqual(['Take 10:09 · pronto×', 'Take 21:01 · pronto×', 'Take 30:05 · pronto×']);
    expect(screen.getByText('3 takes · 1 min 15 s')).toBeTruthy();
    const alcas = screen.getAllByRole('button', { name: /^Mover Take/ });
    fireEvent.keyDown(alcas[0], { key: 'ArrowDown' });
    fireEvent.keyDown(alcas[0], { key: 'ArrowUp' });   // já é o primeiro
    expect(ordenar.mock.calls.map(([lista]) => lista.map(({ id }) => id).join(''))).toEqual(['bac']);
    // As linhas ficam a 88 px uma da outra: arrastar 170 px para cima leva o terceiro ao começo.
    screen.getAllByTestId('take').forEach((linha, i) => { linha.getBoundingClientRect = () => ({ top: i * 88 }); });
    fireEvent.pointerDown(alcas[2], { clientY: 200, pointerId: 1 });
    fireEvent.pointerMove(alcas[2], { clientY: 30 });
    fireEvent.pointerUp(alcas[2]);
    expect(ordenar.mock.calls.at(-1)[0].map(({ id }) => id)).toEqual(['c', 'a', 'b']);
    fireEvent.click(botao('Tirar Take 2'));
    await waitFor(() => expect(pedir).toHaveBeenCalledWith('/takes/b', 'DELETE'));
    fireEvent.click(botao('Tirar todos'));
    await waitFor(() => expect(pedir).toHaveBeenCalledWith('/takes', 'DELETE'));
  });

  it('mostra o envio andando e o motivo do que não entrou; só monta quando todos chegaram', () => {
    const envios = [{ chave: '1', nome: 'IMG_4.MOV', pct: 64, erro: '' }, { chave: '2', nome: 'foto.jpg', pct: 0, erro: 'Este arquivo não é um vídeo.' }];
    const { tirarEnvio } = abrir({ estado: { takes: TAKES }, envios });
    expect(screen.getByText('Enviando · 64%')).toBeTruthy();
    expect(screen.getByRole('alert').textContent).toBe('Este arquivo não é um vídeo.');
    expect(botao('Montar meu vídeo').disabled).toBe(true);
    fireEvent.click(botao('Tirar foto.jpg'));
    expect(tirarEnvio).toHaveBeenCalledWith('2');
  });

  it('monta no idioma escolhido e espera quando o app está ocupado', async () => {
    const { pedir, setIdioma } = abrir({ estado: { takes: TAKES, erro: 'Tire um take e monte de novo.' } });
    expect(screen.getByRole('alert').textContent).toBe('Tire um take e monte de novo.');
    fireEvent.change(screen.getByLabelText('Idioma da fala'), { target: { value: 'en' } });
    expect(setIdioma).toHaveBeenCalledWith('en');
    fireEvent.click(botao('Montar meu vídeo'));
    await waitFor(() => expect(pedir).toHaveBeenCalledWith('/montar', 'POST', { idioma: 'pt' }));
    cleanup();
    abrir({ estado: { takes: TAKES }, tela: { ocupado: true } });
    expect(botao('Montar meu vídeo').disabled).toBe(true);
    expect(screen.getByText(/está trabalhando em outro vídeo/)).toBeTruthy();
  });

  it('montando, marca os passos e trava a lista; dá para cancelar', async () => {
    const andamento = { passo: 'juntar', parte: .5, silencio: 8.2, takes: 3, pct: 30, cancelando: false };
    const { pedir } = abrir({ estado: { situacao: 'montando', takes: TAKES, andamento }, tela: { ocupado: true } });
    const passos = [...document.querySelectorAll('[data-situacao]')].map(item => [item.dataset.situacao, item.textContent]);
    expect(passos).toEqual([['feito', '✓Silêncios tirados8 s a menos'], ['agora', '•Juntar os takes na ordem'], ['depois', '•Fazer a legenda'], ['depois', '•Procurar cenas na fala'],
      ['depois', '•Colocar as cenas'], ['depois', '•Salvar o vídeo pronto']]);
    expect(screen.getByRole('progressbar').getAttribute('aria-valuenow')).toBe('30');
    expect([botao('Tirar Take 1').disabled, document.querySelector('input[type=file]').disabled]).toEqual([true, true]);
    fireEvent.click(botao('Cancelar'));
    await waitFor(() => expect(pedir).toHaveBeenCalledWith('/cancelar'));
  });

  it('colocando as cenas, diz em qual está; sem nenhuma, o passo sai da lista', () => {
    const passos = () => [...document.querySelectorAll('[data-situacao]')].slice(3).map(item => [item.dataset.situacao, item.textContent]);
    const montando = andamento => ({ estado: { situacao: 'montando', takes: TAKES, andamento: { silencio: 8.2, takes: 3, pct: 60, cancelando: false, ...andamento } } });
    abrir(montando({ passo: 'cenas', cenas: 3, colocadas: 1 }));
    expect(passos()).toEqual([['feito', '✓Cenas encontradas na fala3 cenas'], ['agora', '•Colocar as cenas2 de 3'], ['depois', '•Salvar o vídeo pronto']]);
    cleanup();
    abrir(montando({ passo: 'salvar', cenas: 0, colocadas: 0 }));
    expect(passos()).toEqual([['feito', '✓Cenas encontradas na falanenhuma'], ['agora', '•Salvar o vídeo pronto']]);
  });

  it('pronto, a lista de cenas leva o vídeo até cada uma', () => {
    const cenas = [{ tipo: 'like', inicio: .4, fim: 3.2, falou: 2.1, frase: 'deixa o like no vídeo' }, { tipo: 'medida', inicio: 65.6, fim: 69, falou: 67, frase: 'tem 2 metros' }];
    const pronto = { corte: 'corte_1.mp4', duracao: 75, silencio: 0, takes: 1 };
    abrir({ estado: { situacao: 'pronto', takes: TAKES, pronto: { ...pronto, cenas } } });
    expect(screen.getByText(/2 cenas/)).toBeTruthy();
    expect(screen.getAllByTestId('cena').map(item => item.textContent)).toEqual(['Like e inscrição0:00“deixa o like no vídeo”', 'Medida1:05“tem 2 metros”']);
    expect(document.querySelectorAll('[data-testid=cena] img')[1].getAttribute('src')).toBe('/api/livre/cenas/1/miniatura?corte_1.mp4-0');
    const video = document.querySelector('video');
    const tocar = vi.spyOn(video, 'play').mockResolvedValue();
    fireEvent.click(screen.getAllByTestId('cena')[1]);
    expect([video.currentTime, tocar.mock.calls.length]).toEqual([65.6, 1]);
    fireEvent.timeUpdate(video);
    expect(screen.getAllByTestId('cena').map(item => item.getAttribute('aria-current'))).toEqual([null, 'true']);
    for (const [mais, texto] of [[{ cenas: [] }, /^Nenhuma desta vez/], [{ cenas: [], cenas_falharam: true }, /^Não deu para colocar as cenas/]]) {
      cleanup();
      abrir({ estado: { situacao: 'pronto', takes: TAKES, pronto: { ...pronto, ...mais } } });
      expect(screen.getByText(texto)).toBeTruthy();
    }
    cleanup();   // montado antes de o app ter cenas
    abrir({ estado: { situacao: 'pronto', takes: TAKES, pronto } });
    expect(screen.queryByText('Cenas que o app colocou')).toBeNull();
  });

  it('pronto, mostra o vídeo, salva e abre na Revisão e na Edição', () => {
    const abertos = [];
    const ouvir = ({ detail }) => abertos.push(detail);
    window.addEventListener('clippro:abrir-corte', ouvir);
    abrir({ estado: { situacao: 'pronto', takes: TAKES, pronto: { corte: 'corte_1.mp4', duracao: 34, silencio: 13.7, takes: 3 } } });
    expect(document.querySelector('video').getAttribute('src')).toContain('/videos/corte_1.mp4');
    expect(screen.getByText(/14 s de silêncio a menos/)).toBeTruthy();
    expect(screen.getByRole('link', { name: 'Salvar no PC' }).getAttribute('href')).toBe('/videos/corte_1.mp4');
    fireEvent.click(botao('Corrigir a legenda'));
    fireEvent.click(botao('Abrir na Edição'));
    expect(abertos).toEqual([{ pagina: 'revisao', nome: 'corte_1.mp4' }, { pagina: 'edicao', nome: 'corte_1.mp4' }]);
    expect(botao('Montar de novo').disabled).toBe(false);
    window.removeEventListener('clippro:abrir-corte', ouvir);
  });

  describe('trocar e tirar uma cena', () => {
    const LIKE = { tipo: 'like', inicio: .4, fim: 3.2, falou: 2.1, frase: 'deixa o like', forma: 'video', formas: ['video', 'objetos', 'foto'], volta: null, campos: [], foto: null };
    const VALOR = { tipo: 'valor', inicio: 8, fim: 11, falou: 9.5, frase: 'paguei 15 reais', forma: 'numero', formas: ['numero', 'foto'], volta: null, foto: null,
      campos: [{ id: 'numero0', tipo: 'numero', antes: 'R$', texto: '15', depois: '' }] };
    const com = (cenas, mais = {}) => ({ estado: { situacao: 'pronto', takes: TAKES,
      pronto: { corte: 'corte_1.mp4', duracao: 20, silencio: 0, takes: 1, versao: 2, trocavel: true, erro: '', mudando: null, cenas, ...mais } } });
    const opcoes = () => screen.getAllByRole('radio').map(item => [item.textContent, item.getAttribute('aria-checked')]);
    beforeEach(() => {
      URL.createObjectURL = vi.fn(forma => `blob:${forma}`);
      URL.revokeObjectURL = vi.fn();
    });
    afterEach(() => { delete URL.createObjectURL; delete URL.revokeObjectURL; });

    it('tira com um clique, e a cena tirada pode voltar', async () => {
      const { pedir } = abrir(com([LIKE, { ...VALOR, forma: 'nenhuma', volta: 'numero' }]));
      expect(document.querySelector('video').getAttribute('src')).toContain('/videos/corte_1.mp4?v=2');
      expect(screen.getByText(/1 cena(?!s)/)).toBeTruthy();   // a tirada não conta
      expect(screen.getByText('sem cena')).toBeTruthy();
      expect(screen.queryByRole('button', { name: 'Trocar a cena Número' })).toBeNull();
      fireEvent.click(botao('Tirar a cena Like e inscrição'));
      fireEvent.click(botao('Pôr de volta a cena Número'));
      await waitFor(() => expect(pedir.mock.calls).toEqual([['/cenas/0', 'POST', { forma: 'nenhuma' }], ['/cenas/1', 'POST', { forma: 'numero' }]]));
    });

    it('mostra cada opção no vídeo da pessoa e usa a escolhida', async () => {
      const { amostra, pedir } = abrir(com([LIKE, VALOR]));
      fireEvent.click(botao('Trocar a cena Like e inscrição'));
      expect(opcoes()).toEqual([['Cartão do vídeo', 'true'], ['Objetos em volta', 'false'], ['Uma foto minha', 'false'], ['Sem cena aqui', 'false']]);
      await waitFor(() => expect([...document.querySelectorAll('[role=radio] img')].map(img => img.getAttribute('src'))).toEqual(['blob:video', 'blob:objetos', 'blob:nenhuma']));
      expect(amostra.mock.calls.every(([numero]) => numero === 0)).toBe(true);
      expect(screen.queryByRole('group')).toBeNull();   // nada escrito nesta cena
      fireEvent.click(screen.getByRole('radio', { name: 'Objetos em volta' }));
      fireEvent.click(botao('Usar esta'));
      await waitFor(() => expect(pedir).toHaveBeenCalledWith('/cenas/0', 'POST', { forma: 'objetos', textos: {} }));
      await waitFor(() => expect(screen.queryByRole('radiogroup')).toBeNull());
      expect(document.querySelector('video').getAttribute('src')).toContain('#t=2.50');   // o vídeo novo abre com a cena já na tela
    });

    it('mostra todos os modelos de like, com o nome de cada um', async () => {
      const formas = ['video', 'coluna', 'avisos', 'barra', 'botao', 'reacoes', 'objetos', 'foto'];
      const { amostra, pedir } = abrir(com([{ ...LIKE, forma: 'barra', formas }]));
      fireEvent.click(botao('Trocar a cena Like e inscrição'));
      expect(opcoes()).toEqual(['Cartão do vídeo', 'Coluna', 'Avisos', 'Barra', 'Botão', 'Reações', 'Objetos em volta', 'Uma foto minha', 'Sem cena aqui']
        .map(nome => [nome, String(nome === 'Barra')]));
      await waitFor(() => expect(amostra).toHaveBeenCalledTimes(8));   // menos a foto, que ainda não foi escolhida
      fireEvent.click(screen.getByRole('radio', { name: 'Avisos' }));
      fireEvent.click(botao('Usar esta'));
      await waitFor(() => expect(pedir).toHaveBeenCalledWith('/cenas/0', 'POST', { forma: 'avisos', textos: {} }));
    });

    it('corrige o número ouvido errado, com a amostra nova, e diz por que um não serve', async () => {
      const { amostra, pedir } = abrir(com([LIKE, VALOR]));
      fireEvent.click(botao('Trocar a cena Número'));
      await waitFor(() => expect(amostra).toHaveBeenCalledTimes(2));
      fireEvent.change(screen.getByLabelText('Número'), { target: { value: '50' } });
      await waitFor(() => expect(amostra).toHaveBeenLastCalledWith(1, { forma: 'numero', textos: { numero0: '50' } }));
      pedir.mockRejectedValueOnce(new Error('Escreva só o número.'));
      fireEvent.click(botao('Usar esta'));
      expect((await screen.findByRole('alert')).textContent).toBe('Escreva só o número.');
      fireEvent.click(botao('Usar esta'));
      await waitFor(() => expect(screen.queryByRole('radiogroup')).toBeNull());
      expect(pedir).toHaveBeenLastCalledWith('/cenas/1', 'POST', { forma: 'numero', textos: { numero0: '50' } });
    });

    it('nas cenas do assunto, cada campo tem o nome e o tamanho dele', async () => {
      const cena = (tipo, forma, campos) => ({ ...LIKE, tipo, forma, formas: [forma, 'foto'], campos: campos.map(([id, texto, maximo]) => ({ id, tipo: 'texto', antes: '', texto, depois: '', maximo })) });
      const { pedir } = abrir(com([
        cena('apresentacao', 'placa', [['nome', 'Denis', 24], ['canal', '', 24]]), cena('lista', 'itens', [['item0', 'Luz', 44], ['item1', 'Celular', 44]]),
        cena('comparacao', 'divisao', [['item0', 'ANTES', 20], ['item1', 'DEPOIS', 20]]), cena('veredito', 'carimbo', [['texto', 'MITO', 20]]),
        cena('redes', 'faixas', [['apelido', 'Serial Healer', 40], ['twitch', 'serialhealer_', 40], ['tiktok', 'serialhealer', 40]])]));
      for (const [titulo, nomes] of [['Suas redes', ['Nome em destaque', 'Twitch', 'TikTok']], ['Apresentação', ['Nome', 'Nome do canal']], ['Lista', ['Item 1', 'Item 2']], ['Comparação', ['Lado 1', 'Lado 2']], ['Certo e errado', ['O que o carimbo diz']]]) {
        fireEvent.click(botao(`Trocar a cena ${titulo}`));
        expect(screen.getAllByRole('textbox').map(campo => campo.labels[0].textContent)).toEqual(nomes);
        if (titulo === 'Lista') expect(screen.getByLabelText('Item 1').maxLength).toBe(44);
        if (titulo === 'Certo e errado') break;
        fireEvent.click(botao('Fechar'));
        await waitFor(() => expect(screen.queryByRole('radiogroup')).toBeNull());
      }
      fireEvent.change(screen.getByLabelText('O que o carimbo diz'), { target: { value: 'LENDA' } });
      fireEvent.click(botao('Usar esta'));
      await waitFor(() => expect(pedir).toHaveBeenCalledWith('/cenas/3', 'POST', { forma: 'carimbo', textos: { texto: 'LENDA' } }));
    });

    it('põe uma foto da pessoa no lugar da cena', async () => {
      const { amostra, enviarFoto, pedir } = abrir(com([LIKE]));
      fireEvent.click(botao('Trocar a cena Like e inscrição'));
      const arquivo = new File(['x'], 'eu.jpg', { type: 'image/jpeg' });
      fireEvent.change(document.querySelector('dialog input[type=file]'), { target: { files: [arquivo] } });
      await waitFor(() => expect(amostra).toHaveBeenLastCalledWith(0, { forma: 'foto', textos: {}, foto: 'foto_1.jpg' }));
      expect(enviarFoto).toHaveBeenCalledWith(arquivo);
      expect(opcoes()[2]).toEqual(['Uma foto minha', 'true']);
      fireEvent.click(botao('Usar esta'));
      await waitFor(() => expect(pedir).toHaveBeenCalledWith('/cenas/0', 'POST', { forma: 'foto', textos: {}, foto: 'foto_1.jpg' }));
    });

    it('refazendo, avisa que o vídeo ainda é o de antes e só deixa mexer nas cenas', () => {
      abrir(com([LIKE, VALOR], { mudando: { cena: 1, salvando: false, pct: 42 } }));
      expect(screen.getByRole('progressbar').getAttribute('aria-valuenow')).toBe('42');
      expect(screen.getByText('Refazendo: este ainda é o vídeo de antes')).toBeTruthy();
      expect(['Salvar no PC', 'Corrigir a legenda', 'Abrir na Edição', 'Montar de novo', 'Tirar a cena Número'].map(nome => botao(nome).disabled)).toEqual([true, true, true, true, false]);
      cleanup();
      abrir(com([LIKE], { erro: 'Não foi possível refazer o vídeo.' }));
      expect(screen.getByRole('alert').textContent).toBe('Não foi possível refazer o vídeo.');
    });

    it('uma cena cortada na Edição não oferece troca; um vídeo sem a base, nenhuma', () => {
      abrir(com([{ ...LIKE, fora: true }]));
      expect(screen.getByText('cortada na Edição')).toBeTruthy();
      expect([screen.getByTestId('cena').disabled, screen.queryByRole('button', { name: /^Tirar a cena/ })]).toEqual([true, null]);
      cleanup();
      abrir(com([LIKE], { trocavel: false }));
      expect(screen.queryByRole('button', { name: /^(Trocar|Tirar) a cena/ })).toBeNull();
    });
  });

  it('na Galeria, os vídeos daqui ficam juntos com o nome da aba', () => {
    const escolher = vi.fn();
    renderizar(<SeparacaoPorVideo escolhido={null} escolher={escolher} grupos={[{ origem: 'modo-livre', videos: ['1', '2'] }, { origem: 'C:\\a.mp4', videos: ['3'] }]} />);
    fireEvent.click(botao(/Modo Livre\s*2/));
    expect(escolher).toHaveBeenCalledWith('modo-livre');
  });
});

describe('Envio dos takes', () => {
  // Um XMLHttpRequest que só responde quando o teste manda.
  function falsoXhr() {
    const pedidos = [];
    vi.stubGlobal('XMLHttpRequest', class {
      upload = {};
      open(metodo, url) { this.url = url; pedidos.push(this); }
      setRequestHeader() {}
      send(corpo) { this.corpo = corpo; }
      abort() { this.onabort(); }
      responder(status, dados) { Object.assign(this, { status, responseText: JSON.stringify(dados) }); this.onload(); }
    });
    return pedidos;
  }

  it('manda um de cada vez, na ordem, e uma recusa não para os outros', async () => {
    const pedidos = falsoXhr();
    vi.stubGlobal('fetch', fetchFalso({ '/livre/cabe': { recebido: false } }));
    const { result } = renderHook(() => useLivre(false));
    await act(async () => { result.current.enviar([new File(['1'], 'a b.mov'), new File(['2'], 'b.mov'), new File(['3'], 'c.mov'), new File(['4'], 'd.mov')]); });
    expect(fetch.mock.calls.map(([url]) => String(url).split('&')[0])).toEqual(['/api/livre/cabe?nome=a%20b.mov']);   // pergunta antes de mandar
    expect(pedidos.map(({ url }) => url)).toEqual([expect.stringMatching(/^\/api\/livre\/takes\?nome=a%20b\.mov&envio=[0-9a-f]{32}$/)]);
    act(() => pedidos[0].upload.onprogress({ loaded: 64, total: 100 }));
    expect(result.current.envios.map(({ pct }) => pct)).toEqual([64, 0, 0, 0]);
    await act(async () => pedidos[0].responder(200, { ...PARADO, takes: TAKES.slice(0, 1) }));
    expect(result.current.estado.takes).toHaveLength(1);
    await act(async () => pedidos[1].responder(422, { detail: 'Não é um vídeo.' }));
    expect(pedidos).toHaveLength(3);
    act(() => result.current.tirarEnvio(result.current.envios.at(-1).chave));   // o d.mov, ainda na espera
    await act(async () => { result.current.tirarEnvio(result.current.envios.at(-1).chave); });   // o c.mov, no meio do envio
    expect(result.current.envios.map(({ nome, erro }) => [nome, erro])).toEqual([['b.mov', 'Não é um vídeo.']]);
    expect(pedidos).toHaveLength(3);
  });
});
