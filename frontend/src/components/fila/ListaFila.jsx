import { useI18n } from '../../i18n/useI18n';
import { useDialog } from '../layout/useDialog';
import { estaPendente, filaAtual, nomeDoVideo } from '../../fila';
import { ModoIcon } from '../icons/Icons';
import { BarraProgresso } from './BarraProgresso';
import { IconeOrigem } from './IconeOrigem';

const CORES_ESTADO = {
  aguardando: 'border-contorno bg-chip text-slate-200',
  processando: 'border-cyan-400/60 bg-cyan-950/40 text-cyan-200',
  concluido: 'border-lima/40 bg-lima/10 text-lima',
  falhou: 'border-rose-500/50 bg-rose-950/40 text-rose-300',
  cancelado: 'border-amber-500/40 bg-amber-950/30 text-amber-300',
};
const botao = 'rounded-lg border px-2 py-1.5 text-xs font-semibold focus-visible:outline-2 focus-visible:outline-cyan-400 disabled:opacity-30';
const neutro = `${botao} border-linha bg-card text-slate-200 hover:border-purple-500/60 hover:text-forte`;

const hora = segundos => new Date(segundos * 1000).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });

/** Duas listas lado a lado: a fila atual, na ordem em que roda, e os vídeos já processados, com os cortes que
 *  saíram ou o motivo do que falhou. Cada vídeo da fila mantém o número (o do Monitoramento) quando outro termina. */
