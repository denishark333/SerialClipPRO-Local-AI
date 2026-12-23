import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { aceita, ehArquivo, reiniciarPainel } from '../src/painel';
import { so } from '../src/preferencias';

/** Servidor de mentira com as regras de core/painel.py. */
function servidor() {
  const estado = { sessao: 's1', versao: 0, valores: {} };
  const publicados = [];
  let falha = null;
  vi.stubGlobal('fetch', vi.fn(async (_url, { method = 'GET', body } = {}) => {
    if (falha === 'rede') throw new TypeError('sem rede');
    if (falha && method === 'POST') return { ok: false, status: falha, json: async () => ({ detail: 'recusado' }) };
    if (method === 'POST') {
      const { mudancas } = JSON.parse(body);
      publicados.push(mudancas);
      Object.assign(estado.valores, mudancas);
      estado.versao += 1;
    }
    return { ok: true, status: 200, json: async () => structuredClone(estado) };
  }));
  return { estado, publicados, falhar: valor => { falha = valor; }, versao: () => `${estado.sessao}:${estado.versao}`,
    reabrir: () => Object.assign(estado, { sessao: 's2', versao: 0, valores: {} }) };
}
/** Uma tela com um controle só. */
function tela(noCelular, chave, valor, aceitar = v => v) {
  const painel = reiniciarPainel(noCelular);
  const eu = { valor, painel, mexer: novo => { eu.valor = novo; painel.atualizar(chave, novo); } };
  painel.registrar(chave, { aceitar, mudar: novo => eu.mexer(novo) });
  painel.atualizar(chave, valor);
  return eu;
}
const passar = ms => vi.advanceTimersByTimeAsync(ms);

describe('Controles iguais no PC e no celular', () => {
  let app;
  const consultar = async (...telas) => { telas.forEach(({ painel }) => painel.conferir(app.versao())); await passar(400); };
  beforeEach(() => { vi.useFakeTimers(); app = servidor(); });
  afterEach(() => { vi.useRealTimers(); vi.unstubAllGlobals(); });

  it('o PC preenche o app recém-aberto, e o celular recebe', async () => {
    const pc = tela(false, 'modo', 'picos'), celular = tela(true, 'modo', 'hibrido');
    await consultar(celular);
    expect(app.publicados).toEqual([]); // As escolhas antigas do celular não passam por cima das do PC.
    await consultar(pc);
    await consultar(celular);
    expect(celular.valor).toBe('picos');
    expect(app.publicados).toEqual([{ modo: 'picos' }]);
  });

  it('a mudança vai para o outro lado, nos dois sentidos, sem ficar voltando', async () => {
    const pc = tela(false, 'max_cortes', 50), celular = tela(true, 'max_cortes', 50);
    await consultar(pc); await consultar(celular);
    celular.mexer(12); await passar(400); await consultar(pc);
    expect(pc.valor).toBe(12);
    pc.mexer(30); await passar(400); await consultar(celular);
    expect(celular.valor).toBe(30);
    await consultar(pc, celular); await consultar(pc, celular);
    expect(app.publicados).toEqual([{ max_cortes: 50 }, { max_cortes: 12 }, { max_cortes: 30 }]);
  });

  it('um arraste publica só o ponto final', async () => {
    const pc = tela(false, 'enquadramento', { foco: 50 });
    await consultar(pc);
    for (let foco = 51; foco <= 80; foco += 1) { pc.mexer({ foco }); await passar(16); }
    await passar(400);
    expect(app.publicados).toEqual([{ enquadramento: { foco: 50 } }, { enquadramento: { foco: 80 } }]);
  });

  it('o que a pessoa acabou de mexer aqui não é trocado pelo que chega de lá', async () => {
    const pc = tela(false, 'foco', 'a');
    await consultar(pc);
    app.estado.valores.foco = 'do celular'; app.estado.versao += 1;
    pc.mexer('digitando no PC');
    await consultar(pc); await passar(400);
    expect(pc.valor).toBe('digitando no PC');
    expect(app.estado.valores.foco).toBe('digitando no PC');
  });

  it('um valor no meio da digitação não sai, nem é trocado pelo anterior', async () => {
    const pc = tela(false, 'ignorar_inicio', 10, aceita.preferencia(so.numero(0)));
    await consultar(pc);
    pc.mexer(''); await passar(400); await consultar(pc);
    expect(pc.valor).toBe('');
    pc.mexer('45'); await passar(400);
    expect(app.publicados).toEqual([{ ignorar_inicio: 10 }, { ignorar_inicio: 45 }]);
  });

  it('sem rede, a mudança sai quando o app volta a responder; recusada, não é repetida', async () => {
    const celular = tela(true, 'foco', '');
    await consultar(celular);
    app.falhar('rede');
    celular.mexer('risadas'); await passar(400);
    app.falhar(null);
    await consultar(celular); await passar(400);
    expect(app.estado.valores.foco).toBe('risadas');
    app.falhar(403);
    celular.mexer('outra'); await passar(400);
    const pedidos = fetch.mock.calls.length;
    await consultar(celular); await consultar(celular);
    expect(fetch.mock.calls.length).toBe(pedidos);
  });

  it('app reaberto com a tela aberta: o PC preenche de novo', async () => {
    const pc = tela(false, 'modo', 'hibrido'), celular = tela(true, 'modo', 'hibrido');
    await consultar(pc, celular);
    pc.mexer('contexto'); await passar(400); await consultar(celular);
    app.reabrir();
    await consultar(celular); await consultar(pc); await consultar(celular);
    expect([pc.valor, celular.valor, app.estado.valores.modo]).toEqual(['contexto', 'contexto', 'contexto']);
  });

  it('app reaberto: o que só o servidor escreve não sai daqui, e não leva o resto junto', async () => {
    const remoto = servidor();
    remoto.estado.valores = { marca_salva: { cor: 'ciano' } };
    const pc = tela(false, 'modo', 'picos');
    const marca = vi.fn();
    pc.painel.registrar('marca_salva', { aceitar: v => v, mudar: marca });
    remoto.estado.versao = 1;
    pc.painel.conferir(remoto.versao());
    await vi.advanceTimersByTimeAsync(1000);
    expect(marca).toHaveBeenCalledWith({ cor: 'ciano' });
    remoto.reabrir();
    pc.painel.conferir(remoto.versao());
    await vi.advanceTimersByTimeAsync(1000);
    expect(remoto.publicados.at(-1)).toEqual({ modo: 'picos' });
    expect(remoto.estado.valores).toEqual({ modo: 'picos' });
  });

  it('sem a versão no status, nada é pedido', async () => {
    const pc = tela(false, 'modo', 'hibrido');
    pc.painel.conferir(undefined); pc.painel.buscar(); pc.mexer('picos'); await passar(400);
    expect(fetch).not.toHaveBeenCalled();
  });

  it('link pela metade espera; link inteiro, arquivo do PC e campo vazio valem', () => {
    for (const inteiro of ['', 'https://www.twitch.tv/videos/1', 'youtu.be/abc', 'C:\\videos\\live.mp4', '\\\\nas\\live.mp4', 'https://site.exemplo/v/1']) expect(aceita.video(inteiro)).toBe(inteiro);
    for (const metade of ['h', 'https://www.tw', 'https://site.exemplo', undefined]) expect(aceita.video(metade)).toBeUndefined();
    expect([ehArquivo('D:/a.mp4'), ehArquivo('https://a.b/c')]).toEqual([true, false]);
  });
});
