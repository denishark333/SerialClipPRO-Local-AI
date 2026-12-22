import { useEffect, useState } from 'react';
import { ALTURA_FAIXA, inclinacaoDaFaixa, linhasDaFaixa, pontosDaFaixa } from '../../faixaRasgada';
import { CONTORNO_NO_CORTE, contornoRedondo, CORES_LEGENDA } from '../../legendas';
import { ENTRELINHA_TITULO, ESTILOS_TITULO, FOLGA_TITULO, LARGURA_TITULO, palavraDestacada, textoEscuro } from '../../tituloEstilos';

/** A fonte da prévia já carregou? Antes disso, medir o texto daria a largura de outra letra. */
function useFonteCarregada(fonte) {
  const [carregada, setCarregada] = useState(null);
  useEffect(() => {
    let vivo = true;
    document.fonts?.load(`${fonte.peso} 20px '${fonte.corte}'`).then(() => vivo && setCarregada(fonte.corte), () => {});
    return () => { vivo = false; };
  }, [fonte]);
  return carregada === fonte.corte;
}

/** Faixa rasgada: um papel por linha, com o rasgo e a inclinação que saem no vídeo. ``digitadas``: quantas
 *  letras já apareceram (o papel entra inteiro); null mostra todas. */
function FaixaRasgada({ texto, fonte, letra, cor, maximo, digitadas }) {
  const linhas = linhasDaFaixa(texto, fonte, maximo);
  return linhas.map((linha, i) => {
    const papel = linha.largura + 2 * FOLGA_TITULO.faixa;
    const antes = linhas.slice(0, i).reduce((soma, { texto: anterior }) => soma + anterior.length + 1, 0);
    const visiveis = digitadas === null ? linha.texto.length : Math.max(0, digitadas - antes);
    return <span key={i} data-linha="true" style={{ display: 'block', filter: 'drop-shadow(0.08em 0.08em 0 rgba(0,0,0,0.5))' }}>
      <span style={{ ...letra, position: 'relative', display: 'block', width: 'max-content', left: '50%', whiteSpace: 'pre',
        textTransform: 'none', color: textoEscuro(cor) ? '#000000' : '#ffffff', transform: `translateX(-50%) rotate(${inclinacaoDaFaixa(i)}deg)` }}>
        <svg aria-hidden="true" viewBox={`0 0 ${papel} ${ALTURA_FAIXA}`} style={{ position: 'absolute', overflow: 'visible', maxWidth: 'none',
          left: `-${FOLGA_TITULO.faixa}em`, top: `${(ENTRELINHA_TITULO.faixa - ALTURA_FAIXA) / 2}em`, width: `${papel}em`, height: `${ALTURA_FAIXA}em` }}>
          <polygon points={pontosDaFaixa(texto, i, papel).map(ponto => ponto.join()).join(' ')} fill={cor} />
        </svg>
        <span style={{ position: 'relative' }}>{linha.texto.slice(0, visiveis)}
          {visiveis < linha.texto.length && <span style={{ visibility: 'hidden' }}>{linha.texto.slice(visiveis)}</span>}</span>
      </span>
    </span>;
  });
}

/** O título desenhado no estilo da Marca do Canal (simples, adesivo, caixa, faixa rasgada, tarja), para
 *  as prévias e as miniaturas. Quem chama posiciona e define o tamanho da letra; aqui ficam a fonte, as
 *  cores e a forma, com as medidas do render (core/titulo.py): 1em é o tamanho da letra no vídeo.
 *  ``digitadas``: letras já mostradas na entrada digitando da faixa. ``margemTela``: a margem lateral (em cqw) que a tarja ocupa para ir de lado a lado; 0 na miniatura. */
