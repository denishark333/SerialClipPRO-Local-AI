import { useRef, useState } from 'react';
import { API_BASE_URL } from '../../api';
import { useI18n } from '../../i18n/useI18n';
import { ACEITA_VIDEO, mover, tempoCurto } from '../../livre';
import { NO_CELULAR, NO_IPHONE } from '../../noCelular';
import { formatarTempo } from '../../opcoesPipeline';
import { useTelaPequena } from '../../telaPequena';
import { NavIcon } from '../icons/Icons';

const LINHA = 'flex items-center gap-3 rounded-lg border bg-painel p-2';
const tirar = 'flex h-9 w-9 max-md:h-11 max-md:w-11 shrink-0 items-center justify-center rounded-lg text-lg leading-none text-slate-500 hover:bg-chip hover:text-rose-200 focus-visible:outline-2 focus-visible:outline-cyan-400 disabled:opacity-30';

/** Onde os vídeos entram: clicar (ou tocar) abre a escolha de arquivos; no PC, também dá para arrastar para cá. */
function Escolher({ enviar, travado }) {
  const { t } = useI18n();
  const pequena = useTelaPequena();
  const [porCima, setPorCima] = useState(false);
  const receber = arquivos => { if (!travado && arquivos.length) enviar(arquivos); };
  return <label onDragOver={evento => { evento.preventDefault(); setPorCima(!travado); }} onDragLeave={() => setPorCima(false)}
    onDrop={evento => { evento.preventDefault(); setPorCima(false); receber(evento.dataTransfer.files); }}
    className={`flex flex-col items-center gap-1.5 rounded-xl border-2 border-dashed px-4 py-5 text-center focus-within:outline-2 focus-within:outline-cyan-400 ${travado
      ? 'cursor-default border-linha opacity-50' : porCima ? 'cursor-copy border-cyan-300 bg-cyan-950/50' : 'cursor-pointer border-cyan-400/50 bg-cyan-950/20 hover:bg-cyan-950/40'}`}>
    <input type="file" multiple accept={ACEITA_VIDEO} disabled={travado} className="sr-only"
      onChange={evento => { receber([...evento.target.files]); evento.target.value = ''; }} />
    <NavIcon nome={pequena ? 'celular' : 'livre'} className="h-7 w-7" />
    <span className="text-[15px] font-bold text-cyan-100">{t(pequena ? 'livre.escolherCelular' : 'livre.escolherPc')}</span>
    <span className="text-xs text-slate-400">{t(NO_IPHONE ? 'livre.variosIphone' : 'livre.varios')}</span>
  </label>;
}

/**
 * A lista de takes, na ordem do vídeo. A alça arrasta com o mouse ou com o dedo; pelo teclado, ela move com as
 * setas. As linhas têm todas a mesma altura: o destino sai de quantas linhas o ponteiro andou.
 */
function Lista({ takes, ordenar, tirarTake, travado }) {
  const { t } = useI18n();
  const lista = useRef(null);
  const [arraste, setArraste] = useState(null);   // {de, para, dy, passo}
  const comecar = (evento, de) => {
    if (travado || takes.length < 2) return;
    evento.preventDefault();
    evento.currentTarget.setPointerCapture(evento.pointerId);
    const [a, b] = lista.current.children;
    const passo = b.getBoundingClientRect().top - a.getBoundingClientRect().top || 1;
    setArraste({ de, para: de, dy: 0, passo, y: evento.clientY });
  };
  const andar = evento => {
    if (!arraste) return;
    const dy = evento.clientY - arraste.y;
    const para = Math.max(0, Math.min(takes.length - 1, arraste.de + Math.round(dy / arraste.passo)));
    setArraste({ ...arraste, dy, para });
  };
  const soltar = () => {
    if (arraste && arraste.para !== arraste.de) ordenar(mover(takes, arraste.de, arraste.para));
    setArraste(null);
  };
  const tecla = (evento, de) => {
    const passo = { ArrowUp: -1, ArrowDown: 1 }[evento.key];
    if (!passo || travado) return;
    evento.preventDefault();
    if (takes[de + passo]) ordenar(mover(takes, de, de + passo));
  };
  const deslocamento = i => {
    if (!arraste) return undefined;
    if (i === arraste.de) return { transform: `translateY(${arraste.dy}px)`, zIndex: 1, position: 'relative' };
    const { de, para, passo } = arraste;
    const lado = i > de && i <= para ? -passo : i < de && i >= para ? passo : 0;
    return { transform: `translateY(${lado}px)`, transition: 'transform 150ms ease' };
  };
  return <ol ref={lista} className="flex flex-col gap-2">{takes.map((take, i) => {
    const nome = t('livre.take', { numero: i + 1 });
    return <li key={take.id} data-testid="take" title={take.nome} style={deslocamento(i)}
      className={`${LINHA} ${arraste?.de === i ? 'border-cyan-300 shadow-xl shadow-black/50' : 'border-contorno-roxo/50'}`}>
      <img src={`${API_BASE_URL}/livre/takes/${take.id}/miniatura`} alt="" draggable="false" className="h-16 w-9 shrink-0 rounded bg-black object-cover" />
      <span className="min-w-0 flex-1">
        <span className="block text-sm font-bold text-forte">{nome}</span>
        <span className="block truncate text-xs text-slate-400">{formatarTempo(Math.round(take.duracao))} · <span className="text-lime-300">{t('livre.pronto')}</span></span>
      </span>
      <button type="button" disabled={travado} onClick={() => tirarTake(take)} aria-label={t('livre.tirar', { nome })} title={t('livre.tirar', { nome })} className={tirar}>×</button>
      <button type="button" disabled={travado || takes.length < 2} aria-label={t('livre.mover', { nome })} title={t('livre.moverDica')}
        onPointerDown={evento => comecar(evento, i)} onPointerMove={andar} onPointerUp={soltar} onPointerCancel={() => setArraste(null)} onKeyDown={evento => tecla(evento, i)}
        className="flex h-11 w-9 shrink-0 cursor-grab touch-none items-center justify-center rounded-lg text-slate-500 hover:text-slate-200 focus-visible:outline-2 focus-visible:outline-cyan-400 active:cursor-grabbing disabled:cursor-default disabled:opacity-30">
        <NavIcon nome="menu" metallic={false} className="h-5 w-5" /></button>
    </li>;
  })}</ol>;
}

