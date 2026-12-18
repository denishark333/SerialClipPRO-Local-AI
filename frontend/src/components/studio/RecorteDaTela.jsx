import React from 'react';

import { useI18n } from '../../i18n/useI18n';
import { RecorteMidia } from './RecorteMidia';

// Recorte da tela: a chave que liga uma parte do vídeo à montagem (FPS, minimapa, chat) e, com ela
// ligada, a lupa do que foi recortado, no formato do quadro. Sem reconhecimento de rosto: o quadro vale
// do começo ao fim do corte. Nos modos que ainda não usam o recorte, a chave fica apagada, sem sumir.
export function RecorteDaTela({ ligado, recorte, aspecto, disponivel, mostrarMidia, mediaUrl, videoRef, onMediaError, atualizar }) {
  const { t } = useI18n();
  const formato = recorte.width / recorte.height * aspecto;
  return (
    <div className={`flex flex-col gap-2 transition-opacity ${disponivel ? '' : 'opacity-35'}`}>
      <label title={t('estudio.dicaRecorteChave')} className={`flex items-center justify-between gap-2 ${disponivel ? 'cursor-pointer' : ''}`}>
        <span className="text-[11px] text-slate-300">{t('estudio.recorteChave')}</span>
        <span className="relative inline-flex shrink-0 items-center">
          <input type="checkbox" role="switch" checked={ligado} disabled={!disponivel}
            onChange={evento => atualizar({ recorteAtivo: evento.target.checked })} className="sr-only peer" />
          <span className="w-9 h-5 bg-interruptor rounded-full peer peer-focus-visible:outline-2 peer-focus-visible:outline-cyan-400 peer-checked:after:translate-x-full after:content-[''] after:absolute after:top-[2px] after:left-[2px] after:bg-white after:rounded-full after:h-4 after:w-4 after:transition-all peer-checked:bg-gradient-to-r peer-checked:from-[#b3ff33] peer-checked:to-[#00ffcc]"></span>
        </span>
      </label>
      {disponivel && ligado && (
        <div className="w-36 max-w-full self-center rounded-xl bg-gradient-to-r from-[#b3ff33] via-[#00ffcc] to-[#7be619] p-[2px]">
          <div data-testid="lupa-recorte" className="sempre-escuro relative overflow-hidden rounded-[10px] bg-black" style={{ aspectRatio: 16 / 9 }}>
            {mostrarMidia && (
              <div className="absolute left-1/2 top-1/2 -translate-x-1/2 -translate-y-1/2 overflow-hidden"
                style={{ aspectRatio: formato, ...(formato > 16 / 9 ? { width: '100%' } : { height: '100%' }) }}>
                <RecorteMidia box={recorte} mediaUrl={mediaUrl} videoRef={videoRef} onError={onMediaError} />
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
