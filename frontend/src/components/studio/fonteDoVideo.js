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
  let instante = 0;
  let parar = () => {};
  const desenhar = (quando = video?.currentTime) => {
    if (!(video?.readyState >= 2)) return;
    instante = quando;
    telas.forEach(tela => tela(video, instante));
  };
  const parado = () => desenhar();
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
      const cada = (_, quadro) => {
        const agora = performance.now();
        if (agora - ultimo >= INTERVALO) { ultimo = agora; desenhar(quadro?.mediaTime); }
        proximo();
      };
      novo.addEventListener('loadeddata', parado);
      novo.addEventListener('seeked', parado);
      parar = () => {
        novo.removeEventListener('loadeddata', parado);
        novo.removeEventListener('seeked', parado);
        if (porQuadro) novo.cancelVideoFrameCallback(pedido); else cancelAnimationFrame(pedido);
      };
      desenhar();
      proximo();
    },
    /** ``tela(video, instante)`` desenha um quadro (o instante dele, em s). O atual vem na hora, mesmo com o vídeo pausado. */
    inscrever(tela) {
      telas.add(tela);
      if (video?.readyState >= 2) tela(video, instante);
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
