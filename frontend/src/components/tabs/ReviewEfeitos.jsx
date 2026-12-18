import { useEffect, useMemo, useRef, useState } from 'react';
import { API_BASE_URL, apiFetch } from '../../api';
import { useI18n } from '../../i18n/useI18n';
import { NavIcon } from '../icons/Icons';
import { BIBLIOTECA_TEMPO, CAMERA, CLIMA, ENTRADAS, FATORES, IMAGENS, INTENSIDADES, PONTOS_ZOOM, SEGUNDOS_CONGELAR, SEGUNDOS_CONTINUA, SOBREPOSICAO,
  TAMANHOS_CIRCULO, TEMPO, TEXTO, TRANSICAO, TREMOR, ehPonto, moverEfeito, novoEfeito, TREMOR_RAIVA, limitarBorda, noIntervalo, previaNoTempo, problemaNoIntervalo,
  variante } from '../../efeitosCorte';
import { AudioContinua, FILTRO_CONTINUA, SetaContinua, TelaVertical, TextosContinua } from './PreviaSobreposicoes';
import { Opcoes } from '../studio/VideoInteiro';
import { ENTRADA_CONTINUA, audioLembrado } from '../../sobreposicoes';

const botao = 'rounded-lg border px-2.5 py-1.5 text-xs font-bold focus-visible:outline-2 focus-visible:outline-cyan-400 disabled:opacity-40';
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
/** Limite do título temporário, como o título do corte (api/review.LIMITE_TITULO). */
const LIMITE_TITULO = 70;
/** Identifica um replay ou um congelar já tocado nesta passada da prévia. */
const chaveDoEfeito = e => `${e.tipo}:${e.inicio}`;
const BIBLIOTECA = [['tempo', BIBLIOTECA_TEMPO], ['impacto', CAMERA], ['transicao', TRANSICAO], ['clima', CLIMA], ['imagem', IMAGENS], ['texto', TEXTO]];
const EM_BREVE = ['som'];
/** Os rabiscos da leva ``leva`` da Raiva: cunhas brancas saindo das bordas para perto do meio (em % da
 *  tela), sorteadas sempre do mesmo jeito para a mesma leva. */
function rabiscosDaLeva(leva) {
  let semente = (leva * 9301 + 49297) % 233280;
  const sorteio = () => { semente = (semente * 9301 + 49297) % 233280; return semente / 233280; };
  return Array.from({ length: 4 }, () => {
    const lado = Math.floor(sorteio() * 4);
    const [x0, y0] = lado === 0 ? [sorteio() * 100, 0] : lado === 1 ? [sorteio() * 100, 100] : lado === 2 ? [0, sorteio() * 100] : [100, sorteio() * 100];
    const [ax, ay] = [50 + (sorteio() - .5) * 36, 50 + (sorteio() - .5) * 30];
    const [dx, dy] = [ax - x0, ay - y0];
    const distancia = Math.hypot(dx, dy) || 1;
    const comprimento = (0.22 + sorteio() * 0.2) * distancia;
    const [ux, uy] = [dx / distancia, dy / distancia];
    const base = 0.6 + sorteio() * 0.6;
    return `M${x0 - uy * base} ${y0 + ux * base}L${x0 + uy * base} ${y0 - ux * base}L${x0 + ux * comprimento} ${y0 + uy * comprimento}Z`;
  });
}

/** Prévia aproximada da Raiva por cima do vídeo: o vermelho (multiplicar), as bordas escuras e uma leva de
 *  rabiscos brancos saindo das bordas, sorteada de novo a cada ~0,1 s do vídeo, como no corte. */
function PreviaRaiva({ instante }) {
  const leva = Math.floor(instante / 0.09);
  const rabiscos = useMemo(() => rabiscosDaLeva(leva), [leva]);
  return <div aria-hidden="true" data-testid="previa-raiva" className="pointer-events-none absolute inset-0">
    <div className="absolute inset-0 mix-blend-multiply" style={{ background: '#ff3b47', opacity: 0.6 }} />
    <div className="absolute inset-0" style={{ background: 'radial-gradient(ellipse at center, transparent 45%, rgba(0,0,0,.55) 100%)' }} />
    <svg viewBox="0 0 100 100" preserveAspectRatio="none" className="absolute inset-0 h-full w-full">
      {rabiscos.map(d => <path key={d} d={d} fill="#fff" fillOpacity=".9" />)}
    </svg>
  </div>;
}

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

