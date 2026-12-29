import { useI18n } from '../../i18n/useI18n';
import { nomeDoVideo } from '../../fila';
import { nomeCurto } from '../../galeria';
import { ORIGEM_LIVRE } from '../../livre';
import { NavIcon } from '../icons/Icons';
import { IconeOrigem } from '../fila/IconeOrigem';

/** Um botão por vídeo, com o ícone da origem e quantos cortes ele deu, e o Todos. ``escolhido`` null: todos. */
export function SeparacaoPorVideo({ grupos, escolhido, escolher }) {
  const { t } = useI18n();
  const total = grupos.reduce((soma, { videos }) => soma + videos.length, 0);
  const botao = (origem, conteudo, quantos, dica) => {
    const ativo = escolhido === origem;
    return <button key={origem ?? 'todos'} type="button" aria-pressed={ativo} title={dica} onClick={() => escolher(origem)}
      className={`flex max-w-[16rem] items-center gap-2 rounded-xl border px-3 py-1.5 text-xs font-semibold transition-colors focus-visible:outline-2 focus-visible:outline-cyan-400 ${ativo
        ? 'border-cyan-400/70 bg-cyan-950/40 text-cyan-200' : 'border-linha bg-card text-slate-300 hover:border-slate-400 hover:text-forte'}`}>
      {conteudo}
      <span className="shrink-0 rounded-full bg-chip px-1.5 py-0.5 font-mono text-[11px] text-forte">{quantos}</span>
    </button>;
  };
  return (
    <div role="group" aria-label={t('pipeline.porVideo.rotulo')} className="flex max-h-32 flex-wrap items-center gap-2 overflow-y-auto">
      {botao(null, t('pipeline.porVideo.todos'), total)}
      {grupos.map(({ origem, videos }) => {
        if (origem === ORIGEM_LIVRE) return botao(origem, <><NavIcon nome="livre" className="h-4 w-4 shrink-0" />{t('compacto.itens.livre')}</>, videos.length, t('livre.daGaleria'));
        return botao(origem, origem
          ? <><IconeOrigem entrada={origem} /><span className="min-w-0 truncate">{nomeCurto(origem)}</span></>
          : t('pipeline.porVideo.semOrigem'), videos.length, origem ? nomeDoVideo(origem) : t('pipeline.porVideo.semOrigemDica'));
      })}
    </div>
  );
}
