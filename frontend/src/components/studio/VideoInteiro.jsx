import React from 'react';

import { useI18n } from '../../i18n/useI18n';

// Corte vertical sem o Modo Estúdio: preencher a tela (as laterais saem) ou o vídeo inteiro no meio,
// com fundo desfocado ou preto (mesma montagem de compor_inteiro, em core/composition.py).

const BOTAO = 'rounded-lg px-3 py-1.5 text-xs font-bold transition';
const BOTAO_ATIVO = 'bg-gradient-to-r from-[#9333ea]/40 to-[#00ffff]/25 text-forte shadow';
const BOTAO_INATIVO = 'text-slate-400 hover:bg-card hover:text-slate-200';

function Opcoes({ rotulo, opcoes, valor, onEscolher, empilhado, pequeno = false }) {
  return (
    <div role="radiogroup" aria-label={rotulo}
      className={`flex gap-1 rounded-xl border border-linha-fraca bg-trilho/80 p-1 ${empilhado ? 'flex-col' : 'items-center'}`}>
      {opcoes.map(([chave, texto]) => (
        <button key={chave} type="button" role="radio" aria-checked={valor === chave} onClick={() => onEscolher(chave)}
          className={`${BOTAO} ${empilhado ? '' : 'flex-1'} ${pequeno ? 'py-1 text-[11px]' : ''} ${valor === chave ? BOTAO_ATIVO : BOTAO_INATIVO}`}>
          {texto}
        </button>
      ))}
    </div>
  );
}

export function SeletorVertical({ inteiro, fundo, atualizar, empilhado = false }) {
  const { t } = useI18n();
  return (
    <div className="flex flex-col gap-2">
      <Opcoes rotulo={t('estudio.enquadramentoVertical')} empilhado={empilhado}
        opcoes={[['preencher', t('estudio.preencher')], ['inteiro', t('estudio.inteiro')]]}
        valor={inteiro ? 'inteiro' : 'preencher'} onEscolher={chave => atualizar({ inteiro: chave === 'inteiro' })} />
      {inteiro && (
        <div className="flex flex-col gap-1">
          <span className="text-[11px] text-slate-400">{t('estudio.fundo')}</span>
          <Opcoes rotulo={t('estudio.fundo')} pequeno
            opcoes={[['desfocado', t('estudio.fundoDesfocado')], ['preto', t('estudio.fundoPreto')]]}
            valor={fundo} onEscolher={chave => atualizar({ fundo: chave })} />
        </div>
      )}
    </div>
  );
}

// Celular com a montagem do vídeo inteiro: o vídeo no meio e o fundo em cima e embaixo.
export function CelularInteiro({ mostrarMidia, mediaUrl, onMediaError, videoRefs, fundo, larguraCelular }) {
  const { t } = useI18n();
  const [fundoRef, frenteRef] = videoRefs;
  return (
    <div className="flex flex-col items-center gap-1">
      <span className="text-[10px] font-mono text-slate-300 font-bold uppercase tracking-wider whitespace-nowrap">{t('estudio.inteiro')}</span>
      <div className={`sempre-escuro relative ${larguraCelular ? '' : 'w-24 '}overflow-hidden rounded-[10px] bg-black outline outline-1 outline-white/70`}
        style={{ aspectRatio: 9 / 16, ...(larguraCelular ? { width: larguraCelular } : {}) }}>
        {mostrarMidia && fundo !== 'preto' && (
          <video ref={fundoRef} src={mediaUrl} autoPlay loop muted playsInline onError={onMediaError}
            data-testid="fundo-desfocado" className="absolute inset-0 h-full w-full scale-110 object-cover blur-[6px] brightness-90" />
        )}
        {mostrarMidia && (
          <video ref={frenteRef} src={mediaUrl} autoPlay loop muted playsInline onError={onMediaError}
            className="absolute inset-0 h-full w-full object-contain" />
        )}
        {/* A legenda sai embaixo, na faixa do fundo. */}
        <span className="absolute bottom-3 left-1/2 -translate-x-1/2 whitespace-nowrap rounded bg-black/60 px-1.5 py-0.5 text-[9px] font-bold text-yellow-300">{t('estudio.legendaAqui')}</span>
      </div>
    </div>
  );
}
