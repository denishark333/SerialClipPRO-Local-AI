import { IMAGENS } from '../../../efeitosCorte';

/** A chave da explicação curta de um efeito, ou null se ele não precisa dela. ``toque``: no celular, a que fala em tocar na prévia. */
export function chaveDaDica(efeito, toque = false) {
  if (efeito.tipo === 'velocidade') return efeito.rampa ? 'revisao.efeitos.dicaRampa' : null;
  if (efeito.tipo === 'replay') return 'revisao.efeitos.dicaReplay';
  if (efeito.tipo === 'congelar') return 'revisao.efeitos.dicaCongelar';
  if (IMAGENS.includes(efeito.tipo)) return toque ? 'revisao.efeitos.dicaPontoToque' : `revisao.efeitos.dicaPonto_${efeito.tipo}`;
  if (efeito.tipo === 'texto') return 'revisao.efeitos.dicaTexto';
  if (efeito.tipo === 'animado') return toque ? 'revisao.efeitos.dicaAnimadoToque' : 'revisao.efeitos.dicaAnimado';
  return null;
}

/** O efeito tem a coluna de explicações ao lado das opções (o To Be Continued tem uma própria). */
export const temExplicacao = efeito => efeito.tipo === 'continua' || chaveDaDica(efeito) !== null;
