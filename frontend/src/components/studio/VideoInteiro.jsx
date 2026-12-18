import React from 'react';

import { useI18n } from '../../i18n/useI18n';
import { TEMPLATES_VERTICAL, medidasDoTemplate, templateVertical } from '../../templatesVertical';
import { RecorteMidia } from './RecorteMidia';

// Corte vertical sem o Modo Estúdio: preencher a tela (as laterais saem), o vídeo inteiro no meio,
// com fundo desfocado ou preto (mesma montagem de compor_inteiro, em core/composition.py), ou um
// template: o vídeo inteiro menor numa moldura lisa (compor_template).

const BOTAO = 'rounded-lg px-3 py-1.5 text-xs font-bold transition';
const BOTAO_ATIVO = 'bg-gradient-to-r from-[#9333ea]/40 to-[#00ffff]/25 text-forte shadow';
const BOTAO_INATIVO = 'text-slate-400 hover:bg-card hover:text-slate-200';

/** Grupo de opções do Modo Estúdio (uma escolha só): o padrão dos seletores do app, usado também no Editor. */
export function Opcoes({ rotulo, opcoes, valor, onEscolher, empilhado, pequeno = false, apagado = false }) {
  return (
    <div role="radiogroup" aria-label={rotulo} aria-disabled={apagado || undefined}
      className={`flex gap-1 rounded-xl border border-linha-fraca bg-trilho/80 p-1 transition-opacity ${empilhado ? 'flex-col' : 'items-center'} ${apagado ? 'pointer-events-none opacity-35' : ''}`}>
      {opcoes.map(([chave, texto]) => (
        <button key={chave} type="button" role="radio" aria-checked={valor === chave} disabled={apagado} onClick={() => onEscolher(chave)}
          className={`${BOTAO} ${empilhado ? '' : 'flex-1'} ${pequeno ? 'py-1 text-[11px]' : ''} ${valor === chave ? BOTAO_ATIVO : BOTAO_INATIVO}`}>
          {texto}
        </button>
      ))}
    </div>
  );
}

export function SeletorVertical({ vertical, fundo, atualizar, empilhado = false }) {
  const { t } = useI18n();
  return (
    <div className="flex flex-col gap-2">
      <Opcoes rotulo={t('estudio.enquadramentoVertical')} empilhado={empilhado}
        opcoes={[['preencher', t('estudio.preencher')], ['inteiro', t('estudio.inteiro')], ['template', t('estudio.template')]]}
        valor={vertical} onEscolher={chave => atualizar({ vertical: chave })} />
      {/* O fundo só vale no Vídeo inteiro; nos outros modos ele fica apagado, sem sumir, e o layout não pula. */}
      <div className={`flex flex-col gap-1 transition-opacity ${vertical === 'inteiro' ? '' : 'opacity-60'}`}>
        <span className="text-[11px] text-slate-400">{t('estudio.fundo')}</span>
        <Opcoes rotulo={t('estudio.fundo')} pequeno apagado={vertical !== 'inteiro'}
          opcoes={[['desfocado', t('estudio.fundoDesfocado')], ['preto', t('estudio.fundoPreto')]]}
          valor={fundo} onEscolher={chave => atualizar({ fundo: chave })} />
      </div>
    </div>
  );
}

const emPorcentagem = medidas => Object.fromEntries(Object.entries(medidas).map(([lado, valor]) => [lado, `${valor}%`]));

/** A tela 9:16 do template: o fundo (liso ou o vídeo desfocado) e o vídeo inteiro no centro. ``espelho``: na Revisão,
 *  o vídeo segue o player escondido. ``recorte``: a parte da tela mostrada acima do vídeo, ou null. */
export function TelaTemplate({ template, aspecto, mediaUrl, recorte = null, espelho = false, mostrarMidia = true, videoRef, fundoRef, recorteRef, onMediaError }) {
  const modelo = templateVertical(template);
  const medidas = medidasDoTemplate(modelo, aspecto || 16 / 9, recorte);
  return (
    <div data-testid="montagem-template" data-template={modelo.id} className="absolute inset-0" style={{ background: modelo.fundo || '#000' }}>
      {!modelo.fundo && mostrarMidia && (
        <video ref={fundoRef} src={mediaUrl} muted playsInline onError={onMediaError} data-testid="fundo-do-template"
          {...(espelho ? { preload: 'auto', 'data-espelho': true } : { autoPlay: true, loop: true })}
          className="absolute inset-0 h-full w-full scale-110 object-cover blur-[6px] brightness-90" />
      )}
      {mostrarMidia && (
        <video ref={videoRef} src={mediaUrl} muted playsInline onError={onMediaError}
          {...(espelho ? { preload: 'auto', 'data-espelho': true } : { autoPlay: true, loop: true })}
          className="absolute object-fill" style={emPorcentagem(medidas.video)} />
      )}
      {medidas.recorte && (
        <div data-testid="recorte-no-template" className="absolute overflow-hidden" style={emPorcentagem(medidas.recorte)}>
          {mostrarMidia && <RecorteMidia espelho={espelho} box={recorte} mediaUrl={mediaUrl} videoRef={recorteRef} onError={onMediaError} />}
        </div>
      )}
    </div>
  );
}

