import { useEffect, useState } from 'react';
import { apiFetch } from './api';
import { ouvirMudancaDaIA } from './useEstadoOllama';

/** O serviço que transcreve na nuvem ("Groq"), ou null quando a transcrição é neste PC. */
export function useTranscricaoNuvem() {
  const [servico, setServico] = useState(null);
  useEffect(() => {
    let ativo = true;
    const conferir = () => apiFetch('/transcricao/estado').then(r => r.json())
      .then(dados => { if (ativo) setServico(dados?.servico || null); })
      .catch(() => { /* backend fora do ar: o app já avisa */ });
    conferir();
    const pararDeOuvir = ouvirMudancaDaIA(conferir);
    return () => { ativo = false; pararDeOuvir(); };
  }, []);
  return servico;
}
