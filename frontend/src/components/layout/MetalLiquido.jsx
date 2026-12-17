// O metal das chapas do topo (classe .chapa, no index.css). O filtro ondula as faixas que correm: é o que
// dá o aspecto líquido. Só CSS e SVG, leve o bastante para correr enquanto o app gera os cortes.
export function MetalLiquido() {
  return <span aria-hidden="true" className="chapa-metal"><i /></span>;
}

/** O filtro das chapas: uma vez só na página. */
export function FiltroMetalLiquido() {
  return (
    <svg aria-hidden="true" focusable="false" className="absolute h-0 w-0">
      <filter id="metal-liquido" x="0" y="0" width="100%" height="100%" colorInterpolationFilters="sRGB">
        <feTurbulence type="fractalNoise" baseFrequency="0.014 0.045" numOctaves="2" seed="4" result="ondas" />
        <feDisplacementMap in="SourceGraphic" in2="ondas" scale="46" xChannelSelector="R" yChannelSelector="G" />
      </filter>
    </svg>
  );
}
