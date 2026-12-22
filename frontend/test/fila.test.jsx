// @vitest-environment jsdom
import { useState } from 'react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { cleanup, fireEvent, screen, waitFor, within } from '@testing-library/react';
import { FilaTab } from '../src/components/tabs/FilaTab';
import { campoDoItem, campoNovo, comEntrada, pedidoDoCampo, rascunhosIniciais } from '../src/fila';
import { PainelMonitoramento } from '../src/components/pipeline/PainelMonitoramento';
import { fetchFalso, renderizar, simularNavegador } from './telas';

// Aba Fila: vários campos, cada vídeo com as próprias escolhas e o próprio enquadramento, e a lista.

const PADRAO = { modoCuradoria: 'hibrido', maxCortes: 20, ignorarInicio: 0, limiteAmostras: 40, termosJogo: '', idioma: 'pt', foco: '' };
const PARADA = { itens: [], rodando: false, em_curso: null, esperando: null, pausar_depois: false, parando: false,
  posicao: 0, total: 0, pausa: null, rodada: { feitos: 0, cortes: 0, falhas: 0 } };
const STATUS = { status: '', progresso_pct: 40, etapa: 0 };
const TWITCH = 'https://www.twitch.tv/videos/1';
const item = (id, estado = 'aguardando', extra = {}) => ({ id, entrada: `C:\\videos\\${id}.mp4`, estado, cortes: [], motivo: null, mensagem: '',
  opcoes: { max_cortes: 8, modo_curadoria: 'contexto', idioma: 'en', trechos: null, juntar: false }, enquadramento: { modo_estudio_ativo: true, foco_conteudo: 20 }, ...extra });

function abrir({ fila = {}, pedir = vi.fn(async () => PARADA), ...opcoes } = {}) {
  const irPara = vi.fn();
  const verCortes = vi.fn();
  function Tela() {
    const [rascunhos, setRascunhos] = useState(rascunhosIniciais);
    return <FilaTab rascunhos={rascunhos} setRascunhos={setRascunhos} padrao={PADRAO} fila={{ ...PARADA, ...fila }} pedir={pedir}
      statusInfo={STATUS} carregando={false} irPara={irPara} verCortes={verCortes} />;
  }
  renderizar(<Tela />, opcoes);
  return { pedir, irPara, verCortes };
}
const campos = () => screen.getAllByTestId('campo-fila');
const digitar = (n, valor) => fireEvent.change(screen.getByRole('textbox', { name: `Vídeo ${n}` }), { target: { value: valor } });
const botao = nome => screen.getByRole('button', { name: nome });
const modo = nome => fireEvent.click(screen.getByRole('radio', { name: nome }));

beforeEach(() => {
  window.localStorage.clear();
  simularNavegador();
  vi.stubGlobal('fetch', fetchFalso({ '/studio-config': { modo_estudio_ativo: false, foco_conteudo: 50 }, '/studio/frame-base': { url: '/serial-healer.png', tipo: 'estatico' } }));
});
afterEach(() => { cleanup(); vi.restoreAllMocks(); vi.unstubAllGlobals(); });

