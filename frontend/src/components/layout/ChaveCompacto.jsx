import { useI18n } from '../../i18n/useI18n';

// Liga e desliga o modo Compacto. Aparece nos dois layouts, no mesmo lugar (ao lado do sino).
export function ChaveCompacto({ compacto, setCompacto }) {
  const { t } = useI18n();
  return (
    <button type="button" role="switch" aria-checked={compacto} onClick={() => setCompacto(valor => !valor)}
      title={t('compacto.dicaChave')}
      className="flex items-center gap-2 rounded-xl px-2 py-1.5 text-xs font-semibold text-slate-300 transition hover:text-white focus-visible:outline-2 focus-visible:outline-cyan-400">
      <span aria-hidden="true" className={`relative h-4 w-[30px] rounded-full transition-colors ${compacto ? 'bg-[#9333ea]' : 'bg-slate-700'}`}>
        <span className={`absolute top-0.5 h-3 w-3 rounded-full bg-white transition-[left] ${compacto ? 'left-4' : 'left-0.5'}`} />
      </span>
      {t('compacto.chave')}
    </button>
  );
}
