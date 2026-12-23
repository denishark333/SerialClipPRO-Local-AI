import { useEffect, useRef } from 'react';
import { NO_CELULAR } from './noCelular';

/** No celular, o Voltar do aparelho retorna à página anterior do app, em vez de sair dele. */
export function useVoltarNoCelular(pagina, irPara, ativo = NO_CELULAR) {
  const atual = useRef(pagina);
  const ir = useRef(irPara);
  useEffect(() => { ir.current = irPara; });
  useEffect(() => {
    if (!ativo) return undefined;
    window.history.replaceState({ pagina: atual.current }, '');
    const voltar = evento => {
      if (!evento.state?.pagina) return;
      atual.current = evento.state.pagina;
      ir.current(evento.state.pagina);
    };
    window.addEventListener('popstate', voltar);
    return () => window.removeEventListener('popstate', voltar);
  }, [ativo]);
  useEffect(() => {
    if (!ativo || atual.current === pagina) return;
    atual.current = pagina;
    window.history.pushState({ pagina }, '');
  }, [ativo, pagina]);
}