describe('Campos da fila', () => {
  it('abre com três campos e aceita mais; só os extras saem', () => {
    abrir();
    expect(campos()).toHaveLength(3);
    expect(botao('Iniciar fila').disabled).toBe(true);
    fireEvent.click(botao('+ Mais um campo'));
    expect(campos()).toHaveLength(4);
    expect(campos()[3].getAttribute('aria-current')).toBe('true');
    fireEvent.click(botao('Tirar este campo: Vídeo 4'));
    expect(campos()).toHaveLength(3);
  });

  it('cada vídeo leva o próprio modo; Iniciar adiciona na ordem e começa', async () => {
    const { pedir } = abrir();
    digitar(1, TWITCH);
    fireEvent.focus(campos()[1]);
    modo('Picos');
    digitar(2, 'C:\\b.mp4');
    fireEvent.click(botao('Iniciar fila (2 vídeos)'));
    await waitFor(() => expect(pedir).toHaveBeenCalledTimes(3));
    expect(pedir.mock.calls[0]).toEqual(['/itens', expect.objectContaining({ entrada: TWITCH, modo_curadoria: 'hibrido', max_cortes: 20 })]);
    expect(pedir.mock.calls[1][1]).toMatchObject({ entrada: 'C:\\b.mp4', modo_curadoria: 'picos' });
    expect(pedir.mock.calls[2]).toEqual(['/iniciar']);
    expect(screen.getByRole('textbox', { name: 'Vídeo 1' }).value).toBe('');
  });

  it('vídeo recusado fica no campo com o motivo, e a fila não começa sem ele', async () => {
    const notify = vi.fn();
    const pedir = vi.fn(async (caminho, corpo) => { if (corpo?.entrada === 'C:\\x.mp4') throw new Error('Arquivo não encontrado'); return PARADA; });
    abrir({ pedir, notify });
    digitar(1, 'C:\\x.mp4');
    digitar(2, TWITCH);
    fireEvent.click(botao('Iniciar fila (2 vídeos)'));
    await waitFor(() => expect(notify).toHaveBeenCalled());
    expect(within(campos()[0]).getByRole('alert').textContent).toBe('Arquivo não encontrado');
    expect(screen.getByRole('textbox', { name: 'Vídeo 2' }).value).toBe('');
    expect(pedir).not.toHaveBeenCalledWith('/iniciar');
  });

  it('copia as escolhas para os outros campos, menos nos trechos marcados à mão', () => {
    abrir();
    fireEvent.click(botao('Próximo modo'));
    fireEvent.click(screen.getAllByRole('button', { name: 'Usar nos outros campos' })[0]);
    for (const campo of campos()) expect(campo.textContent).toContain('Aprofundado');
    modo('Meus trechos');
    expect(screen.getAllByRole('button', { name: 'Usar nos outros campos' })).toHaveLength(1);
  });
});

describe('Lista da fila', () => {
  it('mostra o estado, o motivo e a barra do que roda; sobe só entre os que esperam', () => {
    const { pedir, verCortes } = abrir({ fila: { rodando: true, em_curso: 'b', posicao: 2, total: 4, itens: [
      item('a', 'concluido', { cortes: ['1.mp4', '2.mp4'], inicio: 0, fim: 600 }), item('b', 'processando'),
      item('c', 'falhou', { mensagem: 'VOD não existe mais' }), item('d'), item('e', 'aguardando', { interrompido: true })] } });
    // À esquerda, a fila; à direita, os já processados, com o problema primeiro.
    const linhas = nome => within(screen.getByRole('region', { name: nome })).getAllByTestId('item-fila');
    const [b, d, e] = linhas('Na fila');
    const [c, a] = linhas('Já processados');
    expect([b, d, e].map(li => li.firstChild.textContent)).toEqual(['2', '4', '5']);
    fireEvent.click(within(a).getByRole('button', { name: '2 cortes · 10 min' }));
    expect(verCortes).toHaveBeenCalledWith(expect.objectContaining({ id: 'a', cortes: ['1.mp4', '2.mp4'] }));
    expect(within(b).getByRole('progressbar').getAttribute('aria-valuenow')).toBe('40');
    expect(within(b).queryByRole('button', { name: 'Remover' })).toBeNull();
    expect(c.textContent).toContain('VOD não existe mais');
    expect(within(d).getByRole('button', { name: 'Subir na fila' }).disabled).toBe(true);
    expect(e.textContent).toContain('esses cortes saem de novo');
    fireEvent.click(within(e).getByRole('button', { name: 'Subir na fila' }));
    expect(pedir).toHaveBeenLastCalledWith('/itens/e/mover', { posicao: 3 });
    fireEvent.click(botao('Pausar depois deste vídeo'));
    expect(pedir).toHaveBeenLastCalledWith('/pausar', { ativo: true });
    fireEvent.click(botao('Parar agora'));
    expect(pedir).toHaveBeenLastCalledWith('/parar');
    expect(screen.getByTestId('andamento-fila').textContent).toContain('Fila: vídeo 2 de 4');
  });

  it('ajustar abre o vídeo com as escolhas dele e salva no mesmo item', async () => {
    const { pedir } = abrir({ fila: { itens: [item('a')] } });
    fireEvent.click(botao('Ajustar'));
    expect(screen.getByRole('textbox', { name: 'Vídeo em ajuste' }).value).toBe('a.mp4');
    expect(screen.getByRole('radio', { name: 'Aprofundado' }).getAttribute('aria-checked')).toBe('true');
    modo('Picos');
    fireEvent.click(botao('Salvar ajustes'));
    await waitFor(() => expect(campos()).toHaveLength(3));
    const [caminho, corpo, metodo] = pedir.mock.calls[0];
    expect([caminho, metodo]).toEqual(['/itens/a', 'PUT']);
    expect(corpo).toMatchObject({ modo_curadoria: 'picos', max_cortes: 8, idioma: 'en', enquadramento: { modo_estudio_ativo: true, foco_conteudo: 20 } });
  });

  it('parada por um problema: diz o motivo e o botão vira Continuar', () => {
    abrir({ fila: { itens: [item('a'), item('b')], posicao: 1, total: 3, pausa: { motivo: 'disco', mensagem: 'Restam 0 GB' } } });
    expect(screen.getByText('A fila parou. Faltam 2 de 3.')).toBeTruthy();
    expect(screen.getByText('Restam 0 GB')).toBeTruthy();
    expect(botao('Continuar fila (2 vídeos)').disabled).toBe(false);
  });

  it('rodar de novo um vídeo que já deu cortes pergunta antes', async () => {
    const ask = vi.fn(async () => false);
    const { pedir } = abrir({ ask, fila: { itens: [item('a', 'concluido', { cortes: ['1.mp4'] })] } });
    fireEvent.click(botao('Rodar de novo'));
    await waitFor(() => expect(ask).toHaveBeenCalled());
    expect(pedir).not.toHaveBeenCalled();
  });
});

