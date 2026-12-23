import React from 'react';

import { useI18n } from '../../i18n/useI18n';
import { CORES_QUADRO } from './enquadramento';

const posicao = (box) => ({ left: `${box.x}%`, top: `${box.y}%`, width: `${box.width}%`, height: `${box.height}%` });

// Na tela de toque, a área que pega a alça passa um pouco do canto do quadro: o dedo é maior que ela.
const ALCA_NO_DEDO = "touch-none pointer-coarse:after:absolute pointer-coarse:after:left-0 pointer-coarse:after:top-0 pointer-coarse:after:-right-4 pointer-coarse:after:-bottom-4 pointer-coarse:after:content-['']";

// Quadro de formato livre desenhado pelo usuário (a webcam ou o recorte da tela): arrastar move, a alça
// redimensiona.
function QuadroLivre({ box, chave, rotulo, dica, iniciarArraste, boxRef }) {
  return (
    <div
      ref={boxRef}
      data-testid={`quadro-${chave}`}
      onPointerDown={(e) => iniciarArraste(e, 'drag', chave)}
      style={posicao(box)}
      className="absolute border border-pink-400/80 bg-pink-500/5 rounded-xl cursor-move touch-none flex items-center justify-center z-10 box-border will-change-[left,top,width,height]"
    >
      <div className="box-content bg-black/20 px-2 py-0.5 rounded pointer-events-none flex items-center gap-1 opacity-60">
        <span className="w-2 h-2 rounded-full bg-gradient-to-r from-pink-400 to-rose-400 animate-pulse shrink-0 shadow-[0_0_8px_#ec4899]"></span>
        <span className="text-[10px] font-mono text-pink-200 font-bold tracking-wide truncate">{rotulo}</span>
      </div>

      <div
        onPointerDown={(e) => iniciarArraste(e, 'resize', chave)}
        className={`${ALCA_NO_DEDO} absolute bottom-0 right-0 w-7 h-7 max-w-1/2 max-h-1/2 bg-gradient-to-br from-pink-400 to-rose-600 rounded-tl-md cursor-se-resize hover:brightness-125 transition flex items-center justify-center shadow-md`}
        title={dica}
      >
        <div className="w-1.5 h-1.5 bg-black/60 rounded-full"></div>
      </div>
    </div>
  );
}

