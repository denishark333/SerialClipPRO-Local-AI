import { useId } from 'react';
import { FONTE_PINCEL, SOMBRA, corDe, fonteDe, frasesNaTela, palavrasNoInstante } from '../../falaNaCena';
import { medir, useFontePronta } from '../../medidaDoTexto';
import { useInstante } from './useFalaNaCena';
const familia = fonte => ({ fontFamily: `'${fonte.familia}'`, fontWeight: fonte.peso });

/** Palavras em pixels do corte: cada uma com o meio (``x``, ``y``), a ``altura`` das maiúsculas, o ``corpo`` da letra e o movimento
 *  (``dy``, ``alfa`` e ``rastro``), como o ASS do vídeo as desenha. */
function Palavras({ palavras, cor }) {
  const id = useId().replace(/\W/g, '');
  const desfoque = (nome, x, y) => <filter key={nome} id={`${id}${nome}`} x="-30%" y="-120%" width="160%" height="340%"><feGaussianBlur stdDeviation={`${x.toFixed(2)} ${y.toFixed(2)}`} /></filter>;
  const texto = (p, chave, resto) => <text key={`${p.chave}${chave}`} {...familia(fonteDe(p.fonte))} fontSize={p.corpo} y={p.altura / 2}
    transform={`translate(${p.x.toFixed(2)} ${(p.y + p.dy).toFixed(2)})${p.giro ? ` rotate(${-p.giro})` : ''}`} {...resto}>{p.texto}</text>;
  return <g textAnchor="middle">
    <defs>
      {SOMBRA.map(([tamanho], k) => desfoque(`s${k}`, tamanho, tamanho))}
      {/* O rastro da entrada e da saída, na vertical: do mesmo tamanho das cópias espalhadas do vídeo. */}
      {palavras.filter(p => p.rastro >= 3).map(p => desfoque(`r${p.chave}`, p.rastro * 0.19, p.rastro * 0.5))}
    </defs>
    {palavras.flatMap(p => SOMBRA.map(([, forca], k) => texto(p, `s${k}`, { fill: '#000', opacity: p.alfa * forca, filter: `url(#${id}s${k})` })))}
    {palavras.map(p => texto(p, 't', { fill: cor, opacity: p.alfa, ...(p.rastro >= 3 && { filter: `url(#${id}r${p.chave})` }) }))}
  </g>;
}

const TELA = { viewBox: '0 0 1080 1920', className: 'pointer-events-none absolute inset-0 h-full w-full', style: { textShadow: 'none' }, 'aria-hidden': true };

/** Uma camada da fala na prévia da Revisão: 'atras' (vai entre a imagem e o recorte da pessoa) ou 'frente'. */
export function CamadaDaFala({ frases, camada, aparencia, video, tocando, posicao }) {
  useFontePronta(FONTE_PINCEL);
  useFontePronta(fonteDe(aparencia?.fonte_legenda));
  const agora = useInstante(video, tocando);
  const palavras = palavrasNoInstante(frasesNaTela(frases, agora ?? posicao, agora !== null), agora).filter(p => p.atras === (camada === 'atras'));
  if (!palavras.length) return null;
  return <svg data-testid={`fala-${camada}`} {...TELA}><Palavras palavras={palavras} cor={corDe(aparencia)} /></svg>;
}

const SILHUETA = 'M66 17c-10 0-15.5 7-15.5 16 0 7.5 3.5 13.5 8 16.5v5C43 57 34 64 32 76h68c-2-12-11-19-26.5-21.5v-5c4.5-3 8-9 8-16.5 0-9-5.5-16-15.5-16Z';

