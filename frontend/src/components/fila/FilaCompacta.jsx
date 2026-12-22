import { useI18n } from '../../i18n/useI18n';
import { nomeDoVideo } from '../../fila';
import { BarraProgresso } from './BarraProgresso';
import { IconeOrigem } from './IconeOrigem';

const LINHAS = 3;
const COR_BARRA = { concluido: 'bg-lima', falhou: 'bg-rose-500', cancelado: 'bg-amber-400' };
const COR_TEXTO = { processando: 'text-cyan-200', concluido: 'text-lima', falhou: 'text-rose-300', cancelado: 'text-amber-300' };

/** Os que mais interessam: o que roda, os próximos e, se sobrar lugar, os últimos que terminaram. */
function escolher(itens) {
  const pendentes = itens.filter(({ estado }) => ['processando', 'aguardando'].includes(estado))
    .sort((a, b) => (b.estado === 'processando') - (a.estado === 'processando')).slice(0, LINHAS);
  const prontos = itens.filter(({ estado }) => !['processando', 'aguardando'].includes(estado));
  const visiveis = [...pendentes, ...prontos.slice(Math.max(0, prontos.length - (LINHAS - pendentes.length)))];
  return itens.map((item, i) => ({ item, numero: i + 1 })).filter(({ item }) => visiveis.includes(item));
}

/** A fila dentro do Monitoramento, à vista sem descer a página: uma linha por vídeo, com o ícone, o número
 *  da lista, a barra e o estado (o link aparece ao passar o mouse). ``abrir`` leva à lista completa. */
export function FilaCompacta({ fila, progresso = 0, abrir, rotuloAbrir }) {
  const { t } = useI18n();
  const linhas = escolher(fila.itens);
  const escondidos = fila.itens.length - linhas.length;
  const esperando = fila.itens.filter(item => item.estado === 'aguardando').length;
  const texto = fila.esperando ? t(`fila.esperas.${fila.esperando}`)
    : fila.rodando ? t('fila.posicao', { posicao: fila.posicao, total: fila.total })
      : t('fila.parada', { total: esperando });
  const rotulo = ({ estado, cortes }) => estado === 'concluido'
    ? t(cortes.length === 1 ? 'fila.umCorte' : 'fila.cortes', { total: cortes.length }) : t(`fila.estados.${estado}`);
  return (
    <div data-testid="andamento-fila" className="mb-3 flex flex-col gap-2 rounded-xl border border-cyan-400/40 bg-cyan-950/30 px-3 py-2 text-xs">
      <div className="flex items-center justify-between gap-2">
        <span className="font-bold text-cyan-200">{texto}</span>
        <button type="button" onClick={abrir}
          className="shrink-0 rounded-md font-semibold text-cyan-300 underline-offset-2 hover:underline focus-visible:outline-2 focus-visible:outline-cyan-400">
          {escondidos > 0 ? t('fila.maisNaLista', { total: escondidos }) : rotuloAbrir}</button>
      </div>
      {linhas.length > 0 && <ol className="flex flex-col gap-2">
        {linhas.map(({ item, numero }) => {
          const nome = nomeDoVideo(item.entrada);
          return <li key={item.id} title={nome} className="flex items-center gap-2">
            <IconeOrigem entrada={item.entrada} />
            <span className="w-4 shrink-0 text-center font-mono font-bold text-slate-300">{numero}</span>
            <span className="sr-only">{nome}</span>
            <div className="min-w-0 flex-1">
              {item.estado === 'processando' ? <BarraProgresso nome={nome} progresso={progresso} />
                : <div aria-hidden="true" className="h-1.5 overflow-hidden rounded-full bg-chip">
                  {COR_BARRA[item.estado] && <div className={`h-full rounded-full ${COR_BARRA[item.estado]}`} />}</div>}
            </div>
            <span className={`w-[5.5rem] shrink-0 text-right text-[11px] font-semibold ${COR_TEXTO[item.estado] ?? 'text-slate-400'}`}>{rotulo(item)}</span>
          </li>;
        })}
      </ol>}
    </div>
  );
}
