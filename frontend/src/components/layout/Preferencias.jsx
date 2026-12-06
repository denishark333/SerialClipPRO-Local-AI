import { useEffect, useId, useRef, useState } from 'react';
import { useI18n } from '../../i18n/useI18n';

export function Preferencias() {
  const { t } = useI18n();
  const [aberto, setAberto] = useState(false);
  const raiz = useRef(null);
  const botao = useRef(null);
  const painel = useRef(null);
  const id = useId();

  useEffect(() => {
    if (!aberto) return;
    painel.current?.focus();
    const fora = event => {
      if (!raiz.current?.contains(event.target)) setAberto(false);
    };
    const teclado = event => {
      if (event.key === 'Escape') {
        event.preventDefault();
        setAberto(false);
        botao.current?.focus();
      }
    };
    document.addEventListener('pointerdown', fora);
    document.addEventListener('keydown', teclado);
    return () => {
      document.removeEventListener('pointerdown', fora);
      document.removeEventListener('keydown', teclado);
    };
  }, [aberto]);

  return <div ref={raiz} className="relative">
    <button ref={botao} type="button" title={t('cabecalho.preferencias')} aria-label={t('cabecalho.preferencias')}
      aria-haspopup="dialog" aria-expanded={aberto} aria-controls={aberto ? id : undefined}
      onClick={() => setAberto(value => !value)}
      className={`flex h-9 w-9 items-center justify-center rounded-xl border bg-[#0a0712] transition focus-visible:outline-2 focus-visible:outline-cyan-400 ${aberto ? 'border-cyan-400/60 text-cyan-300' : 'border-[#1b1528] text-slate-400 hover:border-purple-500/60 hover:text-cyan-300'}`}>
      <svg aria-hidden="true" viewBox="0 0 24 24" className="h-5 w-5" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round">
        <path d="m9.5 3-.5 2-2 1-2-.6-2 3.4 1.5 1.5v2.4L3 14.2l2 3.4 2-.6 2 1 .5 2h4l.5-2 2-1 2 .6 2-3.4-1.5-1.5v-2.4L20 8.8l-2-3.4-2 .6-2-1-.5-2Z" />
        <circle cx="11.5" cy="11.5" r="3" />
      </svg>
    </button>
    {aberto && <div ref={painel} id={id} role="dialog" aria-label={t('cabecalho.preferencias')} tabIndex={-1}
      className="absolute right-0 top-full z-40 mt-2 h-36 w-64 max-w-[calc(100vw-2rem)] rounded-xl border border-purple-500/50 bg-[#0e0a1a] p-4 shadow-xl shadow-black/50 outline-none">
      <h2 className="text-sm font-bold text-purple-100">{t('cabecalho.preferencias')}</h2>
    </div>}
  </div>;
}
