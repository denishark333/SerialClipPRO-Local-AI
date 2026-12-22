import React, { useEffect, useState } from 'react';
import { apiFetch } from '../../api';
import { useI18n } from '../../i18n/useI18n';
import { avisarMudancaDaIA } from '../../useEstadoOllama';
import { useTrocaPorAba } from '../../useTrocaPorAba';
import { BotaoComoFunciona } from '../studio/LupaWebcam';
import { AbasEmUso } from './AbasEmUso';
import { IaPorChave } from './IaPorChave';

// As frases do formulário da chave que mudam aqui; as outras são as mesmas da IA da curadoria.
const TEXTOS = Object.fromEntries(['paraQuem', 'funcionou', 'removerEmUso', 'notas.oQueMuda', 'notas.naoRepete', 'notas.voltar']
  .map(nome => [nome, `passos.transcricao.${nome}`]));
const NOTAS = ['oQueMuda', 'naoRepete', 'ondeFica', 'voltar'];

/**
 * Painel de uma aba. Ao lado do card da IA (coluna larga), a aba fechada guarda o lugar, invisível: os dois cards
 * não mudam de altura ao trocar de aba. Um sobre o outro, ela some, para não deixar um vão na página.
 */
function Painel({ id, aba, children }) {
  const fechado = aba !== id;
  return (
    <div id={`painel-fala-${id}`} role="tabpanel" aria-labelledby={`aba-fala-${id}`} aria-hidden={fechado} inert={fechado}
      className={`col-start-1 row-start-1 min-w-0 flex-col gap-3 ${fechado ? 'invisible hidden @min-[1040px]:flex' : 'flex'}`}>
      {children}
    </div>
  );
}

/** Quem transforma a fala em texto: o Whisper deste PC (padrão) ou um serviço na nuvem com a chave da pessoa. */
export function CartaoTranscricao({ className }) {
  const { t, idioma } = useI18n();
  const [info, setInfo] = useState(null);
  const [abaEscolhida, setAba] = useState(null);
  const [erroLeitura, setErroLeitura] = useState('');
  const { erro: erroTroca, trocar } = useTrocaPorAba('/transcricao/provedor', info, receber);

  // Os nomes e as descrições dos modelos vêm do backend no idioma da interface.
  useEffect(() => {
    let valendo = true;
    apiFetch('/transcricao').then(r => r.json()).then(dados => { if (valendo) setInfo(dados); })
      .catch(e => { if (valendo) setErroLeitura(e.message); });
    return () => { valendo = false; };
  }, [idioma]);

  const emUso = !info ? null : info.provedor === 'local' ? 'local' : 'nuvem';
  const aba = abaEscolhida || emUso || 'local';

  function receber(dados) { setInfo(dados); avisarMudancaDaIA(); }

  /** Abrir uma aba passa a usar quem está nela. Sem chave guardada, a da nuvem só mostra como começar. */
  function abrirAba(id) {
    setAba(id); setErroLeitura('');
    trocar(dados => (id === 'local' ? 'local' : dados.servicos.find(s => s.chave_final)?.id));
  }

  return (
    <section aria-labelledby="titulo-transcricao" className={className}>
      {/* A mesma altura do cabeçalho do card da IA, e a explicação só depois das abas: lado a lado, os títulos e
          as abas dos dois ficam na mesma linha. */}
      <div className="flex min-h-9 items-center gap-2">
        <h3 id="titulo-transcricao" className="mr-auto text-base font-bold text-slate-200">{t('passos.transcricao.titulo')}</h3>
        <BotaoComoFunciona secao="transcricao" className="shrink-0" />
      </div>
      <AbasEmUso grupo="fala" rotulo={t('passos.transcricao.titulo')} aba={aba} onAba={abrirAba} emUso={emUso}
        abas={['local', 'nuvem'].map(id => ({ id, nome: t(`passos.transcricao.abas.${id}`) }))} />
      <p role="alert" className="text-amber-400 empty:hidden">{erroTroca || erroLeitura}</p>
      <p className="text-slate-400">{t('passos.transcricao.oQueE')}</p>
      <div className="grid flex-1">
        <Painel id="local" aba={aba}><p className="text-slate-300">{t('passos.transcricao.noPc')}</p></Painel>
        <Painel id="nuvem" aba={aba}>
          {info && <IaPorChave servicos={info.servicos} inicial={info.provedor} provedor={info.provedor} rota="/transcricao/servico"
            textos={TEXTOS} notas={NOTAS} onMudou={dados => { setAba('nuvem'); receber(dados); }} />}
        </Painel>
      </div>
    </section>
  );
}
