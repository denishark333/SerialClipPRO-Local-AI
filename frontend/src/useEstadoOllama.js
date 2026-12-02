import { useEffect, useState } from 'react';
import { apiFetch } from './api';

// De quanto em quanto tempo (ms) o app confere o Ollama; também confere ao voltar para a janela.
const INTERVALO = 15000;

/**
 * Se a curadoria tem como rodar: 'ativo' (Ollama responde e o modelo escolhido está instalado),
 * 'fechado', 'modeloAusente' ou null enquanto a primeira consulta não volta (ou o backend está fora).
 * Uma fonte só para o cabeçalho e o painel Hardware & Pastas, para os dois nunca se contradizerem.
 */
export function useEstadoOllama() {
  const [estado, setEstado] = useState(null);
  useEffect(() => {
    let ativo = true;
    const conferir = async () => {
      try {
        const dados = await (await apiFetch('/ia/estado')).json();
        if (ativo) setEstado(!dados.ollama_online ? 'fechado' : dados.modelo_instalado ? 'ativo' : 'modeloAusente');
      } catch {
        if (ativo) setEstado(null);
      }
    };
    conferir();
    const timer = setInterval(conferir, INTERVALO);
    const aoVoltar = () => { if (document.visibilityState === 'visible') conferir(); };
    window.addEventListener('focus', aoVoltar);
    document.addEventListener('visibilitychange', aoVoltar);
    return () => {
      ativo = false;
      clearInterval(timer);
      window.removeEventListener('focus', aoVoltar);
      document.removeEventListener('visibilitychange', aoVoltar);
    };
  }, []);
  return estado;
}
