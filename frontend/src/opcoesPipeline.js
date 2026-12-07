// Opções e limites do pipeline, iguais aos do backend (api/models.py, PipelineRequest): a tela e as
// escolhas lembradas usam a mesma regra que o Iniciar vai conferir.
export const IDIOMAS_LIVE = ['pt', 'en', 'es', 'fr', 'de', 'it', 'ja', 'ko', 'auto'];
export const MODOS_CURADORIA = ['hibrido', 'contexto', 'picos'];
export const ORIGENS = ['arquivo', 'url'];
export const PLATAFORMAS_LINK = ['youtube', 'twitch', 'kick'];
export const LIMITE_CORTES = { minimo: 1, maximo: 50, padrao: 50 };
export const LIMITE_AMOSTRAS = { minimo: 10, maximo: 80, padrao: 40 };
export const TAMANHO_TEXTO = 500;
