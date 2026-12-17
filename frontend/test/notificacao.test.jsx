// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { act, cleanup, fireEvent, screen } from '@testing-library/react';
import { Notificacao } from '../src/components/layout/Notificacao';
import { renderizar, t } from './telas';

// O sino: convite da estrela e do fork. Abre sozinho enquanto falta a estrela; pelo fork, uma vez só.

const REPO = 'https://github.com/denishark333/SerialClipPRO-Local-AI';
const painel = () => screen.queryByRole('dialog');

function abrirApp() {
  renderizar(<Notificacao />);
  act(() => { vi.advanceTimersByTime(1500); });
}

describe('Notificação: estrela e fork', () => {
  beforeEach(() => {
    vi.useFakeTimers();
    localStorage.clear();
    vi.stubGlobal('open', vi.fn());
  });
  afterEach(() => {
    cleanup();
    vi.useRealTimers();
    vi.unstubAllGlobals();
  });

  it('sem estrela, abre sozinho com os dois convites; o botão do fork leva à página do fork', () => {
    abrirApp();
    expect(painel()).toBeTruthy();
    expect(screen.getByText(t('notificacao.fork.titulo'))).toBeTruthy();
    expect(screen.getByText(t('notificacao.fork.conta'))).toBeTruthy();
    fireEvent.click(screen.getByRole('button', { name: t('notificacao.fork.botao') }));
    expect(window.open).toHaveBeenLastCalledWith(`${REPO}/fork`, '_blank', 'noopener');
    fireEvent.click(screen.getByRole('button', { name: t('notificacao.irGithub') }));
    expect(window.open).toHaveBeenLastCalledWith(REPO, '_blank', 'noopener');
  });

  it('quem já deu a estrela vê o painel abrir sozinho uma única vez por causa do fork', () => {
    localStorage.setItem('clippro_apoio_github', '1');
    abrirApp();
    expect(painel()).toBeTruthy();
    cleanup();
    abrirApp();
    expect(painel()).toBeNull();
    fireEvent.click(screen.getByRole('button', { name: t('notificacao.titulo') }));
    expect(screen.getByText(t('notificacao.fork.titulo')), 'o sino continua mostrando o convite').toBeTruthy();
  });

  it('"Não mostrar mais" fecha e, com a estrela dada, nunca mais abre sozinho', () => {
    abrirApp();
    fireEvent.click(screen.getByRole('checkbox', { name: t('notificacao.jaApoiei') }));
    fireEvent.click(screen.getByRole('button', { name: t('notificacao.fork.naoMostrar') }));
    expect(painel()).toBeNull();
    expect(localStorage.getItem('clippro_fork_github')).toBe('dispensado');
    cleanup();
    abrirApp();
    expect(painel()).toBeNull();
  });

  it('"Já fiz" fica lembrado e some o "Não mostrar mais"', () => {
    abrirApp();
    fireEvent.click(screen.getByRole('checkbox', { name: t('notificacao.fork.jaFiz') }));
    expect(localStorage.getItem('clippro_fork_github')).toBe('feito');
    expect(screen.queryByRole('button', { name: t('notificacao.fork.naoMostrar') })).toBeNull();
  });
});
