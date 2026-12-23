import { useEffect, useRef, useState } from 'react';
import { previaNoTempo } from '../../../efeitosCorte';
import { NO_CELULAR } from '../../../noCelular';
import { pontoDoVideo, saltar, vaiSaltar } from '../../../saltoNoVideo';
import { ENTRADA_CONTINUA } from '../../../sobreposicoes';

/** Identifica um replay ou um congelar já tocado nesta passada da prévia. */
const chaveDoEfeito = e => `${e.tipo}:${e.inicio}`;

/**
 * A prévia instantânea tocando: segue o player do original quadro a quadro e aplica o que muda o tempo (ritmo, pulo do
 * pedaço removido, volta do replay, pausa do congelar, fim no To Be Continued com a música). ``video`` e ``musica`` vão nos
 * elementos da aba.
 */
export function usePreviaEfeitos({ efeitos, inicio, fim, visivel }) {
  const video = useRef(null);
  // Música do To Be Continued: toca de modo que o ápice caia no congelamento.
  const musica = useRef(null);
  const [agora, setAgora] = useState(inicio);
  // Replay e congelar na prévia: o que já tocou nesta passada, o replay em curso e até quando a imagem fica parada.
  const [modo, setModo] = useState(null);
  const feitos = useRef(new Set());
  const replayAtual = useRef(null);
  const congeladoAte = useRef(0);
  const fimContinua = useRef(false);
  const ultimo = useRef(inicio);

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
      if (el && !el.paused && !vaiSaltar(el)) {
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
    if (video.current) saltar(video.current, destino);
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
    const ponto = pontoDoVideo(el);
    if (ponto >= fim - 0.05 || ponto < inicio) { saltar(el, inicio); recomecar(inicio); }
    if (congeladoAte.current) { congeladoAte.current = 0; fimContinua.current = false; setModo(null); }
    if (musica.current) {
      delete musica.current.dataset.tocando;
      // O iPhone só deixa um som começar sozinho depois de um play feito no toque da pessoa: este vale pelo da virada.
      if (NO_CELULAR && musica.current.paused) { musica.current.play()?.catch(() => {}); musica.current.pause(); }
    }
    el.play().catch(() => {});
  };
  const pausar = () => {
    if (congeladoAte.current) { congeladoAte.current = 0; fimContinua.current = false; setModo(null); }
    musica.current?.pause();
    video.current?.pause();
  };
  // Com o dedo arrastando a agulha, o vídeo espera parado; ao soltar, continua de onde ela ficou.
  const esperando = useRef(false);
  const segurar = () => {
    if (!video.current || video.current.paused) return;
    esperando.current = true;
    pausar();
  };
  const soltar = () => {
    if (!esperando.current) return;
    esperando.current = false;
    if (video.current && pontoDoVideo(video.current) < fim - 0.05) tocar();
  };
  const aoSaltar = () => { if (video.current && !vaiSaltar(video.current)) setAgora(video.current.currentTime); };
  return { video, musica, agora, aoSaltar, modo, irPara, tocar, pausar, segurar, soltar };
}
