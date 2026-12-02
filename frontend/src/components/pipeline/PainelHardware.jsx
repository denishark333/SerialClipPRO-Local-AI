import React, { useEffect } from 'react';
import { apiFetch } from '../../api';
import { useI18n } from '../../i18n/useI18n';

// Painel 3: encoder e modelo de IA em uso, a pasta de exportação e o atalho para a Revisão de Legendas.
export function PainelHardware({ statusInfo, estadoOllama, abrirRevisao }) {
  const { t } = useI18n();
  const indisponivel = estadoOllama === 'fechado' || estadoOllama === 'modeloAusente';
  const modeloAusente = estadoOllama === 'modeloAusente';
  // Modelo da curadoria em uso (escolhido em Primeiros Passos); a aba é remontada ao voltar para ela.
  const [modeloIA, setModeloIA] = React.useState('');
  useEffect(() => {
    let ativo = true;
    apiFetch('/ia').then(r => r.json()).then(dados => {
      if (!ativo) return;
      const instalado = dados.instalados?.find(m => m.id === dados.modelo_id);
      setModeloIA(instalado?.nome || dados.modelo);
    }).catch(() => { /* backend fora do ar: o card fica com o traço */ });
    return () => { ativo = false; };
  }, []);
  return (
    <div className="min-w-0 flex flex-col gap-3">
    <div className="bg-[#0a0712] border border-[#1b1528] p-5 rounded-2xl shadow-xl flex flex-col justify-between">
      <div>
        <h2 className="text-sm font-bold uppercase tracking-wider mb-3 text-slate-200 flex items-center gap-2">
          <span></span> {t('pipeline.hardwarePastas')}
        </h2>
        <div className="flex flex-col gap-2.5 text-xs font-mono">
          <div className="bg-[#0e0a1a] border border-[#1f1633] p-2.5 rounded-xl flex justify-between items-center">
            <span className="text-slate-400">{t('pipeline.encoder')}</span>
            <span className="text-[#b3ff33] font-bold text-right" role="status">{statusInfo.encoder_tentativa ? t('pipeline.testandoEncoder', { encoder: statusInfo.encoder_tentativa }) : statusInfo.encoder || t('pipeline.aguardandoRender')}</span>
          </div>
          <div className="bg-[#0e0a1a] border border-[#1f1633] p-2.5 rounded-xl flex justify-between items-center">
            <span className="text-slate-400">{t('pipeline.iaEngine')}</span>
            <span className="text-cyan-400 font-bold text-right">{modeloIA || '—'}</span>
          </div>
          {/* Serviço indisponível em vermelho; modelo ausente em amarelo. */}
          <div title={indisponivel ? t(`pipeline.ollamaDica.${estadoOllama}`) : undefined}
            className={`bg-[#0e0a1a] border p-2.5 rounded-xl flex justify-between items-center ${modeloAusente ? 'border-amber-400/80' : indisponivel ? 'border-red-500/80' : 'border-[#1f1633]'}`}>
            <span className="text-slate-400">{t('pipeline.ollama')}</span>
            <span role="status" className={`font-bold text-right ${modeloAusente ? 'text-amber-300' : indisponivel ? 'text-red-300' : 'text-cyan-400'}`}>
              {estadoOllama ? t(`pipeline.ollamaEstado.${estadoOllama}`) : '—'}
            </span>
          </div>
        </div>
      </div>

      <div className="bg-[#0e0a1a] border border-[#1f1633] p-3 rounded-xl flex items-center justify-between mt-4">
        <span className="text-xs font-mono text-slate-400">{t('pipeline.exportSeguro')}</span>
        <span className="text-xs font-mono font-bold text-cyan-400">Cortes_Exportados</span>
      </div>
    </div>
    <div className="bg-gradient-to-br from-purple-950/70 via-[#0a0712] to-cyan-950/40 border border-purple-500/60 p-4 rounded-2xl flex flex-col gap-2">
      <h2 className="text-center font-bold">{t('pipeline.revisaoTitulo')}</h2>
      <p className="text-center text-sm text-slate-400">{t('pipeline.revisaoTexto')}</p>
      <button onClick={abrirRevisao} className="self-end mt-1 bg-gradient-to-r from-purple-600 to-cyan-600 px-4 py-2 rounded-xl text-sm font-bold hover:brightness-110">{t('pipeline.abrirRevisao')}</button>
    </div>
    </div>
  );
}