describe('Fila compacta no Monitoramento', () => {
  const painel = fila => renderizar(<PainelMonitoramento statusInfo={STATUS} carregando fila={{ ...PARADA, ...fila }} />);

  it('uma linha numerada por vídeo: o que roda, com a barra, e os dois próximos; o resto vira "mais N na lista"', () => {
    painel({ rodando: true, em_curso: 'b', posicao: 2, total: 5, itens: [
      item('a', 'concluido', { cortes: ['1.mp4'] }), item('b', 'processando'), item('c'), item('d'), item('e')] });
    const quadro = screen.getByTestId('andamento-fila');
    expect(quadro.textContent).toContain('Fila: vídeo 2 de 5');
    expect(within(quadro).getAllByRole('listitem').map(li => li.title)).toEqual(['b.mp4', 'c.mp4', 'd.mp4']);
    expect(within(quadro).getByRole('progressbar').getAttribute('aria-valuenow')).toBe('40');
    expect(within(quadro).getAllByRole('listitem')[0].textContent).toBe('2b.mp4Processando');
    expect(within(quadro).getByRole('button').textContent).toBe('mais 2 na lista');
  });

  it('no último vídeo, mostra os que terminaram, com os cortes ou o problema', () => {
    painel({ rodando: true, em_curso: 'c', posicao: 3, total: 3, itens: [
      item('a', 'concluido', { cortes: ['1.mp4', '2.mp4'] }), item('b', 'falhou'), item('c', 'processando')] });
    expect(screen.getAllByRole('listitem').map(li => li.lastChild.textContent)).toEqual(['2 cortes', 'Com problema', 'Processando']);
  });

  it('parada, continua à vista na aba Fila; vazia, não aparece', () => {
    painel({ itens: [item('a')] });
    expect(screen.getByTestId('andamento-fila').textContent).toContain('Fila: esperando 1');
    cleanup();
    painel({});
    expect(screen.queryByTestId('andamento-fila')).toBeNull();
  });
});

