import React from 'react';
import { useI18n } from '../../i18n/useI18n';
import { useTranscricaoNuvem } from '../../useTranscricaoNuvem';
import { USO_DO_CHATGPT } from '../tabs/IaPorConta';

const IA_FORA = ['chaveAtiva', 'nuvemAtiva', 'contaAtiva'];

/**
 * Perto do Iniciar: o que sai do PC com a IA e a transcrição escolhidas. Sem nada fora do PC, não aparece.
 * `usaIa`: falso em Meus trechos, onde a IA não participa. `guardarLugar` deixa o aviso da IA invisível nesse
 * caso, para o Iniciar não pular ao trocar de modo.
 */
export function AvisoForaDoPc({ estadoOllama, usaIa = true, guardarLugar = false }) {
  const { t } = useI18n();
  const transcricao = useTranscricaoNuvem();
  const iaFora = IA_FORA.includes(estadoOllama);
  if (!transcricao && (!iaFora || (!usaIa && !guardarLugar))) return null;
  const escondido = !transcricao && !usaIa;
  return (
    <p aria-hidden={escondido} inert={escondido} className={`text-center text-xs text-amber-200/90 ${escondido ? 'invisible' : ''}`}>
      {transcricao ? t(iaFora && usaIa ? 'pipeline.transcricaoForaDoPc.comIa' : 'pipeline.transcricaoForaDoPc.so', { nome: transcricao })
        : t(`pipeline.iaForaDoPc.${estadoOllama}`)}
      {estadoOllama === 'contaAtiva' && (usaIa || escondido) && <>{' '}<a href={USO_DO_CHATGPT} target="_blank" rel="noopener noreferrer"
        className="underline hover:text-forte">{t('passos.conta.gerenciar')}</a></>}
    </p>
  );
}
