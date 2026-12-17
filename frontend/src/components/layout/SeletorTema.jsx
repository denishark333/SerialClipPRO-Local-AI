import { useI18n } from '../../i18n/useI18n';
import { TEMAS, useTema } from '../../tema';

const DESENHOS = {
  claro: <><circle cx="12" cy="12" r="4" /><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4" /></>,
  escuro: <path d="M20.5 14.2A8.5 8.5 0 0 1 9.8 3.5a8.5 8.5 0 1 0 10.7 10.7Z" />,
  sistema: <><rect x="3" y="4" width="18" height="12" rx="2" /><path d="M8 20h8M12 16v4" /></>,
};

// Ao lado do idioma, na barra superior: Claro, Escuro e Sistema.
export function SeletorTema() {
  const { t } = useI18n();
  const [tema, setTema] = useTema();
  return (
    <div role="group" aria-label={t('cabecalho.tema')}
      className="flex items-center gap-1 rounded-xl border border-linha-fraca bg-barra p-1">
      {TEMAS.map(id => (
        <button key={id} type="button" aria-pressed={tema === id} aria-label={t(`cabecalho.temas.${id}`)}
          title={t(`cabecalho.temas.${id}`)} onClick={() => setTema(id)}
          className={`rounded-lg px-1.5 py-1 transition focus-visible:outline-2 focus-visible:outline-cyan-400 ${tema === id ? 'bg-gradient-to-r from-[#9333ea]/60 to-[#00ffff]/30 text-forte' : 'text-slate-400 hover:text-slate-200'}`}>
          <svg viewBox="0 0 24 24" className="h-4 w-4" fill="none" stroke="currentColor" strokeWidth="1.8"
            strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">{DESENHOS[id]}</svg>
        </button>
      ))}
    </div>
  );
}
