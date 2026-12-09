import { useEffect, useLayoutEffect, useState } from 'react';

// Estúdio na horizontal: só no modo Compacto em tela larga (a partir de 1280 px). Uma regra só
// para o Pipeline e a Revisão de Cortes.
const CONSULTA = '(min-width: 1280px)';

/** true enquanto a janela tiver largura para o Estúdio na horizontal. */
export function useTelaLarga() {
  const [larga, setLarga] = useState(() => typeof window !== 'undefined' && Boolean(window.matchMedia?.(CONSULTA).matches));
  useEffect(() => {
    const consulta = window.matchMedia?.(CONSULTA);
    if (!consulta) return undefined;
    const mudar = () => setLarga(consulta.matches);
    consulta.addEventListener('change', mudar);
    return () => consulta.removeEventListener('change', mudar);
  }, []);
  return larga;
}

/** Largura interna do elemento, acompanhando a janela. Medida antes da pintura: nada pula (CLS). */
export function useLargura(ref, ativo = true) {
  const [largura, setLargura] = useState(0);
  useLayoutEffect(() => {
    const elemento = ref.current;
    if (!ativo || !elemento || typeof ResizeObserver === 'undefined') return undefined;
    const medir = () => setLargura(elemento.clientWidth);
    medir();
    const observador = new ResizeObserver(medir);
    observador.observe(elemento);
    return () => observador.disconnect();
  }, [ref, ativo]);
  return largura;
}
