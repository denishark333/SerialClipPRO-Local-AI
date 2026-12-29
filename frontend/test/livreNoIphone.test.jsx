// @vitest-environment jsdom
import { afterEach, describe, expect, it, vi } from 'vitest';
import { cleanup, screen } from '@testing-library/react';
import { Takes } from '../src/components/livre/Takes';
import { renderizar, simularNavegador } from './telas';

// No iPhone o Safari converte os vídeos antes de entregar quando a página pede só "vídeo".
vi.mock('../src/noCelular', () => ({ NO_CELULAR: true, NO_IPHONE: true }));

afterEach(() => { cleanup(); vi.restoreAllMocks(); vi.unstubAllGlobals(); });

describe('Modo Livre no iPhone', () => {
  it('pede o vídeo original e avisa que ele é preparado antes', () => {
    simularNavegador();
    renderizar(<Takes takes={[]} envios={[]} enviar={vi.fn()} ordenar={vi.fn()} tirarTake={vi.fn()} tirarEnvio={vi.fn()} />);
    expect(document.querySelector('input[type=file]').accept).toBe('video/*,image/*');
    expect(screen.getByText(/O iPhone prepara os vídeos primeiro/)).toBeTruthy();
  });
});

describe('Reconhecer o iPhone', () => {
  const ver = async (userAgent, maxTouchPoints, hostname = '192.168.0.9') => {
    vi.stubGlobal('navigator', { userAgent, maxTouchPoints });
    vi.stubGlobal('window', { location: { hostname } });
    vi.resetModules();
    return (await vi.importActual('../src/noCelular')).NO_IPHONE;
  };
  it('o iPad se apresenta como Mac; um Mac e um Android não contam', async () => {
    expect(await ver('Mozilla/5.0 (iPhone; CPU iPhone OS 26_0 like Mac OS X)', 5)).toBe(true);
    expect(await ver('Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)', 5)).toBe(true);
    expect(await ver('Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)', 0)).toBe(false);
    expect(await ver('Mozilla/5.0 (Linux; Android 16)', 5)).toBe(false);
  });
});
