import { useEffect, useState } from 'react';

import { API_BASE_URL } from '../../api';

// Planos do vídeo como o render vai montá-los (backend: mesma análise de rostos e mesmas contas).
// Podcast: perfis e quadros de cada plano. Webcam + conteúdo: onde a webcam está em cada cena
// (o quadro desenhado, ou onde o rosto foi reencontrado). Recalcula quando a mídia ou as áreas mudam;
// a análise dos rostos fica em cache no backend.
export function usePlanosPreview({ analisavel, mediaUrl, layout, esquerda, direita, webcam, t }) {
  const [planosPrevia, setPlanosPrevia] = useState(null);
  const [analisando, setAnalisando] = useState(false);
  const [erroAnalise, setErroAnalise] = useState('');
  const areasChave = JSON.stringify([layout, esquerda, direita, webcam]);

  useEffect(() => {
    if (!analisavel) return undefined;
    const controller = new AbortController();
    const [layoutAtual, areaEsquerda, areaDireita, areaWebcam] = JSON.parse(areasChave);
    const paraBox = (a) => ({ x: a.x, y: a.y, w: a.width, h: a.height });
    const timer = setTimeout(async () => {
      setAnalisando(true);
      setErroAnalise('');
      try {
        const resposta = await fetch(`${API_BASE_URL}/studio/planos-preview`, {
          method: 'POST', signal: controller.signal, headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ midia: mediaUrl, layout_estudio: ['podcast', 'react'].includes(layoutAtual) ? layoutAtual : 'webcam',
            crop_esquerda: paraBox(areaEsquerda), crop_direita: paraBox(areaDireita), crop_webcam: paraBox(areaWebcam) }),
        });
        const dados = await resposta.json().catch(() => ({}));
        if (!resposta.ok) throw new Error(typeof dados.detail === 'string' ? dados.detail : t('estudio.erroAnalise'));
        setPlanosPrevia(dados.planos || []);
      } catch (erro) {
        if (!controller.signal.aborted) { setPlanosPrevia(null); setErroAnalise(erro.message); }
      } finally {
        if (!controller.signal.aborted) setAnalisando(false);
      }
    }, 250);
    return () => { controller.abort(); clearTimeout(timer); };
  }, [analisavel, mediaUrl, areasChave, t]);

  // Sem mídia analisável (outro layout, imagem, erro), a resposta anterior não vale.
  // Resposta de outro layout (trocou de aba) não vale até a nova chegar.
  const podcast = layout === 'podcast';
  const planos = analisavel && planosPrevia?.every(plano => (plano.layout === 'webcam') === !podcast) ? planosPrevia : null;
  return { planos, analisando, erroAnalise };
}