/** A miniatura do estilo: a cabeça passa na frente da palavra grande, e as pequenas ficam embaixo, na frente. */
export function MiniaturaDaFala({ aparencia, pequenas, grande }) {
  const cor = corDe(aparencia);
  const fonte = fonteDe(aparencia?.fonte_legenda);
  const pronta = useFontePronta(fonte);
  const { maiuscula, larguras: [largura] } = medir(fonte, [grande.toUpperCase()]);
  const altura = Math.min(29, 118 / largura);
  return <svg data-testid="miniatura-da-fala" viewBox="0 0 132 76" className="block h-[76px] w-[132px] max-w-full overflow-hidden" style={{ textShadow: 'none', WebkitTextStroke: 0 }} textAnchor="middle">
    <text x="66" y={5 + (29 + altura) / 2} {...familia(fonte)} fontSize={altura / maiuscula} fill={cor} opacity={pronta ? 1 : 0}>{grande.toUpperCase()}</text>
    <path d={SILHUETA} fill="#4b5a75" />
    <text x="66" y="71" {...familia(FONTE_PINCEL)} fontSize="15" fill={cor} transform="rotate(-3 66 66)" style={{ textShadow: '0 1px 3px #000' }}>{pequenas}</text>
  </svg>;
}

/** O exemplo de cada fonte neste estilo: as pequenas são sempre de pincel. */
export function ExemploDaFala({ fonte, cor, pequenas, grande }) {
  // Como no vídeo, a distância é entre as letras (a altura das maiúsculas): a altura da linha muda muito de uma fonte para outra.
  const soAsLetras = 'whitespace-nowrap [text-box:trim-both_cap_alphabetic]';
  return <span className="flex flex-col items-center gap-[0.4em] leading-none" style={{ textShadow: 'none', WebkitTextStroke: 0, color: cor }}>
    <span className={soAsLetras} style={{ ...familia(FONTE_PINCEL), fontSize: '0.8em' }}>{pequenas}</span>
    <span className={`uppercase ${soAsLetras}`} style={{ ...familia(fonte), fontSize: '1.7em' }}>{grande}</span>
  </span>;
}

const palavra = (chave, texto, fonte, y, altura, maiuscula, giro = 0) => ({ chave, texto, fonte: fonte.id, x: 540, y, altura, giro, corpo: altura / maiuscula, dy: 0, alfa: 1, rastro: 0 });

/** O bloco da frente do exemplo: enche a largura do corte e tem a altura do bloco. */
export function BlocoDeExemplo({ exemplo }) {
  const { prontas, fonte, cor, antes, grandes, maiuscula, pincel, bloco } = exemplo;
  return <svg data-testid="fala-de-exemplo" aria-hidden="true" viewBox={`0 ${-bloco.total / 2} 1080 ${bloco.total}`} className="block w-full overflow-visible" style={{ textShadow: 'none', opacity: prontas ? 1 : 0 }}>
    <Palavras cor={cor} palavras={[palavra('p', antes, FONTE_PINCEL, bloco.yPequena, bloco.pequena, pincel.maiuscula, bloco.giro),
      palavra('g', grandes[0], fonte, bloco.yGrande, bloco.grande, maiuscula)]} />
  </svg>;
}

/** Na simulação: alguém na webcam, com a palavra passando atrás da cabeça quando ``comPalavra``. */
export function PessoaDeExemplo({ exemplo, comPalavra }) {
  const { prontas, fonte, cor, grandes, maiuscula, deTras } = exemplo;
  return <svg data-testid="pessoa-de-exemplo" {...TELA}>
    {comPalavra && prontas && <Palavras cor={cor} palavras={[palavra('a', grandes[1], fonte, 60 + deTras / 2, deTras, maiuscula)]} />}
    <path d={SILHUETA} fill="#5a6b8a" transform="translate(45 20) scale(7.5 7.74)" />
  </svg>;
}

/** Onde o bloco da frente está na tela, em % da altura: para pegar e arrastar. */
export function PegadorDaFala({ frase, arrastar }) {
  const [cima, baixo] = [Math.min(...frase.pecas.map(p => p.y - p.altura / 2)), Math.max(...frase.pecas.map(p => p.y + p.altura / 2))];
  return <div {...arrastar} data-testid="pegador-da-fala" className={`absolute inset-x-[3.7%] ${arrastar.className}`}
    style={{ top: `${cima / 19.2}%`, height: `${(baixo - cima) / 19.2}%` }} />;
}
