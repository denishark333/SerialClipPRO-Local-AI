import { useDialog } from '../layout/useDialog';
import React, { useEffect, useRef } from 'react';
import { apiFetch, MEDIA_BASE_URL } from '../../api';
import { StudioCropper } from '../studio/StudioCropper';
import { clipIdentity } from '../../clipIdentity';
import { notaDoCorte, ordenarPelaNota } from '../../notaCorte';
import { CirculoNota } from '../layout/CirculoNota';
import { useI18n } from '../../i18n/useI18n';
import { PainelConfiguracoes } from '../pipeline/PainelConfiguracoes';
import { PainelMonitoramento } from '../pipeline/PainelMonitoramento';
import { PainelHardware } from '../pipeline/PainelHardware';

export function PipelineTab({
  abrirRevisao,
  modoInput, setModoInput,
  entrada, setEntrada,
  maxCortes, setMaxCortes, ignorarInicio, setIgnorarInicio,
  modoCuradoria, setModoCuradoria, termosJogo, setTermosJogo, detalhesClips = {}, ordenarPorNota, setOrdenarPorNota,
  idioma, setIdioma, foco, setFoco,
  limiteAmostras, setLimiteAmostras,
  carregando, iniciarGeracao,
  statusInfo,
  selecionados, toggleCheckbox, marcarVarios, exportarSelecionados,
  selecionarTodos, limparSelecao,
  deletarSelecionados
}) {
  const { notify } = useDialog();
  const { t } = useI18n();
  // O Modo Estúdio salva o enquadramento pendente (e confere as referências) antes de gerar.
  const prepararEstudioRef = useRef(null);
  const iniciar = async () => {
    if (prepararEstudioRef.current && !await prepararEstudioRef.current()) return;
    iniciarGeracao();
  };
  const [carregandoPreview, setCarregandoPreview] = React.useState(false);
  const [previewPronto, setPreviewPronto] = React.useState(0);
  const quantidadeSelecionada = statusInfo.videos.filter(url => selecionados[url]).length;
  // Galeria na ordem da geração ou pela nota da IA; a Revisão de Legendas segue a mesma escolha.
  const videosExibidos = ordenarPorNota ? ordenarPelaNota(statusInfo.videos, url => detalhesClips[url]) : statusInfo.videos;

  // Seleção na galeria como no Windows: Ctrl + clique marca ou desmarca um corte; Shift + clique marca
  // todos entre o último corte clicado e este. Sem tecla, o clique segue para o vídeo e os botões.
  const ancoraSelecao = useRef(null);
  const marcarCorte = (vidUrl) => {
    ancoraSelecao.current = vidUrl;
    toggleCheckbox(vidUrl);
  };
  const cliqueNoCorte = (event, vidUrl) => {
    if (!event.ctrlKey && !event.metaKey && !event.shiftKey) return;
    event.preventDefault();
    event.stopPropagation();
    const lista = videosExibidos;
    // O intervalo só parte do último clicado se ele ainda estiver marcado: depois de "Limpar seleção"
    // (ou de desmarcá-lo), o Shift + clique marca só o corte clicado e o torna a nova referência.
    const inicio = selecionados[ancoraSelecao.current] ? lista.indexOf(ancoraSelecao.current) : -1;
    if (event.shiftKey && inicio >= 0) {
      const fim = lista.indexOf(vidUrl);
      marcarVarios(lista.slice(Math.min(inicio, fim), Math.max(inicio, fim) + 1));
      ancoraSelecao.current = vidUrl;
    } else {
      marcarCorte(vidUrl);
    }
  };
  // Shift + clique selecionaria o texto da página entre os cliques.
  const semSelecionarTexto = (event) => { if (event.shiftKey) event.preventDefault(); };

  const abrirPastaExportados = async () => {
    try {
      const resposta = await apiFetch('/abrir-pasta-exportados', { method: 'POST' });
      if (!resposta.ok) throw new Error((await resposta.json().catch(() => ({}))).detail || resposta.statusText);
    } catch (erro) {
      notify(t('pipeline.erroAbrirPasta', { erro: erro.message }));
    }
  };

  // 🚀 Disparador automático do Preview com sincronização de estado e cache-buster
  useEffect(() => {
    if (!entrada.trim()) return;

    const timer = setTimeout(async () => {
      try {
        setCarregandoPreview(true);
        setPreviewPronto(0);
        console.log("🎬 A solicitar preview antecipado para a URL:", entrada);
        
        const response = await apiFetch('/gerar-preview', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ entrada })
        });

        if (response.ok) {
          console.log("Preview solicitado; aguardando processamento.");
          setPreviewPronto(Date.now());
        }
      } catch (err) {
        console.error("Erro ao disparar o preview em background:", err);
      } finally {
        setCarregandoPreview(false);
      }
    }, 1000);

    return () => clearTimeout(timer);
  }, [entrada, modoInput]);

  return (
    <div className="flex flex-col gap-6">
      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-[minmax(0,1fr)_minmax(0,1.12fr)_minmax(0,1fr)_minmax(0,1.2fr)] gap-3 items-start">
        
        {/* 1. CONFIGURAÇÕES */}
        <PainelConfiguracoes
          modoInput={modoInput} setModoInput={setModoInput} entrada={entrada} setEntrada={setEntrada}
          carregandoPreview={carregandoPreview}
          maxCortes={maxCortes} setMaxCortes={setMaxCortes} ignorarInicio={ignorarInicio} setIgnorarInicio={setIgnorarInicio}
          modoCuradoria={modoCuradoria} setModoCuradoria={setModoCuradoria} termosJogo={termosJogo} setTermosJogo={setTermosJogo}
          idioma={idioma} setIdioma={setIdioma} foco={foco} setFoco={setFoco}
          limiteAmostras={limiteAmostras} setLimiteAmostras={setLimiteAmostras}
          carregando={carregando} iniciar={iniciar} statusInfo={statusInfo}
        />


        {/* 2. MONITORAMENTO EM TEMPO REAL */}
        <PainelMonitoramento statusInfo={statusInfo} carregando={carregando} />

        {/* 3. HARDWARE & PASTAS */}
        <PainelHardware statusInfo={statusInfo} abrirRevisao={abrirRevisao} />

        <div className="min-w-0 flex flex-col gap-3">
        {/* 4. MODO ESTÚDIO COMPONENTIZADO */}
        <div className="flex flex-col">
          <StudioCropper 
            source={entrada}
            previewPronto={previewPronto}
            buscandoPreview={carregandoPreview}
            prepararRef={prepararEstudioRef}
          />
        </div>

        </div>
        {/* GALERIA */}
        <div className="md:col-span-2 xl:col-span-4 min-w-0 mx-1 sm:mx-3 bg-[#0a0712] border border-[#1b1528] p-4 sm:p-5 rounded-2xl shadow-xl flex flex-col gap-4">
          <div className="flex justify-between items-center border-b border-[#1b1528] pb-3 flex-wrap gap-3">
            <h2 className="text-sm font-bold uppercase tracking-wider text-slate-200 flex items-center gap-2">
              <span></span> {t('pipeline.galeria')}
            </h2>
            <div className="flex items-center gap-4 flex-wrap">
              <button type="button" aria-pressed={ordenarPorNota} onClick={() => setOrdenarPorNota(v => !v)}
                className={`rounded-full border px-3 py-1 text-xs font-semibold transition-colors ${ordenarPorNota
                  ? 'border-lime-400/70 bg-lime-950/40 text-lime-300' : 'border-slate-600 text-slate-300 hover:border-slate-400 hover:text-white'}`}>
                {t('pipeline.ordenarPorNota')}
              </button>
              <button type="button" onClick={() => window.dispatchEvent(new CustomEvent('clippro:como-usar', { detail: 'avaliacao' }))}
                className="rounded-full border border-cyan-400/50 px-2.5 py-0.5 text-[11px] font-bold text-cyan-300 hover:bg-cyan-950/40">
                ? {t('estudio.comoFuncionaPodcast')}
              </button>
              <span className="flex flex-col">
                <span className="text-xs font-mono text-slate-400" aria-live="polite">{t('pipeline.selecionados', { selecionados: quantidadeSelecionada, total: statusInfo.videos.length })}</span>
                <span className="text-[11px] text-slate-500">{t('pipeline.dicaSelecao')}</span>
              </span>
              <div className="flex flex-wrap items-center gap-2">
                <button
                  type="button"
                  onClick={selecionarTodos}
                  disabled={statusInfo.videos.length === 0 || quantidadeSelecionada === statusInfo.videos.length}
                  className="bg-[#1b1528] hover:bg-[#9333ea] text-white px-3.5 py-2 rounded-xl text-xs font-mono transition cursor-pointer disabled:opacity-40 disabled:cursor-not-allowed"
                >
                  {t('pipeline.selecionarTodos')}
                </button>
                <button
                  type="button"
                  onClick={limparSelecao}
                  disabled={quantidadeSelecionada === 0}
                  className="bg-[#1b1528] hover:bg-[#9333ea] text-white px-3.5 py-2 rounded-xl text-xs font-mono transition cursor-pointer disabled:opacity-40 disabled:cursor-not-allowed"
                >
                  {t('pipeline.limparSelecao')}
                </button>
                <button 
                  onClick={deletarSelecionados}
                  className="bg-gradient-to-r from-red-600 to-rose-600 hover:opacity-90 text-white font-black px-3.5 py-2 rounded-xl text-xs font-mono tracking-wide shadow transition-all flex items-center gap-1.5 cursor-pointer"
                >
                   {t('pipeline.excluirSelecionados')}
                </button>
                {/* Um botão dividido: exportar e, na parte mais escura, abrir a pasta de exportação. */}
                <div className="flex items-stretch rounded-xl overflow-hidden shadow">
                  <button
                    type="button"
                    onClick={exportarSelecionados}
                    className="bg-gradient-to-r from-emerald-500 to-cyan-500 hover:brightness-110 text-slate-950 font-black px-4 py-2 text-xs font-mono tracking-wide transition-all flex items-center gap-1.5 cursor-pointer"
                  >
                    {t('pipeline.exportarSelecionados')}
                  </button>
                  <button
                    type="button"
                    onClick={abrirPastaExportados}
                    title={t('pipeline.abrirPastaDica')}
                    className="bg-gradient-to-r from-cyan-600 to-cyan-700 hover:brightness-110 border-l border-slate-950/40 text-slate-950 font-black px-3.5 py-2 text-xs font-mono tracking-wide transition-all cursor-pointer"
                  >
                    {t('pipeline.abrirPasta')}
                  </button>
                </div>
              </div>
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 lg:grid-cols-4 xl:grid-cols-5 gap-4 items-start">
            {videosExibidos.map(vidUrl => (
              <div key={vidUrl} onClickCapture={event => cliqueNoCorte(event, vidUrl)} onMouseDown={semSelecionarTexto}
                className={`bg-[#0e0a1a] border p-3 rounded-xl flex flex-col gap-2.5 shadow-lg transition-all group ${selecionados[vidUrl] ? 'border-[#b3ff33] bg-[#12101e]' : 'border-[#1b1528] hover:border-[#9333ea]'}`}>
                {detalhesClips[vidUrl] && (() => {
                  const nota = notaDoCorte(detalhesClips[vidUrl]);
                  return <div className="flex items-start justify-between gap-2 text-xs text-slate-300">
                    <div className="min-w-0">
                      <strong>{['recomendado', 'revisar', 'sugestao'].includes(detalhesClips[vidUrl].avaliacao) ? t(`pipeline.avaliacao.${detalhesClips[vidUrl].avaliacao}`) : t('pipeline.avaliacao.curadoria')}</strong>
                      <details className="mt-1"><summary className="cursor-pointer text-cyan-300">{t('pipeline.verAvaliacao')}</summary>
                        {nota && <p className="mt-2 font-semibold text-slate-200">{t('pipeline.notasParciais', { interesse: nota.interesse, clareza: nota.clareza, desfecho: nota.desfecho })}</p>}
                        <p className="mt-2 leading-relaxed">{detalhesClips[vidUrl].motivo}</p>
                      </details>
                    </div>
                    <CirculoNota nota={nota} t={t} />
                  </div>;
                })()}
                <div className="relative rounded-lg overflow-hidden bg-black aspect-[9/16] shadow-inner w-full border border-[#1f1633]">
                  <video data-clip-url={vidUrl}
                    controls 
                    preload="metadata" 
                    className="w-full h-full object-cover"
                  >
                    <source src={`${MEDIA_BASE_URL}${vidUrl}`} type="video/mp4" />
                    {t('pipeline.semVideo')}
                  </video>
                  
                  <div className="absolute top-2 left-2 z-10">
                    <input 
                      type="checkbox" 
                      checked={!!selecionados[vidUrl]} 
                      onChange={() => marcarCorte(vidUrl)}
                      className="w-5 h-5 accent-[#b3ff33] cursor-pointer rounded shadow"
                    />
                  </div>

                  <div className="absolute top-2 right-2 bg-black/60 backdrop-blur-md px-2 py-0.5 rounded text-[10px] font-mono text-cyan-400 border border-white/10 pointer-events-none">
                    {clipIdentity(vidUrl, t).numero !== null ? `#${clipIdentity(vidUrl, t).numero}` : t('corte.salvo')}
                  </div>
                </div>

                <div className="flex justify-between items-center mt-0.5">
                  <span title={vidUrl.split('/').pop()} className="text-xs font-mono font-bold text-slate-300 truncate max-w-[110px]">{clipIdentity(vidUrl, t).titulo}</span>
                  <a 
                    href={`${MEDIA_BASE_URL}${vidUrl}`} 
                    onClick={async event => {
                      if (!window.pywebview?.api?.salvar_corte) return;
                      event.preventDefault();
                      try {
                        const result = await window.pywebview.api.salvar_corte(vidUrl.split('/').pop());
                        if (!result.cancelado) notify(t('pipeline.videoSalvo', { caminho: result.caminho }), t('pipeline.downloadConcluido'));
                      } catch (error) { notify(error.message, t('pipeline.erroSalvarVideo')); }
                    }}
                    download
                    target="_blank"
                    rel="noreferrer"
                    className="text-[11px] bg-[#1b1528] hover:bg-[#9333ea] text-slate-200 hover:text-white px-2.5 py-1 rounded-md transition-all font-mono shadow"
                  >
                     {t('pipeline.baixar')}
                  </a>
                </div>
                <p className="text-[10px] text-slate-400">{clipIdentity(vidUrl, t).sessao}</p>
              </div>
            ))}
            {statusInfo.videos.length === 0 && (
              <div className="text-center py-16 border border-dashed border-[#1b1528] rounded-xl col-span-full bg-[#0e0a1a]/50">
                <span className="text-4xl block mb-2 opacity-50"></span>
                <p className="text-xs text-slate-400 font-mono">{t('pipeline.galeriaVazia')}</p>
              </div>
            )}
          </div>
        </div>

      </div>
    </div>
  );
}