/**
 * Aba ③ Efeitos do Editar Corte: player do corte com a prévia instantânea, a linha do tempo dos efeitos
 * (faixa Tempo: velocidade, remover, replay e congelar; faixa Imagem: zoom e tremor; faixa Transição; faixa
 * Clima: raiva) e a
 * biblioteca. A prévia é simulada no navegador sobre o original (ritmo do player, pulo dos pedaços removidos,
 * volta do replay, pausa do congelar, zoom, tremor e glitch por CSS); o vídeo final, com a legenda e o
 * enquadramento, sai no Aplicar. Os tempos ficam no relógio do original da base.
 */
export function ReviewEfeitos({ corte, mediaUrl, efeitos, onChange, visivel, enquadramento = null, aparencia = null }) {
  const { t } = useI18n();
  const video = useRef(null);
  // Música do To Be Continued na prévia: toca de modo que o ápice caia no congelamento.
  const musica = useRef(null);
  const [aspecto, setAspecto] = useState(16 / 9);
  // Tocando ou parado: a tela vertical (espelhos) acompanha o player quando ele começa ou para.
  const [, setTocando] = useState(false);
  // Área das faixas, sem a coluna dos nomes: o clique e a agulha usam a mesma medida.
  const trilho = useRef(null);
  const [agora, setAgora] = useState(corte.inicio_corte);
  const [ativo, setAtivo] = useState(null);
  const [onda, setOnda] = useState(null);
  // Replay e congelar na prévia: o que já tocou nesta passada, o replay em curso e até quando a imagem fica parada.
  const [modo, setModo] = useState(null);
  const feitos = useRef(new Set());
  const replayAtual = useRef(null);
  const congeladoAte = useRef(0);
  const fimContinua = useRef(false);
  const ultimo = useRef(corte.inicio_corte);
  const inicio = corte.inicio_corte;
  const fim = corte.fim_corte;
  const duracao = fim - inicio;
  const previa = previaNoTempo(efeitos, agora, inicio, fim);
  const problema = problemaNoIntervalo(efeitos, inicio, fim);
  const selecionado = ativo !== null && ativo < efeitos.length ? efeitos[ativo] : null;
  const musicaDoCorte = efeitos.find(e => e.tipo === 'continua' && e.audio)?.audio;
  const emendas = (corte.emendas || []).filter(emenda => emenda > inicio && emenda < fim);

  // Onda do áudio: pedida quando a aba abre pela primeira vez; sem ela, a faixa só fica sem o desenho.
  useEffect(() => {
    if (!visivel || onda) return;
    let vivo = true;
    apiFetch(`/revisao/clips/${corte.id}/onda`).then(resposta => resposta.json())
      .then(dados => { if (vivo) setOnda(dados); }).catch(() => { if (vivo) setOnda({ picos: [] }); });
    return () => { vivo = false; };
  }, [visivel, onda, corte.id]);

  // Aba escondida: o vídeo para (o editor mantém as abas montadas).
  useEffect(() => { if (!visivel) video.current?.pause(); }, [visivel]);

  // Começa uma passada nova da prévia: replays e congelados voltam a valer a partir de ``tempo``.
  const recomecar = tempo => {
    if (musica.current && !musica.current.paused) musica.current.pause();
    feitos.current = new Set();
    replayAtual.current = null;
    congeladoAte.current = 0;
    ultimo.current = tempo;
    setModo(null);
  };

  // Enquanto toca, a cada quadro: ritmo do trecho, pulo do pedaço removido, volta do replay, pausa do
  // congelar e parada no fim do corte.
  useEffect(() => {
    let quadro;
    const passo = () => {
      const el = video.current;
      if (el && congeladoAte.current && performance.now() >= congeladoAte.current) {
        congeladoAte.current = 0;
        // Depois do To Be Continued o corte acabou: fica parado no fim.
        if (fimContinua.current) { fimContinua.current = false; musica.current?.pause(); el.currentTime = fim; setAgora(fim); setModo(null); }
        else { setModo(null); el.play().catch(() => {}); }
      }
      if (el && !el.paused) {
        let tempo = el.currentTime;
        const anterior = ultimo.current;
        if (replayAtual.current && tempo >= replayAtual.current.fim) { replayAtual.current = null; setModo(null); }
        const cruzou = ponto => anterior <= ponto && tempo >= ponto;
        const novo = e => !feitos.current.has(chaveDoEfeito(e));
        const repete = !replayAtual.current && efeitos.find(e => e.tipo === 'replay' && anterior < e.fim && tempo >= e.fim && novo(e));
        const parada = !replayAtual.current && !repete && efeitos.find(e => (e.tipo === 'congelar' || e.tipo === 'continua') && cruzou(e.inicio) && novo(e));
        tocarMusica(tempo);
        if (repete) {
          // Fim do lance: volta ao começo dele e repete no ritmo escolhido.
          feitos.current.add(chaveDoEfeito(repete));
          replayAtual.current = repete;
          el.currentTime = repete.inicio;
          tempo = repete.inicio;
          setModo('replay');
        } else if (parada) {
          feitos.current.add(chaveDoEfeito(parada));
          el.pause();
          el.currentTime = parada.inicio;
          tempo = parada.inicio;
          congeladoAte.current = performance.now() + parada.segundos * 1000;
          fimContinua.current = parada.tipo === 'continua';
          setModo(parada.tipo === 'continua' ? 'continua' : 'congelado');
        }
        const efeito = previaNoTempo(efeitos, tempo);
        if (efeito.pularPara !== null && efeito.pularPara > tempo) { el.currentTime = efeito.pularPara; tempo = efeito.pularPara; }
        const ritmo = replayAtual.current ? replayAtual.current.fator : efeito.ritmo;
        if (el.playbackRate !== ritmo) el.playbackRate = ritmo;
        if (tempo >= fim) { el.pause(); el.currentTime = fim; tempo = fim; }
        ultimo.current = tempo;
        setAgora(tempo);
      }
      quadro = requestAnimationFrame(passo);
    };
    quadro = requestAnimationFrame(passo);
    return () => cancelAnimationFrame(quadro);
  }, [efeitos, fim]);  // eslint-disable-line react-hooks/exhaustive-deps

  const irPara = segundos => {
    const destino = Math.max(inicio, Math.min(segundos, fim));
    if (video.current) video.current.currentTime = destino;
    recomecar(destino);
    setAgora(destino);
  };
  /** A música do To Be Continued, no ponto certo para o ápice cair no congelamento (sem a duração dela ainda,
   *  o fim do áudio cai no fim da imagem parada). */
  function tocarMusica(tempo) {
    const som = musica.current;
    const continua = efeitos.find(e => e.tipo === 'continua' && e.audio && e.inicio >= inicio && e.inicio <= fim);
    if (!som || !continua || som.dataset.tocando === `${continua.inicio}` || tempo > continua.inicio) return;
    const apice = continua.apice ?? Math.max(0, (som.duration || 0) - continua.segundos);
    // A virada cai quando a seta termina de entrar, como no render.
    const posicao = apice - (continua.inicio + ENTRADA_CONTINUA - tempo);
    if (posicao < 0) return;
    som.dataset.tocando = `${continua.inicio}`;
    som.currentTime = posicao;
    som.play().catch(() => {});
  }
  const tocar = () => {
    const el = video.current;
    if (!el) return;
    if (el.currentTime >= fim - 0.05 || el.currentTime < inicio) { el.currentTime = inicio; recomecar(inicio); }
    if (congeladoAte.current) { congeladoAte.current = 0; fimContinua.current = false; setModo(null); }
    if (musica.current) delete musica.current.dataset.tocando;
    el.play().catch(() => {});
  };
  const pausar = () => {
    if (congeladoAte.current) { congeladoAte.current = 0; fimContinua.current = false; setModo(null); }
    musica.current?.pause();
    video.current?.pause();
  };
  /** O tempo do corte sob o ponteiro, na linha do tempo; null se ela ainda não tem tamanho. */
  const tempoNoTrilho = evento => {
    const caixa = trilho.current?.getBoundingClientRect();
    return caixa?.width ? inicio + (evento.clientX - caixa.left) / caixa.width * duracao : null;
  };
  const pularPelaBarra = evento => {
    const tempo = tempoNoTrilho(evento);
    if (tempo !== null) irPara(tempo);
  };

  const alterar = (i, mudanca) => onChange(efeitos.map((e, n) => n === i ? { ...e, ...mudanca } : e));
  const adicionar = tipo => {
    const novo = novoEfeito(tipo, agora, inicio, fim);
    if (!novo) return;
    // To Be Continued começa com o último áudio escolhido (a pessoa troca ou tira no painel).
    const lembrado = tipo === 'continua' ? audioLembrado() : null;
    const efeito = lembrado ? { ...novo, audio: lembrado.audio, nome_audio: lembrado.nome_audio,
      ...(lembrado.apice != null ? { apice: lembrado.apice } : {}) } : novo;
    onChange([...efeitos, efeito]);
    setAtivo(efeitos.length);
  };
  const excluir = i => { onChange(efeitos.filter((_, n) => n !== i)); setAtivo(null); };
  const moverPara = valor => {
    const ponto = Math.round(Math.max(inicio, Math.min(valor, fim)) * 1000) / 1000;
    alterar(ativo, { inicio: ponto, fim: ponto });
  };
  const marcar = (lado, valor) => {
    if (!selecionado) return;
    alterar(ativo, { [lado]: limitarBorda(selecionado, lado, valor, inicio, fim, efeitos) });
  };
  // Arrastar a borda de um bloco: a mesma regra dos botões, e a agulha acompanha para a prévia mostrar o ponto.
  const arrastarBorda = (i, lado, evento) => {
    const tempo = tempoNoTrilho(evento);
    if (tempo === null) return;
    const valor = limitarBorda(efeitos[i], lado, tempo, inicio, fim, efeitos);
    if (valor !== efeitos[i][lado]) alterar(i, { [lado]: valor });
    irPara(valor);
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
    if (novo.inicio !== efeitos[i].inicio || novo.fim !== efeitos[i].fim) alterar(i, novo);
    setAtivo(i);
  };
  const soltarBloco = (i, evento) => {
    const pego = arrasto.current;
    arrasto.current = null;
    // Depois de arrastar, a agulha vai para o começo do efeito, para a prévia mostrar de onde ele parte.
    if (pego?.andou) { evento.preventDefault(); irPara(efeitos[i].inicio); ultimoArrasto.current = performance.now(); }
  };
  const relativo = segundos => `${Math.max(0, segundos - inicio).toFixed(1).replace('.', t('revisao.efeitos.decimal'))} s`;
  const numero = valor => String(valor).replace('.', t('revisao.efeitos.decimal'));
  const nome = tipo => t(`revisao.efeitos.tipos.${tipo}.nome`);
  const detalheDe = efeito => {
    if (efeito.tipo === 'velocidade') return `${numero(efeito.fator)}x`;
    if (efeito.tipo === 'congelar' || efeito.tipo === 'continua') return `${numero(efeito.segundos)} s`;
    return '';
  };
  /** Grupo de opções do efeito escolhido, no padrão do Modo Estúdio: o nome pequeno em cima e uma escolha só. */
  const grupo = (rotulo, itens, atual, escolher, empilhado = false) => <div className="flex flex-col gap-1">
    <span className="text-[11px] text-slate-400">{rotulo}</span>
    <Opcoes rotulo={rotulo} opcoes={itens} valor={atual} onEscolher={escolher} empilhado={empilhado} pequeno={!empilhado && itens.length > 3} />
  </div>;
  const temTexto = efeito => efeito.tipo === 'continua' || Boolean(dicaDoEfeito(efeito));
  /** A explicação curta do efeito escolhido, na coluna ao lado das opções dele. */
  const dicaDoEfeito = efeito => {
    if (efeito.tipo === 'velocidade') return efeito.rampa ? t('revisao.efeitos.dicaRampa') : '';
    if (efeito.tipo === 'replay') return t('revisao.efeitos.dicaReplay');
    if (efeito.tipo === 'congelar') return t('revisao.efeitos.dicaCongelar');
    if (IMAGENS.includes(efeito.tipo)) return t(`revisao.efeitos.dicaPonto_${efeito.tipo}`);
    if (efeito.tipo === 'texto') return t('revisao.efeitos.dicaTexto');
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
      onClick={() => { setAtivo(i); if (performance.now() - ultimoArrasto.current > 250) irPara(efeito.inicio); }}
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
      onPointerDown={e => { e.stopPropagation(); e.currentTarget.setPointerCapture?.(e.pointerId); setAtivo(i); }}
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

  return <div className="grid gap-4 lg:grid-cols-[minmax(0,1fr)_17rem]">
    <div className="flex min-w-0 flex-col gap-3 rounded-xl border border-contorno-roxo/60 bg-campo p-3">
      {/* O vídeo no tamanho dele e, com Seta, Círculo ou Título escolhido, a tela vertical do corte ao lado (onde
          se escolhe o ponto), da mesma altura: os dois centralizados. */}
      <div className="flex flex-col items-center gap-3 lg:flex-row lg:items-start lg:justify-center">
      <div className={`sempre-escuro relative shrink-0 overflow-hidden rounded-lg bg-black max-lg:w-full ${!selecionado ? '' : SOBREPOSICAO.includes(selecionado.tipo) ? 'lg:max-w-[calc(100%-46rem)]' : temTexto(selecionado) ? 'lg:max-w-[calc(100%-32.5rem)]' : 'lg:max-w-[calc(100%-17.5rem)]'}`}>
        <video ref={video} src={mediaUrl} preload="metadata" aria-label={t('revisao.efeitos.video')}
          onLoadedMetadata={e => { e.currentTarget.currentTime = inicio; if (e.currentTarget.videoHeight) setAspecto(e.currentTarget.videoWidth / e.currentTarget.videoHeight); }}
          onSeeked={e => setAgora(e.currentTarget.currentTime)} onPlay={() => setTocando(true)} onPause={() => setTocando(false)} onClick={() => (video.current?.paused ? tocar() : video.current.pause())}
          style={{ transform: `scale(${previa.zoom})`, transformOrigin: previa.origem, transition: 'transform 120ms ease-out',
            '--tremor': previa.tremor ? `${TREMOR[previa.tremor] / 4}px` : previa.raiva ? `${TREMOR_RAIVA / 4}px` : '0px',
            filter: [previa.desfoque && `blur(${previa.desfoque * 0.6}px)`, previa.raiva && 'blur(0.8px) contrast(1.12) saturate(1.25)',
              modo === 'continua' && FILTRO_CONTINUA]
              .filter(Boolean).join(' ') || undefined }}
          className={`efeitos-previa block cursor-pointer ${previa.tremor || previa.raiva ? 'previa-tremor' : ''} ${previa.glitch ? 'previa-glitch' : ''}`} />
        {previa.raiva && <PreviaRaiva instante={agora} />}
        {modo === 'continua' && <SetaContinua />}
        {previa.brilho !== 0 && <div aria-hidden="true" data-testid="previa-brilho" className="pointer-events-none absolute inset-0"
          style={{ background: previa.brilho > 0 ? '#fff' : '#000', opacity: Math.abs(previa.brilho) }} />}
        <span className="pointer-events-none absolute left-2 top-2 rounded bg-black/70 px-2 py-0.5 text-[10px] font-semibold text-slate-200">{t('revisao.efeitos.previa')}</span>
      </div>
      {selecionado && SOBREPOSICAO.includes(selecionado.tipo) &&
        <TelaVertical mediaUrl={mediaUrl} enquadramento={enquadramento} aspecto={aspecto} agora={agora} efeitos={efeitos} aparencia={aparencia} player={video}
          ponto={IMAGENS.includes(selecionado.tipo) ? { x: selecionado.x ?? 50, y: selecionado.y ?? 50 } : null}
          onPonto={IMAGENS.includes(selecionado.tipo) ? ponto => alterar(ativo, ponto) : null} />}
      {/* Título temporário: o texto e a entrada ao lado da tela vertical, à vista (embaixo podiam passar
          despercebidos, fora da tela); o resto dos controles fica no painel embaixo. */}
      {/* Opções do efeito escolhido ao lado das prévias, no padrão do Modo Estúdio; embaixo ficam só o
          começo e o fim. */}
      {selecionado && <div className="flex w-full flex-col gap-3 lg:w-auto lg:shrink-0 lg:flex-row">
      <div data-testid="controles-efeito" className="flex w-full flex-col gap-3 text-xs lg:w-64">
        <div className="flex flex-wrap gap-2">
          <button type="button" onClick={() => { irPara(Math.max(inicio, selecionado.inicio - 1)); tocar(); }}
            className={`${botao} flex items-center gap-1.5 border-lime-400/60 bg-lime-950/60 text-lime-100 hover:bg-lime-900/60`}><NavIcon nome="tocar" className="h-3.5 w-3.5" />{t('revisao.efeitos.verEfeito')}</button>
          <button type="button" onClick={() => excluir(ativo)} className={`${botao} border-rose-400/60 bg-rose-950/50 text-rose-100 hover:bg-rose-900/60`}>{t('revisao.efeitos.excluir')}</button>
        </div>
        {selecionado.tipo === 'velocidade' && grupo(t('revisao.efeitos.fator'), FATORES.map(fator => [fator, `${numero(fator)}x`]), selecionado.fator, fator => alterar(ativo, { fator }))}
        {selecionado.tipo === 'congelar' && grupo(t('revisao.efeitos.pausa'), SEGUNDOS_CONGELAR.map(segundos => [segundos, `${numero(segundos)} s`]), selecionado.segundos, segundos => alterar(ativo, { segundos }))}
        {selecionado.tipo === 'continua' && <>
          {grupo(t('revisao.efeitos.pausa'), SEGUNDOS_CONTINUA.map(segundos => [segundos, `${numero(segundos)} s`]), selecionado.segundos, segundos => alterar(ativo, { segundos }))}
          <AudioContinua efeito={selecionado} onChange={mudanca => alterar(ativo, mudanca)} />
        </>}
        {INTENSIDADES[selecionado.tipo] && grupo(t('revisao.efeitos.intensidade'), INTENSIDADES[selecionado.tipo].map(nivel => [nivel, t(`revisao.efeitos.intensidades.${nivel}`)]),
          selecionado.intensidade, nivel => alterar(ativo, { intensidade: nivel }))}
        {selecionado.tipo === 'zoom' && <div className="flex flex-col gap-1" title={t('revisao.efeitos.dicaPonto')}>
          <span className="text-[11px] text-slate-400">{t('revisao.efeitos.ponto')}</span>
          {/* Grade 3x3 da tela vertical: o zoom aproxima para o ponto escolhido. */}
          <span role="radiogroup" aria-label={t('revisao.efeitos.ponto')} className="grid w-max grid-cols-3 gap-0.5 rounded-lg border border-linha-fraca bg-trilho/80 p-1">
            {PONTOS_ZOOM.flatMap(y => PONTOS_ZOOM.map(x => {
              const marcado = (selecionado.x ?? 50) === x && (selecionado.y ?? 50) === y;
              return <button key={`${x}-${y}`} type="button" role="radio" aria-checked={marcado} aria-label={t(`revisao.efeitos.pontos.${x}-${y}`)}
                title={t(`revisao.efeitos.pontos.${x}-${y}`)} onClick={() => alterar(ativo, { x, y })}
                className={`h-4 w-4 rounded-sm border transition focus-visible:outline-2 focus-visible:outline-cyan-400 ${marcado ? 'border-cyan-300 bg-gradient-to-r from-[#9333ea] to-[#00ffff]/80' : 'border-contorno-roxo/50 bg-painel hover:border-cyan-400'}`} />;
            }))}
          </span>
        </div>}
        {selecionado.tipo === 'circulo' && grupo(t('revisao.efeitos.tamanho'), TAMANHOS_CIRCULO.map(tamanho => [tamanho, t(`revisao.efeitos.tamanhos.${tamanho}`)]),
          selecionado.tamanho ?? 'medio', tamanho => alterar(ativo, { tamanho }))}
        {selecionado.tipo === 'texto' && <>
          <label className="flex flex-col gap-1">
            <span className="text-[11px] text-slate-400">{t('revisao.efeitos.textoTitulo')}</span>
            <input type="text" value={selecionado.texto ?? ''} maxLength={LIMITE_TITULO} placeholder={t('revisao.efeitos.textoExemplo')}
              onChange={e => alterar(ativo, { texto: e.target.value.replace(/[\r\n<>{}\\]/g, '') })}
              className="rounded-xl border border-linha-fraca bg-trilho/80 px-3 py-2 text-sm font-semibold text-forte focus:border-cyan-400 focus:outline-none" />
          </label>
          {grupo(t('revisao.efeitos.entrada'), ENTRADAS.map(entrada => [entrada, t(`revisao.efeitos.entradas.${entrada}`)]),
            selecionado.entrada ?? 'instantanea', entrada => alterar(ativo, { entrada }), true)}
        </>}
      </div>
      {/* As explicações numa coluna própria, ao lado dos controles (embaixo deles a coluna ficava comprida). */}
      {temTexto(selecionado) && <div data-testid="textos-efeito" className="flex w-full flex-col gap-2 text-[11px] leading-snug text-slate-400 lg:w-56">
        {selecionado.tipo === 'continua' ? <TextosContinua efeito={selecionado} /> : <p>{dicaDoEfeito(selecionado)}</p>}
      </div>}
      </div>}
      </div>
      <div className="flex flex-wrap items-center gap-2">
        <button type="button" onClick={tocar} className={`${botao} flex items-center gap-1.5 border-lime-400/60 bg-lime-950/60 text-lime-100 hover:bg-lime-900/60`}><NavIcon nome="tocar" className="h-3.5 w-3.5" />{t('revisao.efeitos.tocar')}</button>
        <button type="button" onClick={pausar} className={`${botao} flex items-center gap-1.5 border-purple-400/60 bg-purple-950 text-purple-100 hover:bg-purple-900`}><NavIcon nome="pausar" className="h-3.5 w-3.5" />{t('revisao.efeitos.pausar')}</button>
        <span className="font-mono text-sm text-lime-300">{relativo(agora)} / {relativo(fim)}</span>
        {!modo && previa.ritmo !== 1 && <span className="rounded-full border border-cyan-400/60 px-2 text-[11px] font-bold text-cyan-200">{numero(previa.ritmo)}x</span>}
        {modo === 'replay' && <span data-testid="previa-modo" className="rounded-full border border-fuchsia-400/70 px-2 text-[11px] font-bold text-fuchsia-200">{t('revisao.efeitos.emReplay')}</span>}
        {modo === 'continua' && <span data-testid="previa-modo" className="rounded-full border border-amber-300/70 px-2 text-[11px] font-bold text-amber-100">{t('revisao.efeitos.emContinua')}</span>}
        {musicaDoCorte && <audio ref={musica} src={`${API_BASE_URL}/revisao/audios/${musicaDoCorte}`} preload="auto" className="hidden" />}
        {modo === 'congelado' && <span data-testid="previa-modo" className="rounded-full border border-sky-300/70 px-2 text-[11px] font-bold text-sky-100">{t('revisao.efeitos.emPausa')}</span>}
      </div>

      {/* Linha do tempo do corte: clique (ou arraste) fora dos blocos para pular; o bloco abre para ajustar. */}
      <div data-testid="linha-efeitos" title={t('revisao.efeitos.dicaLinha')}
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
      </div>

      {emendas.length > 0 && <p className="flex items-center gap-2 text-[11px] text-slate-400">
        <span aria-hidden="true" className="h-3 border-l-2 border-dashed border-amber-200/80" />{t('revisao.efeitos.emendas', { total: emendas.length })}</p>}

      {problema && <p role="alert" className="rounded-lg border border-amber-500/50 bg-amber-950/30 px-3 py-2 text-xs text-amber-200">
        {t(`revisao.efeitos.problemas.${problema.chave}`)}</p>}

      {/* Embaixo, perto da linha do tempo: o efeito escolhido e onde ele começa e termina. As opções dele ficam
          ao lado das prévias. */}
      {selecionado ? <div className="flex flex-wrap items-center gap-x-4 gap-y-2 rounded-lg border border-cyan-500/50 bg-cyan-950/20 p-3 text-xs">
        <p className="flex items-center gap-2 text-sm font-bold text-cyan-100"><NavIcon nome={variante(selecionado)} className="h-5 w-5 shrink-0" />{nome(variante(selecionado))}
          <span className="ml-2 font-mono font-normal text-slate-300">{ehPonto(selecionado) ? relativo(selecionado.inicio) : `${relativo(selecionado.inicio)} → ${relativo(selecionado.fim)}`}</span></p>
        <div className="flex flex-wrap items-center gap-2">
          {ehPonto(selecionado)
            ? <button type="button" onClick={() => moverPara(agora)} className={`${botao} border-cyan-400/60 bg-cyan-950 text-cyan-100 hover:bg-cyan-900`}>{t('revisao.efeitos.moverAqui')}</button>
            : <>
              <button type="button" onClick={() => marcar('inicio', agora)} className={`${botao} border-cyan-400/60 bg-cyan-950 text-cyan-100 hover:bg-cyan-900`}>[ {t('revisao.efeitos.inicioAqui')}</button>
              <button type="button" onClick={() => marcar('fim', agora)} className={`${botao} border-cyan-400/60 bg-cyan-950 text-cyan-100 hover:bg-cyan-900`}>{t('revisao.efeitos.fimAqui')} ]</button>
            </>}
        </div>
      </div> : <p className="text-xs text-slate-400">{t(efeitos.length ? 'revisao.efeitos.escolhaBloco' : 'revisao.efeitos.nenhum')}</p>}

    </div>

    <aside aria-labelledby="titulo-biblioteca" className="flex flex-col gap-2.5 rounded-xl border border-contorno-roxo/60 bg-biblioteca p-3">
      <h4 id="titulo-biblioteca" className="text-sm font-bold text-purple-100">{t('revisao.efeitos.biblioteca')}</h4>
      {BIBLIOTECA.map(([grupo, tipos]) => <div key={grupo} className="flex flex-col gap-1.5">
        <p className="text-[10px] font-bold uppercase tracking-wide text-slate-500">{t(`revisao.efeitos.grupos.${grupo}`)}</p>
        <div className="grid grid-cols-2 gap-1.5">
          {tipos.map(tipo => <button key={tipo} type="button" onClick={() => adicionar(tipo)} aria-describedby={`dica-efeito-${tipo}`}
            title={`${nome(tipo)}: ${t(`revisao.efeitos.tipos.${tipo}.dica`)}`}
            className="flex min-w-0 items-center gap-2 rounded-lg border border-contorno-roxo/70 bg-painel p-1.5 text-left transition hover:border-cyan-400 hover:bg-cyan-950/30 focus-visible:outline-2 focus-visible:outline-cyan-400">
            <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-md border border-slate-500/40 bg-gradient-to-b from-slate-700/40 to-slate-950/60 shadow-[inset_0_1px_0_rgba(255,255,255,.12)]">
              <NavIcon nome={tipo} className="h-4 w-4" /></span>
            <span className="text-[11px] font-bold leading-tight text-forte">{nome(tipo)}</span>
            <span id={`dica-efeito-${tipo}`} className="sr-only">{t(`revisao.efeitos.tipos.${tipo}.dica`)}</span>
          </button>)}
        </div>
      </div>)}
      <div className="flex flex-col gap-1.5">
        <p className="text-[10px] font-bold uppercase tracking-wide text-slate-500">{t('revisao.efeitos.grupos.emBreve')}</p>
        <div className="flex flex-wrap gap-1.5">
          {EM_BREVE.map(tipo => <span key={tipo} className="flex items-center gap-1.5 rounded-full border border-dashed border-slate-700 px-2 py-1 text-[11px] text-slate-500">
            <NavIcon nome={tipo} className="h-3.5 w-3.5 shrink-0 opacity-60" />{nome(tipo)}</span>)}
        </div>
      </div>
    </aside>
  </div>;
}
