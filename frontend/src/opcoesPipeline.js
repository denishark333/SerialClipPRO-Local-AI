// Opções e limites do pipeline, iguais aos do backend (api/models.py, PipelineRequest): a tela e as
// escolhas lembradas usam a mesma regra que o Iniciar vai conferir.
export const IDIOMAS_LIVE = ['pt', 'en', 'es', 'fr', 'de', 'it', 'ja', 'ko', 'auto'];
export const MODOS_CURADORIA = ['hibrido', 'contexto', 'picos'];
export const ORIGENS = ['arquivo', 'url'];
export const PLATAFORMAS_LINK = ['youtube', 'twitch', 'kick'];
export const LIMITE_CORTES = { minimo: 1, maximo: 50, padrao: 50 };
export const LIMITE_AMOSTRAS = { minimo: 10, maximo: 80, padrao: 40 };
export const TAMANHO_TEXTO = 500;

// Domínios de cada plataforma, iguais aos do backend (core/plataformas.py); os subdomínios contam junto.
const DOMINIOS = { youtube: ['youtube.com', 'youtu.be'], twitch: ['twitch.tv'], kick: ['kick.com'] };

function hostDoLink(texto) {
  try { return new URL(texto).hostname.toLowerCase(); } catch { return ''; }
}

// A plataforma de um link colado pelo endereço do site, nunca por um pedaço do texto; undefined se não é de nenhuma.
// Um link sem "https://" (como "youtube.com/watch?v=...") também é reconhecido: o backend completa o endereço.
export function plataformaDoLink(texto) {
  const limpo = String(texto ?? '').trim().replace(/^["']+|["']+$/g, '').trim();
  if (!limpo) return undefined;
  const host = /^[a-z][a-z0-9+.-]*:\/\//i.test(limpo) ? hostDoLink(limpo) : hostDoLink(`https://${limpo}`);
  return PLATAFORMAS_LINK.find(id => DOMINIOS[id].some(dominio => host === dominio || host.endsWith(`.${dominio}`)));
}
