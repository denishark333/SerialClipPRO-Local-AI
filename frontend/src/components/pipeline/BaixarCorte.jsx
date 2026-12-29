import { MEDIA_BASE_URL } from '../../api';
import { useI18n } from '../../i18n/useI18n';
import { useDialog } from '../layout/useDialog';

/** Baixar um corte: no app instalado abre a janela de salvar do Windows; no navegador, baixa o arquivo. */
export function BaixarCorte({ url, className, children }) {
  const { notify } = useDialog();
  const { t } = useI18n();
  return <a href={`${MEDIA_BASE_URL}${url}`} download target="_blank" rel="noreferrer" className={className}
    onClick={async evento => {
      if (!window.pywebview?.api?.salvar_corte) return;
      evento.preventDefault();
      try {
        const resultado = await window.pywebview.api.salvar_corte(url.split('/').pop());
        if (!resultado.cancelado) notify(t('pipeline.videoSalvo', { caminho: resultado.caminho }), t('pipeline.downloadConcluido'));
      } catch (erro) { notify(erro.message, t('pipeline.erroSalvarVideo')); }
    }}>{children}</a>;
}
