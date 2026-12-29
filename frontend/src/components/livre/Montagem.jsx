import { API_BASE_URL, MEDIA_BASE_URL } from '../../api';
import { useI18n } from '../../i18n/useI18n';
import { PASSOS_LIVRE, tempoCurto } from '../../livre';
import { NO_CELULAR } from '../../noCelular';
import { formatarTempo } from '../../opcoesPipeline';
import { BarraProgresso } from '../fila/BarraProgresso';
import { BaixarCorte } from '../pipeline/BaixarCorte';

const CARTAO = 'flex min-w-0 flex-col gap-3 rounded-xl border border-linha bg-card p-4 max-md:p-3';
export const PRINCIPAL = 'flex w-full items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-[#9333ea] to-cyan-600 px-5 py-3.5 text-[15px] font-bold text-white hover:brightness-110 focus-visible:outline-2 focus-visible:outline-cyan-400 disabled:cursor-default disabled:opacity-40 disabled:hover:brightness-100';
const BOLINHA = {
  feito: 'border-lime-400/60 bg-lime-950/60 text-lime-300',
  agora: 'animate-pulse border-cyan-300 bg-cyan-950/60 text-cyan-200',
  depois: 'border-slate-700 text-transparent',
};

const quantasCenas = (total, t) => total ? t(total === 1 ? 'livre.cenas.uma' : 'livre.cenas.varias', { total }) : t('livre.cenas.nenhuma');

/** Os passos que o app faz sozinho: antes de montar, o que vai acontecer; montando, onde ele está. */
function Passos({ andamento }) {
  const { t } = useI18n();
  // Nenhuma cena na fala: não há o que colocar, e o passo sai da lista.
  const passos = andamento?.cenas === 0 ? PASSOS_LIVRE.filter(passo => passo !== 'cenas') : PASSOS_LIVRE;
  const atual = andamento ? passos.indexOf(andamento.passo) : -1;
  const emCurso = andamento?.passo === 'cenas' && t('livre.passos.deTantas', { atual: Math.min(andamento.colocadas + 1, andamento.cenas), total: andamento.cenas });
  const detalhes = andamento && {
    silencios: t('livre.passos.menos', { tempo: tempoCurto(andamento.silencio ?? 0) }),
    juntar: andamento.takes > 1 ? t('livre.passos.emUm', { total: andamento.takes }) : '',
    legenda: t('livre.passos.estilo'),
    achar: quantasCenas(andamento.cenas, t),
  };
  return <ol className="flex flex-col">{passos.map((passo, i) => {
    const situacao = i < atual ? 'feito' : i === atual ? 'agora' : 'depois';
    return <li key={passo} data-situacao={situacao} aria-current={situacao === 'agora' ? 'step' : undefined}
      className="flex items-center gap-3 border-b border-linha-fraca py-3 last:border-0">
      <span aria-hidden="true" className={`flex h-6 w-6 shrink-0 items-center justify-center rounded-full border text-xs font-black ${BOLINHA[situacao]}`}>{situacao === 'feito' ? '✓' : '•'}</span>
      <span className={`text-sm font-semibold ${andamento && situacao === 'depois' ? 'text-slate-500' : 'text-forte'}`}>{t(`livre.passos.${passo}.${situacao === 'feito' ? 'feito' : 'fazer'}`)}</span>
      {situacao !== 'depois' && <span className="ml-auto text-right text-xs text-slate-400">{situacao === 'feito' ? detalhes[passo] : passo === 'cenas' && emCurso}</span>}
    </li>;
  })}</ol>;
}

export function OQueOAppFaz() {
  const { t } = useI18n();
  return <section aria-labelledby="titulo-sozinho" className={CARTAO}>
    <h2 id="titulo-sozinho" className="text-sm font-bold text-purple-100">{t('livre.sozinho')}</h2>
    <Passos andamento={null} />
    <p className="text-xs leading-relaxed text-slate-300">{t('livre.cenas.conhece')}</p>
    <p className="text-xs leading-relaxed text-slate-400">{t('livre.sozinhoDica')}</p>
  </section>;
}

export function Montando({ andamento, primeiro, cancelar }) {
  const { t } = useI18n();
  return <section aria-label={t('livre.montandoTitulo')} className={CARTAO}>
    <div className="sempre-escuro relative mx-auto aspect-[9/16] w-44 overflow-hidden rounded-xl bg-black">
      {primeiro && <img src={`${API_BASE_URL}/livre/takes/${primeiro.id}/miniatura`} alt="" className="h-full w-full object-cover opacity-50" />}
      <span role="status" className="absolute inset-0 flex items-center justify-center text-4xl font-black text-white [text-shadow:0_2px_12px_#000]">{andamento.pct}%</span></div>
    <BarraProgresso nome={t('livre.montandoTitulo')} progresso={andamento.pct} />
    <Passos andamento={andamento} />
    {NO_CELULAR && <p className="rounded-lg bg-painel px-3 py-2.5 text-center text-xs text-slate-300">{t('livre.podeBloquear')}</p>}
    <button type="button" onClick={cancelar} disabled={andamento.cancelando}
      className="self-center rounded-lg border border-rose-400/50 bg-rose-950/40 px-4 py-2 text-xs font-bold text-rose-100 hover:bg-rose-900/60 focus-visible:outline-2 focus-visible:outline-rose-400 disabled:opacity-50">
      {t(andamento.cancelando ? 'livre.cancelando' : 'livre.cancelar')}</button>
  </section>;
}

