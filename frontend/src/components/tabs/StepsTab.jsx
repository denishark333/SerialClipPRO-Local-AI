import React, { useEffect, useRef, useState } from 'react';
import { apiFetch } from '../../api';
import { useI18n } from '../../i18n/useI18n';
import { TituloCompacto } from '../layout/TituloCompacto';
import { PainelHardware } from '../pipeline/PainelHardware';
import { avisarMudancaDaIA } from '../../useEstadoOllama';
import { IaPorChave } from './IaPorChave';
import { IaPorConta } from './IaPorConta';
import { EnderecoProprio, PROPRIO } from './EnderecoProprio';
import { CHIP, LinhaModelo } from './LinhaModelo';
import { BotaoComoFunciona } from '../studio/LupaWebcam';

// Os dois cartões do topo seguem o mesmo molde: título, ações e notas retráteis.
const CARTAO = 'bg-card border border-linha p-5 rounded-xl text-sm flex flex-col gap-3';
const NOTAS = 'text-slate-400 border border-linha rounded-lg p-3';

const ABAS = ['local', 'chave', 'conta', 'avancado'];
/** A aba de cada provedor: a IA local, a conta do ChatGPT, o endereço próprio (Avançado) ou um serviço por API Key. */
const abaDe = provedor => (!provedor || provedor === 'ollama' ? 'local' : provedor === 'chatgpt' ? 'conta'
  : provedor === PROPRIO ? 'avancado' : 'chave');

/**
 * As IAs possíveis da curadoria, no mesmo card: a local (Ollama), a do serviço por API Key, a da conta do
 * ChatGPT e, em Avançado, a de um endereço próprio. Abrir uma aba já usa aquela IA; por isso as setas do teclado só levam o foco, e Enter abre.
 */
function AbasIA({ aba, onAba, emUso }) {
  const { t } = useI18n();
  function teclado(event) {
    if (event.key !== 'ArrowRight' && event.key !== 'ArrowLeft') return;
    event.preventDefault();
    const atual = ABAS.findIndex(id => `aba-ia-${id}` === document.activeElement?.id);
    const proxima = ABAS[(atual + (event.key === 'ArrowRight' ? 1 : -1) + ABAS.length) % ABAS.length];
    document.getElementById(`aba-ia-${proxima}`)?.focus();
  }
  return (
    <div role="tablist" aria-label={t('passos.modeloTitulo')} onKeyDown={teclado}
      className="grid grid-cols-4 gap-1 rounded-xl border border-purple-800/60 bg-trilho/80 p-1">
      {ABAS.map(id => {
        const ativa = aba === id;
        return <button key={id} id={`aba-ia-${id}`} type="button" role="tab" aria-selected={ativa} aria-controls={`painel-ia-${id}`}
          tabIndex={ativa ? 0 : -1} onClick={() => onAba(id)}
          className={`flex items-center justify-center gap-2 rounded-lg px-2 py-2 text-sm font-bold whitespace-nowrap transition ${ativa
            ? 'bg-gradient-to-r from-[#9333ea]/40 to-[#00ffff]/25 text-forte shadow'
            : 'text-slate-400 hover:bg-card hover:text-slate-200'}`}>
          {t(`passos.abasIA.${id}`)}
          {emUso === id && <span className={`${CHIP} border-cyan-400/40 bg-cyan-950/40 text-cyan-200`}>{t('passos.emUsoCurto')}</span>}
        </button>;
      })}
    </div>
  );
}

/**
 * Painel de uma aba. Todos ficam sempre montados, um sobre o outro: o card tem a altura do maior e não
 * salta ao trocar de aba. Os escondidos saem do teclado e do leitor de tela (visibility).
 */
function PainelIA({ id, aba, children }) {
  return (
    <div id={`painel-ia-${id}`} role="tabpanel" aria-labelledby={`aba-ia-${id}`} style={aba === id ? undefined : { visibility: 'hidden' }}
      className="col-start-1 row-start-1 flex min-w-0 flex-col gap-3">
      {children}
    </div>
  );
}

