import { useState } from 'react';
import { escolherVideo } from '../../api';
import { NO_CELULAR } from '../../noCelular';
import { useI18n } from '../../i18n/useI18n';
import { plataformaDoLink } from '../../opcoesPipeline';
import { nomeDoVideo } from '../../fila';
import { useDialog } from '../layout/useDialog';
import { FolderIcon, ModoIcon } from '../icons/Icons';
import { IconeOrigem } from './IconeOrigem';

/** Um vídeo a preparar: cola o link ou escolhe o arquivo no mesmo campo. Clicar nele (ou digitar) faz o
 *  carrossel, as escolhas e o Modo Estúdio mostrarem as dele. */
export function CampoVideo({ numero, campo, resumo, ativo, selecionar, mudarEntrada, remover }) {
  const { t } = useI18n();
  const { notify } = useDialog();
  const [escolhendo, setEscolhendo] = useState(false);
  // De um arquivo, parado, mostra só o nome (o caminho inteiro não cabe); ao clicar, o caminho, para corrigir.
  const [digitando, setDigitando] = useState(false);
  const eLink = Boolean(plataformaDoLink(campo.entrada)) || /^https?:/i.test(campo.entrada);
  const rotulo = numero ? t('fila.video', { numero }) : t('fila.ajuste.campo');
  async function escolher() {
    if (escolhendo) return;
    selecionar?.();
    setEscolhendo(true);
    try {
      const caminho = await escolherVideo();
      if (caminho) mudarEntrada(caminho);
    } catch (erro) {
      notify(t('pipeline.erroSelecionar', { erro: erro.message }));
    } finally {
      setEscolhendo(false);
    }
  }
  return (
    <div data-testid="campo-fila" aria-current={ativo || undefined} onClick={selecionar} onFocus={selecionar}
      className={`flex flex-col gap-1.5 rounded-xl border p-2 transition ${ativo
        ? 'border-[var(--cor)] bg-card shadow-[0_0_14px_-6px_var(--brilho)]' : 'cursor-pointer border-linha bg-card/50 hover:border-contorno'}`}>
      <div className="flex items-center gap-1.5">
        {numero && <span aria-hidden="true" className={`flex h-6 w-6 shrink-0 items-center justify-center rounded-full text-xs font-bold ${ativo
          ? 'bg-[linear-gradient(135deg,var(--cor),var(--cor2))] text-[#05070b]' : 'bg-chip text-slate-300'}`}>{numero}</span>}
        <div className="flex min-w-0 flex-1 items-center gap-2 rounded-lg border border-linha bg-campo px-2.5 focus-within:border-[#9333ea]">
          <IconeOrigem entrada={campo.entrada} />
          <input type="text" value={digitando || eLink ? campo.entrada : nomeDoVideo(campo.entrada)} onFocus={() => setDigitando(true)} onBlur={() => setDigitando(false)}
             aria-label={rotulo} title={campo.entrada || undefined} spellCheck={false}
            onChange={e => mudarEntrada(e.target.value)} placeholder={t(NO_CELULAR ? 'fila.placeholderLink' : 'fila.placeholder')}
            className="min-w-0 flex-1 bg-transparent py-2 text-xs text-forte outline-none" />
        </div>
        {remover && <button type="button" onClick={e => { e.stopPropagation(); remover(); }}
          title={t(campo.entrada ? 'fila.limparCampo' : 'fila.tirarCampo')} aria-label={`${t(campo.entrada ? 'fila.limparCampo' : 'fila.tirarCampo')}: ${rotulo}`}
          className="h-8 w-6 shrink-0 rounded-md text-base font-bold text-slate-400 hover:text-rose-300 focus-visible:outline-2 focus-visible:outline-rose-400">×</button>}
      </div>
      <div className={`flex items-center gap-2 ${numero ? 'pl-[30px]' : ''}`}>
        {!NO_CELULAR && <button type="button" onClick={escolher} disabled={escolhendo} title={t('fila.escolherArquivo')}
          aria-label={`${t('fila.escolherArquivo')}: ${rotulo}`}
          className="flex shrink-0 items-center gap-1.5 rounded-lg border border-purple-500/60 bg-card px-2 py-1 text-xs font-semibold text-cyan-200 hover:bg-purple-950 focus-visible:outline-2 focus-visible:outline-cyan-400 disabled:opacity-50">
          <FolderIcon metallic className="h-4 w-4 shrink-0" />{t('pipeline.arquivo')}
        </button>}
        <p title={resumo.texto} className="flex min-w-0 flex-1 items-center gap-1.5 text-[11px] text-slate-400">
          <ModoIcon modo={resumo.modo} className="h-3.5 w-3.5 shrink-0" /><span className="truncate">{resumo.texto}</span></p>
      </div>
      {campo.erro && <p role="alert" className={`text-xs leading-snug [overflow-wrap:anywhere] text-rose-300 ${numero ? 'pl-[30px]' : ''}`}>{campo.erro}</p>}
    </div>
  );
}
