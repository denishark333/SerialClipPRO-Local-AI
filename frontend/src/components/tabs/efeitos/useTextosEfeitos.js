import { useI18n } from '../../../i18n/useI18n';

/** Como a aba escreve um tempo (a partir do começo do corte), um número e o nome de um efeito. */
export function useTextosEfeitos(inicio) {
  const { t } = useI18n();
  const relativo = segundos => `${Math.max(0, segundos - inicio).toFixed(1).replace('.', t('revisao.efeitos.decimal'))} s`;
  const numero = valor => String(valor).replace('.', t('revisao.efeitos.decimal'));
  const nome = tipo => t(`revisao.efeitos.tipos.${tipo}.nome`);
  return { t, relativo, numero, nome };
}
