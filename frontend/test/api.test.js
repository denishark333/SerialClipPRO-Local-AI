import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { apiFetch, fraseDaValidacao } from '../src/api';

// O idioma vem da cópia que o I18nProvider guarda; aqui, português.
beforeEach(() => {
  vi.stubGlobal('window', { localStorage: { getItem: () => 'pt-BR' } });
});
afterEach(() => vi.unstubAllGlobals());

const resposta = (status, corpo) => ({
  ok: status < 400, status,
  json: async () => { if (corpo === undefined) throw new Error('sem JSON'); return corpo; },
});

describe('apiFetch', () => {
  it('devolve a resposta quando dá certo', async () => {
    const ok = resposta(200, {});
    vi.stubGlobal('fetch', async () => ok);
    expect(await apiFetch('/status')).toBe(ok);
  });

  it('mostra a frase do backend', async () => {
    vi.stubGlobal('fetch', async () => resposta(409, { detail: 'Aguarde o pipeline terminar.' }));
    await expect(apiFetch('/iniciar-pipeline')).rejects.toThrow('Aguarde o pipeline terminar.');
  });

  it('junta as frases da validação sem o prefixo técnico', async () => {
    vi.stubGlobal('fetch', async () => resposta(422, { detail: [
      { msg: 'Value error, A área sai do vídeo.' }, { msg: 'Input should be less than or equal to 100' },
    ] }));
    await expect(apiFetch('/studio-config')).rejects.toThrow('A área sai do vídeo.; Input should be less than or equal to 100');
  });

  it('erro sem explicação ganha frase própria, no idioma da interface', async () => {
    vi.stubGlobal('fetch', async () => resposta(502));
    await expect(apiFetch('/x')).rejects.toThrow('O ClipPRO respondeu com um erro (código 502)');
    vi.stubGlobal('window', { localStorage: { getItem: () => 'en' } });
    await expect(apiFetch('/x')).rejects.toThrow('ClipPRO responded with an error (code 502)');
  });

  it('app sem resposta não mostra o "Failed to fetch" do navegador', async () => {
    vi.stubGlobal('fetch', async () => { throw new TypeError('Failed to fetch'); });
    const erro = await apiFetch('/status').catch(e => e);
    expect(erro.message).toMatch(/^O ClipPRO não respondeu/);
    expect(erro.cause.message).toBe('Failed to fetch');
  });

  it('cancelamento segue como cancelamento', async () => {
    const abortado = Object.assign(new Error('aborted'), { name: 'AbortError' });
    vi.stubGlobal('fetch', async () => { throw abortado; });
    await expect(apiFetch('/status')).rejects.toBe(abortado);
  });
});

describe('fraseDaValidacao', () => {
  it('tira o prefixo do pydantic e aceita item sem msg', () => {
    expect(fraseDaValidacao({ msg: 'Value error, Nome inválido.' })).toBe('Nome inválido.');
    expect(fraseDaValidacao({ msg: 'Field required' })).toBe('Field required');
    expect(fraseDaValidacao(null)).toBe('');
  });
});
