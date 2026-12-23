import { useEffect, useRef } from 'react';
import { apiFetch } from './api';
import { NO_CELULAR } from './noCelular';
import { plataformaDoLink } from './opcoesPipeline';

// Os controles do Pipeline, do enquadramento e da Fila, iguais no PC e no celular (core/painel.py). Cada tela
// publica o que a pessoa mudou e recebe o que mudou na outra. O /status, consultado a cada segundo, traz a versão:
// só quando ela muda há algo para buscar.

const ESPERA = 250; // Junta a digitação e o arraste numa publicação só.
// O que está salvo quem diz é o servidor (core/painel.py): as telas só recebem.
const SO_DO_SERVIDOR = ['estudio_salvo', 'marca_salva'];

function criarPainel(noCelular) {
  const controles = new Map();
  let sessao = null, versao = 0, ocupado = false, espera = null;
  let publicado = {}; // O que o servidor tem de cada controle, em JSON.

  const jsonDe = (controle, valor) => {
    const aceito = valor === undefined ? undefined : controle.aceitar(valor);
    return aceito === undefined ? undefined : JSON.stringify(aceito);
  };
  // O servidor recém-aberto não tem nada: quem preenche é o PC, com as escolhas lembradas. O celular só publica
  // o que a pessoa mudar nele.
  const conhecido = (chave, controle) => publicado[chave] ?? (noCelular ? controle.inicial : undefined);
  const mudou = (chave, controle) => !SO_DO_SERVIDOR.includes(chave) && controle.json !== undefined && controle.json !== controle.recusado
    && controle.json !== conhecido(chave, controle);
  const temMudanca = () => sessao !== null && [...controles].some(([chave, controle]) => mudou(chave, controle));
  const agendar = () => { clearTimeout(espera); espera = setTimeout(publicar, ESPERA); };

  function aplicar(controle, valor) {
    const json = jsonDe(controle, valor);
    if (json === undefined || json === controle.json) return;
    controle.json = json;
    controle.mudar(controle.aceitar(valor));
  }

  function receber(dados) {
    if (dados.sessao === sessao && dados.versao < versao) return;
    if (dados.sessao !== sessao) {
      publicado = {};
      controles.forEach(controle => { controle.inicial = controle.json; });
    }
    ({ sessao, versao } = dados);
    for (const [chave, valor] of Object.entries(dados.valores)) {
      const json = JSON.stringify(valor);
      if (json === publicado[chave]) continue;
      const controle = controles.get(chave);
      // Mexido aqui e ainda não publicado: vale o daqui, que sai em seguida.
      const pendente = controle && chave in publicado && mudou(chave, controle);
      publicado[chave] = json;
      if (controle && !pendente) aplicar(controle, valor);
    }
  }

  async function pedir(opcoes) {
    if (ocupado) return;
    ocupado = true;
    try { receber(await (await apiFetch('/painel', opcoes)).json()); }
    finally { ocupado = false; }
    if (temMudanca()) agendar();
  }
  const buscar = () => pedir().catch(() => { /* a próxima consulta do status tenta de novo */ });

  async function publicar() {
    if (!sessao || ocupado) return;
    const saindo = [...controles].filter(([chave, controle]) => mudou(chave, controle)).map(([chave, controle]) => [chave, controle, controle.json]);
    if (!saindo.length) return;
    try {
      const corpo = JSON.stringify({ mudancas: Object.fromEntries(saindo.map(([chave, , json]) => [chave, JSON.parse(json)])) });
      const antes = publicado;
      publicado = { ...publicado, ...Object.fromEntries(saindo.map(([chave, , json]) => [chave, json])) };
      try {
        await pedir({ method: 'POST', headers: { 'Content-Type': 'application/json' }, body: corpo });
      } catch (erro) { publicado = antes; throw erro; }
    } catch (erro) {
      // Sem conexão, sai de novo quando o status voltar a responder. Recusado, o mesmo valor não é mandado outra vez.
      if (!erro.cause) saindo.forEach(([, controle, json]) => { controle.recusado = json; });
    }
  }

  return {
    /** A versão que veio no /status. Um app sem painel não manda nenhuma, e nada é compartilhado. */
    conferir(atual) {
      if (atual && atual !== `${sessao}:${versao}`) buscar();
      else if (atual && temMudanca()) agendar();
    },
    buscar: () => (sessao ? buscar() : undefined),
    valor: chave => (chave in publicado ? JSON.parse(publicado[chave]) : undefined),
    registrar(chave, controle) {
      controles.set(chave, controle);
      if (chave in publicado) aplicar(controle, JSON.parse(publicado[chave]));
      return () => { if (controles.get(chave) === controle) controles.delete(chave); };
    },
    atualizar(chave, valor) {
      const controle = controles.get(chave);
      const json = controle && jsonDe(controle, valor);
      if (json === undefined) return;
      controle.json = json;
      controle.inicial ??= json;
      if (sessao && mudou(chave, controle)) agendar();
    },
  };
}

export let painel = criarPainel(NO_CELULAR);
/** Só para os testes: um painel novo, como o de uma página recém-aberta. */
export function reiniciarPainel(noCelular = false) { painel = criarPainel(noCelular); return painel; }

/**
 * Liga um estado ao controle ``chave`` das outras telas abertas. ``aceitar`` confere um valor, daqui ou de lá, e
 * devolve undefined quando ele não serve (um campo no meio da digitação, por exemplo): esse não sai nem entra.
 * Sem ``chave``, o estado fica só nesta tela.
 */
export function useCompartilhado(chave, valor, mudar, aceitar = igual) {
  const funcoes = useRef({ mudar, aceitar });
  useEffect(() => { funcoes.current = { mudar, aceitar }; });
  useEffect(() => chave ? painel.registrar(chave, {
    mudar: novo => funcoes.current.mudar(novo), aceitar: novo => funcoes.current.aceitar(novo),
  }) : undefined, [chave]);
  useEffect(() => { if (chave) painel.atualizar(chave, valor); }, [chave, valor]);
}
const igual = valor => valor;

export const ehArquivo = texto => /^["']?([a-z]:[\\/]|\\\\)/i.test(String(texto ?? '').trim());
const videoCompleto = texto => typeof texto === 'string'
  && (!texto.trim() || ehArquivo(texto) || Boolean(plataformaDoLink(texto)) || /^https?:\/\/[^\s/]+\.[a-z]{2,}\/\S/i.test(texto.trim()));
/** O que cada controle aceita. Um link pela metade espera ficar completo. */
export const aceita = {
  // Os normalizadores das preferências leem texto.
  preferencia: normalizar => valor => normalizar(String(valor)),
  video: texto => (videoCompleto(texto) ? texto : undefined),
  trechos: valor => (videoCompleto(valor?.entrada) && Array.isArray(valor.lista) && Array.isArray(valor.videos) ? valor : undefined),
  enquadramento: valor => (valor?.webcam ? valor : undefined),
  fila: valor => (valor?.campos?.length && valor.campos.every(({ entrada }) => videoCompleto(entrada))
    && (!valor.edicao || videoCompleto(valor.edicao.campo?.entrada)) ? valor : undefined),
};
