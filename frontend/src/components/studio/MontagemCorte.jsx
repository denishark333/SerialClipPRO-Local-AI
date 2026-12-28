import React from 'react';

import { AreaDaPessoa } from './AreaDaPessoa';
import { FRACAO_WEBCAM, WebcamNoEspaco } from './MontagensWebcam';
import { recorteEmUso } from '../../templatesVertical';
import { QuadroDoVideo } from './QuadroDoVideo';
import { TelaTemplate } from './VideoInteiro';

// O corte vertical montado com o enquadramento do corte, para a prévia da Revisão: preencher, vídeo
// inteiro (fundo desfocado ou preto) ou webcam em cima e conteúdo embaixo. Mesmas contas de
// core/composition.py e do EditorEnquadramento. Desenha o vídeo da FonteDoVideo em volta: o player da Revisão ou o da Edição.
// Fica de fora o que o app decide cena a cena ao gerar (close, só conteúdo, rostos do Podcast e do React).
export function MontagemCorte({ value, aspecto }) {
  const { ativo, webcam, foco = 50, layout = 'webcam', vertical = 'preencher', template, fundo = 'desfocado' } = value;
  if (!ativo && vertical === 'template') {
    return <TelaTemplate template={template} aspecto={aspecto} recorte={recorteEmUso(value)} />;
  }
  if (!ativo && vertical === 'inteiro') {
    return <>
      {fundo !== 'preto' && <QuadroDoVideo leve data-testid="montagem-fundo"
        className="absolute inset-0 h-full w-full scale-110 object-cover blur-[6px] brightness-90" />}
      <QuadroDoVideo data-testid="montagem-inteiro"
        className="absolute inset-0 h-full w-full object-contain" />
    </>;
  }
  const larguraTela = Math.min(100, 9 / 16 / aspecto * 100);
  const comWebcam = ativo && layout !== 'podcast' && webcam?.width > 0 && webcam?.height > 0;
  if (!comWebcam) {
    // Preencher (ou o estúdio sem webcam): o vídeo cobre a tela e a posição escolhe o trecho.
    // No Podcast, o centro, onde o app começa antes de achar os rostos.
    const x = (100 - larguraTela) * (ativo && layout === 'podcast' ? 50 : foco) / 100;
    return <div data-testid="montagem-preencher" className="absolute inset-0 overflow-hidden">
      <AreaDaPessoa area="cheia" altura={1920}><QuadroDoVideo box={{ x, y: 0, width: larguraTela, height: 100 }} /></AreaDaPessoa>
    </div>;
  }
  const proporcaoWebcam = webcam.width / webcam.height * aspecto;
  const larguraConteudo = Math.min(100, 1080 / (1920 - 608) / aspecto * 100);
  return <>
    <div data-testid="montagem-webcam" className="absolute inset-x-0 top-0 overflow-hidden" style={{ height: `${FRACAO_WEBCAM * 100}%` }}>
      <AreaDaPessoa area="webcam" altura={608}>
        <WebcamNoEspaco box={webcam} preenche={Math.abs(proporcaoWebcam / (16 / 9) - 1) <= 0.03} proporcao={proporcaoWebcam} />
      </AreaDaPessoa>
    </div>
    <div className="absolute inset-x-0 bottom-0 overflow-hidden" style={{ height: `${(1 - FRACAO_WEBCAM) * 100}%` }}>
      <QuadroDoVideo box={{ x: (100 - larguraConteudo) * foco / 100, y: 0, width: larguraConteudo, height: 100 }} />
    </div>
  </>;
}
