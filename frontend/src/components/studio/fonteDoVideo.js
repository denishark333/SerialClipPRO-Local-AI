import { createContext, useEffect, useState } from 'react';

import { NO_CELULAR } from '../../noCelular';

// Em cada editor só um vídeo toca. A lupa, os celulares e as montagens desenham os quadros dele (QuadroDoVideo):
// com um <video> para cada parte, o celular baixava e decodificava três ou mais cópias, fora de sincronia.
// No celular, as prévias ficam em até 30 quadros por segundo.
const INTERVALO = NO_CELULAR ? 30 : 0;

export const FonteDoVideo = createContext(null);

function criarFonteDoVideo() {
  const telas = new Set();
  let video = null;
  let parar = () => {};
  const desenhar = () => { if (video?.readyState >= 2) telas.forEach(tela => tela(video)); };
  return {
    /** O vídeo que toca; null quando ele sai da tela. */
    usar(novo) {
      parar();
      video = novo;
      parar = () => {};
      if (!novo) return;
      // Um desenho por quadro novo do vídeo; sem esse recurso no navegador, um por atualização da tela.
      const porQuadro = 'requestVideoFrameCallback' in novo;
      let pedido;
      let ultimo = 0;
      const proximo = () => { pedido = porQuadro ? novo.requestVideoFrameCallback(cada) : requestAnimationFrame(cada); };
      const cada = () => {
        const agora = performance.now();
        if (agora - ultimo >= INTERVALO) { ultimo = agora; desenhar(); }
        proximo();
      };
      novo.addEventListener('loadeddata', desenhar);
      novo.addEventListener('seeked', desenhar);
      parar = () => {
        novo.removeEventListener('loadeddata', desenhar);
        novo.removeEventListener('seeked', desenhar);
        if (porQuadro) novo.cancelVideoFrameCallback(pedido); else cancelAnimationFrame(pedido);
      };
      desenhar();
      proximo();
    },
    /** ``tela(video)`` desenha um quadro. O quadro atual vem na hora, mesmo com o vídeo pausado. */
    inscrever(tela) {
      telas.add(tela);
      if (video?.readyState >= 2) tela(video);
      return () => { telas.delete(tela); };
    },
  };
}

/** A fonte ligada ao <video> de ``ref``, para o FonteDoVideo.Provider. ``url``: a mídia que ele toca. */
export function useFonteDoVideo(ref, url, ativo = true) {
  const [fonte] = useState(criarFonteDoVideo);
  useEffect(() => {
    if (!ativo) return undefined;
    fonte.usar(ref.current);
    return () => fonte.usar(null);
  }, [fonte, ref, url, ativo]);
  return fonte;
}
