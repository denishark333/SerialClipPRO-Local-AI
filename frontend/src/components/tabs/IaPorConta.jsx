import React, { useEffect, useRef, useState } from 'react';
import { apiFetch } from '../../api';
import { useI18n } from '../../i18n/useI18n';
import { useDialog } from '../layout/useDialog';
import { BOTAO, Passo } from './IaPorChave';
import { LinhaModelo } from './LinhaModelo';

export const USO_DO_CHATGPT = 'https://chatgpt.com/settings/usage';
// De quanto em quanto tempo (ms) a tela pergunta se o login no navegador terminou.
const INTERVALO_LOGIN = 1500;

/** Marca do ChatGPT, exigida pela OpenAI no botão de entrar. */
function LogoChatGPT() {
  return (
    <svg viewBox="0 0 24 24" className="h-5 w-5 shrink-0" fill="currentColor" aria-hidden="true">
      <path d="M9.20509 8.76514V6.50548C9.20509 6.31517 9.27649 6.17237 9.44293 6.07733L13.9861 3.46091C14.6046 3.10416 15.342 2.93772 16.103 2.93772C18.9573 2.93772 20.7651 5.14986 20.7651 7.50457C20.7651 7.67101 20.7651 7.86132 20.7412 8.05164L16.0316 5.29243C15.7462 5.12599 15.4607 5.12599 15.1753 5.29243L9.20509 8.76514ZM19.8136 17.566V12.1665C19.8136 11.8334 19.6708 11.5955 19.3854 11.4291L13.4152 7.95637L15.3656 6.83836C15.5321 6.74332 15.6749 6.74332 15.8413 6.83836L20.3845 9.45477C21.6928 10.216 22.5728 11.8334 22.5728 13.4032C22.5728 15.2108 21.5025 16.8759 19.8136 17.5657V17.566ZM7.80173 12.8088L5.8513 11.6671C5.68486 11.5721 5.61346 11.4293 5.61346 11.239V6.00616C5.61346 3.46114 7.56389 1.53436 10.2042 1.53436C11.2033 1.53436 12.1307 1.86746 12.9159 2.46205L8.2301 5.17374C7.94475 5.34018 7.80196 5.57801 7.80196 5.91112V12.809L7.80173 12.8088ZM12 15.2349L9.20509 13.6651V10.3352L12 8.76537L14.7947 10.3352V13.6651L12 15.2349ZM13.7958 22.4659C12.7967 22.4659 11.8693 22.1328 11.0841 21.5382L15.7699 18.8265C16.0553 18.6601 16.198 18.4223 16.198 18.0892V11.1912L18.1723 12.3329C18.3388 12.4279 18.4102 12.5707 18.4102 12.7611V17.9939C18.4102 20.5389 16.4359 22.4657 13.7958 22.4657V22.4659ZM8.15848 17.1617L3.61528 14.5453C2.30696 13.784 1.42701 12.1667 1.42701 10.5969C1.42701 8.76537 2.52115 7.12417 4.20987 6.43431V11.8575C4.20987 12.1906 4.35266 12.4284 4.63802 12.5948L10.5846 16.0437L8.63415 17.1617C8.46771 17.2567 8.32492 17.2567 8.15848 17.1617ZM7.897 21.0626C5.20919 21.0626 3.23488 19.0407 3.23488 16.5432C3.23488 16.3529 3.25875 16.1626 3.2824 15.9723L7.96817 18.684C8.25352 18.8504 8.53911 18.8504 8.82447 18.684L14.7947 15.2351V17.4948C14.7947 17.6851 14.7233 17.8279 14.5568 17.9229L10.0136 20.5394C9.39518 20.8961 8.6578 21.0626 7.89677 21.0626H7.897ZM13.7958 23.8929C16.6739 23.8929 19.0762 21.8475 19.6235 19.1358C22.2874 18.4459 24 15.9484 24 13.4034C24 11.7383 23.2865 10.121 22.002 8.95546C22.121 8.45591 22.1924 7.95637 22.1924 7.45705C22.1924 4.05573 19.4331 1.51048 16.2458 1.51048C15.6037 1.51048 14.9852 1.60553 14.3668 1.81971C13.2963 0.773101 11.8215 0.107117 10.2042 0.107117C7.32606 0.107117 4.92383 2.15259 4.37653 4.86428C1.7126 5.55414 0 8.05164 0 10.5967C0 12.2617 0.713506 13.8791 1.99795 15.0446C1.87904 15.5441 1.80764 16.0437 1.80764 16.543C1.80764 19.9443 4.56685 22.4896 7.75421 22.4896C8.39632 22.4896 9.01478 22.3945 9.63324 22.1803C10.7035 23.2269 12.1783 23.8929 13.7958 23.8929Z" />
    </svg>
  );
}

