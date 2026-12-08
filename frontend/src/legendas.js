// Catálogo compartilhado pela personalização e pelo resumo da Revisão.
export const FONTES_LEGENDA = [
  { id: 'bangers', nome: 'Bangers', familia: 'Clip Bangers', peso: 400 },
  { id: 'anton', nome: 'Anton', familia: 'Clip Anton', peso: 400 },
  { id: 'oswald', nome: 'Oswald', familia: 'Clip Oswald', peso: 600 },
  { id: 'spacegrotesk', nome: 'Space Grotesk', familia: 'Clip Space Grotesk', peso: 700 },
  { id: 'orbitron', nome: 'Orbitron', familia: 'Clip Orbitron', peso: 600 },
  { id: 'audiowide', nome: 'Audiowide', familia: 'Clip Audiowide', peso: 400 },
  { id: 'freckleface', nome: 'Freckle Face', familia: 'Clip Freckle Face', peso: 400 },
  { id: 'permanentmarker', nome: 'Permanent Marker', familia: 'Clip Permanent Marker', peso: 400 },
  { id: 'schoolbell', nome: 'Schoolbell', familia: 'Clip Schoolbell', peso: 400 },
];

// Margem de cada lado da legenda, em % da largura do corte; igual a margem_lateral no backend
// (core/subtitles.py): abaixo de 100% a legenda encolhe por inteiro, letra e largura juntas.
export const margemLateralPct = tamanho => (384 - 364 * Math.min(1, (tamanho ?? 100) / 100)) / 2 / 384 * 100;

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
