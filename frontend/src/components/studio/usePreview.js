import { useEffect, useState } from 'react';
import { apiFetch } from '../../api';

/** Pede ao backend o preview do vídeo escolhido, um segundo depois da última mudança, e devolve o que o
 *  StudioCropper precisa saber: se está buscando, quando ficou pronto e o erro do pedido. */
export function usePreview(entrada) {
  const [carregandoPreview, setCarregandoPreview] = useState(false);
  const [previewPronto, setPreviewPronto] = useState(0);
  // O pedido do preview falhou (app sem resposta, entrada recusada): o estúdio avisa na hora, sem esperar.
  const [erroPreview, setErroPreview] = useState('');
  useEffect(() => {
    if (!entrada.trim()) return undefined;
    // Trocar de vídeo no meio do pedido: a resposta do anterior não vale para o novo.
    let valendo = true;
    const timer = setTimeout(async () => {
      try {
        setCarregandoPreview(true);
        setPreviewPronto(0);
        setErroPreview('');
        await apiFetch('/gerar-preview', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ entrada })
        });
        if (valendo) setPreviewPronto(Date.now());
      } catch (err) {
        if (valendo) setErroPreview(err.message);
      } finally {
        if (valendo) setCarregandoPreview(false);
      }
    }, 1000);
    return () => { valendo = false; clearTimeout(timer); setCarregandoPreview(false); setErroPreview(''); };
  }, [entrada]);
  return { carregandoPreview, previewPronto, erroPreview };
}
