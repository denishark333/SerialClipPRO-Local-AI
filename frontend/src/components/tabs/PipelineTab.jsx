import React, { useEffect, useRef } from 'react';
import { apiFetch } from '../../api';
import { StudioCropper } from '../studio/StudioCropper';
import { PainelConfiguracoes } from '../pipeline/PainelConfiguracoes';
import { PainelMonitoramento } from '../pipeline/PainelMonitoramento';
import { PainelHardware } from '../pipeline/PainelHardware';
import { GaleriaCortes } from '../pipeline/GaleriaCortes';

export function PipelineTab({
  abrirRevisao,
  modoInput, setModoInput,
  entrada, setEntrada,
  maxCortes, setMaxCortes, ignorarInicio, setIgnorarInicio,
  modoCuradoria, setModoCuradoria, termosJogo, setTermosJogo, detalhesClips = {}, ordenarPorNota, setOrdenarPorNota,
  idioma, setIdioma, foco, setFoco,
  limiteAmostras, setLimiteAmostras,
  carregando, iniciarGeracao,
  statusInfo, estadoOllama,
  selecionados, toggleCheckbox, marcarVarios, exportarSelecionados,
  selecionarTodos, limparSelecao,
  deletarSelecionados
}) {
  // O Modo Estúdio salva o enquadramento pendente (e confere as referências) antes de gerar.
  const prepararEstudioRef = useRef(null);
  const iniciar = async () => {
    if (prepararEstudioRef.current && !await prepararEstudioRef.current()) return;
    iniciarGeracao();
  };
  const [carregandoPreview, setCarregandoPreview] = React.useState(false);
  const [previewPronto, setPreviewPronto] = React.useState(0);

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
        <PainelHardware statusInfo={statusInfo} estadoOllama={estadoOllama} abrirRevisao={abrirRevisao} />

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
        <GaleriaCortes
          statusInfo={statusInfo} detalhesClips={detalhesClips} ordenarPorNota={ordenarPorNota} setOrdenarPorNota={setOrdenarPorNota}
          selecionados={selecionados} toggleCheckbox={toggleCheckbox} marcarVarios={marcarVarios}
          exportarSelecionados={exportarSelecionados} selecionarTodos={selecionarTodos} limparSelecao={limparSelecao}
          deletarSelecionados={deletarSelecionados}
        />

      </div>
    </div>
  );
}
