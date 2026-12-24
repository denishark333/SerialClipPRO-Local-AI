// @vitest-environment jsdom
import { act, cleanup, renderHook } from '@testing-library/react';
import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import { useEstadoOllama } from '../src/useEstadoOllama';

// O sinal do cabeçalho enquanto o app abre o Ollama: confere a cada segundo e, depois de pronto, a cada 15 s.
const FECHADO = { ollama_online: false, modelo_instalado: false, modelo: 'llama3.1', ollama_abrindo: false };
const ABERTO = { ollama_online: true, modelo_instalado: true, modelo: 'llama3.1', nuvem: false };
let resposta;
let consultas;

beforeEach(() => {
  vi.useFakeTimers();
  consultas = 0;
  vi.stubGlobal('fetch', vi.fn(async () => { consultas += 1; return { ok: true, status: 200, json: async () => resposta }; }));
});
afterEach(() => { cleanup(); vi.useRealTimers(); vi.unstubAllGlobals(); });
const passar = ms => act(() => vi.advanceTimersByTimeAsync(ms));

it('abrindo confere a cada segundo; ativo volta ao ritmo normal', async () => {
  resposta = { ...FECHADO, ollama_abrindo: true };
  const { result } = renderHook(() => useEstadoOllama());
  await passar(0);
  expect(result.current).toBe('abrindo');
  await passar(2000);
  expect(consultas).toBe(3);
  resposta = ABERTO;
  await passar(1000);
  expect([result.current, consultas]).toEqual(['ativo', 4]);
  await passar(14000);
  expect(consultas).toBe(4);
  await passar(1000);
  expect(consultas).toBe(5);
});

it('fechado, ou sem resposta do app, confere no ritmo normal; ao sair da tela, para', async () => {
  resposta = FECHADO;
  const { result, unmount } = renderHook(() => useEstadoOllama());
  await passar(0);
  expect([result.current, consultas]).toEqual(['fechado', 1]);
  fetch.mockImplementation(async () => { consultas += 1; throw new TypeError('sem resposta'); });
  await passar(15000);
  expect([result.current, consultas]).toEqual([null, 2]);
  unmount();
  await passar(60000);
  expect(consultas).toBe(2);
});
