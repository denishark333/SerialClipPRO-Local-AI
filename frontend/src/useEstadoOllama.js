import { useEffect, useState } from 'react';
import { apiFetch } from './api';

// De quanto em quanto tempo (ms) o app confere o Ollama; também confere ao voltar para a janela.
const INTERVALO = 15000;
const MUDOU = 'clippro:ia-mudou';

/** A pessoa trocou de IA em Primeiros Passos: o cabeçalho e o painel conferem na hora. */
export const avisarMudancaDaIA = () => window.dispatchEvent(new Event(MUDOU));

/** Chama ``aoMudar`` a cada troca de IA; devolve a função que para de ouvir. */
export function ouvirMudancaDaIA(aoMudar) {
  window.addEventListener(MUDOU, aoMudar);
  return () => window.removeEventListener(MUDOU, aoMudar);
}

// IA por API Key ou conta: aqui só se sabe se ela está guardada; chamar o serviço gastaria a cota da pessoa.
function situacao(dados) {
  if (dados.servico) return dados.conta ? (dados.pronto ? 'contaAtiva' : 'semConta') : dados.pronto ? 'chaveAtiva' : 'semChave';
  return !dados.ollama_online ? 'fechado' : !dados.modelo_instalado ? 'modeloAusente' : dados.nuvem ? 'nuvemAtiva' : 'ativo';
}

/**
 * Se a curadoria tem como rodar: 'ativo' (Ollama responde e o modelo escolhido está instalado),
 * 'fechado', 'modeloAusente', 'nuvemAtiva' (modelo da nuvem do Ollama), 'chaveAtiva' ou 'semChave' (IA por API Key),
 * 'contaAtiva' ou 'semConta' (plano do ChatGPT), ou null enquanto a primeira consulta não volta (ou o backend está fora).
 * Uma fonte só para o cabeçalho e o painel Hardware & Pastas, para os dois nunca se contradizerem.
 */
export function useEstadoOllama() {
  const [estado, setEstado] = useState(null);
  useEffect(() => {
    let ativo = true;
    const conferir = async () => {
      try {
        const dados = await (await apiFetch('/ia/estado')).json();
        if (ativo) setEstado(situacao(dados));
      } catch {
        if (ativo) setEstado(null);
      }
    };
    conferir();
    const timer = setInterval(conferir, INTERVALO);
    const aoVoltar = () => { if (document.visibilityState === 'visible') conferir(); };
    const pararDeOuvir = ouvirMudancaDaIA(conferir);
    window.addEventListener('focus', aoVoltar);
    document.addEventListener('visibilitychange', aoVoltar);
    return () => {
      ativo = false;
      clearInterval(timer);
      pararDeOuvir();
      window.removeEventListener('focus', aoVoltar);
      document.removeEventListener('visibilitychange', aoVoltar);
    };
  }, []);
  return estado;
}