// O celular do corte vertical nos três modos, sempre no mesmo lugar e do mesmo tamanho: preencher (o
// recorte na posição escolhida), vídeo inteiro (com o fundo) ou o template. As setas, fora do celular,
// passam entre os templates; nos outros modos ficam apagadas. O nome do modo ou do template fica embaixo.
export function CelularVertical({ vertical, template, fundo, foco = 50, aspecto, recorte = null, mostrarMidia, mediaUrl, onMediaError,
  videoRefs, atualizar, larguraCelular }) {
  const { t } = useI18n();
  const [fundoRef, frenteRef, recorteRef] = videoRefs || [];
  const emTemplate = vertical === 'template';
  const modelo = templateVertical(template);
  const indice = TEMPLATES_VERTICAL.indexOf(modelo);
  const total = TEMPLATES_VERTICAL.length;
  const passar = passo => atualizar({ vertical: 'template', template: TEMPLATES_VERTICAL[(indice + passo + total) % total].id });
  const { faixa } = medidasDoTemplate(modelo, aspecto || 16 / 9, recorte);
  const nome = emTemplate ? t(`estudio.templates.${modelo.id}`) : t(vertical === 'inteiro' ? 'estudio.inteiro' : 'estudio.preencher');
  const seta = (passo, rotulo, simbolo) => (
    <button type="button" onClick={() => passar(passo)} aria-label={rotulo} title={rotulo} disabled={!emTemplate || total < 2}
      className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full border border-linha-fraca bg-trilho/80 text-base font-bold leading-none text-slate-200 transition hover:border-cyan-400 hover:text-cyan-200 focus-visible:outline-2 focus-visible:outline-cyan-400 disabled:pointer-events-none disabled:opacity-30">
      {simbolo}
    </button>
  );
  return (
    <div className="flex flex-col items-center gap-1">
      <div className="flex items-center gap-2">
        {seta(-1, t('estudio.templateAnterior'), '‹')}
        <div className={`sempre-escuro relative ${larguraCelular ? '' : 'w-24 '}overflow-hidden rounded-[10px] bg-black outline outline-1 outline-white/70`}
          style={{ aspectRatio: 9 / 16, ...(larguraCelular ? { width: larguraCelular } : {}) }}>
          {emTemplate ? (
            <>
              <TelaTemplate template={modelo.id} aspecto={aspecto} mediaUrl={mediaUrl} mostrarMidia={mostrarMidia}
                recorte={recorte} videoRef={frenteRef} fundoRef={fundoRef} recorteRef={recorteRef} onMediaError={onMediaError} />
              {/* O título no meio da faixa de cima, como no corte. */}
              <span className="absolute left-1/2 -translate-x-1/2 -translate-y-1/2 whitespace-nowrap text-[9px] font-black uppercase"
                style={{ top: `${faixa / 2}%`, color: modelo.texto || '#ffffff', textShadow: modelo.texto ? undefined : '0 0 3px #000, 0 0 3px #000' }}>{t('estudio.tituloAqui')}</span>
            </>
          ) : mostrarMidia && (
            <>
              {vertical === 'inteiro' && fundo !== 'preto' && (
                <video ref={fundoRef} src={mediaUrl} autoPlay loop muted playsInline onError={onMediaError}
                  data-testid="fundo-desfocado" className="absolute inset-0 h-full w-full scale-110 object-cover blur-[6px] brightness-90" />
              )}
              <video ref={frenteRef} src={mediaUrl} autoPlay loop muted playsInline onError={onMediaError}
                className={`absolute inset-0 h-full w-full ${vertical === 'inteiro' ? 'object-contain' : 'object-cover'}`}
                style={vertical === 'inteiro' ? undefined : { objectPosition: `${foco}% 50%` }} />
            </>
          )}
          {/* A legenda: no meio da faixa de baixo no template e no vídeo inteiro; embaixo ao preencher. */}
          <span data-testid="legenda-vertical" className={`absolute left-1/2 -translate-x-1/2 whitespace-nowrap rounded bg-black/60 px-1.5 py-0.5 text-[9px] font-bold text-yellow-300 ${emTemplate ? '-translate-y-1/2' : ''}`}
            style={emTemplate ? { top: `${100 - faixa / 2}%` } : { bottom: '0.75rem' }}>{t('estudio.legendaAqui')}</span>
        </div>
        {seta(1, t('estudio.templateSeguinte'), '›')}
      </div>
      {/* O nome do modo ou do template embaixo: em cima, o celular fica alinhado com o vídeo e as opções. */}
      <span data-testid="nome-vertical" className="text-[10px] font-mono text-slate-300 font-bold uppercase tracking-wider whitespace-nowrap">{nome}</span>
    </div>
  );
}
