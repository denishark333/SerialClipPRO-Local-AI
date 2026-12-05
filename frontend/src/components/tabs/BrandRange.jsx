import { useId } from 'react';

// Controle nativo por baixo do trilho: mantém teclado, toque e arraste do range.
export function BrandRange({ label, min, max, step = 1, value, disabled = false, onChange, onCommit, showValue = true, action }) {
  const id = useId();
  const progresso = Math.max(0, Math.min(100, (value - min) / (max - min) * 100));
  const intervalos = (max - min) % (4 * step) === 0 ? 4 : 5;
  const ticks = Array.from({ length: intervalos + 1 }, (_, i) => Math.round(min + (max - min) * i / intervalos));
  return <div className="brand-range" style={{ '--range-progress': `${progresso}%` }}>
    <div className="brand-range__header">
      <label htmlFor={id}>{label}</label>
      {showValue && <span className="brand-range__value" aria-hidden="true">{value}<span>%</span></span>}
      {action}
    </div>
    <div className="brand-range__track">
      <div className="brand-range__fill" />
      <input id={id} aria-label={label} aria-valuetext={`${value}%`} type="range" min={min} max={max} step={step}
        value={value} disabled={disabled} onChange={event => onChange(Number(event.target.value))}
        onPointerUp={event => onCommit?.(Number(event.currentTarget.value))}
        onKeyUp={event => {
          if (['ArrowLeft', 'ArrowRight', 'ArrowUp', 'ArrowDown', 'Home', 'End', 'PageUp', 'PageDown'].includes(event.key)) {
            onCommit?.(Number(event.currentTarget.value));
          }
        }} />
    </div>
    <div className="brand-range__ticks" aria-hidden="true">{ticks.map(tick => <span key={tick}>{tick}</span>)}</div>
  </div>;
}
