import { BIBLIOTECA_TEMPO, CAMERA, CLIMA, IMAGENS, TEXTO, TRANSICAO } from '../../../efeitosCorte';
import { NavIcon } from '../../icons/Icons';
import { useTextosEfeitos } from './useTextosEfeitos';

const BIBLIOTECA = [['tempo', BIBLIOTECA_TEMPO], ['impacto', CAMERA], ['transicao', TRANSICAO], ['clima', CLIMA], ['imagem', IMAGENS], ['texto', TEXTO]];
const EM_BREVE = ['som'];

/** A biblioteca de efeitos, por grupo: um clique põe o efeito no ponto da agulha. */
export function BibliotecaEfeitos({ onEscolher }) {
  const { t, nome } = useTextosEfeitos(0);
  return <aside aria-labelledby="titulo-biblioteca" className="flex flex-col gap-2.5 rounded-xl border border-contorno-roxo/60 bg-biblioteca p-3">
    <h4 id="titulo-biblioteca" className="text-sm font-bold text-purple-100">{t('revisao.efeitos.biblioteca')}</h4>
    {BIBLIOTECA.map(([grupo, tipos]) => <div key={grupo} className="flex flex-col gap-1.5">
      <p className="text-[10px] font-bold uppercase tracking-wide text-slate-500">{t(`revisao.efeitos.grupos.${grupo}`)}</p>
      <div className="grid grid-cols-2 gap-1.5">
        {tipos.map(tipo => <button key={tipo} type="button" onClick={() => onEscolher(tipo)} aria-describedby={`dica-efeito-${tipo}`}
          title={`${nome(tipo)}: ${t(`revisao.efeitos.tipos.${tipo}.dica`)}`}
          className="flex min-w-0 items-center gap-2 rounded-lg border border-contorno-roxo/70 bg-painel p-1.5 text-left max-md:min-h-12 transition hover:border-cyan-400 hover:bg-cyan-950/30 focus-visible:outline-2 focus-visible:outline-cyan-400">
          <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-md border border-slate-500/40 bg-gradient-to-b from-slate-700/40 to-slate-950/60 shadow-[inset_0_1px_0_rgba(255,255,255,.12)]">
            <NavIcon nome={tipo} className="h-4 w-4" /></span>
          <span className="text-[11px] font-bold leading-tight text-forte">{nome(tipo)}</span>
          <span id={`dica-efeito-${tipo}`} className="sr-only">{t(`revisao.efeitos.tipos.${tipo}.dica`)}</span>
        </button>)}
      </div>
    </div>)}
    <div className="flex flex-col gap-1.5">
      <p className="text-[10px] font-bold uppercase tracking-wide text-slate-500">{t('revisao.efeitos.grupos.emBreve')}</p>
      <div className="flex flex-wrap gap-1.5">
        {EM_BREVE.map(tipo => <span key={tipo} className="flex items-center gap-1.5 rounded-full border border-dashed border-slate-700 px-2 py-1 text-[11px] text-slate-500">
          <NavIcon nome={tipo} className="h-3.5 w-3.5 shrink-0 opacity-60" />{nome(tipo)}</span>)}
      </div>
    </div>
  </aside>;
}
