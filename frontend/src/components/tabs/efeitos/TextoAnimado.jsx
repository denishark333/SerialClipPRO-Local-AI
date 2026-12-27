import { useEffect, useMemo, useState } from 'react';
import { useI18n } from '../../../i18n/useI18n';
import { CORES_LEGENDA, FONTES_LEGENDA } from '../../../legendas';
import { ALTURA_ANIMADO, CONTORNO_ANIMADO, LIMITE_ANIMADO, MOVIMENTOS, POR_LETRA, TAMANHOS_ANIMADO, animadoEmDescanso, animadoNoInstante, montarAnimado, pecasDoAnimado, porTras } from '../../../textoAnimado';
import { Opcoes } from '../../studio/VideoInteiro';

const fonteDe = id => FONTES_LEGENDA.find(fonte => fonte.id === id) ?? FONTES_LEGENDA[0];
const RGB = hex => [1, 3, 5].map(i => parseInt(hex.slice(i, i + 2), 16));
/** A cor mais escura quanto mais longe a letra está, como no vídeo. */
const escurecer = (hex, luz) => (luz >= 1 ? hex : `rgb(${RGB(hex).map(valor => Math.round(valor * luz)).join(' ')})`);
let quadro = null;

/** Larguras das peças em vezes a altura das maiúsculas, e essa altura em vezes o tamanho da letra. */
function medir(fonte, pecas) {
  quadro ??= document.createElement('canvas').getContext?.('2d') ?? false;
  // Sem o canvas (nos testes), uma letra média: só a posição fica aproximada.
  if (!quadro) return { maiuscula: 0.72, larguras: pecas.map(peca => peca.length * 0.55) };
  quadro.font = `${fonte.peso} 1000px '${fonte.familia}'`;
  const maiuscula = quadro.measureText('H').actualBoundingBoxAscent / 1000;
  return { maiuscula, larguras: pecas.map(peca => quadro.measureText(peca).width / 1000 / maiuscula) };
}

/** O Texto animado na tela vertical, no instante ``agora``, em pixels do corte: vai dentro do svg dos desenhos. ``parado``: com o
 *  vídeo em pausa e a agulha no começo do bloco a frase aparece inteira, para quem está escrevendo ver o que escreve. ``camada``: 'atras'
 *  (o que passa por trás da pessoa) ou 'frente'. */
export function TextoAnimado({ efeito, agora, parado, camada = 'frente' }) {
  const fonte = fonteDe(efeito.fonte);
  const [pronta, setPronta] = useState('');
  // A medida só vale com a fonte carregada.
  useEffect(() => {
    let vivo = true;
    Promise.resolve(document.fonts?.load(`${fonte.peso} 100px '${fonte.familia}'`)).catch(() => {}).then(() => { if (vivo) setPronta(fonte.id); });
    return () => { vivo = false; };
  }, [fonte]);
  const { texto, texto_frente, movimento, tamanho, x, y, inicio, fim } = efeito;
  const desenho = useMemo(() => {
    const { pecas, letras, frente } = pecasDoAnimado({ movimento, texto, texto_frente });
    if (!letras.length || pronta !== fonte.id) return null;
    const { maiuscula, larguras } = medir(fonte, pecas);
    // Letras soltas ficam encostadas: o contorno de todas vai embaixo do miolo de todas.
    const solta = i => POR_LETRA.includes(movimento) || (frente.length > 0 && i >= letras.length);
    return { pecas, solta, maiuscula, plano: montarAnimado({ movimento, tamanho, x, y }, larguras, letras, fim - inicio, frente) };
  }, [texto, texto_frente, movimento, tamanho, x, y, inicio, fim, fonte, pronta]);
  if (!desenho) return null;
  const { pecas, solta, maiuscula, plano } = desenho;
  const t = agora - inicio;
  const estados = (parado && t < 0.1 ? animadoEmDescanso(plano) : animadoNoInstante(plano, t)).filter(e => e.atras === (camada === 'atras'));
  if (!estados.length) return null;
  const ultima = pecas.length - 1;
  const desenhar = ({ i, x: meioX, y: meio, altura, escala, giro, alfa, janela, volta, luz, vazado, copia }, parte) => {
    const borda = altura * CONTORNO_ANIMADO * Math.min(1.3, escala) / escala;
    const cor = escurecer(plano.fortes.has(i) ? CORES_LEGENDA[efeito.cor] : '#ffffff', luz);
    const virada = volta ? `scale(${Math.cos(volta * Math.PI / 180).toFixed(4)} 1) ` : '';
    const chave = `${i}-${copia}-${parte}`;
    const peca = <text key={chave} transform={`translate(${meioX.toFixed(2)} ${meio.toFixed(2)}) ${virada}rotate(${(-giro).toFixed(2)}) scale(${escala.toFixed(4)})`}
      y={altura / 2} fontSize={altura / maiuscula} opacity={alfa}
      {...(vazado ? { fill: 'none', stroke: '#fff', strokeWidth: borda * 0.45 }
        : { fill: parte === 'contorno' ? '#000' : cor, strokeWidth: parte === 'miolo' ? 0 : 2 * borda })}>{pecas[i]}</text>;
    if (!janela) return peca;
    // Um svg dentro do outro corta o que passa da janela.
    const [cima, baixo] = janela;
    return <svg key={chave} x="0" y={cima} width="1080" height={baixo - cima} viewBox={`0 ${cima} 1080 ${baixo - cima}`}>{peca}</svg>;
  };
  const embaixo = estados.filter(e => solta(e.i) || e.vazado || e.i !== ultima);
  const emCima = estados.filter(e => solta(e.i) || (!e.vazado && e.i === ultima));
  return <g data-testid={camada === 'atras' ? 'previa-animado-atras' : 'previa-animado'} fontFamily={`'${fonte.familia}'`} fontWeight={fonte.peso} textAnchor="middle" stroke="#000" strokeLinejoin="round" paintOrder="stroke">
    {embaixo.map(e => desenhar(e, solta(e.i) ? 'contorno' : 'inteira'))}
    {emCima.map(e => desenhar(e, solta(e.i) ? 'miolo' : 'inteira'))}
  </g>;
}

