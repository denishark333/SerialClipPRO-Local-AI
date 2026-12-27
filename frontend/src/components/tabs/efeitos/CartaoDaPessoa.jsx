import { useI18n } from '../../../i18n/useI18n';
import { useTelaPequena } from '../../../telaPequena';

const link = 'self-start font-bold text-cyan-200 underline underline-offset-2 hover:text-cyan-100 focus-visible:outline-2 focus-visible:outline-cyan-400';

/** Como está o recorte da pessoa no trecho do texto que passa por trás dela (usePessoa): andando, pronto, sem ninguém ou com falha. */
export function CartaoDaPessoa({ efeito, pessoa, onChange }) {
  const { t } = useI18n();
  const pequena = useTelaPequena();
  const texto = (chave, variaveis) => t(`revisao.efeitos.animado.pessoa.${chave}`, variaveis);
  const { progresso = 0, pronto = false, pessoa: achou = null, falhou = false, tentarDeNovo } = pessoa ?? {};
  const andando = !falhou && !pronto;
  const pct = Math.min(99, Math.round(progresso * 100));
  const estado = falhou ? 'falhou' : andando ? 'recortando' : achou ? 'pronta' : 'ninguem';
  return <div data-testid="recorte-da-pessoa" data-estado={estado}
    className={`flex flex-col gap-1.5 rounded-lg border px-2.5 py-2 ${estado === 'pronta' ? 'border-lime-400/50 bg-lime-950/20' : 'border-amber-300/60 bg-amber-950/20'}`}>
    <span className={`font-bold ${estado === 'pronta' ? 'text-lime-100' : 'text-amber-100'}`}>{texto(estado, { pct })}</span>
    {andando && <span role="progressbar" aria-label={texto('barra')} aria-valuemin={0} aria-valuemax={100} aria-valuenow={pct} className="h-1.5 overflow-hidden rounded-full bg-black/50">
      <span className="block h-full rounded-full bg-gradient-to-r from-[#9333ea] to-[#00ffff] transition-[width] duration-500" style={{ width: `${pct}%` }} /></span>}
    <span>{texto(estado === 'pronta' && pequena ? 'prontaDicaToque' : `${estado}Dica`)}</span>
    {falhou && <button type="button" onClick={tentarDeNovo} className={link}>{texto('deNovo')}</button>}
    {estado === 'pronta' && efeito.x != null && <button type="button" onClick={() => onChange({ x: undefined, y: undefined })} className={link}>{texto('automatico')}</button>}
  </div>;
}
