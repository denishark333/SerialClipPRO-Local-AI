// @vitest-environment jsdom
import { afterEach, expect, it, vi } from 'vitest';
import { act, cleanup, renderHook } from '@testing-library/react';
import { useVoltarNoCelular } from '../src/voltarNoCelular';

afterEach(cleanup);

it('o Voltar do aparelho retorna à página anterior, sem empilhar outra; no PC, nada muda no histórico', () => {
  const irPara = vi.fn();
  const antes = window.history.length;
  const { rerender } = renderHook(({ pagina, ativo }) => useVoltarNoCelular(pagina, irPara, ativo), { initialProps: { pagina: 'pipeline', ativo: true } });
  rerender({ pagina: 'fila', ativo: true });
  rerender({ pagina: 'marca', ativo: true });
  expect(window.history.length).toBe(antes + 2);
  act(() => { window.dispatchEvent(new PopStateEvent('popstate', { state: { pagina: 'fila' } })); });
  expect(irPara).toHaveBeenCalledWith('fila');
  rerender({ pagina: 'fila', ativo: true });
  expect(window.history.length).toBe(antes + 2);
  // Com uma janela aberta, ele fecha a janela; quem decide se fecha é ela.
  document.body.innerHTML = '<dialog open></dialog>';
  const janela = document.querySelector('dialog');
  janela.close = vi.fn();
  const cancelar = vi.fn(evento => evento.preventDefault());
  janela.addEventListener('cancel', cancelar);
  act(() => { window.dispatchEvent(new PopStateEvent('popstate', { state: { pagina: 'pipeline' } })); });
  expect(cancelar).toHaveBeenCalledTimes(1);
  expect(janela.close).not.toHaveBeenCalled();
  expect(irPara).toHaveBeenCalledTimes(1);
  janela.removeEventListener('cancel', cancelar);
  act(() => { window.dispatchEvent(new PopStateEvent('popstate', { state: { pagina: 'pipeline' } })); });
  expect(janela.close).toHaveBeenCalledTimes(1);
  document.body.innerHTML = '';
  const depois = window.history.length;
  cleanup();

  const pc = renderHook(({ pagina }) => useVoltarNoCelular(pagina, irPara, false), { initialProps: { pagina: 'pipeline' } });
  pc.rerender({ pagina: 'fila' });
  expect(window.history.length).toBe(depois);
});