function ModelCard() {
  const { t, idioma } = useI18n();
  // Decimais com vírgula em português e ponto em inglês.
  const num = valor => (idioma === 'pt-BR' ? String(valor).replace('.', ',') : String(valor));
  const [info, setInfo] = useState(null);
  const [escolhido, setEscolhido] = useState('');
  const [salvando, setSalvando] = useState(false);
  const [mensagem, setMensagem] = useState('');
  const [atualizando, setAtualizando] = useState(false);
  // Sem escolha da pessoa, abre na IA que está em uso.
  const [abaEscolhida, setAba] = useState(null);
  const [erroTroca, setErroTroca] = useState('');
  // A última resposta do backend e a fila das trocas: cliques seguidos nas abas valem na ordem, e o último fica.
  const atualRef = useRef(null);
  const filaRef = useRef(Promise.resolve());

  async function carregar() {
    setAtualizando(true);
    try {
      const dados = await (await apiFetch('/ia')).json();
      setInfo(dados);
      setEscolhido(dados.modelo_id);
    } catch (e) { setMensagem(e.message); }
    finally { setAtualizando(false); }
  }
  // Perfil e descrição dos modelos vêm do backend no idioma da interface: recarrega ao trocar.
  useEffect(() => { const timer = setTimeout(carregar, 0); return () => clearTimeout(timer); }, [idioma]);

  useEffect(() => { atualRef.current = info; }, [info]);

  /** Abrir uma aba passa a usar a IA dela. Sem chave ou conta guardada, a aba só mostra como começar. */
  function abrirAba(id) {
    setAba(id); setErroTroca(''); setMensagem('');
    filaRef.current = filaRef.current.then(async () => {
      const dados = atualRef.current;
      // Com chave em mais de um serviço, volta o último usado. O endereço próprio vale só na aba Avançado.
      const servicos = dados?.servicos || [];
      const comChave = servicos.filter(s => s.chave_final && s.id !== PROPRIO);
      const provedor = { local: 'ollama', chave: (comChave.find(s => s.id === dados.servico_chave) || comChave[0])?.id,
        conta: dados?.chatgpt?.conectado && dados.chatgpt.id,
        avancado: servicos.find(s => s.id === PROPRIO && s.endereco)?.id }[id];
      if (!dados || !provedor || provedor === dados.provedor) return;
      try {
        const novo = await (await apiFetch('/ia/provedor', {
          method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ provedor }),
        })).json();
        atualRef.current = novo;
        setInfo(novo);
        setEscolhido(novo.modelo_id);
        avisarMudancaDaIA();
      } catch (e) { setErroTroca(e.message); }
    });
  }

  async function salvar() {
    setSalvando(true); setMensagem('');
    try {
      const dados = await (await apiFetch('/ia', {
        method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ modelo: escolhido }),
      })).json();
      setInfo(dados);
      setEscolhido(dados.modelo_id);
      const salvo = dados.instalados.find(m => m.id === dados.modelo_id);
      setMensagem(t('passos.modeloSalvo', { nome: salvo?.nome || dados.modelo }));
      avisarMudancaDaIA();
    } catch (e) { setMensagem(e.message); }
    finally { setSalvando(false); }
  }

  const instalados = info?.instalados || [];
  const porChave = (info?.servicos || []).filter(s => s.id !== PROPRIO);
  const proprio = info?.servicos?.find(s => s.id === PROPRIO);
  const selecionado = instalados.find(m => m.id === escolhido);
  const atual = instalados.find(m => m.id === info?.modelo_id);
  const abaEmUso = abaDe(info?.provedor);
  const local = abaEmUso === 'local';
  const semMudanca = escolhido === info?.modelo_id && local;
  const aba = abaEscolhida || abaEmUso;
  const botaoAtualizar = (
    <button onClick={carregar} disabled={atualizando} aria-label={t('passos.atualizarModelos')} title={t('passos.atualizarModelos')}
      className="h-9 w-9 flex items-center justify-center border border-slate-700 rounded-lg hover:border-purple-500 disabled:opacity-70">
      <svg viewBox="0 0 24 24" className={`w-4 h-4 ${atualizando ? 'animate-spin' : ''}`} fill="none" stroke="currentColor"
        strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
        <path d="M21 12a9 9 0 0 1-15.4 6.4L3 16" /><path d="M3 21v-5h5" />
        <path d="M3 12a9 9 0 0 1 15.4-6.4L21 8" /><path d="M21 3v5h-5" />
      </svg>
    </button>
  );
  // Lista aberta, uma linha por modelo instalado (como um gerenciador de modelos): clique para
  // escolher e confirme em Selecionar. O que cada um é fica na dica e nas Notas.
  return (
    <div className={CARTAO}>
      <div className="flex min-h-9 items-center gap-2">
        <h3 className="mr-auto text-base font-bold text-slate-200">{t('passos.modeloTitulo')}</h3>
        <BotaoComoFunciona secao="ia" className="shrink-0" />
        {aba === 'local' && <><button disabled={!info || salvando || semMudanca} onClick={salvar}
          className="h-9 rounded-lg bg-purple-700 px-4 font-semibold hover:bg-purple-600 disabled:opacity-50 disabled:hover:bg-purple-700">
          {salvando ? t('passos.salvando') : !info || semMudanca ? t('passos.selecionado') : t('passos.selecionar')}
        </button>
        {botaoAtualizar}</>}
      </div>
      <AbasIA aba={aba} onAba={abrirAba} emUso={info ? abaEmUso : null} />
      <p role="alert" className="text-amber-400 empty:hidden">{erroTroca}</p>
      <div className="grid">
        <PainelIA id="chave" aba={aba}>
          {porChave.length > 0 && <IaPorChave servicos={porChave} inicial={info.servico_chave} provedor={info.provedor}
            onMudou={dados => { setAba('chave'); setInfo(dados); setMensagem(''); avisarMudancaDaIA(); }} />}
        </PainelIA>
        <PainelIA id="avancado" aba={aba}>
          {proprio && <EnderecoProprio servico={proprio} emUso={info.provedor === PROPRIO}
            onMudou={dados => { setAba('avancado'); setInfo(dados); setMensagem(''); avisarMudancaDaIA(); }} />}
        </PainelIA>
        <PainelIA id="conta" aba={aba}>
          {info?.chatgpt && <IaPorConta conta={info.chatgpt} emUso={info.provedor === info.chatgpt.id}
            onMudou={dados => { setInfo(dados); setMensagem(''); avisarMudancaDaIA(); }} />}
        </PainelIA>
        <PainelIA id="local" aba={aba}>
      {/* Quem nunca usou o Ollama costuma achar que precisa entrar numa conta (como no Claude ou no
          ChatGPT) ou deixar a janela dele aberta. Nada disso: ele só precisa estar rodando. */}
      <p className="flex items-start gap-2 rounded-lg border border-cyan-400/30 bg-cyan-950/20 px-3 py-2 text-slate-300">
        <span aria-hidden="true" className="font-bold text-cyan-300">i</span>
        <span>{t('passos.ollamaSemConta')}</span>
      </p>
      {info && !info.ollama_online && <p className="text-amber-400">{t('passos.ollamaOffline')}</p>}
      {info && info.ollama_online && !info.modelo_instalado && (
        <p className="text-amber-400">{t('passos.modeloAusente', { modelo: info.modelo })}</p>
      )}
      {(!info || instalados.length > 0) && (
        <div role="radiogroup" aria-label={t('passos.modeloTitulo')}
          className="flex flex-1 flex-col overflow-hidden rounded-lg border border-linha divide-y divide-linha">
          {!info && <p className="px-3 py-2.5 text-slate-400">{t('passos.consultandoOllama')}</p>}
          {/* Modelo configurado que saiu do Ollama: continua na lista, marcado, com o aviso. */}
          {info && !atual && (
            <LinhaModelo nome={info.modelo_id} marcado={escolhido === info.modelo_id} onEscolher={() => setEscolhido(info.modelo_id)}
              aviso={t('passos.naoInstalado')} />
          )}
          {instalados.map(m => (
            <LinhaModelo key={m.id} nome={m.nome} marcado={m.id === escolhido} onEscolher={() => setEscolhido(m.id)}
              dica={m.descricao} perfil={m.perfil} emUso={m.id === info?.modelo_id && local}
              aviso={m.nuvem ? t('passos.nuvem') : m.cabe_na_gpu === false ? t('passos.naoCabe') : ''}
              detalhe={m.nuvem ? '' : m.memoria_gb ? t('passos.gbVideo', { gb: num(m.memoria_gb) }) : t('passos.gbDisco', { gb: num(m.tamanho_gb) })} />
          ))}
          {/* Espaço que sobra: fecha a linha do último modelo. Sem sobra, a margem evita a borda dupla. */}
          <div aria-hidden="true" className="-mt-px flex-1" />
        </div>
      )}
      {selecionado?.cabe_na_gpu === false && (
        <p className="text-amber-400">
          {t('passos.memoriaInsuficiente', { gb: num(info.memoria_gpu_gb) })}
        </p>
      )}
      {selecionado?.nuvem && <p className="text-amber-400">{t('passos.avisoNuvem')}</p>}
      <p role="status" className="text-slate-300 empty:hidden">{mensagem}</p>
      <details className={NOTAS}>
        <summary className="cursor-pointer font-medium text-slate-300">{t('passos.notas')}</summary>
        {selecionado && <p className="mt-2 text-slate-300">{selecionado.descricao}</p>}
        <p className="mt-2">
          {local && <>{t('passos.emUso')} <span className="text-slate-200">{atual?.nome || info?.modelo || '—'}</span>
          {info?.memoria_gpu_gb ? ` · ${t('passos.suaPlaca', { gb: num(info.memoria_gpu_gb) })}` : ''}.{' '}</>}
          {t('passos.instalarOutro')} <code>ollama pull {t('passos.nomeModelo')}</code> {t('passos.instalarOutroFim')}
        </p>
      </details>
        </PainelIA>
      </div>
    </div>
  );
}