/** ``video``: a referência do player, que a lista de cenas usa; ``aoAndar`` recebe o instante em que ele está. */
export function VideoPronto({ pronto, video, aoAndar }) {
  const { t } = useI18n();
  const url = `/videos/${pronto.corte}`;
  return <section aria-label={t('livre.videoPronto')} className={`${CARTAO} items-center`}>
    <div className="sempre-escuro relative aspect-[9/16] w-[306px] max-w-full overflow-hidden rounded-xl bg-black outline outline-1 outline-white/30 max-md:w-[70vw]">
      {/* key: um vídeo montado de novo tem outro nome; o player recomeça com ele. O #t mostra o primeiro quadro no iPhone. */}
      <video key={url} ref={video} onTimeUpdate={evento => aoAndar(evento.currentTarget.currentTime)} onSeeking={evento => aoAndar(evento.currentTarget.currentTime)} data-clip-url={url} controls playsInline preload="metadata" src={`${MEDIA_BASE_URL}${url}#t=0.1`} className="h-full w-full object-contain">
        {t('pipeline.semVideo')}</video></div>
    <p className="text-xs text-slate-300"><b className="text-forte">{tempoCurto(pronto.duracao)}</b>
      {pronto.cenas?.length > 0 && <> · {quantasCenas(pronto.cenas.length, t)}</>}
      {pronto.silencio >= .5 && <> · {t('livre.silencioAMenos', { tempo: tempoCurto(pronto.silencio) })}</>}</p>
  </section>;
}

/** As cenas que o app colocou no vídeo pronto: clicar numa mostra o vídeo a partir dela. ``agora``: onde o vídeo está. */
export function CenasDoVideo({ pronto, agora, mostrar }) {
  const { t } = useI18n();
  const { cenas, corte } = pronto;
  if (!cenas) return null;   // montado antes de o app colocar cenas
  return <section aria-labelledby="titulo-cenas" className={CARTAO}>
    <div className="flex items-baseline justify-between gap-3">
      <h2 id="titulo-cenas" className="text-sm font-bold text-purple-100">{t('livre.cenas.titulo')}</h2>
      {cenas.length > 0 && <span className="text-xs text-slate-400">{t(NO_CELULAR ? 'livre.cenas.toque' : 'livre.cenas.clique')}</span>}</div>
    {cenas.length > 0 ? <ul className="flex flex-col gap-2">{cenas.map((cena, numero) => {
      const naTela = agora >= cena.inicio && agora < cena.fim;
      return <li key={cena.inicio}><button type="button" data-testid="cena" aria-current={naTela || undefined} onClick={() => mostrar(cena.inicio)}
        className={`flex w-full min-w-0 items-center gap-3 rounded-lg border p-2.5 text-left hover:border-cyan-400/60 focus-visible:outline-2 focus-visible:outline-cyan-400 ${naTela
          ? 'border-cyan-400 bg-cyan-950/30' : 'border-contorno-roxo/50 bg-painel'}`}>
        <img src={`${API_BASE_URL}/livre/cenas/${numero}/miniatura?${encodeURIComponent(corte)}`} alt="" className="h-16 w-9 shrink-0 rounded bg-black object-cover" />
        <span className="min-w-0 flex-1">
          <span className="flex flex-wrap items-baseline gap-x-2 text-sm font-bold text-forte">{t(`livre.cenas.tipos.${cena.tipo}`)}
            <span className="font-mono text-xs font-normal text-lime-300">{formatarTempo(Math.floor(cena.inicio))}</span></span>
          <span className="block text-xs leading-relaxed text-slate-400 [overflow-wrap:anywhere]">“{cena.frase}”</span></span>
      </button></li>;
    })}</ul>
      : <p className="text-xs leading-relaxed text-slate-300">{t(pronto.cenas_falharam ? 'livre.cenas.falharam' : 'livre.cenas.semNenhuma')}</p>}
  </section>;
}

export function Salvar({ pronto, voltar = null }) {
  const { t } = useI18n();
  const abrir = pagina => window.dispatchEvent(new CustomEvent('clippro:abrir-corte', { detail: { pagina, nome: pronto.corte } }));
  const atalho = 'rounded-lg border border-contorno-roxo/70 bg-painel px-3 py-2.5 text-xs font-bold text-slate-200 hover:border-cyan-400/60 focus-visible:outline-2 focus-visible:outline-cyan-400';
  return <section aria-label={t('livre.oQueFazer')} className={CARTAO}>
    <BaixarCorte url={`/videos/${pronto.corte}`} className={PRINCIPAL}>{t(NO_CELULAR ? 'livre.salvarCelular' : 'livre.salvarPc')}</BaixarCorte>
    <p className="text-center text-xs text-slate-400">{t('livre.naGaleria')}</p>
    <div className="flex flex-col gap-2 border-t border-linha-fraca pt-3">
      <p className="text-xs text-slate-400">{t('livre.mexerMais')}</p>
      <div className="grid grid-cols-2 gap-2">
        <button type="button" onClick={() => abrir('revisao')} className={atalho}>{t('livre.corrigirLegenda')}</button>
        <button type="button" onClick={() => abrir('edicao')} className={atalho}>{t('livre.abrirEdicao')}</button>
      </div>
      {voltar && <button type="button" onClick={voltar} className={atalho}>{t('livre.mudarTakes')}</button>}
    </div>
  </section>;
}
