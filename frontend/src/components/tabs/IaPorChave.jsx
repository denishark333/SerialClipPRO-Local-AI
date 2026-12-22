import React, { useId, useState } from 'react';
import { apiFetch } from '../../api';
import { useI18n } from '../../i18n/useI18n';
import { useDialog } from '../layout/useDialog';
import { LinhaModelo } from './LinhaModelo';

// Página oficial de cada serviço onde a pessoa cria a própria chave.
const CRIAR_CHAVE = { gemini: 'https://aistudio.google.com/apikey', nvidia: 'https://build.nvidia.com/settings/api-keys',
  groq: 'https://console.groq.com/keys' };
export const BOTAO = 'h-9 rounded-lg border border-slate-700 px-3 text-slate-200 hover:border-purple-500 disabled:opacity-50';

export function Passo({ numero, children }) {
  return (
    <div className="flex items-start gap-3">
      <span aria-hidden="true" className="sempre-escuro mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded-full border border-slate-400 bg-gradient-to-br from-slate-100 via-slate-400 to-slate-200 text-xs font-black text-slate-900">{numero}</span>
      <div className="flex min-w-0 flex-1 flex-col gap-2 text-slate-300">{children}</div>
    </div>
  );
}

/**
 * Usar a IA de um serviço (Gemini, NVIDIA) com a chave da pessoa: escolher o modelo, criar e colar a chave e
 * testar. Os modelos de todos os serviços ficam numa lista só; a chave, os passos e o aviso são os do serviço do
 * modelo marcado. O backend só guarda e ativa o que respondeu ao teste.
 *
 * A transcrição na nuvem usa o mesmo formulário, com outra `rota` e, em `textos`, as frases que mudam.
 */
