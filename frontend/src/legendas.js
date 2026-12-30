// Catálogo compartilhado pela personalização e pelo resumo da Revisão. ``corte``: a mesma fonte na medida
// do vídeo, para as prévias (index.css); ``ajuste``: quanto ela encolhe nessa medida.
export const FONTES_LEGENDA = [
  { id: 'bangers', nome: 'Bangers', familia: 'Clip Bangers', peso: 400, corte: 'Corte Bangers', ajuste: 0.56915 },
  { id: 'anton', nome: 'Anton', familia: 'Clip Anton', peso: 400, corte: 'Corte Anton', ajuste: 0.57690 },
  { id: 'oswald', nome: 'Oswald', familia: 'Clip Oswald', peso: 600, corte: 'Corte Oswald', ajuste: 0.58754 },
  { id: 'spacegrotesk', nome: 'Space Grotesk', familia: 'Clip Space Grotesk', peso: 700, corte: 'Corte Space Grotesk', ajuste: 0.69348 },
  { id: 'orbitron', nome: 'Orbitron', familia: 'Clip Orbitron', peso: 600, corte: 'Corte Orbitron', ajuste: 0.79745 },
  { id: 'audiowide', nome: 'Audiowide', familia: 'Clip Audiowide', peso: 400, corte: 'Corte Audiowide', ajuste: 0.78437 },
  { id: 'freckleface', nome: 'Freckle Face', familia: 'Clip Freckle Face', peso: 400, corte: 'Corte Freckle Face', ajuste: 0.81367 },
  { id: 'permanentmarker', nome: 'Permanent Marker', familia: 'Clip Permanent Marker', peso: 400, corte: 'Corte Permanent Marker', ajuste: 0.70089 },
  { id: 'schoolbell', nome: 'Schoolbell', familia: 'Clip Schoolbell', peso: 400, corte: 'Corte Schoolbell', ajuste: 0.73039 },
  { id: 'sora', nome: 'Sora', familia: 'Clip Sora', peso: 700, corte: 'Corte Sora', ajuste: 0.64935 },
  { id: 'eduqldhand', nome: 'Edu QLD Hand', familia: 'Clip Edu QLD Hand', peso: 700, corte: 'Corte Edu QLD Hand', ajuste: 0.43937 },
];

// Cores da legenda e do título (mesmos nomes do backend, core/branding.py).
export const CORES_LEGENDA = { amarelo: '#ffff00', branco: '#ffffff', ciano: '#00ffff', lima: '#b3ff33', rosa: '#ff69b4',
  laranja: '#ff9500', vermelho: '#ff4d4d', azul: '#60a5fa', lilas: '#c4b5fd', dourado: '#ffd166' };

// Onde a legenda fica numa simulação 9:16 (Marca do Canal e prévia da Revisão), em CSS.
export function posicaoLegendaCss(config) {
  if (config?.posicao_legenda === 'manual') return { top: `${config.altura_legenda}%`, transform: 'translateY(-50%)' };
  if (config?.posicao_legenda === 'topo') return { top: '3.4722%' };
  if (config?.posicao_legenda === 'divisao') return { top: '31.6667%', transform: 'translateY(-50%)' };
  return { bottom: '3.4722%' };
}

// Numa cena do Modo Livre, a legenda que começa em ``inicio`` vai para o lugar da cena (core/cenas_fala.py, lugar_da_legenda): a altura
// em %, ou null quando não há cena ou ela não tem lugar próprio.
export function alturaNaCena(cenas, inicio) {
  const cena = cenas?.find(({ legenda, inicio: de, fim }) => legenda != null && inicio >= de - .5 && inicio < fim - .1);
  return cena ? cena.legenda * 100 : null;
}

// Altura arrastada da legenda ou do título, em % da tela: entre 5% e 95%, com uma casa decimal.
export const limitarAltura = valor => Math.round(Math.max(5, Math.min(95, valor)) * 10) / 10;

// Margem de cada lado da legenda, em % da largura do corte; igual a margem_lateral no backend
// (core/subtitles.py): abaixo de 100% a legenda encolhe por inteiro, letra e largura juntas.
export const margemLateralPct = tamanho => (384 - 364 * Math.min(1, (tamanho ?? 100) / 100)) / 2 / 384 * 100;

// Letra do título e da legenda numa prévia 9:16 (com container-type), igual ao vídeo: 24 de 288 da altura
// do quadro em 100%, linhas coladas e, sem forma, divididas por igual.
export const letraNoCorte = tamanho => ({ fontSize: `${(14.8148 * (tamanho || 100) / 100).toFixed(4)}cqw`, lineHeight: 1, textWrap: 'balance' });
// Contorno de ``raio`` em volta da letra, com os cantos redondos do vídeo (o -webkit-text-stroke faz pontas).
export function contornoRedondo(raio, unidade, cor, deslocado = 0) {
  return [1, 0.5].flatMap(parte => Array.from({ length: 16 }, (_, i) => {
    const [x, y] = [Math.cos, Math.sin].map(f => (f(i * Math.PI / 8) * raio * parte + deslocado).toFixed(3));
    return `${x}${unidade} ${y}${unidade} 0 ${cor}`;
  })).join(', ');
}
// Contorno e sombra do texto sem forma no vídeo (Outline 2.5 e Shadow 1): não mudam com o tamanho da letra.
export const CONTORNO_NO_CORTE = { textShadow: `${contornoRedondo(1.5432, 'cqw', '#000')}, ${contornoRedondo(1.5432, 'cqw', '#000', 0.6173)}` };

export function resumoLegenda(config, t) {
  if (config.mostrar_legenda === false) return t('revisao.semLegendaResumo');
  return t('revisao.aparenciaResumo', {
    fonte: FONTES_LEGENDA.find(f => f.id === config.fonte_legenda)?.nome || 'Bangers',
    estilo: t(`marca.estilos.${config.estilo_legenda || 'destaque'}.nome`),
    cor: t(`marca.coresLegenda.${config.cor_legenda || 'amarelo'}`),
    tamanho: config.tamanho_legenda ?? 100,
    posicao: t(`marca.posicoesLegenda.${config.posicao_legenda || 'automatica'}`),
  });
}
