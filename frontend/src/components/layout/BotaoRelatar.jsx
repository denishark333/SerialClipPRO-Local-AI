import { useI18n } from '../../i18n/useI18n';
import { useRelatar } from './useCabecalho';

// Layout clássico: ao lado de "Verificar atualizações", no cabeçalho. No Compacto ele fica na barra
// lateral, logo acima do Apoie o projeto (BarraLateral).
export function BotaoRelatar() {
  const { t } = useI18n();
  const abrir = useRelatar();
  return (
    <button type="button" onClick={abrir} title={t('relatar.dica')}
      className="inline-flex items-center gap-1.5 rounded-full border border-slate-600 px-2.5 py-0.5 text-xs font-semibold text-slate-300 transition-colors hover:border-slate-400 hover:text-white focus-visible:outline focus-visible:outline-cyan-300">
      {t('relatar.botao')}
    </button>
  );
}
