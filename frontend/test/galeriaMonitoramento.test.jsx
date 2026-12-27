// @vitest-environment jsdom
import { useState } from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { act, cleanup, fireEvent, screen, waitFor, within } from '@testing-library/react';
import { GaleriaCortes } from '../src/components/pipeline/GaleriaCortes';
import { nomeCurto, separarPorVideo } from '../src/galeria';
import { lugarDaPrevia } from '../src/lugarDaPrevia';
import { PainelMonitoramento } from '../src/components/pipeline/PainelMonitoramento';
import { ComProvedores, fetchFalso, renderizar } from './telas';

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  delete window.pywebview;
});

// ---------------------------------------------------------------- Monitoramento

const STATUS = { status: '', etapa: 0, progresso_pct: 0, tempo_decorrido: '', tempo_total: '' };

describe('Pipeline: monitoramento', () => {
  it('parado, diz que está pronto; ao terminar, que concluiu', () => {
    const { rerender } = renderizar(<PainelMonitoramento statusInfo={STATUS} carregando={false} />);
    expect(screen.getAllByRole('status')[0].textContent).toBe('Pronto para iniciar');
    rerender(<ComProvedores>
      <PainelMonitoramento statusInfo={{ ...STATUS, progresso_pct: 100, tempo_total: '12:34' }} carregando={false} />
    </ComProvedores>);
    expect(screen.getAllByRole('status')[0].textContent).toBe('Processamento concluído');
    expect(screen.getByText('100%')).toBeTruthy();
    expect(screen.getByText('12:34')).toBeTruthy();
  });

  it('durante a execução, mostra a etapa atual e o tempo', () => {
    renderizar(<PainelMonitoramento carregando
      statusInfo={{ ...STATUS, status: 'Transcrevendo o áudio...', progresso_pct: 42, tempo_decorrido: '03:10' }} />);
    expect(screen.getAllByRole('status')[0].textContent).toBe('Transcrevendo o áudio...');
    expect(screen.getByText('42%')).toBeTruthy();
    expect(screen.getByText('03:10')).toBeTruthy();
  });

  it('um erro aparece em vermelho, com a frase inteira nos detalhes', () => {
    const erro = 'O YouTube bloqueou temporariamente esta rede.';
    renderizar(<PainelMonitoramento carregando={false} statusInfo={{ ...STATUS, etapa: -1, status: erro }} />);
    const status = screen.getAllByRole('status')[0];
    expect(status.textContent).toBe(erro);
    expect(status.className).toContain('text-rose-300');
    expect(screen.getAllByText(erro)).toHaveLength(2);
  });

  it('cancelado não é erro: não fica vermelho', () => {
    renderizar(<PainelMonitoramento carregando={false} statusInfo={{ ...STATUS, etapa: -1, cancelado: true, status: 'Cancelado.' }} />);
    expect(screen.getAllByRole('status')[0].className).not.toContain('text-rose-300');
  });

  it('terminou com um corte a menos: avisa em amarelo e diz o motivo nos detalhes', () => {
    const frase = '2 de 3 cortes prontos. O de 25:00 do vídeo falhou. (12:34)';
    const info = { ...STATUS, etapa: 3, progresso_pct: 100, status: frase,
      cortes_com_falha: [{ inicio: 1500, momento: '25:00', erro: 'A conexão caiu.' }] };
    const { rerender } = renderizar(<PainelMonitoramento carregando={false} statusInfo={info} />);
    const status = screen.getAllByRole('status')[0];
    expect(status.textContent).toBe(frase);
    expect(status.className).toContain('text-amber-300');
    expect(within(screen.getByRole('list', { name: 'Cortes que não saíram' })).getByText(/A conexão caiu/)).toBeTruthy();
    // Ainda gerando os outros: a etapa atual continua à vista.
    rerender(<ComProvedores>
      <PainelMonitoramento carregando statusInfo={{ ...info, progresso_pct: 80, status: 'Renderizando corte 3 de 3...' }} />
    </ComProvedores>);
    expect(screen.getAllByRole('status')[0].textContent).toBe('Renderizando corte 3 de 3...');
    expect(screen.queryByRole('list', { name: 'Cortes que não saíram' })).toBeNull();
  });

  it('resume a curadoria: blocos avaliados, aviso e link do relatório', () => {
    renderizar(<PainelMonitoramento carregando={false} statusInfo={{
      ...STATUS, progresso_pct: 100, relatorio_curadoria: 'relatorios/curadoria_123.json',
      resumo_curadoria: { mensagem: 'Alguns blocos falharam.', situacao: 'parcial', analisadas: 25, janelas: 27,
        falhas_tentadas: 2, suspensas: 0 },
    }} />);
    expect(screen.getByText('Blocos avaliados: 25/27. Falhas: 2. Suspensos: 0.')).toBeTruthy();
    expect(screen.getByText('Alguns blocos falharam.').className).toContain('text-amber-400');
    expect(screen.getByRole('link', { name: 'Baixar relatório de curadoria' }).getAttribute('href'))
      .toBe('/api/relatorios-curadoria/curadoria_123.json');
  });
});

