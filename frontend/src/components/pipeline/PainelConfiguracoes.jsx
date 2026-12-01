import React from 'react';
import { useDialog } from '../layout/useDialog';
import { apiFetch } from '../../api';
import { useI18n } from '../../i18n/useI18n';
import { IDIOMAS as IDIOMAS_INTERFACE, traduzir } from '../../i18n/traduzir';

// Idiomas que o Whisper reconhece na live; os nomes ficam em pipeline.idiomasLive.*.
const IDIOMAS_LIVE = ['pt', 'en', 'es', 'fr', 'de', 'it', 'ja', 'ko', 'auto'];

// Pontos de partida editáveis (pipeline.presets.*). A IA recebe o texto como prioridade, não como molde.
const PRESETS = ['nenhum', 'mmorpg', 'fps', 'chatting', 'podcast'];

// O foco fica salvo entre execuções e pode ter sido escrito no outro idioma da interface.
function presetDoFoco(foco) {
  return PRESETS.find(chave => IDIOMAS_INTERFACE.some(({ id }) => traduzir(id, `pipeline.presets.${chave}.texto`) === foco))
    ?? 'personalizado';
}

// Painel 1: o vídeo de entrada, quantos cortes, como escolher e os botões Iniciar e Parar.
export function PainelConfiguracoes({
  modoInput, setModoInput, entrada, setEntrada, carregandoPreview,
  maxCortes, setMaxCortes, ignorarInicio, setIgnorarInicio,
  modoCuradoria, setModoCuradoria, termosJogo, setTermosJogo,
  idioma, setIdioma, foco, setFoco, limiteAmostras, setLimiteAmostras,
  carregando, iniciar, statusInfo,
}) {
  const { notify } = useDialog();
  const { t } = useI18n();
  const presetAtual = presetDoFoco(foco);
  const resumoAvancado = [
    // O idioma aparece sempre: é o ajuste que mais muda o resultado (legendas e curadoria).
    t(`pipeline.idiomaCurto.${idioma}`),
    foco.trim() && (presetAtual === 'personalizado' ? t('pipeline.resumo.focoPersonalizado')
      : t('pipeline.resumo.foco', { nome: t(`pipeline.presets.${presetAtual}.rotulo`) })),
    termosJogo.trim() && t('pipeline.resumo.termos'),
    Number(ignorarInicio) > 0 && t('pipeline.resumo.abertura', { segundos: Number(ignorarInicio) }),
  ].filter(Boolean).join(' · ');
  const [selecionandoArquivo, setSelecionandoArquivo] = React.useState(false);
  const entradas = React.useRef({ arquivo: '', url: '' });
  function trocarModo(modo) {
    if (modo === modoInput) return;
    entradas.current[modoInput] = entrada;
    setEntrada(entradas.current[modo]);
    setModoInput(modo);
  }
  async function selecionarArquivo() {
    if (selecionandoArquivo) return;
    setSelecionandoArquivo(true);
    try {
      const resultado = window.pywebview?.api?.selecionar_video
        ? await window.pywebview.api.selecionar_video()
        : await (await apiFetch('/selecionar-video', { method: 'POST' })).json();
      if (resultado.caminho) setEntrada(resultado.caminho);
    } catch (erro) {
      notify(t('pipeline.erroSelecionar', { erro: erro.message }));
    } finally {
      setSelecionandoArquivo(false);
    }
  }
  // Função para lidar com a paragem forçada do pipeline
  const pararPipeline = async () => {
    try {
      const res = await apiFetch('/stop-pipeline', {
        method: 'POST',
      });
      if (res.ok) {
        console.log("Cancelamento solicitado.");
        // O polling acompanha o encerramento real da execução.
      }
    } catch (err) {
      notify(t('pipeline.erroCancelar', { erro: err.message }));
    }
  };

  return (
    <div className="min-w-0 bg-[#0a0712] border border-[#1b1528] p-5 rounded-2xl shadow-xl flex flex-col justify-between relative overflow-hidden">
      <div>
        <div className="flex justify-between items-center border-b border-[#1b1528] pb-3 mb-4">
          <h2 className="text-base font-bold uppercase tracking-wider text-slate-200 flex items-center gap-2">
            <span className="text-[#9333ea]">⚙️</span> {t('pipeline.configuracoes')}
          </h2>
          <div className="flex gap-1 bg-[#05070b] p-1 rounded-lg border border-[#1b1528]">
            <button 
              disabled={selecionandoArquivo} onClick={() => trocarModo('arquivo')}
              className={`px-2 py-1 rounded-md text-[12px] font-medium transition-all ${modoInput === 'arquivo' ? 'bg-[#9333ea] text-white font-bold' : 'text-slate-400 hover:text-white'}`}
            >
              📁 {t('pipeline.arquivo')}
            </button>
            <button 
              disabled={selecionandoArquivo} onClick={() => trocarModo('url')}
              className={`px-2 py-1 rounded-md text-[12px] font-medium transition-all ${modoInput === 'url' ? 'bg-[#9333ea] text-white font-bold' : 'text-slate-400 hover:text-white'}`}
            >
              🌐 {t('pipeline.link')}
            </button>
          </div>
        </div>

        {modoInput === 'arquivo' ? (
          <div className="flex flex-col gap-2 mb-4 relative">
            <div className="flex justify-between items-center">
              <label className="text-sm text-slate-400 font-medium">{t('pipeline.videoComputador')}</label>
              {entrada && (
                <div className="flex items-center gap-1 bg-[#b3ff33]/10 border border-[#b3ff33]/30 px-2 py-0.5 rounded-full" title={t('pipeline.caminhoInformado')}>
                  <span className="w-3.5 h-3.5 rounded-full bg-[#b3ff33] flex items-center justify-center text-black text-[9px] font-bold">✓</span>
                  <span className="text-[9px] font-mono text-[#b3ff33]">{t('pipeline.informado')}</span>
                </div>
              )}
            </div>
            <button type="button" onClick={selecionarArquivo} disabled={selecionandoArquivo}
              title={entrada || t('pipeline.selecionarNoComputador')}
              className="w-full min-w-0 bg-[#0e0a1a] border border-purple-500/60 rounded-xl p-3 text-sm text-left text-white hover:bg-purple-950 focus-visible:outline-2 focus-visible:outline-cyan-400 disabled:opacity-50">
              <span className="block font-semibold text-cyan-200">📁 {selecionandoArquivo ? t('pipeline.aguardandoSelecao') : entrada ? t('pipeline.trocarVideo') : t('pipeline.selecionarVideo')}</span>
              {entrada && <span className="mt-1 block truncate text-xs text-slate-300">{entrada}</span>}
            </button>
            <span className="text-sm text-slate-400">{t('pipeline.dicaArquivo')}</span>
          </div>
        ) : (
          <div className="flex flex-col gap-2 mb-4 relative">
            <div className="flex justify-between items-center">
              <label className="text-sm text-slate-400 font-medium flex items-center gap-1.5">
                {t('pipeline.urlTransmissao')}
                {carregandoPreview && <span className="text-[10px] font-mono text-amber-400 animate-pulse">({t('pipeline.carregandoPreview')})</span>}
              </label>
              {entrada && !carregandoPreview && (
                <div className="flex items-center gap-1 bg-[#b3ff33]/10 border border-[#b3ff33]/30 px-2 py-0.5 rounded-full" title={t('pipeline.urlInformada')}>
                  <span className="w-3.5 h-3.5 rounded-full bg-[#b3ff33] flex items-center justify-center text-black text-[9px] font-bold">✓</span>
                  <span className="text-[9px] font-mono text-[#b3ff33]">{t('pipeline.informada')}</span>
                </div>
              )}
            </div>
            <input 
              type="text" 
              value={entrada} 
              onChange={(e) => setEntrada(e.target.value)}
              placeholder="https://www.twitch.tv/videos/..."
              className="w-full bg-[#0e0a1a] border border-[#1f1633] rounded-xl p-3 text-xs text-white focus:outline-none focus:border-[#9333ea]"
            />
            <p className="text-xs text-slate-500 mt-1.5">{t('pipeline.dicaUrl')}</p>
          </div>
        )}

        <div className="flex flex-col gap-2 mb-4">
          <div className="flex flex-wrap justify-between items-center gap-2 text-xs">
            <label htmlFor="limite-cortes" className="text-slate-400 font-medium text-sm">{t('pipeline.limiteCortes')}</label>
            <span className="font-mono text-[#b3ff33] font-bold whitespace-nowrap">{t('pipeline.ateCortes', { total: maxCortes })}</span>
          </div>
          <input 
            type="range" 
            id="limite-cortes"
            min="1" 
            max="50" 
            value={maxCortes} 
            onChange={(e) => setMaxCortes(e.target.value)}
            className="accent-[#b3ff33] cursor-pointer bg-[#0e0a1a]"
          />
        </div>
      </div>

      <div className="flex items-center justify-between gap-2 mb-1">
        <label htmlFor="modo-curadoria" className="text-sm text-slate-400">{t('pipeline.selecaoCortes')}</label>
        <button type="button" onClick={() => window.dispatchEvent(new CustomEvent('clippro:como-usar', { detail: 'curadoria' }))}
          className="rounded-full border border-cyan-400/50 px-2.5 py-0.5 text-[11px] font-bold text-cyan-300 hover:bg-cyan-950/40">
          ? {t('estudio.comoFuncionaPodcast')}
        </button>
      </div>
      <label className="text-sm text-slate-400 mb-3 flex flex-col gap-1">
        <select id="modo-curadoria" value={modoCuradoria} onChange={e => setModoCuradoria(e.target.value)} disabled={carregando}
          className="bg-[#0e0a1a] border border-[#1f1633] rounded p-2">
          <option value="hibrido">{t('pipeline.modos.hibrido')}</option>
          <option value="contexto">{t('pipeline.modos.contexto')}</option>
          <option value="picos">{t('pipeline.modos.picos')}</option>
        </select>
        {modoCuradoria === 'contexto' && <span className="text-sm">{t('pipeline.dicaContexto')}</span>}
      </label>
      {modoCuradoria === 'hibrido' && <details className="text-sm text-slate-400 mb-3 border border-[#1f1633] rounded-lg p-3">
        <summary className="cursor-pointer font-medium text-slate-300">{t('pipeline.analiseAvancada')}</summary>
        <label className="mt-3 flex flex-col gap-2">
          {t('pipeline.limiteAmostras')}
          <input type="number" min="10" max="80" value={limiteAmostras} disabled={carregando}
            onChange={e => setLimiteAmostras(e.target.value)} className="bg-[#0e0a1a] border border-[#1f1633] rounded p-2" />
          <span>{t('pipeline.dicaAmostras')}</span>
          <span>{t('pipeline.dicaMinutos', { minutos: Number(limiteAmostras) * 1.5 })}</span>
        </label>
      </details>}
      {/* Idioma e foco ficam salvos entre execuções: o título mostra o idioma e o que está fora do padrão. */}
      <details className="text-sm text-slate-400 mb-3 border border-[#1f1633] rounded-lg p-3">
        <summary className="cursor-pointer font-medium text-slate-300">
          {t('pipeline.configuracoesAvancadas')}
          {resumoAvancado && <span className="ml-2 text-xs font-normal text-cyan-300/80">· {resumoAvancado}</span>}
        </summary>
        <div className="mt-3 flex flex-col">
      <label className="text-sm text-slate-400 mb-3 flex flex-col gap-1">
        {t('pipeline.idiomaLive')}
        <select value={idioma} onChange={e => setIdioma(e.target.value)} disabled={carregando}
          className="bg-[#0e0a1a] border border-[#1f1633] rounded p-2">
          {IDIOMAS_LIVE.map(codigo => <option key={codigo} value={codigo}>{t(`pipeline.idiomasLive.${codigo}`)}</option>)}
        </select>
        <span>{t('pipeline.dicaIdiomaLive')}</span>
      </label>
      <label className="text-sm text-slate-400 mb-3 flex flex-col gap-1">
        {t('pipeline.oQueProcurar')}
        <select value={presetAtual} disabled={carregando}
          onChange={e => { if (e.target.value !== 'personalizado') setFoco(t(`pipeline.presets.${e.target.value}.texto`)); }}
          className="bg-[#0e0a1a] border border-[#1f1633] rounded p-2">
          {PRESETS.map(chave => <option key={chave} value={chave}>{t(`pipeline.presets.${chave}.rotulo`)}</option>)}
          {presetAtual === 'personalizado' && <option value="personalizado">{t('pipeline.personalizado')}</option>}
        </select>
        <textarea value={foco} onChange={e => setFoco(e.target.value)} maxLength={500} disabled={carregando} rows={2}
          placeholder={t('pipeline.placeholderFoco')}
          className="bg-[#0e0a1a] border border-[#1f1633] rounded p-2" />
        <span>{t('pipeline.dicaFoco')}</span>
      </label>
      <label className="text-sm text-slate-400 mb-3 flex flex-col gap-1">
        {t('pipeline.termos')}
        <input value={termosJogo} onChange={e => setTermosJogo(e.target.value)} maxLength={500} disabled={carregando}
          placeholder={t('pipeline.placeholderTermos')}
          className="bg-[#0e0a1a] border border-[#1f1633] rounded p-2" />
      </label>
      <label className="text-sm text-slate-400 mb-3 flex flex-col gap-1">
        {t('pipeline.ignorarAbertura')}
        <input type="number" min="0" value={ignorarInicio}
          onChange={e => setIgnorarInicio(e.target.value)}
          className="bg-[#0e0a1a] border border-[#1f1633] rounded p-2" />
        <span>{t('pipeline.dicaAbertura')}</span>
      </label>
        </div>
      </details>

      {/* BOTÕES DE CONTROLE: INICIAR E PARAR */}
      <div className="flex flex-col gap-2.5 mt-2">
        <button 
          onClick={iniciar}
          disabled={carregando}
          className="w-full bg-gradient-to-r from-[#b3ff33] via-[#9333ea] to-[#00ffff] hover:opacity-90 disabled:from-slate-800 disabled:to-slate-800 text-[#05070b] font-black py-3 rounded-xl transition-all shadow-[0_0_20px_rgba(147,51,234,0.3)] flex items-center justify-center gap-2 uppercase text-sm tracking-wider cursor-pointer"
        >
          {carregando ? t('pipeline.processando') : t('pipeline.iniciar')}
        </button>

        <button 
          onClick={pararPipeline}
          disabled={!carregando || statusInfo.cancelando}
          className={`w-full font-bold py-2.5 rounded-xl transition-all uppercase text-xs tracking-wider flex items-center justify-center gap-1.5 ${
            carregando 
              ? 'bg-gradient-to-r from-red-600 via-rose-600 to-orange-600 text-white shadow-[0_0_15px_rgba(239,68,68,0.5)] cursor-pointer hover:opacity-90' 
              : 'bg-gradient-to-r from-red-950/40 via-rose-950/30 to-zinc-900/50 text-slate-500 border border-red-900/20 opacity-40 cursor-not-allowed shadow-none'
          }`}
        >
          🛑 {t('pipeline.parar')}
        </button>
      </div>
    </div>
  );
}