/** Os envios em curso (e os que não deram certo, com o motivo), depois dos takes que já chegaram. */
function Envios({ envios, tirarEnvio, enviarDeNovo }) {
  const { t } = useI18n();
  const chegando = envios.some(({ erro }) => !erro);
  return <><ul className="flex flex-col gap-2">{envios.map(({ chave, nome, pct, erro }) =>
    <li key={chave} data-testid="envio" className={`${LINHA} ${erro ? 'border-amber-500/50' : 'border-contorno-roxo/50'}`}>
      <span className="min-w-0 flex-1 px-1 py-1.5">
        <span className="block truncate text-sm font-bold text-forte">{nome}</span>
        {erro ? <span role="alert" className="block text-xs text-amber-300">{erro}</span>
          : <><span className="block text-xs text-cyan-200">{pct >= 100 ? t('livre.conferindo') : pct ? t('livre.enviando', { pct }) : t('livre.esperando')}</span>
            <span className="mt-1.5 block h-1.5 overflow-hidden rounded-full bg-chip">
              <span className="block h-full rounded-full bg-gradient-to-r from-[#9333ea] to-[#00ffff] transition-all" style={{ width: `${pct}%` }} /></span></>}
      </span>
      <button type="button" onClick={() => tirarEnvio(chave)} aria-label={t('livre.tirar', { nome })} title={t('livre.tirar', { nome })} className={tirar}>×</button>
    </li>)}</ul>
    {NO_CELULAR && chegando && <p className="rounded-lg bg-painel px-3 py-2.5 text-xs leading-relaxed text-slate-300">{t('livre.telaAcesa')}</p>}
    {!chegando && envios.some(({ deNovo }) => deNovo) && <button type="button" onClick={enviarDeNovo}
      className="rounded-lg border border-cyan-400/60 bg-cyan-950 px-4 py-2 text-xs font-bold text-cyan-100 hover:bg-cyan-900 focus-visible:outline-2 focus-visible:outline-cyan-400 max-md:min-h-11">{t('livre.enviarDeNovo')}</button>}</>;
}

/** Primeiro passo do Modo Livre: subir os takes e pôr na ordem. ``travado``: o vídeo está sendo montado com eles. */
export function Takes({ takes, envios, enviar, enviarDeNovo, tirarEnvio, ordenar, tirarTake, tirarTodos, travado, children }) {
  const { t } = useI18n();
  const total = takes.reduce((soma, { duracao }) => soma + duracao, 0);
  return <section aria-labelledby="titulo-takes" className="flex min-w-0 flex-col gap-3 rounded-xl border border-linha bg-card p-4 max-md:p-3">
    <Escolher enviar={enviar} travado={travado} />
    {takes.length > 0 && <div className="flex items-baseline justify-between gap-3">
      <h2 id="titulo-takes" className="text-sm font-bold text-purple-100">{t('livre.seusTakes')}</h2>
      <span className="flex items-baseline gap-3 text-xs text-slate-400">{t(takes.length === 1 ? 'livre.totalUm' : 'livre.total', { total: takes.length, tempo: tempoCurto(total) })}
        {takes.length > 1 && !travado && <button type="button" onClick={tirarTodos} className="text-slate-400 underline underline-offset-2 hover:text-rose-200 focus-visible:outline-2 focus-visible:outline-cyan-400">{t('livre.tirarTodos')}</button>}</span>
    </div>}
    {takes.length > 0 && <Lista takes={takes} ordenar={ordenar} tirarTake={tirarTake} travado={travado} />}
    {envios.length > 0 && <Envios envios={envios} tirarEnvio={tirarEnvio} enviarDeNovo={enviarDeNovo} />}
    {takes.length > 1 && <p className="text-xs text-slate-400">{t('livre.ordem')}</p>}
    <p className="rounded-lg border border-amber-300/40 bg-amber-950/20 px-3 py-2.5 text-xs leading-relaxed text-slate-300">
      <b className="text-amber-100">{t('livre.comoGravar')}</b> {t('livre.comoGravarDica')}</p>
    {children}
  </section>;
}
