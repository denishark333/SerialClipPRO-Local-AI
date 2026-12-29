import { useCallback, useEffect, useRef, useState } from 'react';
import { API_BASE_URL, apiFetch } from './api';
import { idiomaAtual, traduzir } from './i18n/traduzir';

// Modo Livre (core/livre.py): os takes e a montagem vêm do backend; os envios em curso ficam aqui, no App, para
// trocar de aba não interromper nenhum.

/** O que a Galeria guarda como origem de um vídeo montado aqui, no lugar do endereço (core/livre.py, ORIGEM). */
export const ORIGEM_LIVRE = 'modo-livre';
/** O que a janela de escolher arquivos mostra: vídeos, e as extensões que o Windows não reconhece como um. */
export const ACEITA_VIDEO = 'video/*,.mp4,.mov,.m4v,.mkv,.webm,.avi,.ts,.flv';
/** Os passos da montagem, na ordem em que acontecem. */
export const PASSOS_LIVRE = ['silencios', 'juntar', 'legenda', 'achar', 'cenas', 'salvar'];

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

/** Manda o arquivo cru; o fetch não conta o quanto já foi, e um take de celular pode ter centenas de MB. */
function mandar(arquivo, aoProgresso, guardarPedido) {
  return new Promise((resolver, recusar) => {
    const pedido = new XMLHttpRequest();
    guardarPedido(pedido);
    pedido.open('POST', `${API_BASE_URL}/livre/takes?nome=${encodeURIComponent(arquivo.name)}`);
    pedido.setRequestHeader('Content-Type', 'application/octet-stream');
    pedido.upload.onprogress = ({ loaded, total }) => { if (total) aoProgresso(Math.floor(loaded / total * 100)); };
    pedido.onload = () => {
      let dados = {};
      try { dados = JSON.parse(pedido.responseText); } catch { /* resposta sem explicação: vale a frase abaixo */ }
      if (pedido.status >= 200 && pedido.status < 300) resolver(dados);
      else recusar(new Error(typeof dados.detail === 'string' ? dados.detail : t('api.erroHttp', { status: pedido.status })));
    };
    pedido.onerror = () => recusar(new Error(t('api.semConexao')));
    pedido.onabort = () => resolver(null);
    pedido.send(arquivo);
  });
}

let ultimoEnvio = 0;

/** O estado do Modo Livre e as ações dele. ``aberta``: a aba está na tela (fora dela, só os envios continuam). */
export function useLivre(aberta) {
  const [estado, setEstado] = useState(VAZIO);
  const [envios, setEnvios] = useState([]);   // {chave, nome, pct, erro}
  const fila = useRef([]);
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
    if (enviando.current?.chave === chave) enviando.current.pedido?.abort();
    setEnvios(lista => lista.filter(envio => envio.chave !== chave));
  }, []);
  // Um de cada vez: os takes entram na lista na ordem em que foram escolhidos.
  const enviar = useCallback(async arquivos => {
    const novos = [...arquivos].map(arquivo => ({ chave: `envio-${++ultimoEnvio}`, arquivo }));
    if (!novos.length) return;
    fila.current.push(...novos);
    setEnvios(lista => [...lista, ...novos.map(({ chave, arquivo }) => ({ chave, nome: arquivo.name, pct: 0, erro: '' }))]);
    if (enviando.current) return;
    while (fila.current.length) {
      const { chave, arquivo } = fila.current.shift();
      enviando.current = { chave };
      try {
        const dados = await mandar(arquivo, pct => mudarEnvio(chave, { pct }), pedido => { enviando.current.pedido = pedido; });
        vez.current += 1;
        if (dados) guardar(dados);
        setEnvios(lista => lista.filter(envio => envio.chave !== chave));
      } catch (erro) { mudarEnvio(chave, { erro: erro.message }); }
    }
    enviando.current = null;
  }, [guardar, mudarEnvio]);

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
  return { estado, envios, enviar, tirarEnvio, ordenar, pedir, amostra, enviarFoto };
}
