import React from 'react';

import { useI18n } from '../../i18n/useI18n';
import { RecorteMidia } from './RecorteMidia';
import { BrandRange } from '../tabs/BrandRange';

// Lupa da webcam: o espaço 16:9 da webcam no corte, como vai sair. Fora do 16:9, a webcam entra
// inteira e as sobras recebem a mesma webcam desfocada. Nas cenas sem webcam, fica apagada.
// Abaixo, o controle de largura do quadro.
// Quadro da lupa: o título e o espaço 16:9 da webcam como vai sair no corte.
export function QuadroLupa({
  isInteracting, isVideo, mediaUrl, webcamLupa, webcamPreenche, proporcaoWebcam, cenaSemWebcam,
  pipVideoRef, pipFundoRef, onMediaError, largura, titulo, dica,
}) {
  const { t } = useI18n();
  return (
    <div className="flex flex-col items-center" title={dica}>
      <div className="flex items-center gap-2 mb-2">
        <span className={`w-2 h-2 rounded-full ${isInteracting ? 'bg-gradient-to-r from-pink-500 to-rose-500 animate-ping' : 'bg-gradient-to-r from-[#b3ff33] to-[#00ffcc]'}`}></span>
        <span className="text-[10px] font-mono text-slate-300 font-bold uppercase tracking-wider">
          {titulo || t('estudio.lupa')}
        </span>
      </div>

      <div className={`relative p-[2px] rounded-xl transition-all duration-300 ${
        isInteracting
          ? 'bg-gradient-to-r from-pink-500 via-fuchsia-500 to-rose-500 scale-105'
          : 'bg-gradient-to-r from-[#b3ff33] via-[#00ffcc] to-[#7be619] shadow-[0_0_20px_rgba(179,255,51,0.25)]'
      }`}>
        <div className={`${largura ? '' : 'w-36 '}sempre-escuro rounded-[10px] overflow-hidden bg-black relative transition-[filter] ${cenaSemWebcam ? 'brightness-[.3] grayscale' : ''}`}
          style={{ aspectRatio: 16 / 9, ...(largura ? { width: largura } : {}) }}>
          {isVideo ? (
            <>
              {!webcamPreenche && (
                <div className="absolute left-1/2 top-1/2 -translate-x-1/2 -translate-y-1/2 overflow-hidden blur-md brightness-90"
                  style={{ aspectRatio: proporcaoWebcam, ...(proporcaoWebcam > 16 / 9 ? { height: '100%' } : { width: '100%' }) }}>
                  <RecorteMidia box={webcamLupa} mediaUrl={mediaUrl} videoRef={pipFundoRef} onError={onMediaError} />
                </div>
              )}
              <div className={`absolute overflow-hidden ${webcamPreenche ? 'inset-0' : 'left-1/2 top-1/2 -translate-x-1/2 -translate-y-1/2'}`}
                style={webcamPreenche ? undefined
                  : { aspectRatio: proporcaoWebcam, ...(proporcaoWebcam > 16 / 9 ? { width: '100%' } : { height: '100%' }) }}>
                <RecorteMidia box={webcamLupa} mediaUrl={mediaUrl} videoRef={pipVideoRef} onError={onMediaError} />
              </div>
            </>
          ) : (
            <img
              src={mediaUrl}
              alt={t('estudio.altZoom')}
              className="absolute inset-0 w-full h-full object-contain p-2"
            />
          )}
        </div>
      </div>
    </div>
  );
}

