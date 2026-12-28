import { useEffect, useId, useMemo, useState } from 'react';
import { useI18n } from '../../i18n/useI18n';
import { CORES_LEGENDA, FONTES_LEGENDA, margemLateralPct } from '../../legendas';
import { fraseNoInstante, legendaNoInstante, legendaParada, montarLegenda, palavraForte, palavrasDoTexto, pecasDaLegenda, temposDaFrase, unidades } from '../../legendaForte';
import { medir, useFontePronta } from '../../medidaDoTexto';
import { useTelaPequena } from '../../telaPequena';

/** Letra da legenda em 100%, em pixels do corte (24 de 288 da altura). */
const LETRA = 160;

/** A legenda do estilo Palavra forte, na medida do vídeo: enche a largura da caixa da legenda e tem a altura do bloco. Com
 *  ``instante`` (s, com ``ate`` e a frase com os tempos) ela se mexe como no vídeo; sem ele, aparece inteira e parada. */
export function LegendaForte({ frase, aparencia, instante, ate }) {
  const fonte = FONTES_LEGENDA.find(f => f.id === aparencia?.fonte_legenda) || FONTES_LEGENDA[0];
  const pronta = useFontePronta(fonte);
  const id = useId().replace(/\W/g, '');
  const { text, forte } = frase;
  const escala = (aparencia?.tamanho_legenda || 100) / 100;
  const desenho = useMemo(() => {
    const textos = palavrasDoTexto(text);
    if (!pronta || !textos.length) return null;
    const pecas = pecasDaLegenda(textos, forte);
    const { maiuscula, larguras } = medir(fonte, pecas.map(([texto]) => texto));
    return { pecas, maiuscula, plano: montarLegenda(pecas.map(([, , papel]) => papel), larguras, LETRA * fonte.ajuste * maiuscula, escala) };
  }, [text, forte, fonte, pronta, escala]);
  if (!desenho) return null;
  const { pecas, maiuscula, plano } = desenho;
  const cor = CORES_LEGENDA[aparencia?.cor_legenda] || CORES_LEGENDA.amarelo;
  const largura = 1080 * (1 - 2 * margemLateralPct(aparencia?.tamanho_legenda) / 100);
  const tempos = instante == null ? null : temposDaFrase(frase);
  const estados = pecas.map(([texto, primeira, papel], i) => {
    const grande = papel === 'forte';
    const estado = tempos ? legendaNoInstante(plano, i, grande, Math.max(0, tempos[primeira] - tempos[0]), ate - tempos[0], instante - tempos[0])
      : legendaParada(plano, i);
    return estado && { ...estado, i, texto, grande };
  }).filter(Boolean);
  const desenhar = ({ i, texto, x, y, altura, escala: aumento, alfa }, chave, { tinta, borda = 0, contorno = tinta, forca = 1, filtro }) => <text key={`${i}-${chave}`}
    transform={`translate(${x.toFixed(2)} ${y.toFixed(2)}) scale(${aumento.toFixed(4)})`} y={altura / 2} fontSize={altura / maiuscula}
    fill={tinta} stroke={contorno} strokeWidth={2 * borda * altura} opacity={Math.max(0, Math.min(1, alfa * forca))} filter={filtro}>{texto}</text>;
  // O desfoque do libass, no desvio do SVG.
  const nevoa = (nome, desvio) => <filter id={`${id}${nome}`} x="-40%" y="-80%" width="180%" height="260%"><feGaussianBlur stdDeviation={(desvio * 0.85).toFixed(2)} /></filter>;
  const [pequena, grande] = [false, true].map(tipo => estados.find(e => e.grande === tipo)?.altura ?? 1);
  return <svg data-testid="legenda-forte" aria-hidden="true" viewBox={`${-largura / 2} ${-plano.total / 2} ${largura} ${plano.total}`}
    className="block w-full overflow-visible" style={{ textShadow: 'none' }} fontFamily={`'${fonte.familia}'`} fontWeight={fonte.peso} textAnchor="middle" strokeLinejoin="round" paintOrder="stroke">
    <defs>
      {nevoa('p', pequena * 0.13)}{nevoa('g', grande * 0.13)}{nevoa('b', grande * 0.2)}{nevoa('c', grande * 0.06)}
    </defs>
    {estados.map(e => desenhar(e, 'sombra', { tinta: '#000', borda: 0.07, forca: 0.62, filtro: `url(#${id}${e.grande ? 'g' : 'p'})` }))}
    {aparencia?.brilho_legenda && estados.filter(e => e.grande).flatMap(e => [
      desenhar(e, 'brilho', { tinta: cor, borda: 0.05, forca: 0.75 * e.brilho + 0.12, filtro: `url(#${id}b)` }),
      desenhar(e, 'luz', { tinta: cor, borda: 0.02, forca: 0.8 * e.brilho, filtro: `url(#${id}c)` })])}
    {[false, true].flatMap(tipo => estados.filter(e => e.grande === tipo).map(e => desenhar(e, 'texto',
      { tinta: tipo ? cor : '#fff', contorno: '#101010', borda: 0.028 })))}
  </svg>;
}

