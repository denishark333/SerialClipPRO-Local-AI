import { API_BASE_URL } from './api';

/** Manda a falha para o errors.log do app; sem isso, um erro de tela não deixaria rastro para diagnóstico. */
export function registrarErroDaTela(erro, info, onde) {
  try {
    fetch(`${API_BASE_URL}/interface/erro`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        mensagem: String(erro?.message ?? erro).slice(0, 1000),
        onde: String(onde || 'app').slice(0, 100),
        pilha: `${erro?.stack || ''}\n${info?.componentStack || ''}`.trim().slice(0, 6000),
      }),
    }).catch(() => { /* o app pode estar fechando: a tela de erro aparece do mesmo jeito */ });
  } catch { /* idem */ }
}
