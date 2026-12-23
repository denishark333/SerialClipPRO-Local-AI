import { useEffect, useLayoutEffect, useRef, useState } from 'react';
import { useTextosEfeitos } from './useTextosEfeitos';

const APROXIMACOES = [1, 2, 4, 8];
/** Segundos entre os números da régua. */
const PASSOS = [1, 2, 5, 10, 15, 30, 60, 120, 300];
/** Quantos números cabem na régua sem aproximar. */
const NUMEROS = 7;
const BOTAO = 'flex h-10 w-10 items-center justify-center rounded-lg border border-linha-forte text-lg font-bold text-slate-200 focus-visible:outline-2 focus-visible:outline-cyan-400 disabled:opacity-35';

/**
 * A linha do tempo no celular: a régua leva a agulha, e os botões aproximam para acertar um efeito curto. Aproximada,
 * ela rola de lado com o dedo e acompanha a agulha. Fora da régua, o dedo continua rolando a página.
 * ``trilho``: a área que vale do começo ao fim do corte (a mesma medida dos blocos).
 */
export function MolduraNoCelular({ trilho, agora, inicio, fim, temEfeitos, onIrPara, onSegurar, onSoltar, tempoNoTrilho, children }) {
  const { t, numero } = useTextosEfeitos(inicio);
  const rolo = useRef(null);
  const [aproximacao, setAproximacao] = useState(1);
  // Com o dedo na linha do tempo, ela não rola sozinha: o ponto fugiria de baixo do dedo.
  const comDedo = useRef(false);
  const toque = useRef(null);
  const duracao = fim - inicio;
  const nivel = APROXIMACOES.indexOf(aproximacao);
  const passo = PASSOS.find(segundos => duracao / segundos <= NUMEROS * aproximacao) ?? PASSOS.at(-1);
  const numeros = Array.from({ length: Math.floor(duracao / passo + 0.001) + 1 }, (_, i) => i * passo);

  const deixarAgulha = (parte, soSeSumiu) => {
    const janela = rolo.current?.getBoundingClientRect(), area = trilho.current?.getBoundingClientRect();
    if (!janela?.width || !area?.width) return;
    const x = area.left + (agora - inicio) / duracao * area.width - janela.left;
    if (soSeSumiu && x > 16 && x < janela.width - 16) return;
    rolo.current.scrollLeft += x - janela.width * parte;
  };
  useLayoutEffect(() => { deixarAgulha(0.5, false); }, [aproximacao]);  // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { if (aproximacao > 1 && !comDedo.current) deixarAgulha(0.25, true); }, [agora]);  // eslint-disable-line react-hooks/exhaustive-deps

  const irPara = evento => {
    const tempo = tempoNoTrilho(evento);
    if (tempo !== null) onIrPara(tempo);
  };
  const levar = evento => { onSegurar(); irPara(evento); };
  // Sem aproximar não há o que rolar de lado: arrastar nas faixas também leva a agulha.
  const arrastarNasFaixas = evento => {
    const comeco = toque.current;
    if (aproximacao > 1 || comeco === null || evento.buttons !== 1) return;
    if (Math.abs(evento.clientX - comeco) < 8 && comeco !== Infinity) return;
    toque.current = Infinity;
    levar(evento);
  };

  return <div data-testid="linha-efeitos" className="isolate flex flex-col gap-1.5"
    onPointerDownCapture={() => { comDedo.current = true; }}
    onPointerUpCapture={() => { comDedo.current = false; onSoltar(); }} onPointerCancelCapture={() => { comDedo.current = false; toque.current = null; onSoltar(); }}>
    <div className="flex items-center gap-2">
      <p className="mr-auto text-[11px] leading-snug text-slate-400">{t(temEfeitos ? 'revisao.efeitos.dicaBlocoToque' : 'revisao.efeitos.dicaReguaToque')}</p>
      <button type="button" className={BOTAO} disabled={nivel === 0} aria-label={t('revisao.efeitos.afastar')} onClick={() => setAproximacao(APROXIMACOES[nivel - 1])}>−</button>
      <span className="w-6 text-center font-mono text-xs text-slate-300">{numero(aproximacao)}x</span>
      <button type="button" className={BOTAO} disabled={nivel === APROXIMACOES.length - 1} aria-label={t('revisao.efeitos.aproximar')} onClick={() => setAproximacao(APROXIMACOES[nivel + 1])}>+</button>
    </div>
    <div ref={rolo} className="-mx-2 overflow-x-auto overscroll-x-contain">
      <div className="px-7" style={{ width: `${aproximacao * 100}%` }}>
        <div className="relative flex flex-col gap-1.5">
          <div data-testid="regua-efeitos" className="relative -mx-7 h-9 cursor-pointer touch-none select-none px-7"
            onPointerDown={e => { e.currentTarget.setPointerCapture?.(e.pointerId); irPara(e); }} onPointerMove={e => { if (e.buttons === 1) levar(e); }}>
            <div aria-hidden="true" className="relative h-full border-b border-linha-forte">
              {numeros.map(segundos => <span key={segundos} className="absolute bottom-0 flex -translate-x-1/2 flex-col items-center gap-0.5 font-mono text-[10px] text-slate-400"
                style={{ left: `${segundos / duracao * 100}%` }}>{numero(segundos)}<span className="h-1.5 w-px bg-slate-500" /></span>)}
            </div>
          </div>
          <div data-testid="faixas-efeitos" className={`flex flex-col gap-1.5 ${aproximacao === 1 ? 'touch-pan-y' : ''}`}
            onPointerDown={e => { toque.current = e.clientX; }} onPointerMove={arrastarNasFaixas} onPointerUp={() => { toque.current = null; }} onClick={irPara}>
            {children}
          </div>
          <div aria-hidden="true" className="pointer-events-none absolute top-0" style={{ left: `${(agora - inicio) / duracao * 100}%` }}>
            <span className="absolute left-0 top-0 h-4 w-4 -translate-x-1/2 rounded-full border-2 border-card bg-agulha shadow-[0_0_6px_#bef264]" />
          </div>
        </div>
      </div>
    </div>
  </div>;
}