// ---------------------------------------------------------------- Galeria

const CORTES = [
  '/cortes/corte_20261207_101500_ab12_1.mp4',
  '/cortes/corte_20261207_101500_ab12_2.mp4',
  '/cortes/corte_20261207_101500_ab12_3.mp4',
  '/cortes/corte_20261207_101500_ab12_4.mp4',
];
const DETALHES = {
  [CORTES[0]]: { avaliacao: 'revisar', interesse: 4, clareza: 5, desfecho: 5, motivo: 'Começo lento.' },
  [CORTES[1]]: { avaliacao: 'recomendado', interesse: 9, clareza: 9, desfecho: 8, motivo: 'Jogada decisiva.', fala_chave: 'Olha isso!' },
  [CORTES[2]]: { avaliacao: 'sugestao', motivo: 'Pico de volume.' },
};

// Mesmo comportamento das funções de seleção do App.
function Galeria({ acoes = {}, videos = CORTES, porVideo }) {
  const [selecionados, setSelecionados] = useState({});
  const [ordenarPorNota, setOrdenarPorNota] = useState(false);
  return <GaleriaCortes porVideo={porVideo} statusInfo={{ videos }} detalhesClips={DETALHES}
    ordenarPorNota={ordenarPorNota} setOrdenarPorNota={setOrdenarPorNota} selecionados={selecionados}
    toggleCheckbox={url => setSelecionados(s => ({ ...s, [url]: !s[url] }))}
    marcarVarios={urls => setSelecionados(s => ({ ...s, ...Object.fromEntries(urls.map(u => [u, true])) }))}
    selecionarTodos={() => setSelecionados(Object.fromEntries(videos.map(u => [u, true])))}
    limparSelecao={() => setSelecionados({})}
    exportarSelecionados={acoes.exportar ?? vi.fn()} deletarSelecionados={acoes.excluir ?? vi.fn()} />;
}