// Tudo o que fica por cima do vídeo do editor: a moldura do corte vertical, os quadros do plano
// atual do Podcast (só para ver) ou as áreas arrastáveis da tela dividida, e na Webcam + conteúdo
// o quadro da webcam, a webcam reencontrada e as cenas sem webcam.
export function QuadrosNoVideo({
  moldura, onArrastarMoldura, quadrosPlano, nomeQuadro, areasPodcast, rotuloLado, iniciarArraste,
  webcamMovida, onUsarWebcamMovida, cenaSemWebcam, webcamBox, boxRef, recorteBox,
}) {
  const { t } = useI18n();
  return (
    <>
      {/* Moldura do recorte vertical do conteúdo */}
      {moldura && (
        <>
          <div className="absolute inset-y-0 left-0 bg-black/55 pointer-events-none" style={{ width: `${moldura.esquerda}%` }} />
          <div className="absolute inset-y-0 right-0 bg-black/55 pointer-events-none" style={{ width: `${100 - moldura.esquerda - moldura.largura}%` }} />
          <div
            onPointerDown={onArrastarMoldura}
            style={{ left: `${moldura.esquerda}%`, width: `${moldura.largura}%` }}
            className="absolute inset-y-0 border-2 border-cyan-300/80 cursor-ew-resize touch-pan-y z-[5] flex items-start justify-center"
            title={t('estudio.dicaMolduraCurta')}
          >
            <span className="mt-1 bg-black/50 px-2 py-0.5 rounded text-[10px] font-mono text-cyan-200 font-bold pointer-events-none">{t(moldura.noRosto ? 'estudio.corteVerticalRosto' : 'estudio.corteVertical')}</span>
          </div>
        </>
      )}

      {/* Quadros do plano atual, como o render vai usar: só para ver, com o nome e a cor de cada um */}
      {quadrosPlano && Object.entries(quadrosPlano).map(([chave, box]) => (
        <div key={chave}
          style={posicao(box)}
          className={`absolute border-2 ${CORES_QUADRO[chave].borda} ${CORES_QUADRO[chave].fundo} rounded-lg pointer-events-none flex items-start justify-center z-10 transition-all duration-300`}>
          <span className="mt-1 bg-black/60 px-2 py-0.5 rounded text-[10px] font-mono text-white font-bold truncate">{nomeQuadro(chave)}</span>
        </div>
      ))}

      {/* Lados do Podcast: áreas 9:8, cada uma presa à sua metade do vídeo */}
      {areasPodcast && [['esquerda', areasPodcast.esquerda, 'border-cyan-300/90 bg-cyan-400/5', 'from-cyan-300 to-sky-600'],
                        ['direita', areasPodcast.direita, 'border-amber-300/90 bg-amber-400/5', 'from-amber-300 to-orange-600']]
        .map(([chave, box, borda, alca]) => (
        <div
          key={chave}
          onPointerDown={(e) => iniciarArraste(e, 'drag', chave)}
          style={posicao(box)}
          className={`absolute border-2 ${borda} rounded-lg cursor-move touch-none flex items-start justify-center z-10 box-border will-change-[left,top,width,height]`}
        >
          <span className="mt-1 bg-black/60 px-2 py-0.5 rounded text-[10px] font-mono text-white font-bold pointer-events-none truncate">{rotuloLado(chave)}</span>
          <div
            onPointerDown={(e) => iniciarArraste(e, 'resize', chave)}
            className={`${ALCA_NO_DEDO} absolute bottom-0 right-0 w-6 h-6 bg-gradient-to-br ${alca} rounded-tl-md cursor-se-resize hover:brightness-125 transition shadow-md`}
            title={t('estudio.dicaRedimensionarPessoa')}
          />
        </div>
      ))}

      {/* Webcam reencontrada pelo rosto nesta cena (o render usa este quadro nela). Um clique leva o
          quadro desenhado para lá: vira a nova referência. */}
      {/* Só o rótulo é clicável: o tracejado não pode cobrir o quadro arrastável da webcam. */}
      {webcamMovida && (
        <div style={posicao(webcamMovida)}
          className="absolute border-2 border-dashed border-fuchsia-400 bg-fuchsia-400/10 rounded-lg pointer-events-none flex items-start justify-center z-20 transition-all duration-300">
          <button type="button" title={t('estudio.webcamUsarAqui')} onClick={onUsarWebcamMovida}
            className="pointer-events-auto mt-1 bg-black/70 hover:bg-fuchsia-600/80 px-2 py-0.5 rounded text-[10px] font-mono text-white font-bold truncate cursor-pointer">
            {t('estudio.webcamReencontrada')}
          </button>
        </div>
      )}

      {/* Câmera em tela cheia nesta cena: o corte vira um close vertical no rosto */}
      {cenaSemWebcam?.perfil === 'close' && cenaSemWebcam.quadros.centro && (
        <div style={posicao(cenaSemWebcam.quadros.centro)}
          className="absolute border-2 border-fuchsia-400 bg-fuchsia-400/10 rounded-lg pointer-events-none flex items-start justify-center z-10 transition-all duration-300">
          <span className="mt-1 bg-black/60 px-2 py-0.5 rounded text-[10px] font-mono text-white font-bold truncate">{t('estudio.cenaClose')}</span>
        </div>
      )}
      {cenaSemWebcam?.perfil === 'conteudo' && (
        <span className="absolute left-1/2 bottom-2 -translate-x-1/2 z-10 rounded bg-black/70 px-2 py-0.5 text-[10px] font-mono font-bold text-fuchsia-200 pointer-events-none">{t('estudio.cenaConteudo')}</span>
      )}

      {webcamBox && <QuadroLivre box={webcamBox} chave="webcam" rotulo={t('estudio.webcam')} dica={t('estudio.dicaRedimensionar')} iniciarArraste={iniciarArraste} boxRef={boxRef} />}
      {recorteBox && <QuadroLivre box={recorteBox} chave="recorte" rotulo={t('estudio.recorte')} dica={t('estudio.dicaRedimensionarRecorte')} iniciarArraste={iniciarArraste} />}
    </>
  );
}