describe('Resumo ao terminar', () => {
  it('os vídeos de uma fila anterior não contam no Monitoramento', () => {
    renderizar(<PainelMonitoramento statusInfo={STATUS} carregando fila={{ ...PARADA, rodando: true, em_curso: 'b', posicao: 1, total: 2,
      itens: [item('a', 'concluido', { cortes: ['1.mp4'], anterior: true }), item('b', 'processando'), item('c')] }} />);
    expect(screen.getAllByRole('listitem').map(li => li.textContent)).toEqual(['1b.mp4Processando', '2c.mp4Esperando']);
    expect(botao('Ver a lista')).toBeTruthy();
  });

  const itens = [item('a', 'concluido', { cortes: ['1.mp4', '2.mp4'] }), item('b', 'falhou'), item('c', 'concluido', { cortes: ['3.mp4'] })];
  const abrirPainel = (fila, extra = {}) => {
    const verCortes = vi.fn();
    renderizar(<PainelMonitoramento statusInfo={STATUS} carregando={false} fila={{ ...PARADA, itens, ...fila }} verCortes={verCortes} {...extra} />);
    return verCortes;
  };

  it('diz quantos vídeos, cortes e problemas, e leva a todos os cortes', () => {
    const verCortes = abrirPainel({});
    expect(screen.getByTestId('andamento-fila').textContent).toMatch(/Fila concluída.*3 vídeos, 3 cortes, 1 com problema/);
    fireEvent.click(botao('Ver os cortes'));
    expect(verCortes).toHaveBeenCalledWith();
    cleanup();
    abrirPainel({ itens: itens.slice(2) });
    expect(screen.getByTestId('andamento-fila').textContent).toContain('1 vídeo, 1 corte, nenhum problema');
  });

  it('no Pipeline, só depois de uma fila rodar com o app aberto, e some quando outro vídeo começa', () => {
    const rodada = { feitos: 3, cortes: 3, falhas: 1 };
    abrirPainel({ rodada }, { abrirFila: vi.fn() });
    expect(botao('Ver os cortes')).toBeTruthy();
    for (const [fila, extra] of [[{}, {}], [{ rodada }, { carregando: true }], [{ rodada, itens: [...itens, item('d')] }, {}]]) {
      cleanup();
      abrirPainel(fila, { abrirFila: vi.fn(), ...extra });
      expect(screen.queryByTestId('andamento-fila')).toBeNull();
    }
  });
});

describe('Conversões da fila', () => {
  it('trechos: vão e voltam iguais, e outro vídeo no campo começa uma lista nova', () => {
    const campo = { ...comEntrada(campoNovo(), 'C:\\a.mp4'), escolhas: { modoCuradoria: 'manual' }, trechos: [{ inicio: '1:00', fim: '1:30' }] };
    const { corpo } = pedidoDoCampo(campo, PADRAO);
    expect(corpo.trechos).toEqual([{ inicio: 60, fim: 90 }]);
    expect(corpo.enquadramento).toBeUndefined();
    const volta = campoDoItem({ entrada: 'C:\\a.mp4', opcoes: corpo, enquadramento: {} });
    expect(volta.trechos).toEqual(campo.trechos);
    expect(comEntrada(volta, 'C:\\b.mp4')).toMatchObject({ trechos: [], escolhas: { modoCuradoria: 'manual' } });
    expect(pedidoDoCampo({ ...campo, trechos: [] }, PADRAO)).toEqual({ erro: 'semTrechos' });
  });

  it('no Pipeline, o Monitoramento leva à Fila enquanto ela roda', () => {
    const abrirFila = vi.fn();
    renderizar(<PainelMonitoramento statusInfo={STATUS} carregando fila={{ ...PARADA, rodando: true, esperando: 'rede' }} abrirFila={abrirFila} />);
    expect(screen.getByTestId('andamento-fila').textContent).toContain('a internet falhou');
    fireEvent.click(botao('Abrir a Fila'));
    expect(abrirFila).toHaveBeenCalled();
  });
});
