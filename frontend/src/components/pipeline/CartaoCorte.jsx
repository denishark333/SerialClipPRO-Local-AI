import { MEDIA_BASE_URL } from '../../api';
import { NO_CELULAR } from '../../noCelular';
import { clipIdentity } from '../../clipIdentity';
import { notaDoCorte, rotuloDaAvaliacao } from '../../notaCorte';
import { CirculoNota } from '../layout/CirculoNota';
import { useDialog } from '../layout/useDialog';
import { useI18n } from '../../i18n/useI18n';
import { EnviarCapCut } from './EnviarCapCut';
import { TextoPublicacao } from './TextoPublicacao';
import { NavIcon } from '../icons/Icons';

// O Safari do iPhone deixa o vídeo preto até o primeiro play; pedindo um ponto do vídeo, ele já desenha o quadro.
const QUADRO_INICIAL = NO_CELULAR ? '#t=0.1' : '';

// Um corte da galeria: selo e nota da IA, o vídeo, a seleção e os botões. A avaliação completa fica na prévia.
export function CartaoCorte({ vidUrl, detalhesClips, selecionados, cliqueNoCorte, semSelecionarTexto, marcarCorte, abrirPrevia, entrarNoVideo, sairDoVideo }) {
  const { notify } = useDialog();
  const { t } = useI18n();
  const curadoria = detalhesClips[vidUrl];
  return (
    <div onClickCapture={event => cliqueNoCorte(event, vidUrl)} onMouseDown={semSelecionarTexto}
      className={`bg-card border p-3 max-md:p-2 rounded-xl flex flex-col gap-2.5 shadow-lg transition-all group ${selecionados[vidUrl] ? 'border-lima bg-selecionado' : 'border-linha-fraca hover:border-[#9333ea]'}`}>
      {curadoria && <button type="button" onClick={event => abrirPrevia(vidUrl, event.currentTarget.parentElement)}
        aria-haspopup="dialog" aria-label={`${rotuloDaAvaliacao(curadoria, t)}. ${t('pipeline.verAvaliacao')}`} title={t('pipeline.verAvaliacao')}
        className="flex min-h-9 items-center justify-between gap-2 rounded-lg text-left text-xs font-bold text-slate-300 transition hover:text-forte focus-visible:outline-2 focus-visible:outline-cyan-400">
        {rotuloDaAvaliacao(curadoria, t)}
        <CirculoNota nota={notaDoCorte(curadoria)} t={t} />
      </button>}
      <div onPointerEnter={event => entrarNoVideo(event, vidUrl)} onPointerLeave={sairDoVideo}
        className="sempre-escuro relative rounded-lg overflow-hidden bg-black aspect-[9/16] shadow-inner w-full border border-linha">
        <video data-clip-url={vidUrl}
          controls 
          preload="metadata" 
          className="w-full h-full object-cover"
        >
          <source src={`${MEDIA_BASE_URL}${vidUrl}${QUADRO_INICIAL}`} type="video/mp4" />
          {t('pipeline.semVideo')}
        </video>

        <div className="absolute top-2 left-2 z-10">
          <input 
            type="checkbox" 
            checked={!!selecionados[vidUrl]} 
            onChange={() => marcarCorte(vidUrl)}
            aria-label={t('pipeline.selecionarCorte', { corte: `${clipIdentity(vidUrl, t).titulo} · ${clipIdentity(vidUrl, t).sessao}` })}
            className="w-5 h-5 max-md:w-6 max-md:h-6 accent-lima cursor-pointer rounded shadow"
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
          className="text-[11px] bg-chip hover:bg-[#9333ea] text-slate-200 hover:text-white px-2.5 py-1 rounded-md transition-all font-mono shadow"
        >
           {t('pipeline.baixar')}
        </a>
      </div>
      <p className="text-[10px] text-slate-400">{clipIdentity(vidUrl, t).quando}</p>
      {/* Atalhos para a Revisão e a Edição, já com este corte aberto. */}
      <div className="grid grid-cols-2 gap-1.5">
        {[['revisao', 'revisarCurto'], ['edicao', 'editarCurto']].map(([pagina, rotulo]) => (
          <button key={pagina} type="button" aria-label={t(`${pagina}.abrirDe`, { nome: vidUrl.split('/').pop() })}
            onClick={() => window.dispatchEvent(new CustomEvent('clippro:abrir-corte', { detail: { pagina, nome: vidUrl.split('/').pop() } }))}
            className="botao-metal flex items-center justify-center gap-1.5 rounded-md px-2 py-1 max-md:py-2 text-[11px] font-semibold text-slate-200">
            <NavIcon nome={pagina} className="h-3.5 w-3.5 shrink-0 max-md:hidden" />{t(`pipeline.${rotulo}`)}
          </button>
        ))}
      </div>
      {!NO_CELULAR && <EnviarCapCut nome={vidUrl.split('/').pop()} rotulo={`${clipIdentity(vidUrl, t).titulo} · ${clipIdentity(vidUrl, t).sessao}`}
        className="botao-metal w-full rounded-md px-2 py-1.5 text-[11px] font-semibold text-slate-200" />}
      <TextoPublicacao nome={vidUrl.split('/').pop()} rotulo={`${clipIdentity(vidUrl, t).titulo} · ${clipIdentity(vidUrl, t).sessao}`} />
    </div>
  );
}
