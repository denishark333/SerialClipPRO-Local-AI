import React from 'react';

import { useI18n } from '../../i18n/useI18n';
import { CORES_QUADRO } from './enquadramento';
import { RecorteMidia } from './RecorteMidia';
import { BotaoComoFunciona } from './LupaWebcam';

// Prévia do Podcast: as duas montagens do corte vertical (tela dividida e close), com a legenda
// onde ela vai sair. A montagem do plano atual fica acesa e marcada "Este plano".
// Os dois celulares do Podcast. `larguraCelular` fixa o tamanho (Estúdio horizontal); sem ela, w-28.
export function CelularesPodcast({
  montagemAtiva, ordemCorte, quadroClose, mostrarMidia, mediaUrl, videoRefs, onMediaError, rotuloLado,
  planoAtual, ajustarAreas, larguraCelular,
}) {
  const { t } = useI18n();
  const [videoCima, videoBaixo, videoClose] = videoRefs;
  return (
    <div className={`flex items-start justify-center ${larguraCelular ? 'gap-2' : 'gap-3'}`}>
      {['dividido', 'close'].map(tipo => {
        const ativa = montagemAtiva(tipo);
        return (
          <div key={tipo} className={`flex flex-col items-center gap-1 transition-opacity ${ativa ? '' : 'opacity-40'}`}>
            <span className="text-[10px] font-mono text-slate-300 font-bold uppercase tracking-wider whitespace-nowrap">
              {t(tipo === 'close' ? 'estudio.montagemClose' : 'estudio.montagemDividida')}
            </span>
            <div className={`sempre-escuro relative ${larguraCelular ? '' : 'w-28 '}overflow-hidden rounded-[10px] bg-black outline outline-1 ${ativa ? 'outline-white/70' : 'outline-[#221838]'}`}
              style={{ aspectRatio: 9 / 16, ...(larguraCelular ? { width: larguraCelular } : {}) }}>
              {tipo === 'dividido' ? ordemCorte.map(([lado, box], indice) => (
                <div key={lado} className={`relative h-1/2 w-full overflow-hidden ring-2 ring-inset ${CORES_QUADRO[lado].anel}`}>
                  {mostrarMidia
                    ? <RecorteMidia box={box} mediaUrl={mediaUrl} videoRef={indice ? videoBaixo : videoCima} onError={onMediaError} />
                    : <span className="absolute inset-0 flex items-center justify-center text-[10px] font-mono text-slate-500">{rotuloLado(lado)}</span>}
                </div>
              )) : (
                <div className={`absolute inset-0 overflow-hidden ring-2 ring-inset ${CORES_QUADRO.centro.anel}`}>
                  {mostrarMidia
                    ? <RecorteMidia box={quadroClose} mediaUrl={mediaUrl} videoRef={videoClose} onError={onMediaError} />
                    : <span className="absolute inset-0 flex items-center justify-center text-[10px] font-mono text-slate-500">{t('estudio.quadroClose')}</span>}
                </div>
              )}
              <span className={`absolute left-1/2 -translate-x-1/2 whitespace-nowrap rounded bg-black/60 px-1.5 py-0.5 text-[9px] font-bold text-yellow-300 ${tipo === 'close' ? 'bottom-3' : 'top-1/2 -translate-y-1/2'}`}>{t('estudio.legendaAqui')}</span>
            </div>
            {ativa && planoAtual && !ajustarAreas && (
              <span className="rounded-full bg-forte/10 px-2 py-0.5 text-[10px] font-bold text-forte">{t('estudio.estePlano')}</span>
            )}
          </div>
        );
      })}
    </div>
  );
}

// Situação da análise dos rostos e os botões Inverter / Ajustar áreas.
export function ControlesPodcast({ planoAtual, planos, ajustarAreas, onAlternarAreas, onInverterPessoas, analisando, erroAnalise, extra }) {
  const { t } = useI18n();
  const situacao = erroAnalise || (analisando && !planos ? t('estudio.analisandoRostos')
    : planos && !planos.length ? t('estudio.semRostosPreview') : '');
  return (
    <>
      <span className={`text-center text-[11px] ${erroAnalise ? 'text-rose-300' : 'text-slate-500'}`}>{situacao}</span>
      <div className="flex flex-wrap items-center justify-center gap-x-4 gap-y-1">
        <button type="button" onClick={onInverterPessoas}
          className="text-[11px] text-cyan-300 hover:text-cyan-200">⇅ {t('estudio.inverterPessoas')}</button>
        {planoAtual && (
          <button type="button" onClick={onAlternarAreas}
            className="text-[11px] text-cyan-300 hover:text-cyan-200">
            {t(ajustarAreas ? 'estudio.verAutomatico' : 'estudio.ajustarAreas')}
          </button>
        )}
        {extra}
      </div>
      {(ajustarAreas || !planoAtual) && <span className="text-center text-[11px] text-slate-500">{t('estudio.dicaPodcast')}</span>}
    </>
  );
}

export function PreviaPodcast(props) {
  const { t } = useI18n();
  return (
    <div className="flex flex-col items-center gap-2 bg-gradient-to-b from-moldura-topo to-moldura-base border border-linha-fraca p-2 rounded-2xl shadow-2xl">
      <BotaoComoFunciona secao="podcast" className="self-end" />
      <span className="text-center text-[11px] text-slate-400">{t('estudio.dicaPodcastRostos')}</span>
      <div className="w-full"><CelularesPodcast {...props} /></div>
      <ControlesPodcast {...props} />
    </div>
  );
}
