import { useCallback, useEffect, useRef, useState } from 'react';
import { API_BASE_URL, apiFetch } from './api';
import { idiomaAtual, traduzir } from './i18n/traduzir';
import { NO_CELULAR, NO_IPHONE } from './noCelular';

// Modo Livre (core/livre.py): os takes e a montagem vêm do backend; os envios em curso ficam aqui, no App, para
// trocar de aba não interromper nenhum.

/** O que a Galeria guarda como origem de um vídeo montado aqui, no lugar do endereço (core/livre.py, ORIGEM). */
export const ORIGEM_LIVRE = 'modo-livre';
/** O que a janela de escolher arquivos mostra: vídeos, e as extensões que o Windows não reconhece como um. No celular, só "vídeo":
 * assim ele abre direto a galeria e a câmera. No iPhone, com só "vídeo" o Safari converte cada um antes de entregar, e a pessoa
 * espera duas vezes; pedindo imagem junto, ele entrega o original. Uma foto escolhida por engano é recusada (/livre/cabe). */
export const ACEITA_VIDEO = NO_IPHONE ? 'video/*,image/*' : NO_CELULAR ? 'video/*' : 'video/*,.mp4,.mov,.m4v,.mkv,.webm,.avi,.ts,.flv';
/** Os passos da montagem, na ordem em que acontecem. */
export const PASSOS_LIVRE = ['silencios', 'juntar', 'legenda', 'achar', 'cenas', 'salvar'];

/** Quanto esperar (ms) antes de cada nova tentativa de um envio interrompido: o Wi-Fi do celular demora a voltar. */
const ESPERAS = NO_CELULAR ? [1500, 4000, 8000] : [];

const VAZIO = { situacao: 'parado', takes: [], andamento: null, pronto: null, erro: '', maximo: 30 };
const t = (chave, variaveis) => traduzir(idiomaAtual(), chave, variaveis);

/** A lista com o item ``de`` no lugar ``para``. */
export function mover(lista, de, para) {
  const nova = [...lista];
  nova.splice(Math.max(0, Math.min(lista.length - 1, para)), 0, ...nova.splice(de, 1));
  return nova;
}

/** "21 s" ou "1 min 5 s". */
export function tempoCurto(segundos) {
  const total = Math.round(segundos);
  if (total < 60) return `${total} s`;
  return total % 60 ? `${Math.floor(total / 60)} min ${total % 60} s` : `${total / 60} min`;
}

/** A conexão caiu com o take no meio: no celular, quase sempre a tela apagou ou a pessoa trocou de app. */
class EnvioInterrompido extends Error {
  constructor() { super(t(NO_CELULAR ? 'livre.envioCaiuCelular' : 'api.semConexao')); }
}

/** Manda o arquivo cru; o fetch não conta o quanto já foi, e um take de celular pode ter centenas de MB. */
function mandar(arquivo, chave, aoProgresso, guardarPedido) {
  return new Promise((resolver, recusar) => {
    const pedido = new XMLHttpRequest();
    guardarPedido(pedido);
    pedido.open('POST', `${API_BASE_URL}/livre/takes?nome=${encodeURIComponent(arquivo.name)}&envio=${chave}`);
    pedido.setRequestHeader('Content-Type', 'application/octet-stream');
    pedido.upload.onprogress = ({ loaded, total }) => { if (total) aoProgresso(Math.floor(loaded / total * 100)); };
    pedido.onload = () => {
      let dados = {};
      try { dados = JSON.parse(pedido.responseText); } catch { /* resposta sem explicação: vale a frase abaixo */ }
      if (pedido.status >= 200 && pedido.status < 300) resolver(dados);
      // 400: o app cansou de esperar o resto do arquivo.
      else if (pedido.status === 400) recusar(new EnvioInterrompido());
      else recusar(new Error(typeof dados.detail === 'string' ? dados.detail : t('api.erroHttp', { status: pedido.status })));
    };
    pedido.onerror = () => recusar(new EnvioInterrompido());
    pedido.onabort = () => resolver(null);
    pedido.send(arquivo);
  });
}

/** 32 letras e números ao acaso. O crypto.randomUUID não existe numa página sem HTTPS, como a do celular. */
const novaChave = () => Array.from(crypto.getRandomValues(new Uint8Array(16)), n => n.toString(16).padStart(2, '0')).join('');

