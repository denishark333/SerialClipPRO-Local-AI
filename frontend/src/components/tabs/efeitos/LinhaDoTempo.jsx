import { useMemo, useRef } from 'react';
import { CAMERA, CLIMA, SOBREPOSICAO, TEMPO, TRANSICAO, ehPonto, limitarBorda, moverEfeito, noIntervalo, variante } from '../../../efeitosCorte';
import { NavIcon } from '../../icons/Icons';
import { useTextosEfeitos } from './useTextosEfeitos';

const COR = {
  velocidade: 'border-cyan-300/80 bg-cyan-500/45', remover: 'border-rose-300/80 bg-rose-500/45',
  replay: 'border-fuchsia-300/80 bg-fuchsia-500/45', congelar: 'border-sky-100/90 bg-sky-300/50',
  zoom: 'border-lime-300/80 bg-lime-500/40', tremor: 'border-amber-300/80 bg-amber-500/45',
  flash: 'border-white/90 bg-slate-100/35', escurecer: 'border-slate-400 bg-slate-950/85', desfoque: 'border-violet-300/80 bg-violet-500/40',
  glitch: 'border-pink-300/80 bg-pink-600/45', raiva: 'border-red-400/90 bg-red-600/55', continua: 'border-amber-200/90 bg-amber-700/60',
  seta: 'border-red-300/90 bg-red-500/50', circulo: 'border-rose-300/90 bg-rose-500/40', texto: 'border-yellow-200/90 bg-yellow-500/40',
};
/** Faixa Tempo sem o To Be Continued: ele fica na faixa Clima, onde está na biblioteca. */
const FAIXA_TEMPO = TEMPO.filter(tipo => tipo !== 'continua');

/** Barras da onda desenhadas no máximo: mais que isso não aparece na largura da linha do tempo. */
const BARRAS = 360;

/** Onda do áudio do trecho do corte, no fundo da faixa Tempo: mostra falas, picos e silêncios. */
function OndaDoAudio({ onda, inicio, fim }) {
  const barras = useMemo(() => {
    if (!onda?.picos?.length) return [];
    const de = Math.max(0, Math.floor(inicio * onda.por_segundo));
    const ate = Math.min(onda.picos.length, Math.ceil(fim * onda.por_segundo));
    const trecho = onda.picos.slice(de, ate);
    const grupo = Math.max(1, Math.ceil(trecho.length / BARRAS));
    const lista = [];
    for (let i = 0; i < trecho.length; i += grupo) lista.push(Math.max(...trecho.slice(i, i + grupo)));
    return lista;
  }, [onda, inicio, fim]);
  if (!barras.length) return null;
  // Raiz quadrada: falas baixas continuam visíveis ao lado dos picos.
  const caminho = barras.map((pico, i) => {
    const altura = Math.max(2, Math.sqrt(pico) * 92);
    return `M${i + 0.5} ${50 - altura / 2}v${altura}`;
  }).join('');
  return <svg aria-hidden="true" data-testid="onda-audio" viewBox={`0 0 ${barras.length} 100`} preserveAspectRatio="none"
    className="pointer-events-none absolute inset-0 h-full w-full">
    <defs><linearGradient id="onda-cor" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stopColor="#67e8f9" stopOpacity=".55" /><stop offset=".5" stopColor="#c084fc" stopOpacity=".75" />
      <stop offset="1" stopColor="#67e8f9" stopOpacity=".55" />
    </linearGradient></defs>
    <path d={caminho} stroke="url(#onda-cor)" strokeWidth="0.62" fill="none" />
  </svg>;
}

/** A linha do tempo dos efeitos: clique (ou arraste) fora dos blocos para pular; uma faixa por grupo, com a onda do áudio no fundo da faixa Tempo, os blocos (clique para
 *  escolher, arraste para mover, bordas para mudar o começo e o fim), as emendas da montagem e a agulha. */