export function StepsTab({ statusInfo = {}, estadoOllama = null }) {
  const { t } = useI18n();
  const [environment, setEnvironment] = useState(null);
  const [checking, setChecking] = useState(false);
  const [error, setError] = useState('');
  async function check() {
    setChecking(true); setError('');
    try { setEnvironment(await (await apiFetch('/ambiente')).json()); }
    catch (e) { setError(e.message); }
    finally { setChecking(false); }
  }
  // As peças da página; o Compacto e o layout normal só mudam a arrumação.
  const dependencias = (
    <div className={CARTAO}>
      <h3 className="text-base font-bold text-slate-200">{t('passos.dependencias')}</h3>
      <button disabled={checking} onClick={check} className="self-start h-10 bg-purple-700 rounded px-4">{checking ? t('passos.verificando') : t('passos.verificar')}</button>
      <p role="status" className="empty:hidden">{error}</p>
      {environment && <div className="mt-3">
        {Object.entries(environment.dependencias).map(([name, status]) => <p key={name}>{name}: {status}</p>)}
        <p className="mt-2 break-all">{t('passos.seusArquivos', { pasta: environment.pasta_dados })}</p>
        <p>{environment.observacao}</p>
      </div>}
      <details className={NOTAS}>
        <summary className="cursor-pointer font-medium text-slate-300">{t('passos.notas')}</summary>
        <p className="mt-2">{t('passos.notasInstalador')}</p>
      </details>
    </div>
  );
  const checklist = (
    <div className="bg-card/70 border border-linha p-4 rounded-xl">
      <div className="flex items-center gap-2 text-slate-200 font-bold text-base mb-3">
        <span className="text-ciano">✅</span> {t('passos.checklist')}
      </div>
      <ul className="space-y-2 text-sm text-slate-400 list-disc list-inside">
        {['ffmpeg', 'ollama', 'modelo', 'entrada', 'preview'].map(item => <li key={item}>{t(`passos.itensChecklist.${item}`)}</li>)}
      </ul>
    </div>
  );
  const dicas = (
    <div className="bg-card/70 border border-linha p-4 rounded-xl">
      <div className="flex items-center gap-2 text-slate-200 font-bold text-base mb-3">
        <span className="text-lima">💡</span> {t('passos.dicas')}
      </div>
      <ul className="space-y-2 text-sm text-slate-400 list-disc list-inside">
        {['hibrido', 'contexto', 'parar'].map(item => <li key={item}>{t(`passos.itensDicas.${item}`)}</li>)}
      </ul>
    </div>
  );
  // O uso do app é explicado no Como Usar; aqui fica só a preparação.
  const proximo = (
    <div className="flex flex-col sm:flex-row items-center justify-center gap-3 rounded-xl border border-cyan-400/40 bg-gradient-to-r from-purple-950/40 to-cyan-950/30 p-4 text-center">
      <p className="text-sm font-semibold text-slate-200">{t('passos.proximoTitulo')}</p>
      <button type="button" onClick={() => window.dispatchEvent(new CustomEvent('clippro:como-usar', { detail: 'curadoria' }))}
        className="rounded-xl border border-cyan-400/60 bg-cyan-950/50 px-4 py-2 text-sm font-bold text-cyan-200 hover:bg-cyan-900/60">
        {t('passos.proximoBotao')} →
      </button>
    </div>
  );

  // À esquerda, o modelo de IA com o Hardware & Pastas ao lado
  // e, embaixo, o convite para o Como Usar; numa coluna estreita à direita, checklist, dicas e
  // dependências, um sobre o outro.
  return (
    <>
      <TituloCompacto titulo={t('passos.titulo')} subtitulo={t('passos.subtitulo')} />
      <div className="grid grid-cols-1 items-start gap-4 lg:grid-cols-[minmax(0,1fr)_340px]">
        <div className="flex min-w-0 flex-col gap-4">
          <div className="grid grid-cols-1 items-start gap-4 2xl:grid-cols-[minmax(0,1fr)_360px]">
            <ModelCard />
            <PainelHardware statusInfo={statusInfo} estadoOllama={estadoOllama} />
          </div>
          {proximo}
        </div>
        <div className="flex flex-col gap-4">{checklist}{dicas}{dependencias}</div>
      </div>
    </>
  );
}