export function ConteudoTitulo({ aparencia, texto, fonte, destaque = null, margemTela = 0, digitadas = null }) {
  const fonteCarregada = useFonteCarregada(fonte);
  const estilo = ESTILOS_TITULO.includes(aparencia?.estilo_titulo) ? aparencia.estilo_titulo : 'simples';
  const id = aparencia?.cor_titulo in CORES_LEGENDA ? aparencia.cor_titulo : 'branco';
  const cor = CORES_LEGENDA[id];
  const letra = { fontFamily: `'${fonte.corte}', sans-serif`, fontWeight: fonte.peso,
    ...(aparencia?.maiusculas_titulo ? { textTransform: 'uppercase' } : {}) };
  // Com forma, o vídeo enche cada linha até a largura máxima (sem dividir por igual).
  const bloco = { display: 'block', width: 'fit-content', margin: '0 auto', textWrap: 'wrap', lineHeight: ENTRELINHA_TITULO[estilo],
    ...(margemTela ? { maxWidth: `calc(${LARGURA_TITULO}cqw - ${2 * FOLGA_TITULO[estilo]}em)` } : {}) };
  if (estilo === 'adesivo') {
    return <span data-estilo="adesivo" style={{ ...letra, ...bloco, color: id === 'branco' ? '#111111' : cor,
      // Por baixo o contorno branco grosso; a letra colorida tem ainda um escuro fino, que a separa do branco.
      // Na miniatura, de letra muito pequena, um traço simples fica mais regular.
      ...(margemTela ? { textShadow: [...(id === 'branco' ? [] : [contornoRedondo(0.07, 'em', '#1a1a1a')]), contornoRedondo(0.24, 'em', '#ffffff')].join(', ') }
        : { WebkitTextStroke: '2.4px #ffffff', paintOrder: 'stroke fill' }),
      filter: 'drop-shadow(0.14em 0.14em 0 rgba(0,0,0,0.56))' }}>{texto}</span>;
  }
  if (estilo === 'faixa' && fonteCarregada) {
    const limpo = texto.trim().replace(/\s+/g, ' ');
    const maximo = margemTela ? LARGURA_TITULO / (14.8148 * (aparencia.tamanho_titulo || 100) / 100) - 2 * FOLGA_TITULO.faixa : Infinity;
    return <span data-estilo="faixa" style={{ display: 'block', lineHeight: ENTRELINHA_TITULO.faixa }}>
      <FaixaRasgada texto={aparencia.maiusculas_titulo ? limpo.toUpperCase() : limpo} fonte={fonte} letra={letra} cor={cor}
        maximo={maximo} digitadas={digitadas} /></span>;
  }
  // A faixa cai aqui só enquanto a fonte carrega.
  if (estilo === 'caixa' || estilo === 'faixa') {
    // Uma forma por linha (box-decoration-break), como no render. A margem negativa tira a folga dos
    // lados da conta da quebra, já descontada na largura do bloco: sozinha, o navegador só a contaria em parte.
    const lado = `${FOLGA_TITULO[estilo]}em`;
    const forma = <span style={{ ...letra, background: cor, color: textoEscuro(cor) ? '#000000' : '#ffffff',
      padding: `${estilo === 'caixa' ? 0.14 : 0.17}em ${lado}`, margin: `0 -${lado}`, borderRadius: estilo === 'caixa' ? '0.32em' : '0.06em',
      boxDecorationBreak: 'clone', WebkitBoxDecorationBreak: 'clone' }}>{texto}</span>;
    return estilo === 'faixa'
      ? <span data-estilo="faixa" style={{ ...bloco, transform: 'rotate(-2deg)', filter: 'drop-shadow(0.08em 0.08em 0 rgba(0,0,0,0.5))' }}>{forma}</span>
      : <span data-estilo="caixa" style={bloco}>{forma}</span>;
  }
  if (estilo === 'tarja') {
    const palavras = texto.split(/\s+/).filter(Boolean);
    const marcada = palavraDestacada(palavras, destaque);
    const corDestaque = id === 'branco' ? CORES_LEGENDA.amarelo : cor;
    return <span data-estilo="tarja" style={{ ...letra, display: 'block', background: 'rgba(0,0,0,0.94)', color: '#ffffff',
      margin: `0 calc(-1 * ${margemTela}cqw)`, padding: `${(1.55 - ENTRELINHA_TITULO.tarja) / 2}em ${margemTela ? 0 : FOLGA_TITULO.tarja}em` }}>
      <span style={bloco}>{palavras.map((palavra, i) => <span key={i}>{i > 0 && ' '}
        {i === marcada ? <span data-destaque="true" style={{ color: corDestaque }}>{palavra}</span> : palavra}</span>)}</span>
    </span>;
  }
  // ``cor_titulo_rgb``: a cor imposta por um template do corte vertical, sobre fundo liso e sem contorno.
  if (aparencia?.cor_titulo_rgb) return <span data-estilo="simples" style={{ ...letra, color: aparencia.cor_titulo_rgb }}>{texto}</span>;
  const contorno = margemTela ? CONTORNO_NO_CORTE : { WebkitTextStroke: '0.65px #000', paintOrder: 'stroke fill', textShadow: '1px 2px 0 #000' };
  return <span data-estilo="simples" style={{ ...letra, color: cor, ...contorno }}>{texto}</span>;
}