export function IaPorChave({ servicos, inicial, provedor, onMudou, rota = '/ia/servico', textos = {}, notas = ['oQueMuda', 'ondeFica', 'voltar'] }) {
  const { t } = useI18n();
  const tx = (nome, variaveis) => t(textos[nome] || `passos.chave.${nome}`, variaveis);
  const { ask } = useDialog();
  const campo = useId();
  const [modelo, setModelo] = useState((servicos.find(s => s.id === inicial) || servicos[0]).modelo);
  const [chave, setChave] = useState('');
  const [visivel, setVisivel] = useState(false);
  const [trocando, setTrocando] = useState(false);
  const [ocupado, setOcupado] = useState(false);
  const [resultado, setResultado] = useState(null);
  const servico = servicos.find(s => s.modelos.some(m => m.id === modelo));
  const emUso = provedor === servico.id;
  const guardada = servico.chave_final && !trocando;
  const nomeModelo = id => servico.modelos.find(m => m.id === id)?.nome || id;

  /** Outro serviço começa do zero: a chave digitada para um nunca é enviada ao outro. */
  function escolher(novo, dono) {
    if (dono.id !== servico.id) { setChave(''); setVisivel(false); setTrocando(false); }
    setModelo(novo); setResultado(null);
  }

  async function pedir(caminho, opcoes, aoDarCerto) {
    setOcupado(true); setResultado(null);
    try {
      const dados = await (await apiFetch(caminho, opcoes)).json();
      setChave(''); setVisivel(false); setTrocando(false);
      setResultado({ certo: true, texto: aoDarCerto });
      onMudou(dados);
    } catch (e) { setResultado({ certo: false, texto: e.message }); }
    finally { setOcupado(false); }
  }

  function testar(event) {
    event.preventDefault();
    const digitada = guardada ? '' : chave.trim();
    if (!guardada && !digitada) {
      setResultado({ certo: false, texto: t('passos.chave.falta') });
      document.getElementById(campo)?.focus();
      return;
    }
    pedir(rota, {
      method: 'PUT', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ provedor: servico.id, modelo, ...(digitada ? { chave: digitada } : {}) }),
    }, tx('funcionou', { modelo: nomeModelo(modelo) }));
  }

  async function remover() {
    if (!await ask(tx(emUso ? 'removerEmUso' : 'removerPergunta', { nome: servico.nome }), t('passos.chave.remover'))) return;
    pedir(`${rota}/${servico.id}`, { method: 'DELETE' }, t('passos.chave.removida'));
  }

  const semMudanca = emUso && guardada && modelo === servico.modelo;
  return (
    <form onSubmit={testar} className="flex flex-1 flex-col gap-4">
      <p className="flex items-start gap-2 rounded-lg border border-cyan-400/30 bg-cyan-950/20 px-3 py-2 text-slate-300">
        <span aria-hidden="true" className="font-bold text-cyan-300">i</span>
        <span>{tx('paraQuem')}</span>
      </p>
      <div role="radiogroup" aria-label={t('passos.chave.modelos')}
        className="overflow-hidden rounded-lg border border-linha divide-y divide-linha">
        {servicos.flatMap(s => s.modelos.map(m => (
          <LinhaModelo key={m.id} nome={m.nome} perfil={m.perfil} dica={m.descricao} marcado={m.id === modelo} disabled={ocupado}
            emUso={provedor === s.id && m.id === s.modelo} detalhe={t(`passos.chave.servicos.${s.id}.preco`)}
            onEscolher={() => escolher(m.id, s)} />
        )))}
      </div>
      <p className="-mt-2 text-slate-400">{servico.modelos.find(m => m.id === modelo)?.descricao}</p>

      {guardada ? (
        <div className="flex flex-wrap items-center gap-2 rounded-lg border border-linha px-3 py-2">
          <span className="mr-auto text-slate-300">{t('passos.chave.guardada', { nome: servico.nome })} <code className="text-cyan-200">••••{servico.chave_final}</code></span>
          <button type="button" className={BOTAO} disabled={ocupado} onClick={() => { setTrocando(true); setResultado(null); }}>{t('passos.chave.trocar')}</button>
          <button type="button" className={BOTAO} disabled={ocupado} onClick={remover}>{t('passos.chave.remover')}</button>
        </div>
      ) : (
        <>
          <Passo numero="1">
            <p>{t(`passos.chave.servicos.${servico.id}.criar`)}</p>
            <a href={CRIAR_CHAVE[servico.id]} target="_blank" rel="noopener noreferrer"
              className="self-start rounded-lg border border-cyan-400/60 bg-cyan-950/50 px-3 py-1.5 font-semibold text-cyan-200 hover:bg-cyan-900/60">
              {t('passos.chave.criar', { nome: servico.nome })} →
            </a>
          </Passo>
          <Passo numero="2">
            <label htmlFor={campo}>{t('passos.chave.passoColar')}</label>
            <div className="flex gap-2">
              <input id={campo} type={visivel ? 'text' : 'password'} value={chave} disabled={ocupado} autoComplete="off" spellCheck="false"
                onChange={e => { setChave(e.target.value); setResultado(null); }}
                className="h-9 min-w-0 flex-1 rounded-lg border border-purple-500/60 bg-campo px-3 font-mono text-cyan-200 outline-none focus:border-cyan-400 focus:ring-2 focus:ring-cyan-400/30" />
              <button type="button" className={BOTAO} aria-pressed={visivel} onClick={() => setVisivel(v => !v)}>{t(visivel ? 'passos.chave.esconder' : 'passos.chave.mostrar')}</button>
              {trocando && <button type="button" className={BOTAO} onClick={() => { setTrocando(false); setChave(''); setResultado(null); }}>{t('passos.chave.cancelar')}</button>}
            </div>
          </Passo>
          <Passo numero="3"><p>{t('passos.chave.passoTestar')}</p></Passo>
        </>
      )}

      <div className="flex flex-wrap items-center gap-3">
        <button type="submit" disabled={ocupado}
          className="h-9 rounded-lg bg-purple-700 px-4 font-semibold hover:bg-purple-600 disabled:opacity-50 disabled:hover:bg-purple-700">
          {t(ocupado ? 'passos.chave.testando' : semMudanca ? 'passos.chave.testarDeNovo' : 'passos.chave.testar')}
        </button>
        <p role="status" className={`min-w-0 flex-1 empty:hidden ${resultado?.certo ? 'text-lima' : 'text-amber-300'}`}>{resultado?.texto}</p>
      </div>
      <details className="mt-auto text-slate-400 border border-linha rounded-lg p-3">
        <summary className="cursor-pointer font-medium text-slate-300">{t('passos.notas')}</summary>
        <ul className="mt-2 list-disc space-y-1 pl-5">
          {notas.map(nota => <li key={nota}>{tx(`notas.${nota}`)}</li>)}
          <li>{t(`passos.chave.servicos.${servico.id}.limite`)}</li>
        </ul>
      </details>
      <p className="rounded-lg border border-amber-500/40 bg-amber-950/20 px-3 py-2 text-amber-100">{t(`passos.chave.servicos.${servico.id}.aviso`)}</p>
    </form>
  );
}