export function LinhaDoTempo({ efeitos, ativo, problema, onda, emendas, agora, inicio, fim, onEscolher, onAlterar, onIrPara }) {
  const { t, relativo, numero, nome } = useTextosEfeitos(inicio);
  const duracao = fim - inicio;
  // Área das faixas, sem a coluna dos nomes: o clique e a agulha usam a mesma medida.
  const trilho = useRef(null);
  /** O tempo do corte sob o ponteiro, na linha do tempo; null se ela ainda não tem tamanho. */
  const tempoNoTrilho = evento => {
    const caixa = trilho.current?.getBoundingClientRect();
    return caixa?.width ? inicio + (evento.clientX - caixa.left) / caixa.width * duracao : null;
  };
  const pularPelaBarra = evento => {
    const tempo = tempoNoTrilho(evento);
    if (tempo !== null) onIrPara(tempo);
  };

  // Arrastar a borda de um bloco: a mesma regra dos botões, e a agulha acompanha para a prévia mostrar o ponto.
  const arrastarBorda = (i, lado, evento) => {
    const tempo = tempoNoTrilho(evento);
    if (tempo === null) return;
    const valor = limitarBorda(efeitos[i], lado, tempo, inicio, fim, efeitos);
    if (valor !== efeitos[i][lado]) onAlterar(i, { [lado]: valor });
    onIrPara(valor);
  };
  // Arrastar o bloco inteiro: guarda onde ele foi pego; passou de alguns pixels, vira arrasto (e o clique de
  // soltar não conta como escolher o ponto da agulha).
  const arrasto = useRef(null);
  const ultimoArrasto = useRef(0);
  const pegarBloco = (i, evento) => {
    evento.stopPropagation();
    const tempo = tempoNoTrilho(evento);
    if (tempo === null) return;
    evento.currentTarget.setPointerCapture?.(evento.pointerId);
    arrasto.current = { i, folga: tempo - efeitos[i].inicio, x: evento.clientX, andou: false };
  };
  const arrastarBloco = (i, evento) => {
    evento.stopPropagation();
    const pego = arrasto.current;
    if (!pego || pego.i !== i || evento.buttons !== 1) return;
    if (!pego.andou && Math.abs(evento.clientX - pego.x) < 4) return;
    pego.andou = true;
    const tempo = tempoNoTrilho(evento);
    if (tempo === null) return;
    const novo = moverEfeito(efeitos[i], tempo - pego.folga, inicio, fim, efeitos);
    if (novo.inicio !== efeitos[i].inicio || novo.fim !== efeitos[i].fim) onAlterar(i, novo);
    onEscolher(i);
  };
  const soltarBloco = (i, evento) => {
    const pego = arrasto.current;
    arrasto.current = null;
    // Depois de arrastar, a agulha vai para o começo do efeito, para a prévia mostrar de onde ele parte.
    if (pego?.andou) { evento.preventDefault(); onIrPara(efeitos[i].inicio); ultimoArrasto.current = performance.now(); }
  };
  const detalheDe = efeito => {
    if (efeito.tipo === 'velocidade') return `${numero(efeito.fator)}x`;
    if (efeito.tipo === 'congelar' || efeito.tipo === 'continua') return `${numero(efeito.segundos)} s`;
    return '';
  };
  const bloco = (efeito, i) => {
    const pontual = ehPonto(efeito);
    if (!noIntervalo(efeito, inicio, fim)) return null;
    // Um efeito curto (ou invertido, salvo antes do limite das bordas) aparece com a largura mínima, em âmbar.
    const de = pontual ? efeito.inicio : Math.max(Math.min(efeito.inicio, efeito.fim), inicio);
    const ate = Math.min(Math.max(efeito.inicio, efeito.fim), fim);
    const comProblema = problema?.indice === i;
    // Selecionado: a cor do tipo continua, com contorno branco; com problema, âmbar.
    const cor = comProblema ? 'border-amber-200 bg-amber-500/70 text-amber-50' : `${COR[efeito.tipo]} text-forte`;
    const destaque = i === ativo ? 'z-10 ring-2 ring-white shadow-[0_0_10px_rgba(255,255,255,.45)]' : '';
    const detalhe = detalheDe(efeito);
    // O congelar é um instante: um marcador centrado no ponto, com a duração da pausa.
    // Um bloco tem o tamanho real do efeito: uma largura mínima maior mostrava um pedaço de 0,1 s como se
    // tivesse 1 s e, ao arrastar o começo, o desenho passava do fim real. Só 4px de mínimo, centrados, para
    // nunca sumir.
    const esquerda = (de - inicio) / duracao * 100;
    const largura = (ate - de) / duracao * 100;
    const posicao = pontual ? { left: `calc(${esquerda}% - 1.4rem)`, width: '2.8rem' }
      : { left: `calc(${esquerda + largura / 2}% - max(2px, ${largura / 2}%))`, width: `max(4px, ${largura}%)` };
    const rotulo = pontual ? t('revisao.efeitos.blocoPonto', { nome: `${nome(variante(efeito))} ${detalhe}`, inicio: relativo(efeito.inicio) })
      : t('revisao.efeitos.bloco', { nome: `${nome(variante(efeito))} ${detalhe}`.trim(), inicio: relativo(efeito.inicio), fim: relativo(efeito.fim) });
    const corpo = <button key={i} type="button" aria-pressed={i === ativo} aria-label={rotulo}
      onPointerDown={e => pegarBloco(i, e)} onPointerMove={e => arrastarBloco(i, e)} onPointerUp={e => soltarBloco(i, e)}
      onClick={() => { onEscolher(i); if (performance.now() - ultimoArrasto.current > 250) onIrPara(efeito.inicio); }}
      title={t('revisao.efeitos.arrastarBloco')} style={posicao}
      className={`@container absolute inset-y-1 flex cursor-grab touch-none items-center active:cursor-grabbing justify-center gap-1 overflow-hidden whitespace-nowrap rounded border text-[10px] font-bold ${cor} ${destaque}`}>
      {/* Num bloco estreito demais para o ícone, fica só a cor (o nome está no rótulo e no painel embaixo). */}
      <NavIcon nome={variante(efeito)} metallic={false} className="h-3 w-3 shrink-0 @max-[1.25rem]:hidden" />
      {detalhe && <span className="@max-[2.5rem]:hidden">{detalhe}</span>}
    </button>;
    if (pontual) return corpo;
    // Alças nas duas bordas: arrastar muda o começo ou o fim. Para teclado e precisão ficam os botões
    // Começa aqui / Termina aqui, por isso as alças não entram na ordem do Tab.
    const borda = (lado, left) => <span key={`${i}-${lado}`} aria-hidden="true" data-testid={`borda-${lado}-${i}`}
      title={t(lado === 'inicio' ? 'revisao.efeitos.arrastarInicio' : 'revisao.efeitos.arrastarFim')}
      onPointerDown={e => { e.stopPropagation(); e.currentTarget.setPointerCapture?.(e.pointerId); onEscolher(i); }}
      // Sem propagar: a linha do tempo, por baixo, levaria a agulha para o ponteiro em vez da borda.
      onPointerMove={e => { e.stopPropagation(); if (e.buttons === 1) arrastarBorda(i, lado, e); }}
      style={{ left }}
      className="group absolute inset-y-0 z-20 flex w-3 -translate-x-1/2 cursor-ew-resize touch-none items-center justify-center">
      <span className={`h-5 w-1 rounded-full bg-white shadow-[0_0_6px_rgba(255,255,255,.7)] transition-opacity ${i === ativo ? 'opacity-100' : 'opacity-0 group-hover:opacity-100'}`} />
    </span>;
    // As alças ficam nas bordas reais do efeito, não nas do desenho.
    return [corpo, borda('inicio', `${esquerda}%`), borda('fim', `${esquerda + largura}%`)];
  };
  const faixa = (tipos, rotulo, comOnda = false) => <div className="grid grid-cols-[4.5rem_minmax(0,1fr)] items-center gap-2">
    <span className="text-[10px] font-bold uppercase leading-tight tracking-wide text-slate-400">{rotulo}</span>
    <div className={`sempre-escuro relative overflow-hidden rounded-md border border-purple-800/70 bg-realce ${comOnda ? 'h-14' : 'h-8'}`}>
      {comOnda && <OndaDoAudio onda={onda} inicio={inicio} fim={fim} />}
      {efeitos.map((e, i) => tipos.includes(e.tipo) ? bloco(e, i) : null)}
    </div>
  </div>;

  return <div data-testid="linha-efeitos" title={t('revisao.efeitos.dicaLinha')}
    onPointerDown={e => { e.currentTarget.setPointerCapture?.(e.pointerId); pularPelaBarra(e); }}
    onPointerMove={e => { if (e.buttons === 1) pularPelaBarra(e); }}
    className="relative flex cursor-pointer touch-none flex-col gap-1.5">
    {faixa(FAIXA_TEMPO, t('revisao.efeitos.faixaTempo'), true)}
    {faixa(CAMERA, t('revisao.efeitos.faixaImagem'))}
    {faixa(TRANSICAO, t('revisao.efeitos.faixaTransicao'))}
    {faixa(CLIMA, t('revisao.efeitos.faixaClima'))}
    {faixa(SOBREPOSICAO, t('revisao.efeitos.faixaDesenhos'))}
    <div ref={trilho} aria-hidden="true" data-testid="trilho-efeitos" className="pointer-events-none absolute inset-y-0 left-[5rem] right-0">
      {/* Montagem (Juntar os trechos): onde um trecho encontra o outro, bom lugar para uma transição. */}
      {emendas.map(emenda => <div key={emenda} data-testid="emenda" className="absolute inset-y-0 border-l-2 border-dashed border-amber-200/80"
        style={{ left: `${(emenda - inicio) / duracao * 100}%` }} />)}
      <div className="absolute inset-y-0 w-0.5 bg-agulha shadow-[0_0_6px_#bef264]" style={{ left: `${(agora - inicio) / duracao * 100}%` }} />
    </div>
  </div>;
}
