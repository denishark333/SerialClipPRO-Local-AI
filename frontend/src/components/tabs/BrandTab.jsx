import { useDialog } from '../layout/useDialog';
import React, { useEffect, useRef, useState } from 'react';
import { apiFetch, API_BASE_URL } from '../../api';
import { useI18n } from '../../i18n/useI18n';
import { BrandRange } from './BrandRange';
import { FONTES_LEGENDA as FONTES } from '../../legendas';

// Textos em marca.estilos.*; o exemplo é "antes / palavra falada / depois" para destacar a do meio.
const ESTILOS_LEGENDA = ['destaque', 'classico'];
const POSICOES = ['divisao', 'manual', 'topo'];
const CORES = { amarelo: '#ffff00', branco: '#ffffff', ciano: '#00ffff', lima: '#b3ff33', rosa: '#ff69b4',
  laranja: '#ff9500', vermelho: '#ff4d4d', azul: '#60a5fa', lilas: '#c4b5fd', dourado: '#ffd166' };
const POSICOES_LEGENDA = ['embaixo', 'divisao', 'topo', 'automatica'];
// Margem do topo no corte de 1920 px (MARGEM_TOPO_PODCAST no backend), em % da altura.
const TOPO_PCT = 48 / 1920 * 100;

function ExemploLegenda({ id, t }) {
  const [antes, palavra, depois] = ['antes', 'palavra', 'depois'].map(parte => t(`marca.exemplo.${parte}`));
  if (id !== 'destaque') return `${antes} ${palavra} ${depois}`;
  return <>{antes} <span className="inline-block text-[1.22em] leading-none">{palavra}</span> {depois}</>;
}

