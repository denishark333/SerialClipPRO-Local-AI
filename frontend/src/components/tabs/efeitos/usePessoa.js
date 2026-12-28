import { useCallback, useEffect, useMemo, useRef, useState } from 'react';

import { apiFetch } from '../../../api';
import { porTras } from '../../../textoAnimado';
import { criarRecorte, lerBloco } from '../../studio/recorteDaPessoa';

/** Tempo sem mexer no bloco antes de pedir o recorte, e entre uma pergunta e outra enquanto ele não acaba (ms). */
const ESPERA = 350;
const INTERVALO = 700;
/** Segundos de recorte guardados para a prévia: perto de 100 MB. Do que passar disso, ela mostra o texto na frente. */
const MAXIMO_NA_PREVIA = 60;
/** Quantos trechos o app aceita de uma vez. */
const MAXIMO_DE_TRECHOS = 200;

/** Os trechos [n, início, fim] dos efeitos que passam por trás da pessoa, o do escolhido primeiro. */
export const trechosPorTras = (efeitos, ativo, inicio, fim) => efeitos.map((e, n) => [n, Math.max(inicio, e.inicio), Math.min(fim, e.fim)])
  .filter(([n, de, ate]) => efeitos[n].tipo === 'animado' && porTras(efeitos[n].movimento) && ate > de)
  .sort(([a], [b]) => (b === ativo) - (a === ativo) || a - b);

/**
 * O recorte da pessoa para os textos que passam por trás dela. Pede só os ``pedidos`` ([[chave, início, fim]], na ordem de importância) e
 * acompanha até acabar; fechada a tela, o app para sozinho. ``andamento[chave]``: { progresso, pronto, pessoa, cabeca } de cada um.
 * ``enquadramento``: o que mudou na Revisão e ainda não foi aplicado (config), ou nada.
 */
export function usePessoa({ corte, pedidos, visivel, enquadramento = null }) {
  const [estado, setEstado] = useState({ andamento: {}, falhou: false });
  const [previa, setPrevia] = useState({ recorte: null, taxa: 30, passo: 1, blocos: new Map() });
  const guardada = useRef(previa);
  const [tentativa, setTentativa] = useState(0);
  const tentada = useRef(0);
  const pedido = JSON.stringify([pedidos.slice(0, MAXIMO_DE_TRECHOS), enquadramento]);

  useEffect(() => {
    const [trechos, enquadrado] = JSON.parse(pedido);
    if (!visivel || !trechos.length) return undefined;
    const controle = new AbortController();
    const { signal } = controle;
    let espera;
    const carregar = async ({ recorte, taxa, passo, prontos, trechos: dele }) => {
      const precisa = [...new Set(dele.flatMap(trecho => trecho.blocos))].slice(0, MAXIMO_NA_PREVIA);
      const mesma = guardada.current.recorte === recorte;
      const blocos = new Map(mesma ? [...guardada.current.blocos].filter(([n]) => precisa.includes(n)) : []);
      const faltam = precisa.filter(n => prontos.includes(n) && !blocos.has(n));
      if (mesma && !faltam.length) return;
      for (const n of faltam) {
        const resposta = await apiFetch(`/revisao/clips/${corte.id}/pessoa/${recorte}/${n}?passo=${passo}`, { signal });
        blocos.set(n, lerBloco(await resposta.arrayBuffer()));
        guardada.current = { recorte, taxa, passo, blocos: new Map(blocos) };
        setPrevia(guardada.current);
      }
    };
    const perguntar = async () => {
      try {
        const deNovo = tentada.current !== tentativa;
        tentada.current = tentativa;
        const resposta = await apiFetch(`/revisao/clips/${corte.id}/pessoa`, { method: 'POST', signal, headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ trechos: trechos.map(([, de, ate]) => [de, ate]), de_novo: deNovo, ...(enquadrado && { enquadramento: enquadrado }) }) });
        const dados = await resposta.json();
        setEstado({ falhou: dados.falhou, andamento: Object.fromEntries(trechos.map(([n, de, ate], k) => [n, { ...dados.trechos[k], de, ate }])) });
        await carregar(dados);
        if (!dados.falhou && dados.trechos.some(trecho => !trecho.pronto)) espera = setTimeout(perguntar, INTERVALO);
      } catch (erro) {
        if (erro?.name !== 'AbortError') setEstado(atual => ({ ...atual, falhou: true }));
      }
    };
    espera = setTimeout(perguntar, ESPERA);
    return () => { controle.abort(); clearTimeout(espera); };
  }, [pedido, visivel, corte.id, tentativa]);

  const recorte = useMemo(() => {
    const janelas = Object.values(estado.andamento).filter(trecho => trecho.pessoa).map(({ de, ate }) => [de, ate]);
    return janelas.length && previa.blocos.size ? criarRecorte({ ...previa, janelas }) : null;
  }, [estado, previa]);
  const tentarDeNovo = useCallback(() => { setEstado(atual => ({ ...atual, falhou: false })); setTentativa(n => n + 1); }, []);
  return { ...estado, recorte, tentarDeNovo };
}
