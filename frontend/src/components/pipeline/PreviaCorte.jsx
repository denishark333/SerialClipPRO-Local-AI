import { useEffect, useLayoutEffect, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import { MEDIA_BASE_URL } from '../../api';
import { clipIdentity } from '../../clipIdentity';
import { lugarDaPrevia } from '../../lugarDaPrevia';
import { notaDoCorte, rotuloDaAvaliacao } from '../../notaCorte';
import { CirculoNota } from '../layout/CirculoNota';
import { useI18n } from '../../i18n/useI18n';

function Medidor({ rotulo, valor }) {
  return <div className="flex items-center justify-between gap-3">
    <dt className="text-slate-300">{rotulo}</dt>
    <dd className="flex items-center gap-2">
      <span aria-hidden="true" className="flex gap-1">
        {[1, 2, 3, 4, 5].map(n => <span key={n} className={`h-1.5 w-5 rounded-full ${n <= valor ? 'bg-gradient-to-r from-purple-500 to-cyan-400' : 'bg-[#231b38]'}`} />)}
      </span>
      <span className="w-6 text-right font-mono text-slate-200">{valor}/5</span>
    </dd>
  </div>;
}

/**
 * Prévia de um corte da Galeria, numa janela ao lado do card: o vídeo rodando sem som e a avaliação da IA.
 * Aberta pelo mouse, fecha quando ele sai; ``fixa`` (aberta por clique ou teclado), fica até a pessoa fechar.
 */
export function PreviaCorte({ url, curadoria, card, fixa, onEntrar, onSair, onFechar }) {
  const { t } = useI18n();
  const janela = useRef(null);
  const fechar = useRef(onFechar);
  const [lugar, setLugar] = useState(null);
  const nota = notaDoCorte(curadoria);
  const { titulo, quando } = clipIdentity(url, t);

  useEffect(() => { fechar.current = onFechar; });
  useLayoutEffect(() => {
    setLugar(lugarDaPrevia(card.getBoundingClientRect(), janela.current.getBoundingClientRect(), { width: window.innerWidth, height: window.innerHeight }));
  }, [card, url]);
  useEffect(() => {
    const fora = evento => !janela.current?.contains(evento.target);
    const tecla = evento => { if (evento.key === 'Escape') fechar.current(); };
    const rolar = evento => { if (fora(evento)) fechar.current(); };
    const clique = evento => { if (fora(evento) && !card.contains(evento.target)) fechar.current(); };
    window.addEventListener('keydown', tecla);
    window.addEventListener('scroll', rolar, true);
    window.addEventListener('resize', rolar);
    window.addEventListener('pointerdown', clique);
    return () => {
      window.removeEventListener('keydown', tecla);
      window.removeEventListener('scroll', rolar, true);
      window.removeEventListener('resize', rolar);
      window.removeEventListener('pointerdown', clique);
    };
  }, [card]);
  useEffect(() => { if (fixa) janela.current.focus({ preventScroll: true }); }, [fixa, url]);

  return createPortal(
    <div ref={janela} role="dialog" aria-label={t('pipeline.previa', { corte: titulo })} tabIndex={-1} onPointerEnter={onEntrar} onPointerLeave={onSair}
      style={lugar || { left: 0, top: 0, visibility: 'hidden' }}
      className="fixed z-40 flex max-h-[calc(100vh-24px)] max-w-[calc(100vw-24px)] gap-4 overflow-hidden rounded-2xl border border-purple-500/70 bg-[#0e0a1a] p-3 text-slate-100 shadow-2xl shadow-black/70 outline-none">
      <video key={url} src={`${MEDIA_BASE_URL}${url}`} autoPlay muted loop playsInline controls
        className="aspect-[9/16] h-[min(540px,calc(100vh-48px))] shrink-0 rounded-lg border border-[#1f1633] bg-black object-contain" />
      {curadoria && <div className="flex w-64 min-w-0 flex-col gap-4 overflow-y-auto py-1 pr-1 text-xs">
        <div className="flex items-start justify-between gap-3">
          <div className="min-w-0">
            <p className="text-sm font-bold text-white">{titulo}</p>
            <p className="text-[11px] text-slate-400">{quando}</p>
          </div>
          <button type="button" onClick={onFechar} aria-label={t('comum.fechar')} className="botao-metal grid h-6 w-6 shrink-0 place-items-center rounded-md text-slate-200">
            <svg viewBox="0 0 12 12" className="h-2.5 w-2.5" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" aria-hidden="true"><path d="m2 2 8 8M10 2l-8 8" /></svg>
          </button>
        </div>
        <div className="flex items-center gap-3 rounded-xl border border-[#231b38] bg-[#090612] p-3">
          <CirculoNota nota={nota} t={t} />
          <p className="font-semibold text-slate-100">{rotuloDaAvaliacao(curadoria, t)}</p>
        </div>
        {nota && <dl className="flex flex-col gap-2">
          {['interesse', 'clareza', 'desfecho'].map(chave => <Medidor key={chave} rotulo={t(`pipeline.${chave}`)} valor={nota[chave]} />)}
        </dl>}
        {curadoria.motivo && <div>
          <p className="mb-1 text-[10px] font-bold uppercase tracking-wider text-purple-300">{t('pipeline.oQueAcontece')}</p>
          <p className="leading-relaxed text-slate-300">{curadoria.motivo}</p>
        </div>}
        {curadoria.fala_chave && <div>
          <p className="mb-1 text-[10px] font-bold uppercase tracking-wider text-purple-300">{t('pipeline.falaMarcante')}</p>
          <blockquote className="border-l-2 border-cyan-400/60 pl-3 italic leading-relaxed text-slate-300">{curadoria.fala_chave}</blockquote>
        </div>}
      </div>}
    </div>, document.body);
}
