import { CORES_LEGENDA } from '../../legendas';
import { ESTILOS_TITULO, palavraDestacada, textoEscuro } from '../../tituloEstilos';

/** O título desenhado no estilo da Marca do Canal (simples, adesivo, caixa, faixa rasgada, tarja), para
 *  as prévias e as miniaturas. Quem chama posiciona e define o tamanho da letra; aqui ficam a fonte, as
 *  cores e a forma. ``margemTela``: a margem lateral (em cqw) que a tarja ocupa para ir de lado a lado. */
export function ConteudoTitulo({ aparencia, texto, fonte, destaque = null, margemTela = 0 }) {
  const estilo = ESTILOS_TITULO.includes(aparencia?.estilo_titulo) ? aparencia.estilo_titulo : 'simples';
  const id = aparencia?.cor_titulo in CORES_LEGENDA ? aparencia.cor_titulo : 'branco';
  const cor = CORES_LEGENDA[id];
  const letra = { fontFamily: `'${fonte.familia}', sans-serif`, fontWeight: fonte.peso,
    ...(aparencia?.maiusculas_titulo ? { textTransform: 'uppercase' } : {}) };
  if (estilo === 'adesivo') {
    return <span data-estilo="adesivo" style={{ ...letra, color: id === 'branco' ? '#111111' : cor,
      WebkitTextStroke: '0.2em #ffffff', paintOrder: 'stroke fill', filter: 'drop-shadow(0 0.09em 0 rgba(0,0,0,0.45))' }}>{texto}</span>;
  }
  if (estilo === 'caixa' || estilo === 'faixa') {
    // Uma forma por linha (box-decoration-break), como no render.
    const forma = <span style={{ ...letra, background: cor, color: textoEscuro(cor) ? '#000000' : '#ffffff',
      padding: '0.14em 0.55em', borderRadius: estilo === 'caixa' ? '0.32em' : '0.06em',
      boxDecorationBreak: 'clone', WebkitBoxDecorationBreak: 'clone', lineHeight: 1.62,
      ...(estilo === 'faixa' ? { boxShadow: '0 0.08em 0 rgba(0,0,0,0.35)' } : {}) }}>{texto}</span>;
    return estilo === 'faixa'
      ? <span data-estilo="faixa" style={{ display: 'inline-block', transform: 'rotate(-2deg)' }}>{forma}</span>
      : <span data-estilo="caixa">{forma}</span>;
  }
  if (estilo === 'tarja') {
    const palavras = texto.split(/\s+/).filter(Boolean);
    const marcada = palavraDestacada(palavras, destaque);
    const corDestaque = id === 'branco' ? CORES_LEGENDA.amarelo : cor;
    return <span data-estilo="tarja" style={{ ...letra, display: 'block', background: 'rgba(0,0,0,0.94)', color: '#ffffff',
      margin: `0 calc(-1 * ${margemTela}cqw)`, padding: '0.28em 0.4em', lineHeight: 1.18 }}>
      {palavras.map((palavra, i) => <span key={i}>{i > 0 && ' '}
        {i === marcada ? <span data-destaque="true" style={{ color: corDestaque }}>{palavra}</span> : palavra}</span>)}
    </span>;
  }
  // ``cor_titulo_rgb``: a cor imposta por um template do corte vertical, sobre fundo liso e sem contorno.
  if (aparencia?.cor_titulo_rgb) return <span data-estilo="simples" style={{ ...letra, color: aparencia.cor_titulo_rgb }}>{texto}</span>;
  return <span data-estilo="simples" style={{ ...letra, color: cor, WebkitTextStroke: '0.65px #000', paintOrder: 'stroke fill',
    textShadow: '1px 2px 0 #000' }}>{texto}</span>;
}
