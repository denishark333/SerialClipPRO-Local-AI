import { useDialog } from '../layout/useDialog';
import React, { useState, useEffect, useCallback } from 'react';

import { API_BASE_URL, apiFetch } from '../../api';
import { useI18n, useTAtual } from '../../i18n/useI18n';
import { aceita, painel, useCompartilhado } from '../../painel';
import { EditorEnquadramento } from './EditorEnquadramento';
import { ENQUADRAMENTO_PADRAO, configParaEnquadramento, enquadramentoParaConfig } from './enquadramento';

// Modo Estúdio: o preset global de enquadramento, salvo em /studio-config.
// ``prepararRef`` recebe a função que o Iniciar geração chama antes de começar (ver ``prepararGeracao``).
// ``erroPreview``: o pedido do preview nem chegou a começar; a frase aparece já, sem a espera da consulta.
// Padding (p-4) e borda do card, somados à largura do editor no modo horizontal.
const MOLDURA_CARD = 34;
const emTexto = enquadramento => JSON.stringify(enquadramentoParaConfig(enquadramento));

// `horizontal` (modo Compacto): vídeo e celulares lado a lado, na largura que o editor calcula,
// até `larguraMaxima`, e na altura que quem usa define (--altura-estudio, no Pipeline e na Fila).
// `controle` (Fila): o enquadramento é de um vídeo e fica com quem usa ({valor, mudar, rodape}); nada é
// lido nem salvo em /studio-config, e o `rodape` entra no lugar do Salvar.
export function StudioCropper({ source, previewPronto, buscandoPreview = false, erroPreview = '', prepararRef, horizontal = false, larguraMaxima = Infinity, controle = null }) {
  const [larguraEditor, setLarguraEditor] = useState(560);
  const { notify } = useDialog();
  const { t } = useI18n();
  const tAtual = useTAtual();
  const controlado = Boolean(controle);
  const [presetGlobal, setPresetGlobal] = useState(ENQUADRAMENTO_PADRAO);
  const enquadramento = controlado ? controle.valor ?? ENQUADRAMENTO_PADRAO : presetGlobal;
  const setEnquadramento = controlado ? controle.mudar : setPresetGlobal;

  const [frameUrl, setFrameUrl] = useState('/serial-healer.png');
  const [isMediaTypeVideo, setIsMediaTypeVideo] = useState(false);
  const [hasFrameError, setHasFrameError] = useState(false);
  const [carregandoPreset, setIsLoadingConfig] = useState(true);
  const isLoadingConfig = controlado ? !controle.valor : carregandoPreset;
  const [isSaving, setIsSaving] = useState(false);
  const [error, setError] = useState('');
  const [mediaReady, setMediaReady] = useState(false);
  // Config como está no backend: o que difere dela ainda não foi salvo e o pipeline não veria.
  const [configSalva, setConfigSalva] = useState(null);
  // O enquadramento em edição e o que está salvo são os mesmos no PC e no celular.
  useCompartilhado(controlado ? null : 'enquadramento', carregandoPreset ? undefined : presetGlobal, setPresetGlobal, aceita.enquadramento);
  useCompartilhado(controlado ? null : 'estudio_salvo', undefined, config => setConfigSalva(emTexto(configParaEnquadramento(config))));
  const marcarErroMidia = useCallback(() => setHasFrameError(true), []);

  const naoSalvo = configSalva !== null && configSalva !== emTexto(enquadramento);

  // 🎯 SALVA EM PORCENTAGEM PURA (0 a 100%) - INDEPENDENTE DE RESOLUÇÃO
  const saveConfigToBackend = async (valor) => {
    setIsSaving(true);
    try {
      // apiFetch traz a frase do backend (área fora do vídeo, pasta sem permissão), não só "erro ao salvar".
      const response = await apiFetch('/studio-config', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(enquadramentoParaConfig(valor)),
      });
      const resultado = await response.json();
      setConfigSalva(emTexto(valor));
      return resultado;
    } finally {
      setIsSaving(false);
    }
  };

  const [frameRetry, setFrameRetry] = useState(0);
  const loadConfigAndFrame = () => setFrameRetry(value => value + 1);

  // Carrega o preset uma vez; buscar o preview não deve sobrescrever ajustes em edição.
  useEffect(() => {
    if (controlado) return undefined;
    const controller = new AbortController();
    fetch(`${API_BASE_URL}/studio-config`, { signal: controller.signal })
      .then(async response => {
        if (!response.ok) throw new Error(tAtual.current('estudio.erroCarregar'));
        const data = await response.json();
        if (controller.signal.aborted) return;
        const carregado = configParaEnquadramento(data);
        // Um ajuste ainda não salvo, desta ou da outra tela, continua valendo.
        setPresetGlobal(painel.valor('enquadramento') ?? carregado);
        setConfigSalva(emTexto(carregado));
      })
      .catch(err => { if (!controller.signal.aborted) setError(err.message); })
      .finally(() => { if (!controller.signal.aborted) setIsLoadingConfig(false); });
    return () => controller.abort();
  }, [tAtual, controlado]);

  useEffect(() => {
    const controller = new AbortController();
    let timer;
    let tentativa = 0;
    let semPreview = 0;
    const consultar = async () => {
      tentativa += 1;
      if (tentativa === 1) {
        setHasFrameError(false);
        setIsMediaTypeVideo(false);
        setFrameUrl('/serial-healer.png');
        if (source && erroPreview) {
          setHasFrameError(true);
          setError(`${tAtual.current('estudio.erroGerar')} ${erroPreview}`);
          return;
        }
      }
      try {
        const param = source ? `?entrada=${encodeURIComponent(source)}` : '';
        const response = await fetch(`${API_BASE_URL}/studio/frame-base${param}`, { signal: controller.signal });
        if (!response.ok) throw new Error(tAtual.current('estudio.erroConsultar'));
        const data = await response.json();
        if (controller.signal.aborted) return;
        if (data.tipo === 'erro') {
          // A geração falhou no backend: não adianta continuar esperando.
          setHasFrameError(true);
          setError(`${tAtual.current('estudio.erroGerar')} ${data.mensagem || ''}`.trim());
          return;
        }
        // Ainda sendo gerado: espera o tempo que for preciso (a geração sempre termina, com vídeo ou com erro).
        if (data.tipo === 'processando') { timer = setTimeout(consultar, 1500); return; }
        // Nada sendo gerado e sem preview: dá ~3 min (o pedido pode ainda não ter chegado) e desiste.
        // Só estas consultas contam: o tempo em "processando" não gasta a espera.
        if (source && data.tipo !== 'video_real') {
          semPreview += 1;
          if (semPreview < 120) { timer = setTimeout(consultar, 1500); return; }
          throw new Error(tAtual.current('estudio.previewIndisponivelDetalhe'));
        }
        const root = API_BASE_URL.replace(/\/api$/, '');
        const url = data.url.startsWith('http') || !data.url.includes('temp_clip_cache')
          ? data.url : `${root}${data.url}`;
        setFrameUrl(data.tipo === 'video_real' ? `${url}?t=${Date.now()}` : url);
        setIsMediaTypeVideo(data.tipo === 'video_real');
        setHasFrameError(false);
        setError('');
      } catch (err) {
        if (controller.signal.aborted) return;
        if (tentativa < 120) timer = setTimeout(consultar, 1500);
        else { setHasFrameError(true); setError(err.message); }
      }
    };
    timer = setTimeout(consultar, 0);
    return () => { controller.abort(); clearTimeout(timer); };
  }, [source, previewPronto, frameRetry, erroPreview, tAtual]);

  const handleToggleChange = async (e) => {
    const anterior = enquadramento;
    const novo = { ...enquadramento, ativo: e.target.checked };
    setEnquadramento(novo);
    if (controlado) return;
    try {
      await saveConfigToBackend(novo);
    } catch (err) {
      setEnquadramento(anterior);
      setError(err.message);
    }
  };

  const handleSave = async () => {
    try {
      const result = await saveConfigToBackend(enquadramento);
      notify(`⚡ ${result.mensagem || t('estudio.salvo')}`);
    } catch (err) {
      notify(`${t('estudio.erroSalvar')}\n\n${err.message}`);
    }
  };

  // Antes de gerar: o pipeline lê a config salva, então salva o que ficou pendente no editor. False cancela.
  const prepararGeracao = async () => {
    if (naoSalvo) {
      try {
        await saveConfigToBackend(enquadramento);
      } catch (err) {
        notify(`${t('estudio.erroSalvar')}\n\n${err.message}`);
        return false;
      }
    }
    return true;
  };
  useEffect(() => {
    if (!prepararRef) return undefined;
    prepararRef.current = isLoadingConfig ? null : prepararGeracao;
    return () => { prepararRef.current = null; };
  });

  const editor = (
    <EditorEnquadramento
      value={enquadramento}
      onChange={setEnquadramento}
      mediaUrl={frameUrl}
      isVideo={isMediaTypeVideo}
      hasMediaError={hasFrameError}
      onMediaError={marcarErroMidia}
      onReadyChange={setMediaReady}
      horizontal={horizontal}
      larguraMaxima={larguraMaxima - MOLDURA_CARD}
      onLargura={setLarguraEditor}
      semDica={horizontal && Boolean(error)}
    />
  );

  if (horizontal) {
    // A chave, o aviso do preview e o título numa linha só: a altura fica para o vídeo e os celulares.
    return (
      // Quem usa define a altura (no mínimo 470 px, confortável): o card a ocupa inteira (posição
      // absoluta), e o editor ajusta o vídeo para caber nela.
      <div className="relative h-full min-h-[470px] shrink-0" style={{ width: larguraEditor + MOLDURA_CARD }}>
        <div className="absolute inset-0 bg-barra border border-linha-fraca p-4 rounded-2xl shadow-2xl flex flex-col gap-2 overflow-hidden text-slate-200">
          <div className="flex items-center gap-3">
            <h3 className="text-sm font-bold" title={t('estudio.instrucao')}>{t('estudio.titulo')}</h3>
            <label className="flex items-center gap-2 cursor-pointer">
              <span className="relative inline-flex items-center shrink-0">
                <input type="checkbox" checked={enquadramento.ativo} onChange={handleToggleChange} className="sr-only peer" />
                <span className="w-9 h-5 bg-interruptor rounded-full peer peer-checked:after:translate-x-full after:content-[''] after:absolute after:top-[2px] after:left-[2px] after:bg-white after:rounded-full after:h-4 after:w-4 after:transition-all peer-checked:bg-gradient-to-r peer-checked:from-[#b3ff33] peer-checked:to-[#00ffcc]"></span>
              </span>
              <span className="text-[11px] font-mono text-slate-300">{enquadramento.ativo ? t('estudio.ativo') : t('estudio.desativado')}</span>
            </label>
            <div className="ml-auto flex items-center gap-2">
              {hasFrameError && (
                <button type="button" onClick={loadConfigAndFrame}
                  className="rounded-full border border-amber-400/60 bg-amber-950/30 px-3 py-1 text-xs font-bold text-amber-300 hover:bg-amber-950/60">
                  {t('estudio.atualizarPreview')}
                </button>
              )}
              {/* Badge Preview Pronto */}
              <div role="status" className={`flex items-center gap-2 border px-3 py-1 rounded-full text-xs font-bold ${hasFrameError ? 'border-rose-500/50 bg-rose-950/40 text-rose-300' : source && (!mediaReady || buscandoPreview) ? 'border-amber-400/60 bg-amber-950/40 text-amber-300' : mediaReady ? 'border-lime-400/50 bg-lime-950/30 text-lime-300' : 'border-slate-600 text-slate-300'}`}>
                {source && (!mediaReady || buscandoPreview) && !hasFrameError && <span className="h-3 w-3 animate-spin rounded-full border-2 border-amber-300 border-t-transparent" />}
                <span>{hasFrameError ? t('estudio.previewIndisponivel') : source && (!mediaReady || buscandoPreview) ? t('estudio.buscandoPreview') : mediaReady ? t('estudio.previewPronto') : t('estudio.aguardandoFonte')}</span>
              </div>
            </div>
          </div>
          {isLoadingConfig && (
            <div className="text-center text-xs text-amber-400 mb-2 font-mono p-2 bg-amber-950/30 rounded-lg animate-pulse border border-amber-500/20">
              {t('estudio.gerandoPreview')}
            </div>
          )}
          {/* Erro no mesmo lugar, numa faixa de altura fixa (uma linha, inteiro ao passar o mouse); o
              Atualizar preview fica no topo, ao lado do selo. Ela ocupa a altura da linha de dica do editor, que sai enquanto
              há erro: o vídeo e os celulares ficam do mesmo tamanho. */}
          {error && (
            <div className="flex h-10 shrink-0 items-center gap-3 rounded-lg border border-red-500/20 bg-red-950/30 px-3 font-mono text-xs">
              <span title={error} className="min-w-0 flex-1 truncate text-center text-red-400">{error}</span>
            </div>
          )}
          {editor}
          {/* 🟢 BOTÃO DE SALVAR */}
          {/* Salvar: o botão fica sempre na metade direita; a esquerda é do aviso de "não salvo".
              Aparecer ou sumir o aviso não muda o tamanho nem o lugar do botão. */}
          {controlado ? controle.rodape : <div className="grid h-11 shrink-0 grid-cols-2 gap-3">
            {naoSalvo && !isSaving ? (
              <p role="status" className="flex items-center justify-center text-center text-[11px] leading-tight text-amber-300 px-2 bg-amber-950/30 rounded-lg border border-amber-500/20">
                {t('estudio.naoSalvo')}
              </p>
            ) : <span />}
            <button
              onClick={handleSave}
              disabled={isLoadingConfig || isSaving}
              className={`rounded-xl text-xs font-mono font-bold bg-gradient-to-r from-[#b3ff33] via-[#8ce619] to-[#00ffcc] text-black hover:brightness-110 active:scale-[0.99] transition-all duration-200 shadow-[0_0_20px_rgba(179,255,51,0.25)] hover:shadow-[0_0_30px_rgba(0,255,204,0.4)] flex items-center justify-center gap-2 cursor-pointer ${(isLoadingConfig || isSaving) ? 'opacity-50 cursor-not-allowed' : ''}`}
            >
              {isSaving ? `⚡ ${t('estudio.salvando')}` : isLoadingConfig ? t('estudio.carregando') : t('estudio.salvar')}
            </button>
          </div>}
        </div>
      </div>
    );
  }

  return (
    <div className="bg-barra border border-linha-fraca p-4 max-md:p-3 rounded-2xl shadow-2xl w-full flex flex-col gap-2 text-slate-200">

      {/* Topo */}
      <div>
        <div className="flex justify-between items-center pb-2">
          <h3 className="text-sm font-bold flex items-center gap-2">
            <span className="text-lima"></span> {t('estudio.titulo')}
          </h3>

          {/* Badge Preview Pronto */}
          <div role="status" className={`flex items-center gap-2 border px-3 py-2 rounded-full text-xs font-bold ${hasFrameError ? 'border-rose-500/50 bg-rose-950/40 text-rose-300' : source && (!mediaReady || buscandoPreview) ? 'border-amber-400/60 bg-amber-950/40 text-amber-300' : mediaReady ? 'border-lime-400/50 bg-lime-950/30 text-lime-300' : 'border-slate-600 text-slate-300'}`}>
            {source && (!mediaReady || buscandoPreview) && !hasFrameError && <span className="h-3 w-3 animate-spin rounded-full border-2 border-amber-300 border-t-transparent" />}
            <span>{hasFrameError ? t('estudio.previewIndisponivel') : source && (!mediaReady || buscandoPreview) ? t('estudio.buscandoPreview') : mediaReady ? t('estudio.previewPronto') : t('estudio.aguardandoFonte')}</span>
          </div>
        </div>

        <div className="w-full h-[1px] bg-gradient-to-r from-transparent via-linha-fraca to-transparent mb-2"></div>

        <p className="max-md:hidden text-xs text-slate-400 text-center px-2 mb-2">
          {t('estudio.instrucao')}
        </p>

        {isLoadingConfig && (
          <div className="text-center text-xs text-amber-400 mb-2 font-mono p-2 bg-amber-950/30 rounded-lg animate-pulse border border-amber-500/20">
            {t('estudio.gerandoPreview')}
          </div>
        )}
        {error && (
          <div className="text-center text-xs text-red-400 mb-2 font-mono p-2 bg-red-950/30 rounded-lg border border-red-500/20">
            {error}
          </div>
        )}

        {/* Chavinha com Ativação */}
        <div className="flex items-center justify-center gap-3 bg-gradient-to-r from-trilho/90 via-trilho-meio/90 to-trilho/90 border border-linha-fraca px-3 py-2.5 rounded-xl mb-2 shadow-inner">
          <label className="relative inline-flex items-center cursor-pointer shrink-0">
            <input
              type="checkbox"
              checked={enquadramento.ativo}
              onChange={handleToggleChange}
              className="sr-only peer"
            />
            <div className="w-9 h-5 bg-interruptor peer-focus:outline-none rounded-full peer peer-checked:after:translate-x-full peer-checked:after:border-white after:content-[''] after:absolute after:top-[2px] after:left-[2px] after:bg-white after:border-gray-300 after:border after:rounded-full after:h-4 after:w-4 after:transition-all peer-checked:bg-gradient-to-r peer-checked:from-[#b3ff33] peer-checked:to-[#00ffcc]"></div>
          </label>
          <span className="text-[11px] font-mono text-slate-300">
            {enquadramento.ativo ? t('estudio.ativo') : t('estudio.desativado')}
          </span>
        </div>
      </div>

      {editor}

      {hasFrameError && <button onClick={loadConfigAndFrame} className="text-xs text-amber-400">{t('estudio.atualizarPreview')}</button>}
      {/* 🟢 BOTÃO DE SALVAR */}
      {controlado ? controle.rodape : <div className="pt-2 border-t border-linha-fraca flex flex-col items-center gap-2">
        {naoSalvo && !isSaving && (
          <p role="status" className="w-full text-center text-xs text-amber-300 p-2 bg-amber-950/30 rounded-lg border border-amber-500/20">
            {t('estudio.naoSalvo')}
          </p>
        )}
        <button
          onClick={handleSave}
          disabled={isLoadingConfig || isSaving}
          className={`w-full py-3 rounded-xl text-xs font-mono font-bold bg-gradient-to-r from-[#b3ff33] via-[#8ce619] to-[#00ffcc] text-black hover:brightness-110 active:scale-[0.99] transition-all duration-200 shadow-[0_0_20px_rgba(179,255,51,0.25)] hover:shadow-[0_0_30px_rgba(0,255,204,0.4)] flex items-center justify-center gap-2 cursor-pointer ${(isLoadingConfig || isSaving) ? 'opacity-50 cursor-not-allowed' : ''}`}
        >
          {isSaving ? `⚡ ${t('estudio.salvando')}` : isLoadingConfig ? t('estudio.carregando') : t('estudio.salvar')}
        </button>
      </div>}

    </div>
  );
}
