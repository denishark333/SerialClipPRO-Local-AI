import React from 'react';
import { useI18n } from '../../i18n/useI18n';

// Título das páginas no modo Compacto, o mesmo em todas (menos Como Usar, que fica centralizado):
// à esquerda, com uma linha dizendo para que a página serve. Quando a página tem guia, o
// "? Como Funciona" vai ao lado do título.
export function TituloCompacto({ titulo, subtitulo, secao, children }) {
  const { t } = useI18n();
  return (
    <div className="mb-4">
      <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
        <h1 className="text-xl font-bold text-white">{titulo}</h1>
        {secao && (
          <button type="button" onClick={() => window.dispatchEvent(new CustomEvent('clippro:como-usar', { detail: secao }))}
            className="rounded-full border border-cyan-400/50 px-2.5 py-0.5 text-[11px] font-bold text-cyan-300 hover:bg-cyan-950/40 focus-visible:outline-2 focus-visible:outline-cyan-400">
            ? {t('estudio.comoFuncionaPodcast')}
          </button>
        )}
      </div>
      {subtitulo && <p className="text-[13px] text-slate-400">{subtitulo}</p>}
      {children}
    </div>
  );
}
