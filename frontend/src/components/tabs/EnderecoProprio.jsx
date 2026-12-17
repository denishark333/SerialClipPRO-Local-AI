import React, { useId, useState } from 'react';
import { apiFetch } from '../../api';
import { useI18n } from '../../i18n/useI18n';
import { useDialog } from '../layout/useDialog';
import { BOTAO } from './IaPorChave';

export const PROPRIO = 'personalizado';
const CAMPO = 'h-9 min-w-0 rounded-lg border border-purple-500/60 bg-campo px-3 font-mono text-cyan-200 outline-none focus:border-cyan-400 focus:ring-2 focus:ring-cyan-400/30';

/**
 * A aba Avançado de Primeiros Passos: um endereço no formato da OpenAI que a pessoa já usa (9Router, LM Studio...).
 * Endereço, modelo e chave (opcional) são testados juntos; o backend só guarda o que respondeu.
 * A chave guardada só vale no mesmo endereço: trocar o endereço pede a chave de novo.
 */
/**
 * Campo do modelo com a lista que o endereço devolveu, nas cores do app (a lista nativa do navegador
 * não muda de cor nem de largura). Dá para digitar, filtrar, escolher com o mouse ou com as setas e Enter.
 */
function CampoModelo({ id, valor, onValor, lista, disabled, aberta, onAberta }) {
  const { t } = useI18n();
  const [destaque, setDestaque] = useState(-1);
  const filtro = valor.trim().toLowerCase();
  // Com um nome da lista já escolhido, mostra a lista toda; digitando, só os que combinam.
  const opcoes = !filtro || lista.includes(valor) ? lista : lista.filter(nome => nome.toLowerCase().includes(filtro));
  const visivel = aberta && opcoes.length > 0;

  function abrir(sim) { onAberta(sim); setDestaque(sim ? Math.max(0, opcoes.indexOf(valor)) : -1); }
  function escolher(nome) { onValor(nome); abrir(false); }
  function teclado(event) {
    if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
      event.preventDefault();
      if (!visivel) return abrir(lista.length > 0);
      const passo = event.key === 'ArrowDown' ? 1 : -1;
      const proximo = (destaque + passo + opcoes.length) % opcoes.length;
      setDestaque(proximo);
      document.getElementById(`${id}-op-${proximo}`)?.scrollIntoView?.({ block: 'nearest' });
    } else if (event.key === 'Enter' && visivel && opcoes[destaque]) {
      event.preventDefault();
      escolher(opcoes[destaque]);
    } else if (event.key === 'Escape' && visivel) {
      event.preventDefault();
      abrir(false);
    }
  }

  return (
    <div className="relative min-w-0 flex-1">
      <input id={id} role="combobox" aria-expanded={visivel} aria-controls={`${id}-lista`} aria-autocomplete="list"
        aria-activedescendant={visivel && destaque >= 0 ? `${id}-op-${destaque}` : undefined}
        value={valor} disabled={disabled} autoComplete="off" spellCheck="false" onKeyDown={teclado} onBlur={() => abrir(false)}
        onChange={e => { onValor(e.target.value); onAberta(lista.length > 0); setDestaque(-1); }}
        className={`${CAMPO} w-full ${lista.length ? 'pr-9' : ''}`} />
      {lista.length > 0 && (
        <button type="button" tabIndex={-1} disabled={disabled} aria-label={t('passos.chave.proprio.verLista')} title={t('passos.chave.proprio.verLista')}
          onMouseDown={e => e.preventDefault()} onClick={() => { document.getElementById(id)?.focus(); abrir(!visivel); }}
          className="absolute inset-y-0 right-0 flex w-9 items-center justify-center text-slate-400 hover:text-slate-200">
          <svg viewBox="0 0 24 24" className={`h-4 w-4 transition-transform ${visivel ? 'rotate-180' : ''}`} fill="none" stroke="currentColor"
            strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="m6 9 6 6 6-6" /></svg>
        </button>
      )}
      <ul id={`${id}-lista`} role="listbox" hidden={!visivel}
        className="absolute inset-x-0 top-full z-20 mt-1 max-h-60 overflow-y-auto rounded-lg border border-linha-forte bg-card py-1 shadow-xl">
        {visivel && opcoes.map((nome, i) => {
          const marcado = nome === valor;
          return (
            <li key={nome} id={`${id}-op-${i}`} role="option" aria-selected={marcado}
              onMouseDown={e => e.preventDefault()} onMouseEnter={() => setDestaque(i)} onClick={() => escolher(nome)}
              className={`flex cursor-pointer items-center gap-3 border-l-2 px-3 py-2 font-mono ${marcado
                ? 'border-l-[#9333ea] bg-[#9333ea]/15 text-forte' : 'border-l-transparent text-slate-200'} ${i === destaque && !marcado ? 'bg-realce' : ''}`}>
              <span aria-hidden="true" className={`flex h-4 w-4 shrink-0 items-center justify-center rounded-full border ${marcado ? 'border-lima' : 'border-slate-600'}`}>
                {marcado && <span className="h-2 w-2 rounded-full bg-lima" />}
              </span>
              {nome}
            </li>
          );
        })}
      </ul>
    </div>
  );
}

