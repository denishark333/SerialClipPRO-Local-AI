import React from 'react';
import { useI18n } from '../../i18n/useI18n';

export const CHIP = 'rounded-full border px-2 py-0.5 text-[10px] font-semibold';

/** Uma linha da lista de modelos de IA: igual para os do Ollama e os dos serviços por API Key. */
export function LinhaModelo({ nome, marcado, onEscolher, dica, perfil = '', emUso = false, aviso = '', detalhe = '', disabled = false }) {
  const { t } = useI18n();
  return (
    <button type="button" role="radio" aria-checked={marcado} title={dica} onClick={onEscolher} disabled={disabled}
      className={`flex w-full items-center gap-3 border-l-2 px-3 py-2.5 text-left transition-colors focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-cyan-400 ${marcado
        ? 'border-l-[#9333ea] bg-[#9333ea]/15'
        : 'border-l-transparent hover:bg-[#151024]'}`}>
      <span aria-hidden="true" className={`flex h-4 w-4 shrink-0 items-center justify-center rounded-full border ${marcado ? 'border-[#b3ff33]' : 'border-slate-600'}`}>
        {marcado && <span className="h-2 w-2 rounded-full bg-[#b3ff33]" />}
      </span>
      <span className="font-semibold text-slate-100">{nome}</span>
      {perfil && <span className={`${CHIP} border-purple-500/40 bg-purple-950/40 text-purple-200`}>{perfil}</span>}
      {emUso && <span className={`${CHIP} border-cyan-400/40 bg-cyan-950/40 text-cyan-200`}>{t('passos.emUsoCurto')}</span>}
      {aviso && <span className={`${CHIP} border-amber-500/40 bg-amber-950/30 text-amber-200`}>{aviso}</span>}
      {detalhe && <span className="ml-auto shrink-0 font-mono text-[11px] text-slate-400">{detalhe}</span>}
    </button>
  );
}