/** Na prévia da Revisão: tocando, a legenda acompanha o vídeo quadro a quadro; em pausa, a frase aparece inteira. */
export function LegendaForteNaPrevia({ legendas, aparencia, video, tocando, posicao }) {
  const [agora, setAgora] = useState(null);
  useEffect(() => {
    if (!tocando) return undefined;
    let pedido = requestAnimationFrame(function andar() {
      setAgora(video.current?.currentTime ?? 0);
      pedido = requestAnimationFrame(andar);
    });
    return () => { cancelAnimationFrame(pedido); setAgora(null); };
  }, [tocando, video]);
  const instante = agora ?? posicao;
  const atual = tocando ? fraseNoInstante(legendas, instante) : { frase: legendas.find(g => instante >= g.start && instante < g.end) };
  if (!atual?.frase) return null;
  return <LegendaForte frase={atual.frase} aparencia={aparencia} {...(tocando && { instante, ate: atual.ate })} />;
}

/** Na lista da Revisão: a palavra forte da frase; aberta, as palavras para trocar. ``children``: as outras escolhas da Fala na cena, ao lado. */
export function EscolhaDaPalavra({ legenda, numero, aberta, onAbrir, onEscolher, children }) {
  const { t } = useI18n();
  const toque = useTelaPequena();
  const textos = palavrasDoTexto(legenda.text);
  if (!textos.length) return null;
  const grupos = unidades(textos);
  const [marcada, automatica] = [palavraForte(textos, legenda.forte), palavraForte(textos)];
  const nome = grupo => grupo.map(i => textos[i]).join(' ').replace(/[.,;:!?]+$/, '');
  const pilula = marcado => `rounded-full border px-2.5 py-1 max-md:px-3 max-md:py-1.5 font-semibold transition focus-visible:outline focus-visible:outline-cyan-300 ${marcado
    ? 'border-amber-300 bg-amber-400/20 text-amber-200' : 'border-contorno-roxo/60 bg-realce text-slate-300 hover:border-purple-500'}`;
  const escolhida = marcada !== automatica;
  if (!aberta) return <div className="mt-1.5 flex flex-wrap items-center gap-1.5 text-xs">
    <span className="font-semibold text-cyan-200">{t('revisao.palavraForte')}</span>
    <button type="button" aria-expanded="false" aria-label={t('revisao.palavraForteTrocar', { numero, palavra: nome(grupos[marcada]) })} onClick={onAbrir} className={pilula(true)}>{nome(grupos[marcada])}</button>
    {children ?? <span className="text-slate-400">{t(escolhida ? 'revisao.palavraForteEscolhida' : 'revisao.palavraForteAutomatica')} · {t(toque ? 'revisao.palavraForteToque' : 'revisao.palavraForteClique')}</span>}
  </div>;
  return <><div role="radiogroup" aria-label={t('revisao.palavraForteDe', { numero })} className="mt-1.5 flex flex-wrap items-center gap-1.5 text-xs">
    <span className="w-full font-semibold text-cyan-200">{t('revisao.palavraForte')}
      <span className="font-normal text-slate-400"> · {t(toque ? 'revisao.palavraForteQualToque' : 'revisao.palavraForteQual')}</span></span>
    {grupos.map((grupo, k) => <button key={grupo[0]} type="button" role="radio" aria-checked={k === marcada}
      onClick={() => onEscolher(k === automatica ? undefined : grupo[0])} className={pilula(k === marcada)}>{nome(grupo)}</button>)}
    {escolhida && !children && <button type="button" onClick={() => onEscolher(undefined)} className="text-cyan-300 underline-offset-2 hover:underline">{t('revisao.destaqueVoltarAuto')}</button>}
  </div>{children && <div className="mt-1.5 flex text-xs">{children}</div>}</>;
}
