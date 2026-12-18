// Apoio dos testes de tela (arquivos com "// @vitest-environment jsdom"): monta um componente com o
// idioma da interface e a caixa de avisos, como o App faz, sem precisar do backend.
import { vi } from 'vitest';
import { render } from '@testing-library/react';
import { I18nContext } from '../src/i18n/useI18n';
import { DialogContext } from '../src/components/layout/useDialog';
import { traduzir } from '../src/i18n/traduzir';

export const t = (chave, variaveis) => traduzir('pt-BR', chave, variaveis);

/** Envolve a tela com idioma (pt-BR) e avisos; notify e ask podem ser espiões do vi.fn(). */
export function ComProvedores({ children, notify = vi.fn(), ask = vi.fn(async () => true), idioma = 'pt-BR' }) {
  const tradutor = (chave, variaveis) => traduzir(idioma, chave, variaveis);
  return (
    <I18nContext.Provider value={{ idioma, setIdioma: vi.fn(), t: tradutor }}>
      <DialogContext.Provider value={{ notify, ask }}>{children}</DialogContext.Provider>
    </I18nContext.Provider>
  );
}

export function renderizar(ui, opcoes = {}) {
  return render(<ComProvedores {...opcoes}>{ui}</ComProvedores>);
}

/**
 * O que o jsdom não tem e as telas usam: janela modal, vídeo tocando e observadores de layout.
 * Chame no beforeEach; o afterEach precisa de vi.restoreAllMocks() e vi.unstubAllGlobals().
 */
export function simularNavegador() {
  HTMLDialogElement.prototype.showModal ??= function () { this.open = true; };
  HTMLDialogElement.prototype.close ??= function () { this.open = false; };
  vi.spyOn(HTMLMediaElement.prototype, 'pause').mockImplementation(() => {});
  vi.spyOn(HTMLMediaElement.prototype, 'play').mockImplementation(async () => {});
  // O jsdom recusa capturar um ponteiro que não está ativo, como o navegador; os arrastes daqui são simulados.
  Element.prototype.setPointerCapture = () => {};
  const Observador = class { observe() {} unobserve() {} disconnect() {} };
  vi.stubGlobal('ResizeObserver', Observador);
  vi.stubGlobal('IntersectionObserver', Observador);
}

/** fetch falso: responde pelo caminho da API (/api/...) com o JSON dado, ou erro 404. */
export function fetchFalso(respostas = {}) {
  return vi.fn(async (url) => {
    const caminho = String(url).replace(/^\/api/, '').split('?')[0];
    const corpo = typeof respostas[caminho] === 'function' ? respostas[caminho](url) : respostas[caminho];
    if (corpo === undefined) return { ok: false, status: 404, statusText: 'Not Found', json: async () => ({}) };
    return { ok: true, status: 200, json: async () => corpo };
  });
}
