import { useContext, useEffect, useRef } from 'react';

import { zoomNoInstante } from '../../falaNaCena';
import { FonteDoVideo } from './fonteDoVideo';
import { ZoomDaFala } from './zoomDaFala';

const LARGURA = 1080;

/** A parte da montagem em que a pessoa está (``area``: 'webcam' ou 'cheia', com ``altura`` pixels no corte): a imagem se aproxima dela
 *  junto com cada quadro do vídeo. */
export function AreaDaPessoa({ area, altura, children }) {
  const caixa = useRef(null);
  const fonte = useContext(FonteDoVideo);
  const zooms = useContext(ZoomDaFala);
  useEffect(() => {
    const daArea = zooms?.filter(zoom => zoom.area === area) ?? [];
    if (!fonte || !daArea.length) return undefined;
    const { style } = caixa.current;
    const sair = fonte.inscrever((_, instante) => {
      const zoom = daArea.find(z => instante >= z.inicio && instante < z.acaba);
      style.transform = zoom ? `scale(${zoomNoInstante(zoom, instante).toFixed(4)})` : '';
      if (zoom) style.transformOrigin = `${zoom.x / LARGURA * 100}% ${zoom.y / altura * 100}%`;
    });
    return () => { sair(); style.transform = ''; };
  }, [fonte, zooms, area, altura]);
  return <div ref={caixa} data-testid={`area-${area}`} className="absolute inset-0">{children}</div>;
}
