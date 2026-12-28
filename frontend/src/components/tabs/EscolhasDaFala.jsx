import { useI18n } from '../../i18n/useI18n';
import { fraseDaLegenda } from '../../falaNaCena';
import { palavraForte, palavrasDoTexto } from '../../legendaForte';
import { useTelaPequena } from '../../telaPequena';
import { NavIcon } from '../icons/Icons';
import { EscolhaDaPalavra } from './LegendaForte';

const ESCOLHIDO = 'border-amber-300 bg-amber-400/20 text-amber-200';
const FOCO = 'transition focus-visible:outline focus-visible:outline-cyan-300 disabled:cursor-not-allowed disabled:opacity-40';

/** Na lista da Revisão, no estilo Fala na cena: a palavra forte, o lugar e o zoom de uma legenda. Sem escolha da pessoa, mostra o que o
 *  app decidiu (``plano``); o que não dá para fazer naquela frase fica apagado. ``ativa``: a legenda do instante, que traz a explicação. */
export function EscolhasDaFala({ plano, legendas, legenda, numero, ativa, aberta, onAbrir, onEscolher }) {
  const { t } = useI18n();
  const toque = useTelaPequena();
  const frase = fraseDaLegenda(plano, legendas, legenda);
  const { sem_atras: semAtras, sem_zoom: semZoom, do_app: doApp } = frase ?? {};
  const textos = palavrasDoTexto(legenda.text);
  const lugar = semAtras ? 'frente' : legenda.lugar ?? doApp?.lugar;
  const zoom = !semZoom && Boolean(legenda.zoom ?? doApp?.zoom);
  // A mesma escolha do app não fica guardada: se ele decidir de novo, a frase acompanha.
  const escolher = (qual, valor) => onEscolher({ [qual]: valor === doApp?.[qual] ? undefined : valor });
  const minha = legenda.lugar != null || legenda.zoom != null || (textos.length > 0 && palavraForte(textos, legenda.forte) !== palavraForte(textos));
  // Sem ninguém no vídeo, os dois motivos são a mesma frase.
  const motivos = [...new Set([semAtras && t(`revisao.semAtras.${semAtras}`), semZoom && t(`revisao.semZoom.${semZoom}`)])].filter(Boolean);
  return <>
    <EscolhaDaPalavra legenda={legenda} numero={numero} aberta={aberta} onAbrir={onAbrir} onEscolher={forte => onEscolher({ forte })}>
      <span className="ml-2 flex items-center gap-1.5 max-md:ml-0 max-md:w-full">
        <span className="font-semibold text-cyan-200">{t('revisao.lugar')}</span>
        <span role="radiogroup" aria-label={t('revisao.lugarDe', { numero })} className="flex rounded-full border border-contorno-roxo/60 bg-realce">
          {['atras', 'frente'].map(id => <button key={id} type="button" role="radio" aria-checked={lugar === id} disabled={id === 'atras' && Boolean(semAtras)}
            title={id === 'atras' && semAtras ? t(`revisao.semAtras.${semAtras}`) : undefined} onClick={() => escolher('lugar', id)}
            className={`-m-px rounded-full border px-2.5 py-1 font-semibold max-md:px-3 max-md:py-1.5 ${FOCO} ${lugar === id ? ESCOLHIDO : 'border-transparent text-slate-400 enabled:hover:text-slate-200'}`}>
            {t(`revisao.lugares.${id}`)}</button>)}
        </span>
        <button type="button" aria-pressed={zoom} aria-label={t('revisao.zoomDe', { numero })} disabled={Boolean(semZoom)}
          title={t(semZoom ? `revisao.semZoom.${semZoom}` : 'revisao.zoomDica')} onClick={() => escolher('zoom', !zoom)}
          className={`ml-2 flex items-center gap-1.5 rounded-full border px-2.5 py-1 font-semibold max-md:px-3 max-md:py-1.5 ${FOCO} ${zoom ? ESCOLHIDO
            : 'border-contorno-roxo/60 bg-realce text-slate-300 enabled:hover:border-purple-500'}`}>
          <NavIcon nome="zoom" metallic={false} className="h-3.5 w-3.5 shrink-0" />{t('revisao.zoom')}</button>
      </span>
    </EscolhaDaPalavra>
    {ativa && <p className="mt-1.5 text-xs text-slate-400">
      {minha ? <>{t('revisao.escolhidoPorVoce')} · <button type="button" onClick={() => onEscolher({ forte: undefined, lugar: undefined, zoom: undefined })}
        className="text-cyan-300 underline-offset-2 hover:underline">{t('revisao.destaqueVoltarAuto')}</button></>
        : `${t('revisao.escolhidoPeloApp')} · ${t(toque ? 'revisao.palavraForteToque' : 'revisao.palavraForteClique')}`}
      {motivos.length > 0 && <span className="block">{motivos.join('. ')}.</span>}
    </p>}
  </>;
}
