import { useEffect, useRef, useState } from 'react';
import { useI18n } from '../../i18n/useI18n';

function Icon({ kind }) {
  return <svg aria-hidden="true" viewBox="0 0 24 24" className="h-4 w-4" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
    {kind === 'play' && <path d="m8 5 11 7-11 7V5Z" />}
    {kind === 'pause' && <path d="M8 5v14M16 5v14" />}
    {kind === 'reset' && <><path d="M3 10a9 9 0 1 1 2 8M3 4v6h6" /></>}
    {kind === 'left' && <path d="M19 12H5m6-6-6 6 6 6" />}
    {kind === 'right' && <path d="M5 12h14m-6-6 6 6-6 6" />}
  </svg>;
}

export function ReviewCutRange({ corte, mediaUrl, mediaBox, sourcePlayer, onChange }) {
  const { t } = useI18n();
  const panel = useRef(null);
  const video = useRef(null);
  const [playing, setPlaying] = useState(false);
  const [tickCount, setTickCount] = useState(7);
  const [position, setPosition] = useState(corte.inicio_corte);
  const start = corte.inicio_corte;
  const end = corte.fim_corte;
  const duration = corte.duracao;
  const left = 100 * start / duration;
  const right = 100 * end / duration;
  const subtitle = corte.legendas.find(g => position >= g.start && position < g.end)?.text;

  useEffect(() => {
    const element = mediaBox.current;
    const update = () => {
      panel.current?.style.setProperty('--review-video-height', `${element.getBoundingClientRect().height}px`);
      panel.current?.style.setProperty('--review-video-offset', `${element.getBoundingClientRect().top - element.parentElement.getBoundingClientRect().top}px`);
      setTickCount(Math.max(3, Math.min(9, Math.floor((panel.current?.clientWidth ?? 600) / 80))));
    };
    update();
    const observer = new ResizeObserver(update);
    observer.observe(element);
    return () => observer.disconnect();
  }, [mediaBox]);

  useEffect(() => {
    const source = sourcePlayer.current;
    const pausePreview = () => video.current?.pause();
    source?.addEventListener('play', pausePreview);
    return () => source?.removeEventListener('play', pausePreview);
  }, [sourcePlayer]);

  function seek(value) {
    const player = video.current;
    player.pause();
    player.currentTime = value;
    setPosition(value);
  }

  function boundary(edge, value) {
    const next = edge === 'start' ? Math.max(0, Math.min(value, end - .01))
      : Math.min(duration, Math.max(value, start + .01));
    const rounded = Math.round(next * 100) / 100;
    onChange(edge === 'start' ? rounded : start, edge === 'end' ? rounded : end);
    seek(edge === 'start' ? next : Math.max(start, next - .05));
  }

  function toggle() {
    const player = video.current;
    if (!player.paused) { player.pause(); return; }
    sourcePlayer.current?.pause();
    if (player.currentTime < start || player.currentTime >= end - .01) player.currentTime = start;
    player.play().catch(() => setPlaying(false));
  }

  const button = 'flex h-7 w-8 items-center justify-center rounded-md border border-purple-500/60 bg-purple-950 text-cyan-200 hover:border-cyan-400 hover:bg-cyan-950 focus-visible:outline-2 focus-visible:outline-cyan-400 disabled:opacity-30 disabled:cursor-not-allowed';
  const arrow = (edge, delta, label) => <button type="button" className={button} title={t(label)} aria-label={t(label)}
    disabled={edge === 'start' ? (delta < 0 ? start <= 0 : start >= end - .01) : (delta < 0 ? end <= start + .01 : end >= duration)}
    onClick={() => boundary(edge, (edge === 'start' ? start : end) + delta)}><Icon kind={delta < 0 ? 'left' : 'right'} /></button>;
  return <section ref={panel} className="review-cut-range relative min-w-0 rounded-xl border border-purple-500/50 bg-purple-950/20 p-2.5 lg:col-start-2 lg:row-start-1" aria-label={t('revisao.limitesTitulo')}>
    <span className="absolute inset-x-0 -top-[18px] text-center text-[10px] text-slate-400">{t('revisao.previaApoio')}</span>
    <div className="relative min-h-0 flex-1 flex justify-center">
    <div className="review-reference-frame relative h-full max-w-full overflow-hidden rounded-lg bg-black" style={{ aspectRatio: '9 / 16' }}>
      <video ref={video} src={mediaUrl} preload="metadata" playsInline className="h-full w-full object-contain"
        onLoadedMetadata={e => { e.currentTarget.currentTime = start; }}
        onPlay={() => setPlaying(true)} onPause={() => setPlaying(false)} onEnded={() => setPlaying(false)}
        onTimeUpdate={e => {
          const player = e.currentTarget;
          if (!player.paused && player.currentTime >= end) { player.pause(); player.currentTime = end; }
          setPosition(player.currentTime);
        }} />
      <p className="pointer-events-none absolute bottom-2 left-1 right-1 text-center font-bold text-yellow-300" style={{ textShadow: '1px 1px 3px black' }}>{subtitle}</p>
    </div>
    <div className="absolute bottom-0 inset-x-0 flex items-center justify-between gap-1 text-[10px] text-cyan-300">
      <input type="number" min="0" max={end - .01} step="0.01" value={start} aria-label={t('revisao.inicioExato')} onChange={e => { if (e.target.value !== '' && Number.isFinite(e.target.valueAsNumber)) boundary('start', e.target.valueAsNumber); }} className="w-20 rounded border border-cyan-700 bg-[#0e0a1a] px-1 py-0.5" />
      <input type="number" min={start + .01} max={duration} step="0.01" value={end} aria-label={t('revisao.fimExato')} onChange={e => { if (e.target.value !== '' && Number.isFinite(e.target.valueAsNumber)) boundary('end', e.target.valueAsNumber); }} className="w-20 rounded border border-purple-700 bg-[#0e0a1a] px-1 py-0.5" />
    </div>
    </div>
    <div className="review-trim-timeline" style={{ '--trim-start': `${left}%`, '--trim-width': `${right-left}%`, '--trim-position': `${Math.max(0, Math.min(100, 100*position/duration))}%` }}>
      <div className="review-trim-timeline__track" aria-hidden="true"><div className="review-trim-timeline__selection" /><div className="review-trim-timeline__position" /></div>
      <input className="review-trim-timeline__input review-trim-timeline__input--start" type="range" min="0" max={duration} step="0.01" value={start}
        aria-label={t('revisao.inicioCorte')} aria-valuetext={`${start.toFixed(2)} s`} title={`${t('revisao.inicio')} ${start.toFixed(2)}`}
        onChange={e => boundary('start', Number(e.target.value))} />
      <input className="review-trim-timeline__input review-trim-timeline__input--end" type="range" min="0" max={duration} step="0.01" value={end}
        aria-label={t('revisao.fimCorte')} aria-valuetext={`${end.toFixed(2)} s`} title={`${t('revisao.fim')} ${end.toFixed(2)}`}
        onChange={e => boundary('end', Number(e.target.value))} />
      <div className="flex justify-between pt-5 font-mono text-[9px] text-slate-500" aria-hidden="true">{Array.from({ length: tickCount }, (_, i) => <span key={i}>{(duration * i / (tickCount - 1)).toFixed(1)}</span>)}</div>
    </div>
    <div className="flex items-center justify-between gap-1">
      <div className="flex gap-1">{arrow('start', -.1, 'revisao.anteciparInicio')}{arrow('start', .1, 'revisao.avancarInicio')}</div>
      <div className="flex gap-1">
      <button type="button" className={button} title={t(playing ? 'revisao.pausarSelecao' : 'revisao.reproduzirSelecao')} aria-label={t(playing ? 'revisao.pausarSelecao' : 'revisao.reproduzirSelecao')} onClick={toggle}><Icon kind={playing ? 'pause' : 'play'} /></button>
      <button type="button" className={button} title={t('revisao.restaurarLimites')} aria-label={t('revisao.restaurarLimites')} onClick={() => {
        const initialStart = corte.inicio_inicial ?? 0;
        onChange(initialStart, corte.fim_inicial ?? duration); seek(initialStart);
      }}><Icon kind="reset" /></button>
      </div>
      <div className="flex gap-1">{arrow('end', -.1, 'revisao.anteciparFim')}{arrow('end', .1, 'revisao.avancarFim')}</div>
    </div>
    <p className="text-center text-[10px] text-cyan-300">{t('revisao.duracaoSelecao', { duracao: (end-start).toFixed(2) })}</p>
  </section>;
}
