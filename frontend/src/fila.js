import { useCallback, useEffect, useRef, useState } from 'react';
import { apiFetch } from './api';
import { configParaEnquadramento, enquadramentoParaConfig } from './components/studio/enquadramento';
import { formatarTempo, plataformaDoLink, trechosDoPedido } from './opcoesPipeline';

// Fila de vídeos (core/fila.py): o estado que vem do backend e os campos onde a pessoa prepara os vídeos.

export const CAMPOS_INICIAIS = 3;
export const LIMITE_CAMPOS = 10;
/** O que cada vídeo escolhe para si; o que ele não escolheu segue as escolhas do Pipeline. */
export const ESCOLHAS = ['modoCuradoria', 'maxCortes', 'ignorarInicio', 'limiteAmostras', 'termosJogo', 'idioma', 'foco'];

const PARADA = { itens: [], rodando: false, em_curso: null, esperando: null, pausar_depois: false, parando: false,
  posicao: 0, total: 0, pausa: null, rodada: { feitos: 0, cortes: 0, falhas: 0 } };

// O começo é próprio de cada tela aberta: o PC e o celular criam campos na mesma lista.
const DESTA_TELA = Math.random().toString(36).slice(2, 8);
let ultimaChave = 0;
/** Um campo vazio. ``enquadramento`` null: vale o que está salvo no Modo Estúdio do Pipeline. */
export function campoNovo() {
  return { chave: `${DESTA_TELA}-${++ultimaChave}`, entrada: '', erro: '', escolhas: {}, enquadramento: null, trechos: [], juntar: false, videos: [] };
}

export function rascunhosIniciais() {
  const campos = Array.from({ length: CAMPOS_INICIAIS }, campoNovo);
  return { campos, ativo: campos[0].chave, edicao: null };
}

/** O campo que o carrossel, as escolhas e o Modo Estúdio mostram: o vídeo sendo ajustado, ou o campo ativo. */
export const campoAtual = ({ campos, ativo, edicao }) => edicao?.campo ?? campos.find(campo => campo.chave === ativo) ?? campos[0];

/** Outro vídeo no campo: os trechos marcados eram do anterior. As escolhas ficam. */
export const comEntrada = (campo, entrada) => campo.entrada === entrada ? campo
  : { ...campo, entrada, erro: '', trechos: [], juntar: false, videos: [] };

/** Um vídeo da lista de volta a um campo, para ajustar. */
export function campoDoItem({ entrada, opcoes, enquadramento }) {
  const trechos = (opcoes.trechos || []).map(({ inicio, fim, fonte }) =>
    ({ inicio: formatarTempo(inicio), fim: formatarTempo(fim), ...(fonte && fonte !== entrada && { fonte }) }));
  return {
    ...campoNovo(), entrada, enquadramento: configParaEnquadramento(enquadramento),
    escolhas: Object.fromEntries(Object.entries({
      modoCuradoria: opcoes.modo_curadoria, maxCortes: opcoes.max_cortes, ignorarInicio: opcoes.ignorar_inicio_segundos,
      limiteAmostras: opcoes.limite_amostras, termosJogo: opcoes.termos_jogo, idioma: opcoes.idioma, foco: opcoes.foco,
    }).filter(([, valor]) => valor !== undefined)),
    trechos, juntar: Boolean(opcoes.juntar), videos: [...new Set(trechos.map(trecho => trecho.fonte).filter(Boolean))],
  };
}

/** O pedido de um campo para /fila/itens, ou {erro} com o motivo dos trechos (como no Iniciar do Pipeline). */
export function pedidoDoCampo(campo, padrao) {
  const o = { ...padrao, ...campo.escolhas };
  const manual = o.modoCuradoria === 'manual' ? trechosDoPedido(campo.trechos, campo.juntar) : null;
  if (manual?.erro) return { erro: manual.erro };
  return { corpo: {
    entrada: campo.entrada.trim(), max_cortes: Number(o.maxCortes), ignorar_inicio_segundos: Number(o.ignorarInicio),
    modo_curadoria: o.modoCuradoria, termos_jogo: o.termosJogo, limite_amostras: Number(o.limiteAmostras),
    idioma: o.idioma, foco: o.foco,
    ...(manual && { trechos: manual.trechos, juntar: campo.juntar }),
    ...(campo.enquadramento && { enquadramento: enquadramentoParaConfig(campo.enquadramento) }),
  } };
}

const PENDENTES = ['aguardando', 'processando'];
/** Os vídeos da fila atual, com o número de cada um; os de uma fila que já tinha terminado não contam. */
export const filaAtual = ({ itens }) => itens.filter(({ anterior }) => !anterior).map((item, i) => ({ item, numero: i + 1 }));
export const estaPendente = ({ estado }) => PENDENTES.includes(estado);

/** Todos os vídeos da lista já rodaram, com cortes ou com problema. */
export const filaTerminou = ({ rodando, itens }) => !rodando && itens.length > 0
  && !itens.some(estaPendente);

/** Nome curto de um vídeo: o arquivo sem a pasta, ou o link sem "https://www.". */
export function nomeDoVideo(entrada) {
  if (plataformaDoLink(entrada) || /^https?:/i.test(entrada)) return entrada.trim().replace(/^https?:\/\//i, '').replace(/^www\./i, '');
  return entrada.split(/[\\/]/).pop() || entrada;
}

/** O estado da fila, consultado enquanto o app está aberto, e ``pedir`` para mandar uma operação. */
export function useFila() {
  const [estado, setEstado] = useState(PARADA);
  // Uma consulta que saiu antes de uma operação não pode desfazer na tela o que ela mudou.
  const vez = useRef(0);
  const guardar = useCallback(dados => setEstado(atual => JSON.stringify(atual) === JSON.stringify(dados) ? atual : dados), []);
  useEffect(() => {
    let valendo = true;
    let espera;
    const consultar = async () => {
      const minha = vez.current;
      try {
        const dados = await (await apiFetch('/fila')).json();
        if (valendo && minha === vez.current && Array.isArray(dados?.itens)) guardar(dados);
      } catch { /* o Monitoramento já avisa quando o app não responde */ }
      if (valendo) espera = setTimeout(consultar, 1500);
    };
    consultar();
    return () => { valendo = false; clearTimeout(espera); };
  }, [guardar]);
  const pedir = useCallback(async (caminho, corpo, method = 'POST') => {
    vez.current += 1;
    try {
      const resposta = await apiFetch(`/fila${caminho}`, { method,
        ...(corpo !== undefined && { headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(corpo) }) });
      const dados = await resposta.json();
      guardar(dados);
      return dados;
    } finally { vez.current += 1; }
  }, [guardar]);
  return { estado, pedir };
}
