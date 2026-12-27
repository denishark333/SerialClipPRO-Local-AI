import { API_BASE_URL } from '../../api';
import { useI18n } from '../../i18n/useI18n';
import { NO_CELULAR } from '../../noCelular';
import { CopiarDiagnostico } from './PainelHardware';
import { faixaDeTempo } from '../../estimativa';
import { FilaCompacta } from '../fila/FilaCompacta';
import { filaAtual, filaTerminou } from '../../fila';

// Painel 2: o que a execução está fazendo agora, o resumo da curadoria e os tempos.
export function PainelMonitoramento({ statusInfo, carregando, estimativa = null, fila = null, abrirFila, verCortes, className = '' }) {
  const { t } = useI18n();
  // No Pipeline, a fila aparece enquanto roda e, quando termina, com o resumo; na aba Fila (sem abrirFila), sempre que há vídeos nela.
  const mostrarFila = fila && (fila.rodando || (filaAtual(fila).length > 0
    && (!abrirFila || (!carregando && fila.rodada.feitos > 0 && filaTerminou(fila)))));
  // Terminou, mas um ou mais cortes não saíram: a frase diz quantos e de que ponto do vídeo.
  const faltaram = !carregando && statusInfo.progresso_pct === 100 ? statusInfo.cortes_com_falha ?? [] : [];
  return (
    <div className={`bg-barra border border-linha-fraca p-5 max-md:p-4 rounded-2xl shadow-xl flex flex-col justify-between ${className}`}>
      <div>
        {/* O diagnóstico fica à vista aqui, à direita do título, para quem travou pedir ajuda. */}
        <div className="mb-3 flex flex-wrap items-center justify-between gap-x-3 gap-y-2">
          <h2 className="text-sm font-bold uppercase tracking-wider text-slate-200 flex items-center gap-2">
            <span></span> {t('pipeline.monitoramento')}
          </h2>
          {!NO_CELULAR && <CopiarDiagnostico soBotao />}
        </div>
        {mostrarFila && <FilaCompacta verCortes={verCortes} fila={fila} progresso={statusInfo.progresso_pct} rotuloAbrir={t(abrirFila ? 'fila.abrir' : 'fila.verLista')}
          abrir={abrirFila ?? (() => document.getElementById('lista-fila')?.scrollIntoView({ behavior: 'smooth', block: 'start' }))} />}
        {/* Altura fixa de três linhas, texto centralizado: trocar de etapa (ou um erro longo) não empurra o painel.
            Um texto maior é cortado com reticências; ele aparece inteiro em Detalhes da execução e ao passar o mouse. */}
        <div className="h-[6.5rem] max-md:h-auto max-md:min-h-16 bg-card border border-linha p-4 max-md:p-3 rounded-xl mb-4 flex items-center gap-3 justify-between text-sm font-mono">
          <span role="status" title={statusInfo.status} className={`min-w-0 flex-1 text-center line-clamp-3 whitespace-pre-wrap break-words leading-relaxed ${(statusInfo.etapa === -1 && !statusInfo.cancelado) || statusInfo.semComunicacao ? 'text-rose-300' : faltaram.length ? 'text-amber-300' : 'text-lima'}`}>{carregando && <span aria-hidden="true" className="mr-2 inline-block h-3 w-3 animate-spin rounded-full border-2 border-cyan-400 border-t-transparent" />}{carregando || statusInfo.etapa === -1 || statusInfo.semComunicacao || faltaram.length ? statusInfo.status : statusInfo.progresso_pct === 100 ? t('pipeline.concluido') : t('pipeline.pronto')}</span>
          <span className="shrink-0 font-bold text-forte bg-chip px-2.5 py-0.5 rounded-full border border-contorno">
            {statusInfo.progresso_pct}%
          </span>
        </div>

        <details className="my-4 rounded-xl border border-purple-900/60 bg-card p-3 text-sm">
          <summary className="cursor-pointer font-semibold text-cyan-300">{t('pipeline.detalhesExecucao')}</summary>
          <p className="mt-3 whitespace-pre-wrap break-words text-slate-300 leading-relaxed">{statusInfo.status}</p>
          {faltaram.length > 0 && <ul aria-label={t('pipeline.cortesQueFaltaram')} className="mt-2 space-y-1 text-xs text-amber-300">
            {faltaram.map(falha => <li key={falha.inicio} className="break-words"><span className="font-mono font-bold">{falha.momento}</span> {falha.erro}</li>)}
          </ul>}
        {statusInfo.relatorio_curadoria && <a
          href={`${API_BASE_URL}/relatorios-curadoria/${statusInfo.relatorio_curadoria.split('/').pop()}`}
          className="text-xs text-cyan-400 underline" target="_blank" rel="noreferrer">
          {t('pipeline.baixarRelatorio')}
        </a>}
        {statusInfo.resumo_curadoria?.mensagem && <p role="status" className={`text-xs mt-2 ${
          (statusInfo.resumo_curadoria.situacao === 'completa' && !statusInfo.resumo_curadoria.sugestoes)
            || statusInfo.resumo_curadoria.situacao === 'manual' ? 'text-slate-300' : 'text-amber-400'}`}>
          {statusInfo.resumo_curadoria.mensagem}
        </p>}
        {Number.isInteger(statusInfo.resumo_curadoria?.analisadas) && <p className="text-xs text-slate-400 mt-2">
          {t('pipeline.blocosAvaliados', { analisadas: statusInfo.resumo_curadoria.analisadas,
            janelas: statusInfo.resumo_curadoria.janelas, falhas: statusInfo.resumo_curadoria.falhas_tentadas,
            suspensos: statusInfo.resumo_curadoria.suspensas })}
        </p>}
        {statusInfo.resumo_curadoria?.decisoes_invalidas > 0 && statusInfo.resumo_curadoria?.descartes &&
          <ul className="text-xs text-slate-400 mt-2 space-y-1" aria-label={t('pipeline.motivosDescartes')}>
            {['abaixo_minimo', 'acima_maximo', 'ids_inexistentes', 'ordem_invalida', 'nao_detalhado'].map(key =>
              statusInfo.resumo_curadoria.descartes[key] > 0 && <li key={key}>{t(`pipeline.descartes.${key}`)}: {statusInfo.resumo_curadoria.descartes[key]}</li>)}
          </ul>}
        </details>
        <div className="w-full bg-card rounded-full h-2.5 overflow-hidden border border-linha mb-4">
          <div 
            className="bg-gradient-to-r from-[#9333ea] via-[#b3ff33] to-[#00ffff] h-full transition-all duration-500 rounded-full" 
            style={{ width: `${statusInfo.progresso_pct}%` }}
          ></div>
        </div>
      </div>

      <div className="grid grid-cols-2 gap-3 mt-4">
        <div className="bg-card border border-linha p-3 rounded-xl flex flex-col">
          <span className="text-[10px] font-mono text-slate-400 uppercase">{t('pipeline.decorrido')}</span>
          <span className="text-sm font-mono font-bold text-forte mt-0.5">{statusInfo.tempo_decorrido || '00:00'}</span>
        </div>
        {/* Com histórico desta máquina, o segundo contador vira a previsão; na primeira vez, o Total registrado. */}
        {estimativa ? (
          <div title={t('pipeline.estimadoDica')} className="bg-card border border-linha p-3 rounded-xl flex flex-col">
            <span className="text-[10px] font-mono text-slate-400 uppercase">{t('pipeline.estimado')}</span>
            <span className="text-sm font-mono font-bold text-ciano mt-0.5">{faixaDeTempo(estimativa)}</span>
            <span className="text-[10px] text-slate-500">{t('pipeline.estimadoCortes', { cortes: estimativa.cortes })}</span>
          </div>
        ) : (
          <div className="bg-card border border-linha p-3 rounded-xl flex flex-col">
            <span className="text-[10px] font-mono text-slate-400 uppercase">{t('pipeline.totalRegistrado')}</span>
            <span className="text-sm font-mono font-bold text-ciano mt-0.5">{statusInfo.tempo_total || '00:00'}</span>
          </div>
        )}
      </div>
    </div>
  );
}