const COR = '#ffd633';
const FUNDO = '#7c6a26';
const barra = (x, y, largura, altura, cor = COR, giro = 0) => <rect x={x} y={y} width={largura} height={altura} rx="1.2" fill={cor}
  transform={giro ? `rotate(${giro} ${x + largura / 2} ${y + altura / 2})` : undefined} />;
const PESSOA = <g fill="#9aa3b8"><circle cx="30" cy="14" r="6.2" /><path d="M17 34c0-7.5 5.5-11.5 13-11.5S43 26.5 43 34z" /></g>;
/** O desenho de cada movimento: as palavras são barras. */
const DESENHO = {
  volta: <><path d="M4 10C16 2 44 2 53 12" fill="none" stroke={FUNDO} strokeWidth="2" strokeDasharray="3 2.5" />{PESSOA}
    <path d="M53 12c4 8-4 13-10 14.5" fill="none" stroke={COR} strokeWidth="2" /><path d="m46.5 22.5-5 4.5 6 1.5z" fill={COR} />{barra(17, 27, 23, 5)}</>,
  anel: <><path d="M6 19c0-5 11-8.5 24-8.5S54 14 54 19" fill="none" stroke={FUNDO} strokeWidth="3.5" strokeDasharray="4 1.5" />{PESSOA}
    <path d="M6 19c0 5 11 8.5 24 8.5S54 24 54 19" fill="none" stroke={COR} strokeWidth="4.5" strokeDasharray="5 1.5" /></>,
  espia: <>{barra(6, 9, 20, 5, '#fff', -8)}{barra(34, 13, 20, 5, COR, 8)}{PESSOA}{barra(14, 28, 32, 5)}</>,
  paredao: <>{barra(-4, 4, 40, 5, FUNDO)}{barra(39, 4, 30, 5, FUNDO)}{barra(-12, 12, 38, 6)}{barra(30, 12, 40, 6)}{barra(4, 21, 60, 5, FUNDO)}{PESSOA}</>,
  leque: <>{barra(9, 2, 42, 5, FUNDO)}{barra(6, 10, 48, 7)}{barra(9, 20, 42, 5, FUNDO)}{PESSOA}</>,
  quique: <>{barra(7, 17, 13, 8, '#fff')}{barra(23, 11, 14, 10)}{barra(40, 17, 13, 8, '#fff')}
    <path d="M23 27c4 4 10 4 14 0" fill="none" stroke={FUNDO} strokeWidth="1.8" /></>,
  subindo: <>{barra(8, 13, 18, 8, '#fff')}<path d="M30 25v-6h22v6z" fill={COR} /><path d="M5 26h50" stroke={FUNDO} strokeWidth="1.8" /><path d="m41 9 4.5 5h-9z" fill={COR} /></>,
  montada: <>{barra(12, 4, 36, 6, '#fff')}{barra(12, 12, 36, 9)}{barra(12, 23, 16, 7, '#fff')}{barra(30, 23, 18, 7)}</>,
};

const campo = 'w-full rounded-xl border border-linha-fraca bg-trilho/80 px-3 py-2 text-sm font-semibold text-forte focus:border-cyan-400 focus:outline-none';
const rotulo = 'text-[11px] text-slate-400';