const cartoes = () => screen.getAllByRole('checkbox').map(caixa => caixa.closest('.group'));
const titulos = () => cartoes().map(cartao => within(cartao).getByText(/^Corte #\d+$/).textContent);
const contador = () => screen.getByText(/^\d+ de \d+ selecionados$/).textContent;

describe('Galeria separada por vídeo', () => {
  const TWITCH = 'https://www.twitch.tv/videos/123';
  const grupos = separarPorVideo(CORTES, { [CORTES[1]]: TWITCH, [CORTES[2]]: 'C:\\lives\\noite.mp4', [CORTES[3]]: TWITCH });

  it('junta os cortes de cada vídeo; os sem origem vão por último', () => {
    expect(grupos).toEqual([{ origem: TWITCH, videos: [CORTES[1], CORTES[3]] },
      { origem: 'C:\\lives\\noite.mp4', videos: [CORTES[2]] }, { origem: '', videos: [CORTES[0]] }]);
    expect(nomeCurto(TWITCH)).toBe('123');
    expect(nomeCurto('https://www.youtube.com/watch?v=abc')).toBe('abc');
    expect(nomeCurto('https://youtu.be/xyz?t=3')).toBe('xyz');
  });

  it('um botão por vídeo, com a quantidade; com um vídeo só, a linha não aparece', () => {
    const escolher = vi.fn();
    renderizar(<Galeria porVideo={{ grupos, escolhido: TWITCH, escolher }} />);
    const linha = within(screen.getByRole('group', { name: 'Cortes de qual vídeo' }));
    expect(linha.getAllByRole('button').map(b => b.textContent)).toEqual(['Todos4', '1232', 'noite.mp41', 'Sem origem registrada1']);
    expect(linha.getByRole('button', { pressed: true }).title).toBe('twitch.tv/videos/123');
    fireEvent.click(linha.getByRole('button', { name: /noite/ }));
    expect(escolher).toHaveBeenLastCalledWith('C:\\lives\\noite.mp4');
    fireEvent.click(linha.getByRole('button', { name: /Todos/ }));
    expect(escolher).toHaveBeenLastCalledWith(null);
    cleanup();
    renderizar(<Galeria porVideo={{ grupos: grupos.slice(0, 1), escolhido: null, escolher }} />);
    expect(screen.queryByRole('group', { name: 'Cortes de qual vídeo' })).toBeNull();
  });
});

describe('Pipeline: galeria de cortes', () => {
  it('sem cortes, explica o que fazer', () => {
    renderizar(<Galeria videos={[]} />);
    expect(screen.getByText(/Nenhum corte gerado nesta sessão ainda/)).toBeTruthy();
    expect(screen.getByRole('button', { name: 'Selecionar todos' }).disabled).toBe(true);
  });

  it('mostra cada corte com o selo e a nota da IA, sem o texto da avaliação no card', () => {
    renderizar(<Galeria />);
    expect(titulos()).toEqual(['Corte #1', 'Corte #2', 'Corte #3', 'Corte #4']);
    expect(within(cartoes()[1]).getByText('Recomendado')).toBeTruthy();
    expect(screen.queryByText('Jogada decisiva.')).toBeNull();
    // No rodapé só a data e a hora, sem o código da geração.
    expect(within(cartoes()[1]).getByText('07/12/2026 10:15:00')).toBeTruthy();
    expect(within(cartoes()[1]).getByRole('button', { name: 'Texto para publicar' })).toBeTruthy();
  });

  describe('prévia do corte', () => {
    const areaDoVideo = indice => cartoes()[indice].querySelector('video').parentElement;
    const passar = (ms) => act(() => { vi.advanceTimersByTime(ms); });
    afterEach(() => vi.useRealTimers());

    it('o mouse parado no vídeo abre a prévia com a avaliação; sair fecha, e ir até ela não', () => {
      vi.useFakeTimers();
      renderizar(<Galeria />);
      fireEvent.pointerEnter(areaDoVideo(1), { pointerType: 'mouse' });
      passar(300);
      expect(screen.queryByRole('dialog')).toBeNull();
      passar(200);
      const previa = screen.getByRole('dialog', { name: 'Prévia do Corte #2' });
      for (const texto of ['Recomendado', 'Interesse', '8/5', 'Jogada decisiva.', 'Olha isso!']) expect(within(previa).getByText(texto)).toBeTruthy();
      expect(previa.querySelector('video').getAttribute('src')).toContain(CORTES[1]);
      expect(previa.querySelector('video').muted).toBe(true);
      fireEvent.pointerLeave(areaDoVideo(1));
      fireEvent.pointerEnter(previa);
      passar(1000);
      expect(screen.queryByRole('dialog')).not.toBeNull();
      fireEvent.pointerLeave(previa);
      passar(300);
      expect(screen.queryByRole('dialog')).toBeNull();
    });

    it('passar rápido, tocar na tela ou já estar assistindo no card não abre', () => {
      vi.useFakeTimers();
      renderizar(<Galeria />);
      fireEvent.pointerEnter(areaDoVideo(0), { pointerType: 'mouse' });
      passar(200);
      fireEvent.pointerLeave(areaDoVideo(0));
      fireEvent.pointerEnter(areaDoVideo(1), { pointerType: 'touch' });
      Object.defineProperty(areaDoVideo(2).querySelector('video'), 'paused', { value: false });
      fireEvent.pointerEnter(areaDoVideo(2), { pointerType: 'mouse' });
      passar(1000);
      expect(screen.queryByRole('dialog')).toBeNull();
    });

    it('clicar no selo mantém aberta até fechar ou apertar Esc', () => {
      vi.useFakeTimers();
      vi.spyOn(window.HTMLMediaElement.prototype, 'pause').mockImplementation(() => {});
      renderizar(<Galeria />);
      const selo = within(cartoes()[1]).getByRole('button', { name: 'Recomendado. Ver avaliação' });
      fireEvent.click(selo);
      fireEvent.pointerLeave(screen.getByRole('dialog'));
      passar(1000);
      fireEvent.click(within(screen.getByRole('dialog')).getByRole('button', { name: 'Fechar' }));
      expect(screen.queryByRole('dialog')).toBeNull();
      expect(document.activeElement).toBe(selo);
      fireEvent.click(selo);
      fireEvent.keyDown(window, { key: 'Escape' });
      expect(screen.queryByRole('dialog')).toBeNull();
      expect(contador()).toBe('0 de 4 selecionados');
    });

    it('fica ao lado do card, no lado em que couber, sem sair da tela', () => {
      const tela = { width: 1400, height: 800 };
      const previa = { width: 600, height: 560 };
      expect(lugarDaPrevia({ left: 100, right: 300, top: 50 }, previa, tela)).toEqual({ left: 312, top: 50 });
      expect(lugarDaPrevia({ left: 1000, right: 1200, top: 700 }, previa, tela)).toEqual({ left: 388, top: 228 });
      expect(lugarDaPrevia({ left: 300, right: 500, top: -90 }, previa, { width: 900, height: 800 })).toEqual({ left: 288, top: 12 });
    });
  });

  it('Ordenar por nota põe a maior nota primeiro e os sem nota no fim', () => {
    renderizar(<Galeria />);
    fireEvent.click(screen.getByRole('button', { name: 'Ordenar por nota' }));
    expect(titulos()).toEqual(['Corte #2', 'Corte #1', 'Corte #3', 'Corte #4']);
    expect(screen.getByRole('button', { name: 'Ordenar por nota' }).getAttribute('aria-pressed')).toBe('true');
  });

  it('Revisar e Editar no card pedem a página certa com aquele corte, sem marcar a seleção', () => {
    const pedidos = [];
    const ouvir = evento => pedidos.push(evento.detail);
    window.addEventListener('clippro:abrir-corte', ouvir);
    try {
      renderizar(<Galeria />);
      const segundo = cartoes()[1];
      const nome = CORTES[1].split('/').pop();
      fireEvent.click(within(segundo).getByRole('button', { name: `Editar corte de ${nome}` }));
      fireEvent.click(within(segundo).getByRole('button', { name: `Revisar corte de ${nome}` }));
      expect(pedidos).toEqual([{ pagina: 'edicao', nome }, { pagina: 'revisao', nome }]);
      expect(contador()).toBe('0 de 4 selecionados');
    } finally { window.removeEventListener('clippro:abrir-corte', ouvir); }
  });

  it('a caixa marca o corte e o contador acompanha', () => {
    renderizar(<Galeria />);
    fireEvent.click(screen.getAllByRole('checkbox')[2]);
    expect(contador()).toBe('1 de 4 selecionados');
    fireEvent.click(screen.getByRole('button', { name: 'Selecionar todos' }));
    expect(contador()).toBe('4 de 4 selecionados');
    expect(screen.getByRole('button', { name: 'Selecionar todos' }).disabled).toBe(true);
    fireEvent.click(screen.getByRole('button', { name: 'Limpar seleção' }));
    expect(contador()).toBe('0 de 4 selecionados');
  });

  it('Ctrl + clique marca um corte; Shift + clique marca o intervalo', () => {
    renderizar(<Galeria />);
    fireEvent.click(cartoes()[0], { ctrlKey: true });
    fireEvent.click(cartoes()[2], { shiftKey: true });
    expect(screen.getAllByRole('checkbox').map(c => c.checked)).toEqual([true, true, true, false]);
    fireEvent.click(cartoes()[1], { ctrlKey: true });
    expect(screen.getAllByRole('checkbox').map(c => c.checked)).toEqual([true, false, true, false]);
  });

  it('depois de limpar a seleção, Shift + clique marca só o corte clicado', () => {
    renderizar(<Galeria />);
    fireEvent.click(cartoes()[0], { ctrlKey: true });
    fireEvent.click(screen.getByRole('button', { name: 'Limpar seleção' }));
    fireEvent.click(cartoes()[3], { shiftKey: true });
    expect(screen.getAllByRole('checkbox').map(c => c.checked)).toEqual([false, false, false, true]);
  });

  it('Exportar e Excluir chamam as ações do app', () => {
    const exportar = vi.fn();
    const excluir = vi.fn();
    renderizar(<Galeria acoes={{ exportar, excluir }} />);
    fireEvent.click(screen.getByRole('button', { name: 'Exportar Selecionados' }));
    fireEvent.click(screen.getByRole('button', { name: /Excluir Selecionados/ }));
    expect(exportar).toHaveBeenCalledTimes(1);
    expect(excluir).toHaveBeenCalledTimes(1);
  });

  it('se a pasta de exportação não abrir, avisa com o motivo', async () => {
    vi.stubGlobal('fetch', fetchFalso());
    const notify = vi.fn();
    renderizar(<Galeria />, { notify });
    fireEvent.click(screen.getByRole('button', { name: 'Abrir pasta' }));
    await waitFor(() => expect(notify).toHaveBeenCalledTimes(1));
    expect(notify.mock.calls[0][0]).toMatch(/^Não foi possível abrir a pasta: /);
  });

  it('no app desktop, Baixar salva pelo Windows e avisa onde ficou', async () => {
    window.pywebview = { api: { salvar_corte: vi.fn(async () => ({ cancelado: false, caminho: 'C:\\Downloads\\corte.mp4' })) } };
    const notify = vi.fn();
    renderizar(<Galeria />, { notify });
    fireEvent.click(within(cartoes()[0]).getByRole('link', { name: /Baixar/ }));
    await waitFor(() => expect(notify).toHaveBeenCalledWith('Vídeo salvo em:\nC:\\Downloads\\corte.mp4', 'Download concluído'));
    expect(window.pywebview.api.salvar_corte).toHaveBeenCalledWith('corte_20261207_101500_ab12_1.mp4');
  });
});
