import { useEffect, useMemo, useRef, useState } from 'react';
import { useI18n } from '../../i18n/useI18n';
import { FonteDoVideo, useFonteDoVideo } from '../studio/fonteDoVideo';
import { acompanharPonteiro } from '../studio/gestos';
import { MontagemCorte } from '../studio/MontagemCorte';
import { CONTORNO_NO_CORTE, CORES_LEGENDA, FONTES_LEGENDA, alturaNaCena, letraNoCorte, limitarAltura, margemLateralPct, posicaoLegendaCss } from '../../legendas';
import { centroDaLegenda } from '../../zonasPlataformas';
import { CamadaDaFala, PegadorDaFala } from './FalaNaCena';
import { LegendaForte, LegendaForteNaPrevia } from './LegendaForte';
import { ConteudoTitulo } from './TituloNoVideo';
import { usePessoa } from './efeitos/usePessoa';
import { useFalaNaCena } from './useFalaNaCena';
import { RecorteDaPessoa } from '../studio/recorteDaPessoa';
import { ZoomDaFala } from '../studio/zoomDaFala';
import { frasesNaTela, naAltura } from '../../falaNaCena';
import { aparenciaNoTemplate } from '../../templatesVertical';
import { pontoDoVideo, saltar, vaiSaltar } from '../../saltoNoVideo';

function Icon({ kind }) {
  return <svg aria-hidden="true" viewBox="0 0 24 24" className="h-4 w-4" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
    {kind === 'play' && <path d="m8 5 11 7-11 7V5Z" />}
    {kind === 'pause' && <path d="M8 5v14M16 5v14" />}
    {kind === 'reset' && <><path d="M3 10a9 9 0 1 1 2 8M3 4v6h6" /></>}
    {kind === 'left' && <path d="M19 12H5m6-6-6 6 6 6" />}
    {kind === 'right' && <path d="M5 12h14m-6-6 6 6-6 6" />}
  </svg>;
}

/** Título e legenda por cima de uma prévia 9:16, com a fonte, as cores, os tamanhos e as alturas da
 *  Marca do Canal. Sem a aparência carregada, a legenda sai no estilo simples de antes.
 *  ``arrastar``: atributos que deixam a legenda arrastável; sem frase no instante, ``fantasma`` aparece
 *  apagada no lugar dela, para dar onde pegar. ``fala``: as legendas e o vídeo, para o estilo Palavra forte se mexer com ele.
 *  A legenda Fala na cena não passa por aqui: ela tem as camadas dela (FalaNaPrevia). */
function TextosNoCorte({ aparencia, titulo, destaque, legenda, fantasma, arrastar, fala }) {
  const fonte = FONTES_LEGENDA.find(f => f.id === aparencia?.fonte_legenda) || FONTES_LEGENDA[0];
  // O título pode ter fonte própria; "igual" (o padrão) fica com a da legenda.
  const fonteTitulo = FONTES_LEGENDA.find(f => f.id === aparencia?.fonte_titulo) || fonte;
  const texto = cor => ({ fontFamily: `'${fonte.corte}', sans-serif`, fontWeight: fonte.peso, color: cor, ...CONTORNO_NO_CORTE });
  const tamanhoLegenda = aparencia?.tamanho_legenda || 100;
  const margemLegenda = margemLateralPct(tamanhoLegenda);
  const forte = aparencia?.estilo_legenda === 'forte';
  const andando = forte && fala.tocando;
  const frase = legenda || (arrastar && fantasma);
  return <>
    {aparencia?.mostrar_legenda !== false && aparencia?.estilo_legenda !== 'cena' && (frase || andando) && <span data-testid="legenda-na-previa" {...arrastar}
      className={`absolute text-center ${legenda || andando ? '' : 'opacity-50'} ${arrastar ? arrastar.className : 'pointer-events-none'}`}
      style={{ ...texto(CORES_LEGENDA[aparencia?.cor_legenda] || CORES_LEGENDA.amarelo), ...letraNoCorte(tamanhoLegenda),
        left: `${margemLegenda}%`, right: `${margemLegenda}%`, ...posicaoLegendaCss(aparencia) }}>
      {!forte ? frase : legenda || andando ? <LegendaForteNaPrevia {...fala} aparencia={aparencia} /> : <LegendaForte frase={{ text: frase }} aparencia={aparencia} />}</span>}
    {aparencia?.mostrar_titulo && titulo?.trim() && <span data-testid="titulo-na-previa" className="pointer-events-none absolute text-center"
      style={{ fontFamily: `'${fonteTitulo.corte}', sans-serif`, ...letraNoCorte(aparencia.tamanho_titulo),
        left: `${margemLateralPct(100)}%`, right: `${margemLateralPct(100)}%`, top: `${aparencia.altura_titulo ?? 22}%`, transform: 'translateY(-50%)' }}>
      <ConteudoTitulo aparencia={aparencia} texto={titulo.trim()} fonte={fonteTitulo} destaque={destaque} margemTela={margemLateralPct(100)} /></span>}
  </>;
}

