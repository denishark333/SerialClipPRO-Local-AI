import { corDaNota } from '../../notaCorte';

// Círculo com a nota de 0 a 10, na cor da faixa; nada quando o corte não tem nota da IA.
export function CirculoNota({ nota, t }) {
  if (!nota) return null;
  const rotulo = t('pipeline.notaTitulo', { nota: nota.valor });
  return <span title={rotulo} aria-label={rotulo}
    className={`shrink-0 grid h-9 w-9 place-items-center rounded-full border-2 text-sm font-black ${corDaNota(nota.valor)}`}>{nota.valor}</span>;
}