// O que acontece na cena atual. Sempre com a altura de duas linhas: trocar de cena (ou de texto)
// não empurra o resto do estúdio. Lilás só no que foge do normal.
export function StatusCena({ webcamMovida, cenaSemWebcam, compacto = false }) {
  const { t } = useI18n();
  return (
    <p role="status" className={`w-full flex items-center justify-center text-center text-[11px] rounded-lg border ${compacto ? 'h-full px-2 py-1 leading-tight' : 'min-h-[3.25rem] p-2'} ${
      webcamMovida || cenaSemWebcam
        ? 'font-bold text-fuchsia-300 bg-fuchsia-950/30 border-fuchsia-500/30'
        : 'text-slate-400 bg-card border-linha'}`}>
      {t(webcamMovida ? 'estudio.webcamReencontradaDica'
        : !cenaSemWebcam ? 'estudio.cenaWebcamDica'
          : cenaSemWebcam.perfil === 'close' ? 'estudio.cenaCloseDica' : 'estudio.cenaConteudoDica')}
    </p>
  );
}

// Controle da largura do quadro da webcam, mantendo o formato dele.
export function LarguraWebcam({ webcamBox, mediaReady, atualizar }) {
  const { t } = useI18n();
  return (
    <BrandRange label={t('estudio.larguraWebcam', { valor: webcamBox.width.toFixed(1) })} showValue={false}
      min={5} max={80} step={0.1} value={webcamBox.width} disabled={!mediaReady}
      onChange={value => {
        const razao = webcamBox.height / webcamBox.width;
        const width = Math.min(value, 100 - webcamBox.x, (100 - webcamBox.y) / razao);
        atualizar({ webcam: { ...webcamBox, width, height: width * razao } });
      }} />
  );
}

// Botão "? Como Funciona" do Estúdio: abre o Como Usar na seção do tipo de enquadramento.
export function BotaoComoFunciona({ secao, className = '' }) {
  const { t } = useI18n();
  return (
    <button type="button" onClick={() => window.dispatchEvent(new CustomEvent('clippro:como-usar', { detail: secao }))}
      className={`rounded-full border border-cyan-400/50 px-2.5 py-0.5 text-[11px] font-bold text-cyan-300 hover:bg-cyan-950/40 ${className}`}>
      ? {t('estudio.comoFuncionaPodcast')}
    </button>
  );
}

export function LupaWebcam({
  isInteracting, isVideo, mediaUrl, mediaReady, webcamBox, webcamLupa, webcamPreenche, proporcaoWebcam,
  webcamMovida, cenaSemWebcam, pipVideoRef, pipFundoRef, onMediaError, atualizar, montagens, secaoGuia = 'webcam',
}) {
  const { t } = useI18n();
  return (
    <>
      <div className="flex flex-col items-center justify-center bg-gradient-to-b from-moldura-topo to-moldura-base border border-linha-fraca p-2 rounded-2xl shadow-2xl">
        <BotaoComoFunciona secao={secaoGuia} className="self-end mb-1" />
        {/* As montagens do corte à esquerda; a lupa, menor, à direita: confirma a webcam encontrada. */}
        <div className="flex w-full flex-wrap items-center justify-center gap-3">
          {montagens}
          <QuadroLupa isInteracting={isInteracting} isVideo={isVideo} mediaUrl={mediaUrl} webcamLupa={webcamLupa}
            webcamPreenche={webcamPreenche} proporcaoWebcam={proporcaoWebcam} cenaSemWebcam={cenaSemWebcam}
            pipVideoRef={pipVideoRef} pipFundoRef={pipFundoRef} onMediaError={onMediaError} />
        </div>
        <span className="mt-2 max-w-80 text-center text-[11px] text-slate-500">
          {t(webcamPreenche ? 'estudio.webcam169' : 'estudio.webcamLivre')}
        </span>
      </div>

      {/* O que acontece na cena atual, fora do card da lupa. */}
      {mediaReady && <StatusCena webcamMovida={webcamMovida} cenaSemWebcam={cenaSemWebcam} />}
      <p className="mb-3 text-[11px] text-slate-400">{t('estudio.dicaPosicionarWebcam')}</p>
      <LarguraWebcam webcamBox={webcamBox} mediaReady={mediaReady} atualizar={atualizar} />
    </>
  );
}
