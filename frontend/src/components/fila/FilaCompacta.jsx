import { useI18n } from '../../i18n/useI18n';
import { estaPendente, filaAtual, filaTerminou, nomeDoVideo } from '../../fila';
import { BarraProgresso } from './BarraProgresso';
import { IconeOrigem } from './IconeOrigem';

const LINHAS = 3;
const COR_BARRA = { concluido: 'bg-lima', falhou: 'bg-rose-500', cancelado: 'bg-amber-400' };
const COR_TEXTO = { processando: 'text-cyan-200', concluido: 'text-lima', falhou: 'text-rose-300', cancelado: 'text-amber-300' };

/** Os que mais interessam: o que roda, os próximos e, se sobrar lugar, os últimos que terminaram. */
function escolher(atual) {
  const pendentes = atual.filter(({ item }) => estaPendente(item))
    .sort((a, b) => (b.item.estado === 'processando') - (a.item.estado === 'processando')).slice(0, LINHAS);
  const prontos = atual.filter(({ item }) => !estaPendente(item));
  const visiveis = [...pendentes, ...prontos.slice(Math.max(0, prontos.length - (LINHAS - pendentes.length)))];
  return atual.filter(linha => visiveis.includes(linha));
}

/** A fila dentro do Monitoramento, à vista sem descer a página: uma linha por vídeo, com o ícone, o número
 *  da lista, a barra e o estado (o link aparece ao passar o mouse). ``abrir`` leva à lista completa.
 *  Quando todos terminam, a primeira linha vira o resumo, e o botão leva aos cortes. */
export function FilaCompacta({ fila, progresso = 0, abrir, rotuloAbrir, verCortes }) {
  const { t } = useI18n();
  const atual = filaAtual(fila);
  const linhas = escolher(atual);
  const escondidos = atual.length - linhas.length;
  const esperando = atual.filter(({ item }) => item.estado === 'aguardando').length;
  const terminou = filaTerminou(fila);
  const totalCortes = atual.reduce((soma, { item }) => soma + item.cortes.length, 0);
  const problemas = atual.filter(({ item }) => item.estado === 'falhou').length;
  const resumo = () => t('fila.resumo.frase', {
    videos: t(atual.length === 1 ? 'fila.resumo.umVideo' : 'fila.resumo.videos', { total: atual.length }),
    cortes: t(totalCortes === 1 ? 'fila.umCorte' : 'fila.cortes', { total: totalCortes }),
    problemas: problemas ? t('fila.resumo.problemas', { total: problemas }) : t('fila.resumo.semProblemas'),
  });
  const mostrarCortes = terminou && totalCortes > 0 && verCortes;
  const texto = terminou ? t('fila.resumo.titulo') : fila.esperando ? t(`fila.esperas.${fila.esperando}`)
    : fila.rodando ? t('fila.posicao', { posicao: fila.posicao, total: fila.total })
      : t('fila.parada', { total: esperando });
  const rotulo = ({ estado, cortes }) => estado === 'concluido'
    ? t(cortes.length === 1 ? 'fila.umCorte' : 'fila.cortes', { total: cortes.length }) : t(`fila.estados.${estado}`);
  return (
    <div data-testid="andamento-fila" className="mb-3 flex flex-col gap-2 rounded-xl border border-cyan-400/40 bg-cyan-950/30 px-3 py-2 text-xs">
      <div className="flex items-center justify-between gap-2">
        <span className="font-bold text-cyan-200">{texto}</span>
        <button type="button" onClick={mostrarCortes ? () => verCortes() : abrir}
          className="shrink-0 rounded-md font-semibold text-cyan-300 underline-offset-2 hover:underline focus-visible:outline-2 focus-visible:outline-cyan-400">
          {mostrarCortes ? t('fila.resumo.verCortes') : escondidos > 0 ? t('fila.maisNaLista', { total: escondidos }) : rotuloAbrir}</button>
      </div>
      {terminou && <p className="text-slate-300">{resumo()}</p>}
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