export function EnderecoProprio({ servico, emUso, onMudou }) {
  const { t } = useI18n();
  const { ask } = useDialog();
  const id = useId();
  const [endereco, setEndereco] = useState(servico.endereco || '');
  const [modelo, setModelo] = useState(servico.modelo || '');
  const [chave, setChave] = useState('');
  const [visivel, setVisivel] = useState(false);
  const [lista, setLista] = useState([]);
  const [listaAberta, setListaAberta] = useState(false);
  const [ocupado, setOcupado] = useState('');
  const [resultado, setResultado] = useState(null);
  const guardado = Boolean(servico.endereco);
  const mesmoEndereco = guardado && endereco.trim().replace(/\/+$/, '') === servico.endereco;
  const chaveGuardada = mesmoEndereco && servico.chave_final;
  const corpo = () => ({ endereco, ...(chave.trim() ? { chave: chave.trim() } : {}) });

  function faltando() {
    const campo = !endereco.trim() ? 'endereco' : !modelo.trim() ? 'modelo' : '';
    if (campo) {
      setResultado({ certo: false, texto: t(`passos.chave.proprio.falta.${campo}`) });
      document.getElementById(`${id}-${campo}`)?.focus();
    }
    return campo;
  }

  async function buscar() {
    if (!endereco.trim()) { faltando(); return; }
    setOcupado('buscando'); setResultado(null);
    try {
      const { modelos } = await (await apiFetch('/ia/personalizado/modelos', {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(corpo()),
      })).json();
      setLista(modelos);
      setResultado({ certo: modelos.length > 0, texto: t(modelos.length ? 'passos.chave.proprio.achados' : 'passos.chave.proprio.nenhum', { n: modelos.length }) });
      if (modelos.length) { document.getElementById(`${id}-modelo`)?.focus(); setListaAberta(true); }
    } catch (e) { setResultado({ certo: false, texto: e.message }); }
    finally { setOcupado(''); }
  }

  async function pedir(caminho, opcoes, aoDarCerto) {
    setOcupado('testando'); setResultado(null);
    try {
      const dados = await (await apiFetch(caminho, opcoes)).json();
      setChave(''); setVisivel(false);
      setResultado({ certo: true, texto: aoDarCerto });
      onMudou(dados);
      return dados;
    } catch (e) { setResultado({ certo: false, texto: e.message }); }
    finally { setOcupado(''); }
  }

  function testar(event) {
    event.preventDefault();
    if (faltando()) return;
    pedir('/ia/servico', {
      method: 'PUT', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ provedor: PROPRIO, modelo: modelo.trim(), ...corpo() }),
    }, t('passos.chave.funcionou', { modelo: modelo.trim() }));
  }

  async function remover() {
    if (!await ask(t(emUso ? 'passos.chave.proprio.removerEmUso' : 'passos.chave.proprio.removerPergunta'), t('passos.chave.remover'))) return;
    if (await pedir(`/ia/servico/${PROPRIO}`, { method: 'DELETE' }, t('passos.chave.proprio.removido'))) {
      setEndereco(''); setModelo(''); setLista([]);
    }
  }

  const travado = Boolean(ocupado);
  return (
    <form onSubmit={testar} className="flex flex-1 flex-col gap-4">
      <p className="flex items-start gap-2 rounded-lg border border-cyan-400/30 bg-cyan-950/20 px-3 py-2 text-slate-300">
        <span aria-hidden="true" className="font-bold text-cyan-300">i</span>
        <span>{t('passos.chave.proprio.paraQuem')}</span>
      </p>
      <h4 className="font-bold text-slate-200">{t('passos.chave.proprio.nome')}</h4>
      <div className="flex flex-col gap-1.5">
        <label htmlFor={`${id}-endereco`} className="text-slate-300">{t('passos.chave.proprio.endereco')}</label>
        <input id={`${id}-endereco`} type="url" value={endereco} disabled={travado} autoComplete="off" spellCheck="false"
          placeholder="http://localhost:20128/v1" onChange={e => { setEndereco(e.target.value); setResultado(null); }} className={CAMPO} />
      </div>
      <div className="flex flex-col gap-1.5">
        <label htmlFor={`${id}-chave`} className="text-slate-300">{t('passos.chave.proprio.chave')}</label>
        <div className="flex gap-2">
          <input id={`${id}-chave`} type={visivel ? 'text' : 'password'} value={chave} disabled={travado} autoComplete="off" spellCheck="false"
            placeholder={chaveGuardada ? t('passos.chave.proprio.chaveGuardada', { final: servico.chave_final }) : ''}
            onChange={e => { setChave(e.target.value); setResultado(null); }} className={`${CAMPO} flex-1`} />
          <button type="button" className={BOTAO} aria-pressed={visivel} onClick={() => setVisivel(v => !v)}>{t(visivel ? 'passos.chave.esconder' : 'passos.chave.mostrar')}</button>
        </div>
      </div>
      <div className="flex flex-col gap-1.5">
        <label htmlFor={`${id}-modelo`} className="text-slate-300">{t('passos.chave.proprio.modelo')}</label>
        <div className="flex gap-2">
          <CampoModelo id={`${id}-modelo`} valor={modelo} lista={lista} disabled={travado} aberta={listaAberta} onAberta={setListaAberta}
            onValor={valor => { setModelo(valor); setResultado(null); }} />
          <button type="button" className={BOTAO} disabled={travado} onClick={buscar}>
            {t(ocupado === 'buscando' ? 'passos.chave.proprio.buscando' : 'passos.chave.proprio.buscar')}
          </button>
        </div>
      </div>

      <div className="flex flex-wrap items-center gap-3">
        <button type="submit" disabled={travado}
          className="h-9 rounded-lg bg-purple-700 px-4 font-semibold hover:bg-purple-600 disabled:opacity-50 disabled:hover:bg-purple-700">
          {t(ocupado === 'testando' ? 'passos.chave.testando' : 'passos.chave.testar')}
        </button>
        {guardado && <button type="button" className={BOTAO} disabled={travado} onClick={remover}>{t('passos.chave.remover')}</button>}
        <p role="status" className={`min-w-0 flex-1 empty:hidden ${resultado?.certo ? 'text-lima' : 'text-amber-300'}`}>{resultado?.texto}</p>
      </div>
      <details className="mt-auto text-slate-400 border border-linha rounded-lg p-3">
        <summary className="cursor-pointer font-medium text-slate-300">{t('passos.notas')}</summary>
        <ul className="mt-2 list-disc space-y-1 pl-5">
          {['oQueMuda', 'ondeFica', 'semTroca', 'instrucao'].map(nota => <li key={nota}>{t(`passos.chave.proprio.notas.${nota}`)}</li>)}
        </ul>
      </details>
      <p className="rounded-lg border border-amber-500/40 bg-amber-950/20 px-3 py-2 text-amber-100">{t('passos.chave.proprio.aviso')}</p>
    </form>
  );
}
