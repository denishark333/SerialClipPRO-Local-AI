import React, { useContext, useEffect, useRef } from 'react';

import { FonteDoVideo } from './fonteDoVideo';
import { RecorteDaPessoa } from './recorteDaPessoa';

const INTEIRO = { x: 0, y: 0, width: 100, height: 100 };

// Desenha só a área pedida, no tamanho em que ela aparece: uma prévia pequena custa pouco.
// Com ``mascaras`` (o recorte da pessoa), só ela aparece, e o resto fica transparente.
function desenhar(tela, video, box, leve, mascaras) {
  const largura = video.videoWidth * box.width / 100;
  const altura = video.videoHeight * box.height / 100;
  if (!tela || !(largura > 0 && altura > 0)) return;
  const pontos = leve ? 0.5 : Math.min(window.devicePixelRatio || 1, 2);
  const escala = Math.min(1, pontos * Math.max(tela.clientWidth / largura, tela.clientHeight / altura));
  const larguraTela = Math.max(1, Math.round(largura * escala));
  const alturaTela = Math.max(1, Math.round(altura * escala));
  if (tela.width !== larguraTela) tela.width = larguraTela;
  if (tela.height !== alturaTela) tela.height = alturaTela;
  const contexto = tela.getContext('2d', { alpha: Boolean(mascaras) });
  if (!contexto) return;
  contexto.imageSmoothingQuality = 'medium';
  if (mascaras) {
    contexto.globalCompositeOperation = 'source-over';
    contexto.clearRect(0, 0, larguraTela, alturaTela);
    if (!mascaras.length) return;
    const [x, y] = [larguraTela / box.width, alturaTela / box.height];
    for (const { tela: mascara, area } of mascaras) contexto.drawImage(mascara, (area.x - box.x) * x, (area.y - box.y) * y, area.width * x, area.height * y);
    contexto.globalCompositeOperation = 'source-in';
  }
  contexto.drawImage(video, video.videoWidth * box.x / 100, video.videoHeight * box.y / 100, largura, altura, 0, 0, larguraTela, alturaTela);
}

/** O vídeo do editor, ou uma área dele (``box``, em %), desenhado aqui quadro a quadro. ``leve``: para fundo
 *  desfocado, com menos pontos. Dentro de um RecorteDaPessoa, só a pessoa (e nenhum fundo). */
export function QuadroDoVideo({ box = INTEIRO, leve = false, className = 'absolute inset-0 h-full w-full object-cover', ...resto }) {
  const tela = useRef(null);
  const fonte = useContext(FonteDoVideo);
  const recorte = useContext(RecorteDaPessoa);
  const { x, y, width, height } = box;
  useEffect(() => fonte?.inscrever((video, instante) => desenhar(tela.current, video, { x, y, width, height }, leve, recorte?.mascaras(instante))),
    [fonte, recorte, x, y, width, height, leve]);
  if (recorte && leve) return null;
  return <canvas ref={tela} aria-hidden="true" className={className} {...resto} />;
}
