import { useEffect, useState } from 'react';

// Escolhas lembradas neste navegador (no app, o perfil do WebView, que o Limpar cache não apaga).
// Cada uma passa por um normalizador na leitura: um valor de versão antiga, editado ou fora do limite
// volta ao padrão, em vez de chegar ao backend e ser recusado no Iniciar.

/** Valor guardado, já conferido; sem valor, ou com um que não serve, o padrão. */
export function lerPreferencia(chave, padrao, normalizar = valor => valor) {
  try {
    const bruto = window.localStorage.getItem(chave);
    if (bruto === null) return padrao;
    const valor = normalizar(bruto);
    return valor === undefined ? padrao : valor;
  } catch { return padrao; }
}

export function salvarPreferencia(chave, valor) {
  try { window.localStorage.setItem(chave, String(valor)); } catch { /* armazenamento indisponível */ }
}

/** useState que começa no valor lembrado e guarda cada mudança. */
export function usePreferencia(chave, padrao, normalizar) {
  const [valor, setValor] = useState(() => lerPreferencia(chave, padrao, normalizar));
  useEffect(() => { salvarPreferencia(chave, valor); }, [chave, valor]);
  return [valor, setValor];
}

/** Normalizadores: devolvem o valor no tipo certo ou ``undefined`` (vale o padrão). */
export const so = {
  inteiro: (minimo, maximo) => bruto => {
    const numero = Number(bruto);
    return bruto.trim() !== '' && Number.isInteger(numero) && numero >= minimo && numero <= maximo ? numero : undefined;
  },
  numero: (minimo, maximo = Infinity) => bruto => {
    const numero = Number(bruto);
    return bruto.trim() !== '' && Number.isFinite(numero) && numero >= minimo && numero <= maximo ? numero : undefined;
  },
  opcao: opcoes => bruto => (opcoes.includes(bruto) ? bruto : undefined),
  texto: maximo => bruto => bruto.slice(0, maximo),
  // Versões antigas guardavam '1' / ''.
  booleano: bruto => bruto === 'true' || bruto === '1',
};