/** O estado do Modo Livre e as ações dele. ``aberta``: a aba está na tela (fora dela, só os envios continuam). */
export function useLivre(aberta) {
  const [estado, setEstado] = useState(VAZIO);
  const [envios, setEnvios] = useState([]);   // {chave, nome, pct, erro, deNovo}
  const fila = useRef([]);
  const interrompidos = useRef([]);   // os que podem ser mandados de novo, com o arquivo
  const enviando = useRef(null);
  // Uma consulta que saiu antes de uma operação não pode desfazer na tela o que ela mudou.
  const vez = useRef(0);
  const guardar = useCallback(dados => {
    if (Array.isArray(dados?.takes)) setEstado(atual => JSON.stringify(atual) === JSON.stringify(dados) ? atual : dados);
  }, []);
  // Enquanto o vídeo é montado, ou refeito com outra cena, a tela pergunta mais vezes.
  const montando = estado.situacao === 'montando' || Boolean(estado.pronto?.mudando);
  useEffect(() => {
    if (!aberta) return undefined;
    let valendo = true;
    let espera;
    const consultar = async () => {
      const minha = vez.current;
      try {
        const dados = await (await apiFetch('/livre')).json();
        if (valendo && minha === vez.current) guardar(dados);
      } catch { /* o Monitoramento já avisa quando o app não responde */ }
      if (valendo) espera = setTimeout(consultar, montando ? 700 : 2000);
    };
    consultar();
    return () => { valendo = false; clearTimeout(espera); };
  }, [aberta, montando, guardar]);

  const pedir = useCallback(async (caminho, method = 'POST', corpo = undefined) => {
    vez.current += 1;
    try {
      guardar(await (await apiFetch(`/livre${caminho}`, { method,
        ...(corpo !== undefined && { headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(corpo) }) })).json());
    } finally { vez.current += 1; }
  }, [guardar]);

  const mudarEnvio = useCallback((chave, mudanca) => setEnvios(lista => lista.map(e => e.chave === chave ? { ...e, ...mudanca } : e)), []);
  const tirarEnvio = useCallback(chave => {
    fila.current = fila.current.filter(envio => envio.chave !== chave);
    interrompidos.current = interrompidos.current.filter(envio => envio.chave !== chave);
    if (enviando.current?.chave === chave) {
      enviando.current.tirado = true;
      enviando.current.pedido?.abort();
    }
    setEnvios(lista => lista.filter(envio => envio.chave !== chave));
  }, []);
  // Um de cada vez: os takes entram na lista na ordem em que foram escolhidos.
  const andar = useCallback(async () => {
    if (enviando.current) return;
    while (fila.current.length) {
      const envio = fila.current.shift();
      const { chave, arquivo } = envio;
      enviando.current = { chave };
      try {
        // Recusado com o envio andando, o navegador só diria que a conexão caiu: a pergunta vem antes.
        const { recebido } = await (await apiFetch(`/livre/cabe?nome=${encodeURIComponent(arquivo.name)}&tamanho=${arquivo.size}&envio=${chave}`)
          .catch(erro => { throw erro.cause ? new EnvioInterrompido() : erro; })).json();
        if (enviando.current.tirado) continue;
        const dados = !recebido && await mandar(arquivo, chave, pct => mudarEnvio(chave, { pct }), pedido => { enviando.current.pedido = pedido; });
        vez.current += 1;
        if (dados) guardar(dados);
        setEnvios(lista => lista.filter(envio => envio.chave !== chave));
      } catch (erro) {
        const deNovo = erro instanceof EnvioInterrompido;
        const espera = deNovo && !document.hidden && ESPERAS[envio.tentativas ?? 0];
        if (espera) {
          envio.tentativas = (envio.tentativas ?? 0) + 1;
          mudarEnvio(chave, { pct: 0 });
          await new Promise(pronto => { setTimeout(pronto, espera); });
          if (!enviando.current.tirado) fila.current.unshift(envio);
          continue;
        }
        if (!deNovo) {
          mudarEnvio(chave, { erro: erro.message });
          continue;
        }
        // Sem conexão, os próximos cairiam também: todos esperam juntos, e a ordem escolhida não muda.
        const parados = [...(enviando.current.tirado ? [] : [envio]), ...fila.current.splice(0)];
        interrompidos.current.push(...parados);
        parados.forEach(parado => mudarEnvio(parado.chave, { erro: erro.message, deNovo }));
      }
    }
    enviando.current = null;
  }, [guardar, mudarEnvio]);
  const enviar = useCallback(arquivos => {
    const novos = [...arquivos].map(arquivo => ({ chave: novaChave(), arquivo }));
    fila.current.push(...novos);
    setEnvios(lista => [...lista, ...novos.map(({ chave, arquivo }) => ({ chave, nome: arquivo.name, pct: 0, erro: '', deNovo: false }))]);
    return andar();
  }, [andar]);
  /** Manda de novo, do começo, os takes que a conexão interrompeu. */
  const enviarDeNovo = useCallback(() => {
    const voltam = interrompidos.current.splice(0);
    const chaves = voltam.map(({ chave }) => chave);
    fila.current.unshift(...voltam.map(({ chave, arquivo }) => ({ chave, arquivo })));
    setEnvios(lista => lista.map(e => chaves.includes(e.chave) ? { ...e, pct: 0, erro: '', deNovo: false } : e));
    return andar();
  }, [andar]);
  // A pessoa desbloqueou o celular ou voltou para o app: o que caiu continua sozinho.
  useEffect(() => {
    if (!NO_CELULAR) return undefined;
    const voltou = () => { if (!document.hidden && interrompidos.current.length) enviarDeNovo(); };
    document.addEventListener('visibilitychange', voltou);
    return () => document.removeEventListener('visibilitychange', voltou);
  }, [enviarDeNovo]);

  const ordenar = useCallback(takes => {
    setEstado(atual => ({ ...atual, takes }));   // a ordem nova já aparece; o servidor confirma em seguida
    return pedir('/ordem', 'PUT', { ids: takes.map(({ id }) => id) });
  }, [pedir]);
  /** A cena ``numero`` do jeito pedido, num quadro do vídeo; não muda nada nele. */
  const amostra = useCallback(async (numero, escolha) => (await apiFetch(`/livre/cenas/${numero}/amostra`, {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(escolha) })).blob(), []);
  /** Guarda no app uma foto para as cenas deste vídeo e devolve o nome dela. */
  const enviarFoto = useCallback(async arquivo => (await (await apiFetch('/livre/fotos', {
    method: 'POST', headers: { 'Content-Type': 'application/octet-stream' }, body: arquivo })).json()).foto, []);
  return { estado, envios, enviar, enviarDeNovo, tirarEnvio, ordenar, pedir, amostra, enviarFoto };
}