/**
 * Usar o plano do ChatGPT da pessoa: ela entra na página da OpenAI, no navegador, e o app acompanha. Depois do
 * login, o primeiro modelo da conta é testado e passa a valer; outro modelo é testado do mesmo jeito.
 */
export function IaPorConta({ conta, emUso, onMudou }) {
  const { t } = useI18n();
  const { ask, notify } = useDialog();
  const [escolhido, setEscolhido] = useState(null);
  const [esperando, setEsperando] = useState(conta.entrando);
  const [ocupado, setOcupado] = useState(false);
  const [resultado, setResultado] = useState(null);
  const modelo = conta.modelos.some(m => m.id === escolhido) ? escolhido : conta.modelo;

  const falhou = e => setResultado({ certo: false, texto: e.message });

  async function usar(id, modelos) {
    setOcupado(true); setResultado(null);
    try {
      onMudou(await (await apiFetch('/ia/chatgpt', {
        method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ modelo: id }),
      })).json());
      setResultado({ certo: true, texto: t('passos.chave.funcionou', { modelo: modelos.find(m => m.id === id)?.nome || id }) });
      return true;
    } catch (e) { falhou(e); return false; }
    finally { setOcupado(false); }
  }

  async function entrou() {
    const dados = await (await apiFetch('/ia')).json();
    onMudou(dados);
    if (await usar(dados.chatgpt.modelo, dados.chatgpt.modelos)) notify(t('passos.conta.bemVindo'));
  }
  // O relógio da espera chama sempre a versão atual, sem recomeçar a cada desenho da tela.
  const aoEntrar = useRef(entrou);
  useEffect(() => { aoEntrar.current = entrou; });

  useEffect(() => {
    if (!esperando) return undefined;
    let ativo = true;
    let timer;
    const conferir = async () => {
      try {
        const login = await (await apiFetch('/ia/chatgpt/login')).json();
        if (!ativo) return;
        if (login.situacao !== 'esperando') {
          setEsperando(false);
          if (login.situacao === 'pronto') await aoEntrar.current();
          else if (login.mensagem) setResultado({ certo: false, texto: login.mensagem });
          return;
        }
      } catch (e) {
        if (!ativo) return;
        setResultado({ certo: false, texto: e.message });
      }
      timer = setTimeout(conferir, INTERVALO_LOGIN);
    };
    timer = setTimeout(conferir, INTERVALO_LOGIN);
    return () => { ativo = false; clearTimeout(timer); };
  }, [esperando]);

  async function entrar() {
    setResultado(null);
    try { await apiFetch('/ia/chatgpt/login', { method: 'POST' }); setEsperando(true); }
    catch (e) { falhou(e); }
  }

  async function cancelar() {
    setEsperando(false); setResultado(null);
    try { await apiFetch('/ia/chatgpt/login', { method: 'DELETE' }); }
    catch (e) { falhou(e); }
  }

  async function sair() {
    if (!await ask(t(emUso ? 'passos.conta.sairEmUso' : 'passos.conta.sairPergunta'), t('passos.conta.sair'))) return;
    setOcupado(true); setResultado(null);
    try {
      onMudou(await (await apiFetch('/ia/chatgpt', { method: 'DELETE' })).json());
      setResultado({ certo: true, texto: t('passos.conta.saiu') });
    } catch (e) { falhou(e); }
    finally { setOcupado(false); }
  }

  return (
    <div className="flex flex-1 flex-col gap-4">
      <p className="flex items-start gap-2 rounded-lg border border-cyan-400/30 bg-cyan-950/20 px-3 py-2 text-slate-300">
        <span aria-hidden="true" className="font-bold text-cyan-300">i</span>
        <span>{t('passos.conta.paraQuem')}</span>
      </p>
      {conta.conectado ? (
        <>
          <div role="radiogroup" aria-label={t('passos.chave.modelos', { nome: conta.nome })}
            className="overflow-hidden rounded-lg border border-linha divide-y divide-linha">
            {conta.modelos.map(m => (
              <LinhaModelo key={m.id} nome={m.nome} marcado={m.id === modelo} disabled={ocupado}
                emUso={emUso && m.id === conta.modelo} onEscolher={() => { setEscolhido(m.id); setResultado(null); }} />
            ))}
          </div>
          <div className="flex flex-wrap items-center gap-2 rounded-lg border border-linha px-3 py-2">
            <span className="mr-auto text-slate-300">{t('passos.conta.conectada')}</span>
            <a href={USO_DO_CHATGPT} target="_blank" rel="noopener noreferrer" className={`${BOTAO} flex items-center`}>{t('passos.conta.gerenciar')} →</a>
            <button type="button" className={BOTAO} disabled={ocupado} onClick={sair}>{t('passos.conta.sair')}</button>
          </div>
        </>
      ) : (
        ['passoEntrar', 'passoAutorizar', 'passoVoltar'].map((passo, i) => (
          <Passo key={passo} numero={i + 1}><p>{t(`passos.conta.${passo}`)}</p></Passo>
        ))
      )}
      <div className="flex flex-wrap items-center gap-3">
        {conta.conectado ? (
          <button type="button" disabled={ocupado} onClick={() => usar(modelo, conta.modelos)}
            className="h-9 rounded-lg bg-purple-700 px-4 font-semibold hover:bg-purple-600 disabled:opacity-50 disabled:hover:bg-purple-700">
            {t(ocupado ? 'passos.chave.testando' : emUso && modelo === conta.modelo ? 'passos.chave.testarDeNovo' : 'passos.chave.testar')}
          </button>
        ) : (
          <button type="button" disabled={esperando || ocupado} onClick={entrar}
            className="sempre-escuro flex h-10 items-center gap-2 rounded-full bg-white claro:ring-1 claro:ring-slate-300 px-4 font-semibold text-black hover:bg-slate-200 disabled:opacity-50">
            <LogoChatGPT /> {t('passos.conta.entrar')}
          </button>
        )}
        {esperando && <button type="button" className={BOTAO} onClick={cancelar}>{t('passos.chave.cancelar')}</button>}
        <p role="status" className={`min-w-0 flex-1 empty:hidden ${resultado ? (resultado.certo ? 'text-lima' : 'text-amber-300') : 'text-slate-300'}`}>
          {resultado?.texto || (esperando ? t('passos.conta.esperando') : '')}
        </p>
      </div>
      <details className="mt-auto text-slate-400 border border-linha rounded-lg p-3">
        <summary className="cursor-pointer font-medium text-slate-300">{t('passos.notas')}</summary>
        <ul className="mt-2 list-disc space-y-1 pl-5">
          {['oQueMuda', 'ondeFica', 'limite', 'creditos', 'voltar'].map(nota => <li key={nota}>{t(`passos.conta.notas.${nota}`)}</li>)}
        </ul>
      </details>
      <p className="rounded-lg border border-amber-500/40 bg-amber-950/20 px-3 py-2 text-amber-100">{t('passos.conta.aviso')}</p>
    </div>
  );
}
