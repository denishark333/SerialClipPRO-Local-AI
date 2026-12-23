import { useEffect, useState } from 'react';

/** true enquanto a janela atender à consulta de mídia. */
export function useConsultaDeTela(consulta) {
  const [atende, setAtende] = useState(() => typeof window !== 'undefined' && Boolean(window.matchMedia?.(consulta).matches));
  useEffect(() => {
    const midia = window.matchMedia?.(consulta);
    if (!midia) return undefined;
    const mudar = () => setAtende(midia.matches);
    midia.addEventListener('change', mudar);
    return () => midia.removeEventListener('change', mudar);
  }, [consulta]);
  return atende;
}

// Celular em pé. A janela do app no PC nunca chega a esta largura (mínimo de 960 px, em desktop.py). É a mesma
// medida do max-md do Tailwind.
export const useTelaPequena = () => useConsultaDeTela('(max-width: 767px)');