/** A legenda Fala na cena por cima da montagem: as palavras de trás, a pessoa recortada e as da frente. Enquanto o recorte não chega, as
 *  de trás aparecem por cima dela, com o andamento embaixo. */
function FalaNaPrevia({ plano, pessoa, enquadramento, aspecto, aparencia, video, tocando, posicao, arrastar }) {
  const { t } = useI18n();
  const frases = plano.frases;
  const camada = { frases, aparencia, video, tocando, posicao };
  const daFrente = frasesNaTela(frases, posicao).findLast(frase => frase.lugar === 'frente');
  const partes = Object.values(pessoa.andamento);
  const andando = !pessoa.falhou && (!plano.pronto || (plano.janelas.length > 0 && !(partes.length && partes.every(parte => parte.pronto))));
  const total = partes.reduce((soma, parte) => soma + parte.blocos.length, 0);
  const pct = Math.min(99, Math.round(100 * partes.reduce((soma, parte) => soma + parte.progresso * parte.blocos.length, 0) / Math.max(1, total)));
  const aviso = 'absolute inset-x-1 bottom-1 z-10 mx-auto w-fit rounded-full bg-black/75 px-2 py-0.5 text-center text-[10px] font-semibold';
  return <>
    <CamadaDaFala {...camada} camada="atras" />
    {pessoa.recorte && <div data-testid="pessoa-na-frente" className="pointer-events-none absolute inset-0">
      <RecorteDaPessoa.Provider value={pessoa.recorte}><MontagemCorte value={enquadramento} aspecto={aspecto} /></RecorteDaPessoa.Provider>
    </div>}
    <CamadaDaFala {...camada} camada="frente" />
    {arrastar && daFrente && <PegadorDaFala frase={daFrente} arrastar={arrastar} />}
    {andando && <span role="status" className={`${aviso} pointer-events-none text-amber-100`}>{plano.pronto
      ? t('revisao.efeitos.animado.pessoa.recortando', { pct }) : t('revisao.procurandoPessoa')}</span>}
    {pessoa.falhou && plano.janelas.length > 0 && <button type="button" onClick={pessoa.tentarDeNovo} className={`${aviso} text-amber-100 underline underline-offset-2`}>
      {t('revisao.efeitos.animado.pessoa.falhou')}. {t('revisao.efeitos.animado.pessoa.deNovo')}</button>}
  </>;
}

/** Etapa Texto e título, num card só: o título à esquerda, as legendas ao lado e, no canto direito, a
 *  prévia vertical (o único player do editor) com a posição e os limites do corte logo abaixo dela.
 *  O play da seleção para no fim do corte; a reprodução pelos controles do vídeo segue livre.
 *  ``legendas``: recebe o plano da Fala na cena (ou null), para mostrar em cada legenda o que o app escolheu. */
