// @vitest-environment jsdom
import { useState } from 'react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { cleanup, fireEvent, screen, within } from '@testing-library/react';
import { ReviewEfeitos } from '../src/components/tabs/ReviewEfeitos';
import { renderizar, simularNavegador } from './telas';

// Edição de Cortes na tela pequena: a prévia fixa em cima, a linha do tempo para o dedo e as opções embaixo dela.

const CORTE = { id: 'c1', inicio_corte: 10, fim_corte: 30 };
const FLASH = { tipo: 'flash', inicio: 20, fim: 20.4 }, RAIVA = { tipo: 'raiva', inicio: 12, fim: 16 };
const LARGURA = 400; // px da linha do tempo: 20 px por segundo

let efeitosAgora;
function Editor({ iniciais }) {
  const [efeitos, setEfeitos] = useState(iniciais);
  return <ReviewEfeitos corte={CORTE} mediaUrl="/original" visivel efeitos={efeitos} onChange={novos => { efeitosAgora = novos; setEfeitos(novos); }} />;
}
function abrir(iniciais = []) {
  efeitosAgora = iniciais;
  renderizar(<Editor iniciais={iniciais} />);
  screen.getByTestId('trilho-efeitos').getBoundingClientRect = () => ({ left: 0, width: LARGURA, top: 0, height: 100 });
}
const x = segundos => (segundos - CORTE.inicio_corte) * LARGURA / 20;
const dedo = { pointerId: 1, isPrimary: true, pointerType: 'touch' };
function arrastar(elemento, de, ate) {
  fireEvent.pointerDown(elemento, { ...dedo, clientX: de, buttons: 1 });
  fireEvent.pointerMove(elemento, { ...dedo, clientX: ate, buttons: 1 });
  fireEvent.pointerUp(elemento, { ...dedo, clientX: ate });
}
const tempo = () => within(screen.getByTestId('previa-e-controles')).getByText(/ \/ 20,0 s$/).textContent.split(' /')[0];

