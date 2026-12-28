import { useEffect, useState } from 'react';
import { apiFetch } from '../../api';
import { FONTE_PINCEL, alturaDeTras, blocoDaFrente, corDe, fonteDe, legendasDoPlano } from '../../falaNaCena';
import { medir, useFontePronta } from '../../medidaDoTexto';

/** Tempo sem mexer em nada antes de pedir o plano, e entre uma pergunta e outra enquanto o app olha onde a pessoa está (ms). */
const ESPERA = 250;
const INTERVALO = 600;

/**
 * O plano da legenda Fala na cena para o corte aberto: onde cada palavra fica, como no vídeo final. Quem decide é o app; a tela pede
 * de novo quando algo muda (a Marca do Canal também) e, enquanto não chega, continua com o anterior. ``enquadramento``: o mudado na
 * Revisão (config), ou null.
 * Devolve { frases, janelas, altura e pedidas (as do pedido), pronto, progresso } ou null.
 */
export function useFalaNaCena({ corte, enquadramento, aparencia, ativo }) {
  const [plano, setPlano] = useState(null);
  const altura = corte.altura_legenda ?? null;
  const pedido = JSON.stringify({ legendas: legendasDoPlano(corte.legendas), inicio: corte.inicio_corte, fim: corte.fim_corte, altura_legenda: altura, enquadramento });
  useEffect(() => {
    if (!ativo) return undefined;
    const controle = new AbortController();
    let espera;
    const perguntar = async () => {
      try {
        const resposta = await apiFetch(`/revisao/clips/${corte.id}/fala`, { method: 'POST', signal: controle.signal,
          headers: { 'Content-Type': 'application/json' }, body: pedido });
        const novo = await resposta.json();
        const { altura_legenda, legendas } = JSON.parse(pedido);
        setPlano({ ...novo, altura: altura_legenda, pedidas: legendas, corte: corte.id });
        if (!novo.pronto) espera = setTimeout(perguntar, INTERVALO);
      } catch { /* uma legenda pela metade, ou o app fechando: vale o plano anterior */ }
    };
    espera = setTimeout(perguntar, ESPERA);
    return () => { controle.abort(); clearTimeout(espera); };
  }, [pedido, ativo, corte.id, aparencia]);
  return ativo && plano?.corte === corte.id ? plano : null;
}

/** O instante do vídeo, quadro a quadro enquanto ele toca; null em pausa. */
export function useInstante(video, tocando) {
  const [agora, setAgora] = useState(null);
  useEffect(() => {
    if (!tocando) return undefined;
    let pedido = requestAnimationFrame(function andar() {
      setAgora(video.current?.currentTime ?? 0);
      pedido = requestAnimationFrame(andar);
    });
    return () => { cancelAnimationFrame(pedido); setAgora(null); };
  }, [tocando, video]);
  return agora;
}

/** As medidas do exemplo da simulação da Marca do Canal; ``bloco.total``: a altura do bloco da frente, em pixels do corte. */
export function useFalaDeExemplo(aparencia, [antes, palavra, depois]) {
  const fonte = fonteDe(aparencia?.fonte_legenda);
  const prontas = [useFontePronta(fonte), useFontePronta(FONTE_PINCEL)].every(Boolean);
  const escala = (aparencia?.tamanho_legenda || 100) / 100;
  const grandes = [palavra, depois].map(texto => texto.toUpperCase());
  const { maiuscula, larguras } = medir(fonte, grandes);
  const pincel = medir(FONTE_PINCEL, [antes]);
  return { prontas, fonte, cor: corDe(aparencia), antes, grandes, maiuscula, pincel,
    bloco: blocoDaFrente(pincel.larguras[0], larguras[0], escala), deTras: alturaDeTras(larguras[1], escala) };
}