export function ReviewCutRange({ corte, mediaUrl, onPlayer, onTime, onChange, onAlturaLegenda, aparencia, enquadramento, enquadramentoMudado = null, titulo, legendas }) {
  const { t } = useI18n();
  const panel = useRef(null);
  const video = useRef(null);
  const tocandoSelecao = useRef(false);
  // A montagem do corte desenha os quadros deste player.
  const fonte = useFonteDoVideo(video, mediaUrl);
  const tela = useRef(null);
  const [aspecto, setAspecto] = useState(16 / 9);
  const [playing, setPlaying] = useState(false);
  const [tickCount, setTickCount] = useState(7);
  const [position, setPosition] = useState(corte.inicio_corte);
  const start = corte.inicio_corte;
  const end = corte.fim_corte;
  const duration = corte.duracao;
  const left = 100 * start / duration;
  const right = 100 * end / duration;
  const naHora = corte.legendas.find(g => position >= g.start && position < g.end);
  const subtitle = naHora?.text;
  // Numa cena do Modo Livre a legenda vai para o lugar que a cena deixou, como no vídeo final.
  const daCena = corte.altura_legenda == null ? alturaNaCena(corte.cenas, naHora?.start ?? position) : null;

  // Altura da legenda só neste corte (arrastada na prévia); sem ela vale a posição da Marca do Canal.
  const [arrastandoLegenda, setArrastandoLegenda] = useState(false);
  // Num template do corte vertical, o título e a legenda automática vão para as faixas, como no render.
  const aparenciaBase = aparenciaNoTemplate(aparencia, enquadramento, aspecto);
  const alturaPropria = corte.altura_legenda ?? daCena;
  const aparenciaDoCorte = alturaPropria == null ? aparenciaBase
    : { ...aparenciaBase, posicao_legenda: 'manual', altura_legenda: alturaPropria };
  // Fala na cena: o app manda onde cada palavra fica, e o recorte da pessoa nos trechos com palavras atrás dela.
  const naCena = aparencia?.estilo_legenda === 'cena' && aparencia.mostrar_legenda !== false;
  const doApp = useFalaNaCena({ corte, enquadramento: enquadramentoMudado, aparencia, ativo: naCena });
  const altura = corte.altura_legenda ?? null;
  const plano = doApp && altura !== null && altura !== doApp.altura ? { ...doApp, frases: naAltura(doApp.frases, altura) } : doApp;
  const zooms = useMemo(() => doApp?.frases.map(frase => frase.zoom).filter(Boolean), [doApp]);
  // Os trechos perto de onde o vídeo está vêm primeiro.
  const perto = Math.round(position / 20) * 20;
  const pessoa = usePessoa({ corte, visivel: naCena, enquadramento: enquadramentoMudado, pedidos: (plano?.janelas ?? [])
    .map(([de, ate], n) => [n, de, ate]).sort(([, a, b], [, c, d]) => Math.abs(a + b - 2 * perto) - Math.abs(c + d - 2 * perto)) });
  const daFrente = plano?.frases && frasesNaTela(plano.frases, position).findLast(frase => frase.lugar === 'frente');
  const centroLegenda = corte.altura_legenda ?? (daFrente ? daFrente.meio / 19.2 : daCena ?? centroDaLegenda(aparenciaBase));
  function arrastarLegenda(evento) {
    const caixa = tela.current?.getBoundingClientRect();
    if (!caixa?.height || evento.isPrimary === false) return;
    evento.preventDefault();
    evento.currentTarget.setPointerCapture?.(evento.pointerId);
    setArrastandoLegenda(true);
    const inicio = { y: evento.clientY, centro: centroLegenda };
    // Só o movimento muda a altura: um clique sem arrastar não tira a legenda do padrão da Marca.
    acompanharPonteiro(evento, e => onAlturaLegenda(limitarAltura(inicio.centro + (e.clientY - inicio.y) / caixa.height * 100)),
      () => setArrastandoLegenda(false));
  }
  // Pelo teclado: setas mudam 1% (com Shift, 5%).
  function alturaPeloTeclado(evento) {
    const passo = { ArrowUp: -1, ArrowDown: 1 }[evento.key];
    if (!passo) return;
    evento.preventDefault();
    onAlturaLegenda(limitarAltura(centroLegenda + passo * (evento.shiftKey ? 5 : 1)));
  }
  const legendaArrastavel = onAlturaLegenda && aparencia && {
    role: 'slider', tabIndex: 0, 'aria-label': t('revisao.alturaLegenda'), 'aria-valuemin': 5, 'aria-valuemax': 95,
    'aria-valuenow': Math.round(centroLegenda), 'aria-valuetext': `${Math.round(centroLegenda)}%`,
    title: t('revisao.arrastarLegenda'), onPointerDown: arrastarLegenda, onKeyDown: alturaPeloTeclado,
    className: `z-10 select-none touch-none rounded outline-dashed outline-1 focus-visible:outline-cyan-300 ${arrastandoLegenda ? 'cursor-grabbing outline-cyan-300' : 'cursor-ns-resize outline-transparent hover:outline-cyan-300/70'}`,
  };

  useEffect(() => {
    const element = panel.current;
    const update = () => setTickCount(Math.max(3, Math.min(9, Math.floor((element?.clientWidth ?? 300) / 70))));
    update();
    const observer = new ResizeObserver(update);
    observer.observe(element);
    return () => observer.disconnect();
  }, []);

  function seek(value) {
    const atual = video.current;
    tocandoSelecao.current = false;
    atual.pause();
    saltar(atual, value);
    setPosition(value); onTime(value);
  }

  function boundary(edge, value) {
    const next = edge === 'start' ? Math.max(0, Math.min(value, end - .01))
      : Math.min(duration, Math.max(value, start + .01));
    const rounded = Math.round(next * 100) / 100;
    onChange(edge === 'start' ? rounded : start, edge === 'end' ? rounded : end);
    seek(edge === 'start' ? next : Math.max(start, next - .05));
  }

  /** Um play só. Dentro do corte toca até o fim dele e para; parado no fim, recomeça do início do corte.
   *  Fora do corte (a pessoa levou a posição até lá para decidir se estende) toca livre. */
  function toggle() {
    const atual = video.current;
    if (!atual.paused) { atual.pause(); return; }
    if (Math.abs(pontoDoVideo(atual) - end) < .06) saltar(atual, start);
    const ponto = pontoDoVideo(atual);
    tocandoSelecao.current = ponto >= start - .01 && ponto < end;
    atual.play().catch(() => setPlaying(false));
  }

  const button = 'flex h-7 w-8 items-center justify-center rounded-md border border-purple-500/60 bg-purple-950 text-cyan-200 hover:border-cyan-400 hover:bg-cyan-950 focus-visible:outline-2 focus-visible:outline-cyan-400 disabled:opacity-30 disabled:cursor-not-allowed max-md:h-10 max-md:w-10 max-md:shrink-0';
  const arrow = (edge, delta, label) => <button type="button" className={`${button} ${delta > 0 ? 'max-md:order-2' : ''}`} title={t(label)} aria-label={t(label)}
    disabled={edge === 'start' ? (delta < 0 ? start <= 0 : start >= end - .01) : (delta < 0 ? end <= start + .01 : end >= duration)}
    onClick={() => boundary(edge, (edge === 'start' ? start : end) + delta)}><Icon kind={delta < 0 ? 'left' : 'right'} /></button>;
  const exato = (edge, valor, minimo, maximo, cor, rotulo) => <input type="number" min={minimo} max={maximo} step="0.01" value={valor}
    aria-label={t(rotulo)} onChange={e => { if (e.target.value !== '' && Number.isFinite(e.target.valueAsNumber)) boundary(edge, e.target.valueAsNumber); }}
    className={`w-16 rounded border ${cor} bg-card px-1 py-0.5 text-[11px] text-cyan-300 max-md:order-1 max-md:h-10 max-md:min-w-0 max-md:flex-1 max-md:text-center`} />;
  // No celular cada limite tem a sua linha, com o nome em cima.
  const nomeDoLimite = rotulo => <span aria-hidden="true" className="hidden w-full text-[11px] leading-none text-slate-400 max-md:block">{t(rotulo)}</span>;
  return <section className="review-cut-range min-w-0 rounded-xl border border-purple-500/50 bg-purple-950/20 p-3 sm:p-4 max-md:p-2" aria-label={t('revisao.limitesTitulo')}>
    {/* Título | legendas | (espaço para o que vier, como modelos de título) | prévia no canto direito, como o
        corte final, com os controles logo abaixo dela. No celular, a prévia e os controles vêm primeiro e ficam à vista
        enquanto o título e as legendas rolam embaixo. */}
    <div className="grid gap-5 max-md:flex max-md:flex-col max-md:gap-4 lg:grid-cols-[minmax(0,380px)_minmax(0,520px)_minmax(0,1fr)_auto]">
    <div className="min-w-0 flex flex-col gap-3">{titulo}</div>
    {/* As legendas acompanham a altura da coluna da prévia e rolam por dentro dela. */}
    <div className="flex min-w-0 max-h-[520px] flex-col max-md:max-h-none lg:h-0 lg:min-h-full lg:max-h-none">{legendas(doApp)}</div>
    <div aria-hidden="true" className="hidden lg:block" />
    <div className="flex w-full flex-col gap-2 justify-self-center max-md:sticky max-md:top-14 max-md:z-20 max-md:order-first max-md:grid max-md:grid-cols-[auto_minmax(0,1fr)] max-md:items-center max-md:gap-x-3 max-md:rounded-b-lg max-md:bg-card max-md:pb-2 md:w-[400px]">
    <div ref={tela} data-testid="previa-corte" className="sempre-escuro review-cut-range__previa review-reference-frame relative self-center overflow-hidden rounded-lg bg-black" style={{ aspectRatio: '9 / 16', containerType: 'inline-size' }}>
      {/* O player (som e tempo) fica atrás; a tela mostra o corte montado com o enquadramento. */}
      <video ref={el => { video.current = el; onPlayer(el); }} src={mediaUrl} preload="metadata" playsInline aria-hidden="true" className="pointer-events-none absolute inset-0 h-full w-full opacity-0"
        onLoadedMetadata={e => {
          const atual = e.currentTarget;
          if (atual.videoWidth > 0 && atual.videoHeight > 0) setAspecto(atual.videoWidth / atual.videoHeight);
          atual.currentTime = start;
        }}
        onPlay={() => setPlaying(true)}
        onPause={() => { setPlaying(false); tocandoSelecao.current = false; }}
        onEnded={() => setPlaying(false)}
        onTimeUpdate={e => {
          const atual = e.currentTarget;
          if (vaiSaltar(atual)) return;
          if (tocandoSelecao.current && !atual.paused && atual.currentTime >= end) { atual.pause(); atual.currentTime = end; }
          setPosition(atual.currentTime); onTime(atual.currentTime);
        }} />
      <FonteDoVideo.Provider value={fonte}><ZoomDaFala.Provider value={zooms}><MontagemCorte value={enquadramento} aspecto={aspecto} />
        {plano && <FalaNaPrevia plano={plano} pessoa={pessoa} enquadramento={enquadramento} aspecto={aspecto} aparencia={aparencia}
          video={video} tocando={playing} posicao={position} arrastar={legendaArrastavel} />}
      </ZoomDaFala.Provider></FonteDoVideo.Provider>
      <TextosNoCorte aparencia={aparenciaDoCorte} titulo={corte.titulo} destaque={corte.destaque_titulo} legenda={subtitle}
        fantasma={corte.legendas[0]?.text} arrastar={legendaArrastavel}
        fala={{ legendas: corte.legendas, video, tocando: playing, posicao: position }} />
    </div>
    {enquadramento.ativo && <p className="text-center text-[10px] leading-snug text-slate-400 max-md:hidden">{t('revisao.previaAproximada')}</p>}
    {/* Posição no vídeo. */}
    <input type="range" min="0" max={duration} step="0.01" value={position} aria-label={t('revisao.posicaoVideo')}
      aria-valuetext={`${position.toFixed(2)} s`} onChange={e => seek(Number(e.target.value))} className="w-full accent-cyan-400 max-md:col-span-2 max-md:h-8" />
    {/* Limites do corte. */}
    <div ref={panel} className="review-trim-timeline max-md:col-span-2" style={{ '--trim-start': `${left}%`, '--trim-width': `${right-left}%`, '--trim-position': `${Math.max(0, Math.min(100, 100*position/duration))}%` }}>
      <div className="review-trim-timeline__track" aria-hidden="true"><div className="review-trim-timeline__selection" /><div className="review-trim-timeline__position" /></div>
      <input className="review-trim-timeline__input review-trim-timeline__input--start" type="range" min="0" max={duration} step="0.01" value={start}
        aria-label={t('revisao.inicioCorte')} aria-valuetext={`${start.toFixed(2)} s`} title={`${t('revisao.inicio')} ${start.toFixed(2)}`}
        onChange={e => boundary('start', Number(e.target.value))} />
      <input className="review-trim-timeline__input review-trim-timeline__input--end" type="range" min="0" max={duration} step="0.01" value={end}
        aria-label={t('revisao.fimCorte')} aria-valuetext={`${end.toFixed(2)} s`} title={`${t('revisao.fim')} ${end.toFixed(2)}`}
        onChange={e => boundary('end', Number(e.target.value))} />
      <div className="flex justify-between pt-5 font-mono max-md:pt-9 text-[9px] text-slate-500" aria-hidden="true">{Array.from({ length: tickCount }, (_, i) => <span key={i}>{(duration * i / (tickCount - 1)).toFixed(1)}</span>)}</div>
    </div>
    {/* Uma linha só: início | play e restaurar | fim. No celular, ao lado da prévia, um embaixo do outro. */}
    <div className="flex items-center justify-between gap-1 max-md:col-start-2 max-md:row-start-1 max-md:flex-col max-md:items-stretch max-md:gap-3">
      <div className="flex items-center gap-1 max-md:flex-wrap">{nomeDoLimite('revisao.inicio')}{arrow('start', -.1, 'revisao.anteciparInicio')}{arrow('start', .1, 'revisao.avancarInicio')}
        {exato('start', start, 0, end - .01, 'border-cyan-700', 'revisao.inicioExato')}</div>
      <div className="flex items-center gap-1 max-md:order-first max-md:gap-2">
      <button type="button" className={`${button} max-md:flex-1`} title={t(playing ? 'revisao.pausarSelecao' : 'revisao.reproduzirSelecao')} aria-label={t(playing ? 'revisao.pausarSelecao' : 'revisao.reproduzirSelecao')} onClick={toggle}><Icon kind={playing ? 'pause' : 'play'} /></button>
      <button type="button" className={button} title={t('revisao.restaurarLimites')} aria-label={t('revisao.restaurarLimites')} onClick={() => {
        const initialStart = corte.inicio_inicial ?? 0;
        onChange(initialStart, corte.fim_inicial ?? duration); seek(initialStart);
      }}><Icon kind="reset" /></button>
      </div>
      <div className="flex items-center gap-1 max-md:flex-wrap">{nomeDoLimite('revisao.fim')}{exato('end', end, start + .01, duration, 'border-contorno-roxo', 'revisao.fimExato')}
        {arrow('end', -.1, 'revisao.anteciparFim')}{arrow('end', .1, 'revisao.avancarFim')}</div>
    </div>
    <p className="text-center text-[11px] leading-snug text-cyan-300 max-md:col-span-2 max-md:flex max-md:justify-between"><span>{t('revisao.posicaoAtual', { tempo: position.toFixed(2) })}</span><br className="max-md:hidden" /><span>{t('revisao.duracaoSelecao', { duracao: (end-start).toFixed(2) })}</span></p>
    </div>
    </div>
  </section>;
}
