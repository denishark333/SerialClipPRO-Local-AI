import { useMemo } from 'react';
import { LEVA_RABISCOS, RABISCOS_POR_LEVA } from '../../../efeitosCorte';

/** Os rabiscos da leva ``leva`` da Raiva: cunhas brancas saindo das bordas para perto do meio (em % da
 *  tela), sorteadas sempre do mesmo jeito para a mesma leva. */
function rabiscosDaLeva(leva) {
  let semente = (leva * 9301 + 49297) % 233280;
  const sorteio = () => { semente = (semente * 9301 + 49297) % 233280; return semente / 233280; };
  return Array.from({ length: RABISCOS_POR_LEVA }, () => {
    const lado = Math.floor(sorteio() * 4);
    const [x0, y0] = lado === 0 ? [sorteio() * 100, 0] : lado === 1 ? [sorteio() * 100, 100] : lado === 2 ? [0, sorteio() * 100] : [100, sorteio() * 100];
    const [ax, ay] = [50 + (sorteio() - .5) * 36, 50 + (sorteio() - .5) * 30];
    const [dx, dy] = [ax - x0, ay - y0];
    const distancia = Math.hypot(dx, dy) || 1;
    const comprimento = (0.22 + sorteio() * 0.2) * distancia;
    const [ux, uy] = [dx / distancia, dy / distancia];
    const base = 0.6 + sorteio() * 0.6;
    return `M${x0 - uy * base} ${y0 + ux * base}L${x0 + uy * base} ${y0 - ux * base}L${x0 + ux * comprimento} ${y0 + uy * comprimento}Z`;
  });
}

/** Prévia aproximada da Raiva por cima do vídeo: o vermelho (multiplicar), as bordas escuras e uma leva de
 *  rabiscos brancos saindo das bordas, sorteada de novo a cada ~0,1 s do vídeo, como no corte. */
export function PreviaRaiva({ instante }) {
  const leva = Math.floor(instante / LEVA_RABISCOS);
  const rabiscos = useMemo(() => rabiscosDaLeva(leva), [leva]);
  return <div aria-hidden="true" data-testid="previa-raiva" className="pointer-events-none absolute inset-0">
    <div className="absolute inset-0 mix-blend-multiply" style={{ background: '#ff3b47', opacity: 0.6 }} />
    <div className="absolute inset-0" style={{ background: 'radial-gradient(ellipse at center, transparent 45%, rgba(0,0,0,.55) 100%)' }} />
    <svg viewBox="0 0 100 100" preserveAspectRatio="none" className="absolute inset-0 h-full w-full">
      {rabiscos.map(d => <path key={d} d={d} fill="#fff" fillOpacity=".9" />)}
    </svg>
  </div>;
}