describe('Edição no celular', () => {
  beforeEach(() => {
    simularNavegador();
    vi.stubGlobal('matchMedia', consulta => ({ matches: consulta.includes('max-width: 767px'), addEventListener() {}, removeEventListener() {} }));
    vi.stubGlobal('fetch', vi.fn(async () => ({ ok: true, status: 200, json: async () => ({ picos: [] }) })));
  });
  afterEach(() => { cleanup(); vi.restoreAllMocks(); vi.unstubAllGlobals(); });

  it('o vídeo toca dentro da página, e as opções ficam no card do efeito; Pronto fecha', () => {
    abrir([RAIVA]);
    expect(screen.getByLabelText('Prévia dos efeitos do corte').hasAttribute('playsinline')).toBe(true);
    fireEvent.click(screen.getByTestId('toque-0'));
    const card = within(screen.getByTestId('efeito-escolhido'));
    expect(card.getByTestId('controles-efeito')).toBeTruthy();
    expect(within(screen.getByTestId('previa-e-controles')).queryByTestId('controles-efeito')).toBeNull();
    fireEvent.click(card.getByRole('button', { name: 'Pronto' }));
    expect(screen.queryByTestId('efeito-escolhido')).toBeNull();
    expect(efeitosAgora).toEqual([RAIVA]);
  });

  it('só aparecem as faixas que têm efeito, além da do áudio', () => {
    abrir([RAIVA]);
    const faixas = within(screen.getByTestId('faixas-efeitos'));
    expect(faixas.getByText('Áudio e tempo')).toBeTruthy();
    expect(faixas.getByText('Clima')).toBeTruthy();
    expect(faixas.queryByText('Transição')).toBeNull();
    fireEvent.click(screen.getByRole('button', { name: /^Flash/ }));
    expect(faixas.getByText('Transição')).toBeTruthy();
  });

  it('a régua leva a agulha; encostar o dedo nas faixas para rolar a página não', () => {
    abrir();
    arrastar(screen.getByTestId('regua-efeitos'), x(12), x(18));
    expect(tempo()).toBe('8,0 s');
    const faixas = screen.getByTestId('faixas-efeitos');
    fireEvent.pointerDown(faixas, { ...dedo, clientX: x(25), buttons: 1 });
    fireEvent.pointerMove(faixas, { ...dedo, clientX: x(25) + 3, buttons: 1 });
    fireEvent.pointerCancel(faixas, dedo);
    expect(tempo()).toBe('8,0 s');
    arrastar(faixas, x(20), x(26));
    expect(tempo()).toBe('16,0 s');
    fireEvent.click(faixas, { clientX: x(14) });
    expect(tempo()).toBe('4,0 s');
  });

  it('tocando, o vídeo espera parado enquanto o dedo arrasta a régua e continua ao soltar', () => {
    abrir();
    const video = screen.getByLabelText('Prévia dos efeitos do corte');
    let parado = false;
    Object.defineProperty(video, 'paused', { get: () => parado });
    video.play = vi.fn(async () => { parado = false; });
    video.pause = vi.fn(() => { parado = true; });
    const regua = screen.getByTestId('regua-efeitos');
    fireEvent.pointerDown(regua, { ...dedo, clientX: x(12), buttons: 1 });
    expect(video.pause).not.toHaveBeenCalled(); // só tocar na régua pula, sem parar
    fireEvent.pointerMove(regua, { ...dedo, clientX: x(18), buttons: 1 });
    expect(parado).toBe(true);
    fireEvent.pointerUp(regua, { ...dedo, clientX: x(18) });
    expect(parado).toBe(false);
    expect(video.currentTime).toBeCloseTo(18, 3);
    // Pausado antes do arrasto, continua pausado; e solto no fim do corte, não recomeça.
    video.play.mockClear(); parado = true;
    arrastar(regua, x(12), x(16));
    parado = false;
    arrastar(regua, x(16), x(30));
    expect(video.play).not.toHaveBeenCalled();
  });

  it('aproximada, arrastar nas faixas rola de lado sem mexer na agulha', () => {
    abrir();
    fireEvent.click(screen.getByRole('button', { name: 'Aproximar a linha do tempo' }));
    expect(screen.getByText('2x')).toBeTruthy();
    arrastar(screen.getByTestId('faixas-efeitos'), x(20), x(26));
    expect(tempo()).toBe('0,0 s');
    fireEvent.click(screen.getByRole('button', { name: 'Afastar a linha do tempo' }));
    expect(screen.getByRole('button', { name: 'Afastar a linha do tempo' }).disabled).toBe(true);
  });

  it('um bloco só se move depois de escolhido; as alças puxam a borda sem dar um salto', () => {
    abrir([FLASH]);
    const toque = () => screen.getByTestId('toque-0');
    arrastar(toque(), x(20), x(15));
    expect(efeitosAgora).toEqual([FLASH]);
    expect(screen.queryByTestId('borda-fim-0')).toBeNull();
    fireEvent.click(toque());
    expect(tempo()).toBe('10,0 s');
    arrastar(toque(), x(20), x(15));
    expect(efeitosAgora[0]).toEqual({ tipo: 'flash', inicio: 15, fim: 15.4 });
    // A alça fica 24 px depois do fim: puxar 40 px são 2 s, sem contar essa distância.
    arrastar(screen.getByTestId('borda-fim-0'), x(15.4) + 24, x(15.4) + 64);
    expect(efeitosAgora[0].fim).toBeCloseTo(17.4, 3);
    arrastar(screen.getByTestId('borda-inicio-0'), x(15) - 24, x(15) - 44);
    expect(efeitosAgora[0].inicio).toBeCloseTo(14, 3);
  });

  it('um título sobre uma seta: tocar de novo passa para o de baixo', () => {
    abrir([{ tipo: 'seta', inicio: 20, fim: 22, x: 50, y: 50 }, { tipo: 'texto', inicio: 20, fim: 23, texto: 'Olha' }]);
    const card = () => screen.getByTestId('efeito-escolhido').textContent;
    fireEvent.click(screen.getByTestId('toque-1'), { clientX: x(21) });
    expect(card()).toContain('Título temporário');
    fireEvent.click(screen.getByTestId('toque-1'), { clientX: x(21) });
    expect(card()).toContain('Seta');
    fireEvent.click(screen.getByTestId('toque-0'), { clientX: x(21) });
    expect(card()).toContain('Título temporário');
    fireEvent.click(screen.getByTestId('toque-1'), { clientX: x(22.6) }); // aqui só há o título
    expect(card()).toContain('Título temporário');
  });

  it('na tela do corte, tocar escolhe o ponto e arrastar o dedo ajusta a partir de onde ele está', () => {
    abrir();
    fireEvent.click(screen.getByRole('button', { name: /^Seta/ }));
    const tela = screen.getByTestId('tela-vertical');
    tela.getBoundingClientRect = () => ({ left: 0, top: 0, width: 100, height: 200 });
    fireEvent.click(tela, { clientX: 20, clientY: 100 });
    expect(efeitosAgora[0]).toMatchObject({ x: 20, y: 50 });
    fireEvent.pointerDown(tela, { ...dedo, clientX: 80, clientY: 180 });
    fireEvent.pointerMove(window, { ...dedo, clientX: 90, clientY: 160 });
    fireEvent.pointerUp(window, { ...dedo, clientX: 90, clientY: 160 });
    fireEvent.click(tela, { clientX: 90, clientY: 160 }); // o clique do fim do arrasto não conta
    expect(efeitosAgora[0]).toMatchObject({ x: 30, y: 40 });
    expect(screen.getByText(/arraste o dedo para acertar o ponto/)).toBeTruthy();
    // Só tocar: vale onde o dedo encostou, mesmo que o clique chegue alguns pixels para o lado.
    fireEvent.pointerDown(tela, { ...dedo, clientX: 60, clientY: 60 });
    fireEvent.pointerUp(window, { ...dedo, clientX: 60, clientY: 60 });
    fireEvent.click(tela, { clientX: 60, clientY: 67 });
    expect(efeitosAgora[0]).toMatchObject({ x: 60, y: 30 });
  });
});
