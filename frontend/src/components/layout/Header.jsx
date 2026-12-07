import React, { useEffect, useState } from 'react';
import { apiFetch } from '../../api';
import { useDialog } from './useDialog';
import { version } from '../../../../version.json';
import { useI18n } from '../../i18n/useI18n';
import { AtualizacaoDialog } from './AtualizacaoDialog';

export function Header({ estadoOllama = null }) {
  const { notify } = useDialog();
  const { t } = useI18n();
  const indisponivel = estadoOllama === 'fechado' || estadoOllama === 'modeloAusente';
  const modeloAusente = estadoOllama === 'modeloAusente';
  const [atualizacaoAberta, setAtualizacaoAberta] = useState(false);
  // Versão nova encontrada pela verificação silenciosa (null = nenhuma ou ainda não conferido).
  const [novaVersao, setNovaVersao] = useState(null);
  useEffect(() => {
    let ativo = true;
    const conferir = async () => {
      try {
        const info = await (await apiFetch('/atualizacao/verificar')).json();
        if (ativo) setNovaVersao(info.disponivel ? info.ultima : null);
      } catch { /* Sem internet ou GitHub fora: o botão só fica no estado normal. */ }
    };
    // Ao abrir o app e depois a cada 6 horas, sem avisos: só o botão muda quando há versão nova.
    const primeira = setTimeout(conferir, 5000);
    const repetir = setInterval(conferir, 6 * 60 * 60 * 1000);
    return () => { ativo = false; clearTimeout(primeira); clearInterval(repetir); };
  }, []);
  const donations = [
    ['pix', t('cabecalho.doarPix'), 'https://livepix.gg/serialhealer'],
    ['paypal', t('cabecalho.doarPaypal'), 'https://www.paypal.com/donate/?business=6KXEQHVYHLLQ8&no_recurring=0&item_name=Host%2FVPS&currency_code=BRL'],
    ['kofi', t('cabecalho.doarKofi'), 'https://ko-fi.com/serialhealer'],
  ];
  return (
    <header className="mb-3 border-b border-[#1b1528] pb-4 flex flex-wrap gap-4 items-center justify-between w-full mx-auto">
      <div className="flex items-center gap-4">
        <div className="relative w-12 h-12 rounded-full p-[2px] bg-gradient-to-tr from-[#b3ff33] via-[#9333ea] to-[#00ffff] shadow-[0_0_15px_rgba(147,51,234,0.4)] flex-shrink-0">
          <img 
            src="https://static-cdn.jtvnw.net/jtv_user_pictures/96fca220-b708-41a9-aef9-79acd713e459-profile_image-70x70.png" 
            alt="SerialHealer Logo" 
            className="w-full h-full object-cover rounded-full bg-black"
          />
        </div>
        <div>
          <h1 className="text-2xl font-black tracking-wider text-transparent bg-clip-text bg-gradient-to-r from-[#b3ff33] via-[#9333ea] to-[#00ffff] drop-shadow-[0_2px_10px_rgba(147,51,234,0.3)]">
            Serial ClipPRO - LOCAL AI
          </h1>
          <span className="mt-1 flex flex-wrap items-center gap-2">
            <span className="inline-block rounded-full border border-purple-500/40 bg-purple-950/40 px-2 py-0.5 text-xs font-mono text-cyan-300">{t('cabecalho.versao', { versao: version })}</span>
            {/* Cinza e discreto por padrão; aceso (lima, com ponto pulsando) quando há versão nova. */}
            <button type="button" onClick={() => setAtualizacaoAberta(true)}
              className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-semibold transition-colors focus-visible:outline focus-visible:outline-cyan-300 ${novaVersao
                ? 'border-lime-400/70 bg-lime-950/40 text-lime-300 shadow-[0_0_12px_rgba(179,255,51,0.35)] hover:bg-lime-900/40'
                : 'border-slate-600 text-slate-300 hover:border-slate-400 hover:text-white'}`}>
              {novaVersao && <span aria-hidden="true" className="h-2 w-2 rounded-full bg-lime-300 animate-pulse" />}
              {novaVersao ? t('cabecalho.atualizacaoDisponivel', { versao: novaVersao }) : t('cabecalho.verificarAtualizacoes')}
            </button>
          </span>
          <p className="text-slate-400 text-xs font-mono mt-0.5">{t('cabecalho.subtitulo')}</p>
        </div>
      </div>

      <div className="flex flex-col gap-3 items-end">
      {/* O mesmo estado do painel Hardware & Pastas: antes, o indicador ficava verde mesmo com o Ollama fechado. */}
      <div role="status" className={`flex items-center gap-2 bg-[#0a0712] px-4 py-2 rounded-xl border text-xs font-mono ${modeloAusente ? 'border-amber-400/80' : indisponivel ? 'border-red-500/80' : 'border-[#1b1528]'}`}>
        <span className={`w-2.5 h-2.5 rounded-full ${estadoOllama === 'ativo' ? 'bg-[#b3ff33] animate-pulse' : modeloAusente ? 'bg-amber-400' : indisponivel ? 'bg-red-500' : 'bg-slate-500'}`}></span>
        <span className={modeloAusente ? 'text-amber-300' : indisponivel ? 'text-red-300' : 'text-slate-300'}>
          {t(estadoOllama === 'ativo' ? 'cabecalho.motorAtivo' : indisponivel ? 'cabecalho.motorIndisponivel' : 'cabecalho.motorVerificando')}
        </span>
      </div>
      <div className="flex flex-wrap gap-2">
        {donations.map(([id, label, url]) => <a key={id} href={url} target="_blank" rel="noopener noreferrer"
          onClick={async event => {
            if (!window.pywebview?.api?.abrir_doacao) return;
            event.preventDefault();
            try {
              if (!await window.pywebview.api.abrir_doacao(id)) notify(t('cabecalho.navegadorFalhou'), t('cabecalho.doacao'));
            } catch (error) { notify(error.message, t('cabecalho.doacao')); }
          }}
          className="rounded-xl p-[1px] bg-gradient-to-r from-[#b3ff33] via-[#9333ea] to-[#00ffff] shadow-[0_0_12px_rgba(147,51,234,0.35)] hover:shadow-[0_0_20px_rgba(0,255,255,0.35)] transition-shadow focus-visible:outline focus-visible:outline-cyan-300">
          <span className="block rounded-xl bg-[#0a0712] px-4 py-2 text-xs font-bold text-slate-100">{label}</span>
        </a>)}
      </div>
      </div>
      <AtualizacaoDialog aberto={atualizacaoAberta} onFechar={() => setAtualizacaoAberta(false)} />
    </header>
  );
}
