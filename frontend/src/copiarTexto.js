/**
 * Copia um texto para a área de transferência. Usa a API do navegador e, se ela não estiver
 * disponível ou recusar, o método antigo (um campo invisível + "copiar"), que o WebView2 aceita.
 * Devolve true se copiou.
 */
export async function copiarTexto(texto, { nav = globalThis.navigator, doc = globalThis.document } = {}) {
  try {
    if (nav?.clipboard?.writeText) {
      await nav.clipboard.writeText(texto);
      return true;
    }
  } catch {
    // Sem permissão ou sem foco: tenta o método antigo abaixo.
  }
  if (!doc?.createElement) return false;
  const campo = doc.createElement('textarea');
  campo.value = texto;
  campo.setAttribute('readonly', '');
  campo.style.position = 'fixed';
  campo.style.opacity = '0';
  doc.body.appendChild(campo);
  try {
    campo.select();
    return Boolean(doc.execCommand?.('copy'));
  } catch {
    return false;
  } finally {
    campo.remove();
  }
}
