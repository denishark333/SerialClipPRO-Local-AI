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
  cleanup();

  const pc = renderHook(({ pagina }) => useVoltarNoCelular(pagina, irPara, false), { initialProps: { pagina: 'pipeline' } });
  pc.rerender({ pagina: 'fila' });
  expect(window.history.length).toBe(antes + 2);
});
