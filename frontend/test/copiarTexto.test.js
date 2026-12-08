import { describe, expect, it, vi } from 'vitest';
import { copiarTexto } from '../src/copiarTexto';

function documentoFalso(copiou = true) {
  const campos = [];
  return {
    campos,
    body: { appendChild: (campo) => campos.push(campo) },
    createElement: () => {
      const campo = { style: {}, setAttribute: vi.fn(), select: vi.fn(), remove: vi.fn() };
      return campo;
    },
    execCommand: vi.fn(() => copiou),
  };
}

// Botão Copiar diagnóstico: o texto precisa chegar à área de transferência no app e no navegador.
describe('copiarTexto', () => {
  it('usa a área de transferência do navegador quando ela existe', async () => {
    const nav = { clipboard: { writeText: vi.fn(async () => {}) } };
    const doc = documentoFalso();
    expect(await copiarTexto('olá', { nav, doc })).toBe(true);
    expect(nav.clipboard.writeText).toHaveBeenCalledWith('olá');
    expect(doc.execCommand).not.toHaveBeenCalled();
  });

  it('cai no método antigo se o navegador recusar, e remove o campo depois', async () => {
    const nav = { clipboard: { writeText: vi.fn(async () => { throw new Error('sem permissão'); }) } };
    const doc = documentoFalso();
    expect(await copiarTexto('diagnóstico', { nav, doc })).toBe(true);
    expect(doc.execCommand).toHaveBeenCalledWith('copy');
    expect(doc.campos[0].value).toBe('diagnóstico');
    expect(doc.campos[0].remove).toHaveBeenCalled();
  });

  it('avisa quando nenhum dos dois funciona', async () => {
    expect(await copiarTexto('x', { nav: {}, doc: documentoFalso(false) })).toBe(false);
    expect(await copiarTexto('x', { nav: {}, doc: {} })).toBe(false);
  });
});