/** O texto e o movimento, na coluna das opções do efeito. */
export function CamposDoAnimado({ efeito, onChange }) {
  const { t } = useI18n();
  const espia = efeito.movimento === 'espia';
  const linha = (chave, nome, exemplo) => <label className="flex flex-col gap-1">
    <span className={rotulo}>{nome}</span>
    <input type="text" value={efeito[chave] ?? ''} maxLength={LIMITE_ANIMADO} placeholder={t(`revisao.efeitos.animado.${exemplo}`)}
      onChange={e => onChange({ [chave]: e.target.value.replace(/[\r\n<>{}\\]/g, '') })} className={`${campo} uppercase placeholder:normal-case`} />
  </label>;
  // Por trás da pessoa o app acha o lugar sozinho; na frente, só a altura conta. Trocando de um tipo para o outro, o lugar recomeça.
  const escolher = movimento => onChange({ movimento, ...(porTras(movimento) === porTras(efeito.movimento) ? {}
    : { x: undefined, y: porTras(movimento) ? undefined : ALTURA_ANIMADO }) });
  return <>
    {linha('texto', t(espia ? 'revisao.efeitos.animado.espiaAtras' : 'revisao.efeitos.textoTitulo'), espia ? 'exemploAtras' : 'exemplo')}
    {espia && linha('texto_frente', t('revisao.efeitos.animado.espiaFrente'), 'exemploFrente')}
    <div className="flex flex-col gap-1">
      <span className={rotulo}>{t('revisao.efeitos.animado.movimento')}</span>
      <div role="radiogroup" aria-label={t('revisao.efeitos.animado.movimento')} className="grid grid-cols-4 gap-1">
        {MOVIMENTOS.map(id => <button key={id} type="button" role="radio" aria-checked={efeito.movimento === id} onClick={() => escolher(id)}
          title={t(`revisao.efeitos.animado.movimentos.${id}.dica`)}
          className={`flex flex-col items-center gap-0.5 rounded-lg border p-0.5 pb-1 transition focus-visible:outline-2 focus-visible:outline-cyan-400 ${efeito.movimento === id
            ? 'border-cyan-300 bg-cyan-950/60 text-cyan-100' : 'border-contorno-roxo/60 bg-painel text-slate-300 hover:border-cyan-400'}`}>
          <svg viewBox="0 0 60 34" aria-hidden="true" className="w-full overflow-hidden rounded bg-[#0b0714]">{DESENHO[id]}</svg>
          <span className="text-[10px] font-bold leading-tight">{t(`revisao.efeitos.animado.movimentos.${id}.nome`)}</span>
        </button>)}
      </div>
    </div>
  </>;
}

/** Fonte, tamanho e cor, na coluna ao lado (no celular, logo embaixo). */
export function AjustesDoAnimado({ efeito, onChange }) {
  const { t } = useI18n();
  const fonte = fonteDe(efeito.fonte);
  return <div className="flex flex-col gap-3 text-xs">
    <label className="flex flex-col gap-1">
      <span className={rotulo}>{t('revisao.efeitos.animado.fonte')}</span>
      <select value={fonte.id} onChange={e => onChange({ fonte: e.target.value })} className={`${campo} tracking-wide`}
        style={{ fontFamily: `'${fonte.familia}', sans-serif`, fontWeight: fonte.peso }}>
        {FONTES_LEGENDA.map(f => <option key={f.id} value={f.id} style={{ fontFamily: `'${f.familia}', sans-serif`, fontWeight: f.peso }}>{f.nome}</option>)}
      </select>
    </label>
    <div className="flex flex-col gap-1">
      <span className={rotulo}>{t('revisao.efeitos.tamanho')}</span>
      <Opcoes rotulo={t('revisao.efeitos.tamanho')} opcoes={TAMANHOS_ANIMADO.map(tamanho => [tamanho, t(`revisao.efeitos.tamanhos.${tamanho}`)])}
        valor={efeito.tamanho} onEscolher={tamanho => onChange({ tamanho })} />
    </div>
    <div className="flex flex-col gap-1">
      <span className={rotulo}>{t('revisao.efeitos.animado.cor')}</span>
      <div role="radiogroup" aria-label={t('revisao.efeitos.animado.cor')} className="flex justify-between gap-0.5 max-md:flex-wrap">
        {Object.entries(CORES_LEGENDA).map(([id, hex]) => <button key={id} type="button" role="radio" aria-checked={efeito.cor === id}
          aria-label={t(`marca.coresLegenda.${id}`)} title={t(`marca.coresLegenda.${id}`)} onClick={() => onChange({ cor: id })} style={{ background: hex }}
          className={`h-[18px] w-[18px] shrink-0 rounded-full border-2 transition focus-visible:outline-2 focus-visible:outline-cyan-400 max-md:h-7 max-md:w-7 ${efeito.cor === id
            ? 'border-cyan-300 ring-2 ring-cyan-400/60' : 'border-black/50 hover:border-white'}`} />)}
      </div>
    </div>
  </div>;
}
