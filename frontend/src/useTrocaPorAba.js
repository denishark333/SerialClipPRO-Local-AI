import { useEffect, useRef, useState } from 'react';
import { apiFetch } from './api';

/**
 * Abas em que abrir já é escolher (a IA da curadoria, quem transcreve): troca o provedor em uso pela `rota`.
 * `trocar(escolher)` recebe o estado mais novo e devolve o provedor da aba; sem chave ou conta guardada, nada, e a
 * aba só mostra como começar. Cliques seguidos valem na ordem, e o último fica.
 */
export function useTrocaPorAba(rota, info, aoTrocar) {
  const [erro, setErro] = useState('');
  // A última resposta do backend e a fila das trocas.
  const atual = useRef(null);
  const fila = useRef(Promise.resolve());
  useEffect(() => { atual.current = info; }, [info]);

  function trocar(escolher) {
    setErro('');
    fila.current = fila.current.then(async () => {
      const dados = atual.current;
      const provedor = dados && escolher(dados);
      if (!provedor || provedor === dados.provedor) return;
      try {
        const novo = await (await apiFetch(rota, {
          method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ provedor }),
        })).json();
        atual.current = novo;
        aoTrocar(novo);
      } catch (e) { setErro(e.message); }
    });
  }
  return { erro, trocar };
}
