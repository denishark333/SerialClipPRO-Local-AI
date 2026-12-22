/** O progresso do vídeo que está rodando: a mesma barra na lista e no Monitoramento. */
export function BarraProgresso({ nome, progresso = 0 }) {
  return (
    <div className="h-1.5 overflow-hidden rounded-full bg-chip" role="progressbar" aria-label={nome}
      aria-valuemin={0} aria-valuemax={100} aria-valuenow={progresso || 0}>
      <div className="h-full rounded-full bg-gradient-to-r from-[#9333ea] via-[#b3ff33] to-[#00ffff] transition-all duration-500"
        style={{ width: `${progresso || 0}%` }} />
    </div>
  );
}