export function BrandTab() {
  const { ask } = useDialog();
  const { t } = useI18n();
  const [config, setConfig] = useState(null);
  const [message, setMessage] = useState('');
  const [busy, setBusy] = useState(false);
  const [revision, setRevision] = useState(0);
  const [aspect, setAspect] = useState(1);
  const simulacaoRef = useRef(null);
  const [arrastando, setArrastando] = useState(false);
  useEffect(() => {
    let active = true;
    apiFetch('/marca').then(r => r.json()).then(data => { if (active) setConfig(data); })
      .catch(e => { if (active) setMessage(e.message); });
    return () => { active = false; };
  }, []);
  async function action(callback, success) {
    setBusy(true); setMessage('');
    try { setConfig(await (await callback()).json()); setRevision(Date.now()); setMessage(success); }
    catch (e) { setMessage(e.message); }
    finally { setBusy(false); }
  }
  // Salva só a legenda, preservando ajustes da marca ainda não confirmados na tela.
  async function salvarLegenda(ajustes) {
    setBusy(true); setMessage('');
    try {
      const atual = await (await apiFetch('/marca')).json();
      const salvo = await (await apiFetch('/marca', { method: 'PUT', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ ...atual, ...ajustes }) })).json();
      const legenda = Object.fromEntries(Object.entries(salvo).filter(([chave]) => chave.endsWith('_legenda')));
      setConfig(prev => ({ ...prev, ...legenda }));
    } catch (e) { setMessage(e.message); }
    finally { setBusy(false); }
  }
  const width = config ? config.largura_pct : 35;
  const height = Math.min(100, width * 9 / 16 / aspect);
  const effectiveWidth = Math.min(width, height * 16 / 9 * aspect);
  const left = config ? (100 - effectiveWidth) * config.x_pct / 100 : 0;
  const top = !config ? 0 : config.posicao === 'topo' ? TOPO_PCT
    : config.posicao === 'divisao' ? Math.max(0, Math.min(100 - height, 31.640625 - height / 2)) : (100 - height) * config.y_pct / 100;
  const fonteAtual = FONTES.find(f => f.id === config?.fonte_legenda) || FONTES[0];
  const corAtual = CORES[config?.cor_legenda] || CORES.amarelo;
  const estiloExemplo = fonte => ({ fontFamily: `'${fonte.familia}', sans-serif`, fontWeight: fonte.peso,
    color: corAtual, WebkitTextStroke: '0.65px #000', paintOrder: 'stroke fill', textShadow: '1px 2px 0 #000' });
  // Arrastar a marca na simulação: o horizontal vale em todas as posições (como o controle X);
  // o vertical, só no Manual (Topo e Divisão têm a altura definida por regra).
  const arrastarMarca = (evento) => {
    const caixa = simulacaoRef.current?.getBoundingClientRect();
    if (!caixa || busy) return;
    evento.preventDefault();
    evento.currentTarget.setPointerCapture(evento.pointerId);
    setArrastando(true);
    const inicio = { x: evento.clientX, y: evento.clientY, left, top };
    const livreX = 100 - effectiveWidth, livreY = 100 - height;
    const mover = (e) => {
      const novoLeft = inicio.left + (e.clientX - inicio.x) / caixa.width * 100;
      const novoTop = inicio.top + (e.clientY - inicio.y) / caixa.height * 100;
      setConfig(atual => ({
        ...atual,
        x_pct: livreX > 0 ? Math.round(Math.max(0, Math.min(100, novoLeft / livreX * 100))) : atual.x_pct,
        y_pct: atual.posicao === 'manual' && livreY > 0 ? Math.round(Math.max(0, Math.min(100, novoTop / livreY * 100))) : atual.y_pct,
      }));
    };
    const soltar = () => {
      window.removeEventListener('pointermove', mover);
      window.removeEventListener('pointerup', soltar);
      setArrastando(false);
    };
    window.addEventListener('pointermove', mover);
    window.addEventListener('pointerup', soltar);
  };
  return <section className="w-full lg:w-[94%] mx-auto bg-[#0a0712] border border-[#1b1528] p-6 rounded-2xl">
    <h2 className="text-lg font-bold text-center">{t('marca.titulo')}</h2>
    <p className="text-sm text-slate-400 mt-3 mb-2 text-center">{t('marca.descricao')}</p>
    <div className="flex justify-center mb-3">
      <button type="button" onClick={() => window.dispatchEvent(new CustomEvent('clippro:como-usar', { detail: 'marca' }))}
        className="rounded-full border border-cyan-400/50 px-2.5 py-0.5 text-[11px] font-bold text-cyan-300 hover:bg-cyan-950/40">
        ? {t('estudio.comoFuncionaPodcast')}
      </button>
    </div>
    <p role="status" className="text-sm text-cyan-300">{message}</p>
    {config && <div className="grid gap-4 mt-6 items-start lg:grid-cols-2 xl:grid-cols-[minmax(230px,0.65fr)_minmax(180px,0.55fr)_minmax(0,2.37fr)]">
      <fieldset disabled={busy} className="min-w-0 flex flex-col gap-5 rounded-xl border border-purple-800/60 bg-purple-950/20 p-4">
        <label>{t('marca.imagem')}
          <input aria-label={t('marca.selecionarImagem')} type="file" accept="image/png" className="block w-full mt-3 text-sm text-slate-300 file:mr-3 file:rounded-lg file:border file:border-cyan-400/50 file:bg-purple-700 file:px-4 file:py-3 file:font-bold file:text-white hover:file:bg-purple-600 cursor-pointer" onChange={event => {
            const file = event.target.files[0];
            if (!file) return;
            if (file.size > 5 * 1024 * 1024) { setMessage(t('marca.limite')); return; }
            action(() => apiFetch('/marca/imagem', { method: 'PUT', headers: { 'Content-Type': 'image/png' }, body: file }), t('marca.imagemEnviada'));
            event.target.value = '';
          }} />
        </label>
        <label><input type="checkbox" checked={config.ativo} disabled={!config.tem_imagem} onChange={e => setConfig({ ...config, ativo: e.target.checked })} /> {t('marca.aplicar')}</label>
        <div role="radiogroup" aria-label={t('marca.posicao')} className="flex flex-col gap-2">
          <span>{t('marca.posicao')}</span>
          <div className="grid grid-cols-3 gap-1 rounded-xl border border-purple-800/60 bg-[#05070b]/80 p-1">
            {POSICOES.map(opcao => (
              <button key={opcao} type="button" role="radio" aria-checked={config.posicao === opcao}
                onClick={() => setConfig({ ...config, posicao: opcao })}
                className={`rounded-lg px-2 py-1.5 text-xs font-bold whitespace-nowrap transition ${config.posicao === opcao
                  ? 'bg-gradient-to-r from-[#9333ea]/40 to-[#00ffff]/25 text-white shadow'
                  : 'text-slate-400 hover:bg-[#0e0a1a] hover:text-slate-200'}`}>
                {t(`marca.${opcao}`)}
              </button>
            ))}
          </div>
          <span className="text-xs text-slate-400">{t(`marca.dicas.${config.posicao}`)}</span>
        </div>
        {[['largura_pct', 5, 80], ['x_pct', 0, 100], ['y_pct', 0, 100]].map(([key, min, max]) =>
          <BrandRange key={key} label={t(`marca.controles.${key}`)} min={min} max={max} value={config[key]}
            disabled={key === 'y_pct' && config.posicao === 'topo'}
            onChange={value => setConfig(prev => ({ ...prev, [key]: value }))} />)}
        <button className="bg-gradient-to-r from-purple-600 to-cyan-600 rounded-xl p-3 font-bold hover:brightness-110" onClick={() => action(() => apiFetch('/marca', { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(config) }), config.ativo ? t('marca.salvaAtiva') : t('marca.salvaInativa'))}>{t('marca.salvar')}</button>
        <button disabled={!config.tem_imagem} onClick={async () => { if (await ask(t('marca.removerPergunta'), t('marca.titulo'))) action(() => apiFetch('/marca', { method: 'DELETE' }), t('marca.removida')); }}>{t('marca.remover')}</button>
      </fieldset>
      <div>
        <div ref={simulacaoRef} style={{ containerType: 'inline-size' }} className="relative w-full max-w-72 mx-auto aspect-[9/16] bg-slate-900 overflow-hidden rounded-xl border border-purple-500/40 touch-none">
          {config.posicao === 'divisao' && <div className="absolute top-0 w-full aspect-video bg-slate-700 flex items-center justify-center text-xs">{t('marca.webcamIlustrativa')}</div>}
          <span className="absolute bottom-1/3 w-full text-center text-slate-500 text-xs">{t('marca.conteudoCorte')}</span>
          <span aria-hidden="true" className="absolute z-10 left-2 right-2 text-center pointer-events-none leading-snug"
            style={{ ...estiloExemplo(fonteAtual), fontSize: `${14.8148 * (config.tamanho_legenda || 100) / 100}cqw`,
              ...(config.posicao_legenda === 'topo' ? { top: '3.4722%' }
                : config.posicao_legenda === 'divisao' ? { top: '31.6667%', transform: 'translateY(-50%)' } : { bottom: '3.4722%' }) }}>
            <ExemploLegenda id={config.estilo_legenda} t={t} />
          </span>
          {config.tem_imagem && <img src={`${API_BASE_URL}/marca/imagem?t=${revision}`} alt={t('marca.altMarca')} onLoad={e => setAspect(e.currentTarget.naturalWidth / e.currentTarget.naturalHeight)} onPointerDown={arrastarMarca} draggable={false} title={t('marca.arrastar')}
            className={`absolute select-none outline-dashed outline-1 ${arrastando ? 'cursor-grabbing outline-cyan-300' : 'cursor-grab outline-transparent hover:outline-cyan-300/70'}`}
            style={{ width: `${effectiveWidth}%`, height: `${height}%`, left: `${left}%`, top: `${top}%`, opacity: config.ativo ? 1 : 0.35 }} />}
        </div>
        {config.tem_imagem && <p className="text-xs text-cyan-300 max-w-72 mx-auto mt-2">{t(config.posicao === 'manual' ? 'marca.arrastarManual' : 'marca.arrastarHorizontal')}</p>}
        <p className="text-xs text-slate-400 max-w-56 mt-2">{t('marca.simulacao')}</p>
      </div>
      <fieldset disabled={busy} className="min-w-0 self-stretch flex flex-col rounded-xl border border-purple-800/60 bg-purple-950/20 p-4 lg:col-span-2 xl:col-span-1">
        <legend className="px-2 text-lg font-bold">{t('marca.estiloTitulo')}</legend>
        <p className="text-xs text-slate-400 mb-3">{t('marca.estiloTexto')}</p>
        <div role="radiogroup" aria-label={t('marca.posicaoLegenda')} className="grid grid-cols-4 gap-1 rounded-xl border border-purple-800/60 bg-[#05070b]/80 p-1 mb-4">
          {POSICOES_LEGENDA.map(id => <button key={id} type="button" role="radio"
            aria-checked={(config.posicao_legenda || 'automatica') === id}
            onClick={() => salvarLegenda({ posicao_legenda: id })}
            className={`rounded-lg px-2 py-2 text-xs font-bold transition ${(config.posicao_legenda || 'automatica') === id
              ? 'bg-gradient-to-r from-[#9333ea]/40 to-[#00ffff]/25 text-white shadow'
              : 'text-slate-400 hover:bg-[#0e0a1a] hover:text-slate-200'}`}>
            {t(`marca.posicoesLegenda.${id}`)}
          </button>)}
        </div>
        <div className="flex items-center justify-between flex-wrap gap-x-6 gap-y-3 mb-4">
        <div role="radiogroup" aria-label={t('marca.corLegenda')} className="flex items-center flex-wrap gap-2.5 py-1">
          <span className="text-xs text-slate-400 mr-1">{t('marca.corLegenda')}</span>
          {Object.entries(CORES).map(([id, cor]) => <button key={id} type="button" role="radio"
            aria-label={t(`marca.coresLegenda.${id}`)} title={t(`marca.coresLegenda.${id}`)}
            aria-checked={(config.cor_legenda || 'amarelo') === id}
            onClick={() => salvarLegenda({ cor_legenda: id })}
            className={`w-6 h-6 rounded-full border-2 transition hover:scale-110 focus-visible:outline focus-visible:outline-cyan-300 ${(config.cor_legenda || 'amarelo') === id ? 'border-white ring-2 ring-cyan-400 ring-offset-2 ring-offset-[#151024]' : 'border-slate-900'}`}
            style={{ backgroundColor: cor }} />)}
        </div>
        <div className="w-[202px] max-w-full ml-auto">
          <BrandRange label={t('marca.tamanhoLegenda')} min={80} max={130} step={5} value={config.tamanho_legenda || 100}
            onChange={value => setConfig(prev => ({ ...prev, tamanho_legenda: value }))}
            onCommit={value => salvarLegenda({ tamanho_legenda: value })} />
        </div>
        </div>
        <div className="grid grid-cols-1 sm:grid-cols-2 2xl:grid-cols-3 gap-x-4 gap-y-3">
          {FONTES.map(fonte => <div key={fonte.id} role="group" aria-label={fonte.nome} className="min-w-0">
            <div className="flex justify-center">
              <span style={{ fontFamily: `'${fonte.familia}', sans-serif`, fontWeight: fonte.peso }} className={`inline-flex h-7 items-center rounded-full border px-3 text-sm ${(config.fonte_legenda || 'bangers') === fonte.id
                ? 'border-cyan-400/70 bg-cyan-950/30 text-cyan-200' : 'border-purple-700/60 bg-[#151024] text-slate-300'}`}>
                {fonte.nome}
              </span>
            </div>
            <svg aria-hidden="true" viewBox="0 0 100 16" preserveAspectRatio="none" className="w-full h-4 text-purple-500/60">
              <path d="M50 0 V5 Q50 8 47 8 H28 Q25 8 25 11 V16 M50 5 Q50 8 53 8 H72 Q75 8 75 11 V16"
                fill="none" stroke="currentColor" strokeWidth="1" vectorEffect="non-scaling-stroke" />
            </svg>
            <div className="grid grid-cols-2 gap-2">
            {[...ESTILOS_LEGENDA].reverse().map(id => <label key={id} title={t(`marca.estilos.${id}.descricao`)} className={`min-w-0 cursor-pointer rounded-lg border px-2 py-1.5 flex flex-col gap-1 ${config.estilo_legenda === id && (config.fonte_legenda || 'bangers') === fonte.id ? 'border-cyan-400 bg-cyan-950/30' : 'border-purple-700/60 bg-[#151024] hover:border-purple-500'}`}>
              <span className="flex items-center gap-1.5 text-xs font-semibold">
                <input type="radio" name="fonte_estilo_legenda" value={`${fonte.id}-${id}`} aria-label={`${fonte.nome} · ${t(`marca.estilos.${id}.nome`)}`}
                  checked={config.estilo_legenda === id && (config.fonte_legenda || 'bangers') === fonte.id}
                  onChange={() => salvarLegenda({ fonte_legenda: fonte.id, estilo_legenda: id })} />
                {t(`marca.estilos.${id}.nome`)}
              </span>
              <span aria-hidden="true" className="flex items-center justify-center h-[72px] min-[1800px]:h-14 shrink-0 rounded-md bg-slate-800 px-1 py-1 text-center leading-[1.2]"
                style={{ ...estiloExemplo(fonte), fontSize: '17.6px' }}><span><ExemploLegenda id={id} t={t} /></span></span>
            </label>)}
            </div>
          </div>)}
        </div>
        <div className="mt-3 space-y-1 text-[11px] text-slate-400 leading-snug text-center">
          {ESTILOS_LEGENDA.map(id => <p key={id}><span className="font-semibold">{t(`marca.estilos.${id}.nome`)}:</span> {t(`marca.estilos.${id}.descricao`)}</p>)}
        </div>
        <p className="text-xs text-slate-400 leading-relaxed text-center mt-auto pt-4">{t(`marca.dicasLegenda.${config.posicao_legenda || 'automatica'}`)}</p>
      </fieldset>
    </div>}
    {config && <aside className="mt-6 rounded-xl border border-cyan-800/50 bg-gradient-to-br from-purple-950/40 to-cyan-950/20 p-5 text-sm text-slate-300 leading-relaxed">
      <h3 className="text-lg font-bold text-cyan-200 mb-4">{t('marca.identidade')}</h3>
      <div className="grid gap-6 md:grid-cols-3">
        <div className="space-y-3">
          <h4 className="font-semibold text-slate-100">{t('marca.titulo')}</h4>
          <p>{t('marca.identidadeTexto')}</p>
          <ol className="list-decimal pl-5 space-y-2"><li>{t('marca.passo1')}</li><li>{t('marca.passo2')}</li><li>{t('marca.passo3')}</li></ol>
        </div>
        <div className="space-y-3">
          <h4 className="font-semibold text-slate-100">{t('marca.explicacaoLegendasTitulo')}</h4>
          <p>{t('marca.legendasAutomaticas')}</p>
          <p>{t('marca.legendasAplicacao')}</p>
        </div>
        <div className="space-y-3">
          <h4 className="font-semibold text-slate-100">{t('marca.explicacaoPosicoesTitulo')}</h4>
          <p>{t('marca.automatica')}</p>
          <p>{t('marca.podcast')}</p>
          <p className="rounded-lg border border-purple-600/40 bg-purple-950/40 p-3">{t('marca.mudancas')}</p>
        </div>
      </div>
    </aside>}
  </section>;
}