export function ListaFila({ estado, statusInfo, resumoDoItem, ajustando, fazer, ajustar, verCortes }) {
  const { t } = useI18n();
  const { ask } = useDialog();
  const { itens } = estado;
  const total = situacao => itens.filter(item => item.estado === situacao).length;
  const contar = pares => pares.filter(([situacao]) => total(situacao)).map(([situacao, chave]) => t(`fila.contagem.${chave}`, { total: total(situacao) })).join(' · ');
  const naFila = filaAtual(estado).filter(({ item }) => estaPendente(item));
  // Os que deram problema pedem atenção: vêm primeiro. Depois, do mais recente para o mais antigo.
  const processados = itens.filter(item => !estaPendente(item))
    .sort((a, b) => (b.estado === 'falhou') - (a.estado === 'falhou') || (b.fim ?? 0) - (a.fim ?? 0));
  const esperando = itens.map((item, i) => item.estado === 'aguardando' ? i : -1).filter(i => i >= 0);
  // Subir e descer entre os que esperam: os que já terminaram não contam.
  const vizinho = (item, passo) => esperando[esperando.indexOf(itens.indexOf(item)) + passo];
  const cortes = n => t(n === 1 ? 'fila.umCorte' : 'fila.cortes', { total: n });

  // Rodar de novo um vídeo que já deu cortes gera os mesmos outra vez: melhor saber antes.
  async function repetir(item) {
    if (item.cortes.length && !await ask(t('fila.repetirPergunta', { cortes: cortes(item.cortes.length) }), t('fila.rodarDeNovo'))) return;
    fazer(`/itens/${item.id}/repetir`);
  }

  const linha = (item, numero) => {
    const espera = item.estado === 'aguardando';
    const roda = item.estado === 'processando';
    const nome = nomeDoVideo(item.entrada);
    const minutos = item.fim > item.inicio && !espera && !roda ? Math.max(1, Math.round((item.fim - item.inicio) / 60)) : 0;
    const { modo, texto } = resumoDoItem(item);
    const aviso = item.repetir_em ? t('fila.novaTentativa', { hora: hora(item.repetir_em) })
      : espera && item.interrompido ? t('fila.interrompido') : '';
    return <li key={item.id} data-testid="item-fila"
      className={`flex flex-wrap items-center gap-x-3 gap-y-2 rounded-xl border p-3 ${ajustando === item.id ? 'border-purple-400 bg-realce'
        : roda ? 'border-cyan-400/50 bg-realce' : 'border-linha bg-card'}`}>
      {numero && <span className="w-5 shrink-0 text-center font-mono text-xs text-slate-500">{numero}</span>}
      <IconeOrigem entrada={item.entrada} className="h-5 w-5 shrink-0" />
      <div className="min-w-0 flex-1 basis-52">
        <p title={item.entrada} className="truncate text-sm font-semibold text-slate-100">{nome}</p>
        <p className="flex items-center gap-1.5 text-xs text-slate-400"><ModoIcon modo={modo} className="h-3.5 w-3.5 shrink-0" />{texto}</p>
        {['falhou', 'cancelado'].includes(item.estado) && item.mensagem && <p className="mt-1 text-xs leading-snug [overflow-wrap:anywhere] text-rose-300">{item.mensagem}</p>}
        {aviso && <p className="mt-1 text-xs leading-snug text-amber-300">{aviso}</p>}
        {roda && <div className="mt-2"><BarraProgresso nome={nome} progresso={statusInfo.progresso_pct} /></div>}
      </div>
      <div className="ml-auto flex flex-wrap items-center justify-end gap-x-3 gap-y-2">
        <span className={`shrink-0 rounded-full border px-2.5 py-0.5 text-[11px] font-bold ${CORES_ESTADO[item.estado]}`}>{t(`fila.estados.${item.estado}`)}</span>
        {(item.cortes.length > 0 || item.estado === 'concluido') && <button type="button" onClick={() => verCortes(item)} title={t('fila.verGaleria')}
          className="shrink-0 rounded-md text-xs font-semibold text-cyan-300 underline-offset-2 hover:underline focus-visible:outline-2 focus-visible:outline-cyan-400">
          {cortes(item.cortes.length)}{minutos > 0 && ` · ${t('fila.minutos', { minutos })}`}</button>}
        {!roda && <div role="group" aria-label={t('fila.acoes', { nome })} className="flex shrink-0 items-center gap-1.5">
          {espera && <>
            <button type="button" disabled={vizinho(item, -1) === undefined} onClick={() => fazer(`/itens/${item.id}/mover`, { posicao: vizinho(item, -1) })}
              title={t('fila.subir')} aria-label={t('fila.subir')} className={neutro}>↑</button>
            <button type="button" disabled={vizinho(item, 1) === undefined} onClick={() => fazer(`/itens/${item.id}/mover`, { posicao: vizinho(item, 1) })}
              title={t('fila.descer')} aria-label={t('fila.descer')} className={neutro}>↓</button>
          </>}
          {(espera || item.estado === 'falhou') && <button type="button" onClick={() => ajustar(item)} title={t('fila.ajustarDica')} className={neutro}>{t('fila.ajustar')}</button>}
          {!espera && <button type="button" onClick={() => repetir(item)} className={neutro}>{t('fila.rodarDeNovo')}</button>}
          <button type="button" onClick={() => fazer(`/itens/${item.id}`, undefined, 'DELETE')} title={t('fila.removerDica')}
            className={`${botao} border-rose-400/50 bg-rose-950/60 text-rose-200 hover:bg-rose-900`}>{t('fila.remover')}</button>
        </div>}
      </div>
    </li>;
  };
  const lista = (id, titulo, contagem, linhas, vazia, acao = null) => (
    <section aria-labelledby={id} className="flex min-w-0 flex-col gap-3 rounded-2xl border border-linha-fraca bg-barra p-4 shadow-xl sm:p-5">
      <div className="flex min-h-8 flex-wrap items-center gap-x-3 gap-y-2">
        <h2 id={id} className="text-sm font-bold uppercase tracking-wider text-slate-200">{titulo}</h2>
        <p className="text-xs text-slate-400">{contagem}</p>
        {acao}
      </div>
      {linhas.length ? <ol className="flex flex-col gap-2">{linhas}</ol>
        : <p className="rounded-xl border border-dashed border-linha-fraca bg-card/50 px-4 py-10 text-center text-sm text-slate-400">{vazia}</p>}
    </section>
  );

  return (
    <div id="lista-fila" data-card="lista-fila" className="max-md:order-2 scroll-mt-4 grid min-w-0 items-start gap-3 md:col-span-full lg:grid-cols-2">
      {lista('titulo-na-fila', t('fila.lista'), contar([['aguardando', 'esperando']]), naFila.map(({ item, numero }) => linha(item, numero)), t('fila.vazia'))}
      {lista('titulo-processados', t('fila.processados'), contar([['concluido', 'concluidos'], ['falhou', 'falhas']]), processados.map(item => linha(item)), t('fila.processadosVazio'),
        total('concluido') > 0 && <button type="button" onClick={() => fazer('/limpar')} title={t('fila.limparDica')} className={`${neutro} ml-auto`}>{t('fila.limpar')}</button>)}
    </div>
  );
}
