import React from 'react';
import { useI18n } from '../../i18n/useI18n';
import { CHIP } from './LinhaModelo';

/**
 * Abas em que abrir já é escolher (a IA da curadoria, quem transcreve): a que está valendo leva o selo "Em uso".
 * Por isso as setas do teclado só levam o foco, e Enter abre. `grupo` separa os ids de cada conjunto na página.
 * Sem `emUso`, são só abas (a Marca do Canal).
 */
export function AbasEmUso({ grupo, rotulo, abas, aba, onAba, emUso }) {
  const { t } = useI18n();
  function teclado(event) {
    if (event.key !== 'ArrowRight' && event.key !== 'ArrowLeft') return;
    event.preventDefault();
    const atual = abas.findIndex(({ id }) => `aba-${grupo}-${id}` === document.activeElement?.id);
    const proxima = abas[(atual + (event.key === 'ArrowRight' ? 1 : -1) + abas.length) % abas.length];
    document.getElementById(`aba-${grupo}-${proxima.id}`)?.focus();
  }
  return (
    <div role="tablist" aria-label={rotulo} onKeyDown={teclado} style={{ gridTemplateColumns: `repeat(${abas.length}, minmax(max-content, 1fr))` }}
      className="grid gap-1 rounded-xl border border-purple-800/60 bg-trilho/80 p-1 max-md:grid-cols-2!">
      {abas.map(({ id, nome }) => {
        const ativa = aba === id;
        return <button key={id} id={`aba-${grupo}-${id}`} type="button" role="tab" aria-selected={ativa} aria-controls={`painel-${grupo}-${id}`}
          tabIndex={ativa ? 0 : -1} onClick={() => onAba(id)}
          className={`flex items-center justify-center gap-2 rounded-lg px-2 py-2 text-sm font-bold whitespace-nowrap transition ${ativa
            ? 'bg-gradient-to-r from-[#9333ea]/40 to-[#00ffff]/25 text-forte shadow'
            : 'text-slate-400 hover:bg-card hover:text-slate-200'}`}>
          {nome}
          {emUso === id && <span className={`${CHIP} border-cyan-400/40 bg-cyan-950/40 text-cyan-200`}>{t('passos.emUsoCurto')}</span>}
        </button>;
      })}
    </div>
  );
}
