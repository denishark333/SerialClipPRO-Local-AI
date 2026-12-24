import React, { useEffect, useRef, useState } from 'react';
import { apiFetch } from '../../api';
import { useI18n } from '../../i18n/useI18n';
import { TituloCompacto } from '../layout/TituloCompacto';
import { PainelHardware } from '../pipeline/PainelHardware';
import { NO_CELULAR } from '../../noCelular';
import { avisarMudancaDaIA } from '../../useEstadoOllama';
import { useTrocaPorAba } from '../../useTrocaPorAba';
import { IaPorChave } from './IaPorChave';
import { IaPorConta } from './IaPorConta';
import { EnderecoProprio, PROPRIO } from './EnderecoProprio';
import { LinhaModelo } from './LinhaModelo';
import { AbasEmUso } from './AbasEmUso';
import { CartaoTranscricao } from './CartaoTranscricao';
import { BotaoComoFunciona } from '../studio/LupaWebcam';

// Os dois cartões do topo seguem o mesmo molde: título, ações e notas retráteis.
const CARTAO = 'min-w-0 bg-card border border-linha p-5 rounded-xl text-sm flex flex-col gap-3';
const NOTAS = 'text-slate-400 border border-linha rounded-lg p-3';

// As IAs possíveis da curadoria, no mesmo card: a local (Ollama), a do serviço por API Key, a da conta do ChatGPT e,
// em Avançado, a de um endereço próprio.
const ABAS = ['local', 'chave', 'conta', 'avancado'];
/** A aba de cada provedor: a IA local, a conta do ChatGPT, o endereço próprio (Avançado) ou um serviço por API Key. */
const abaDe = provedor => (!provedor || provedor === 'ollama' ? 'local' : provedor === 'chatgpt' ? 'conta'
  : provedor === PROPRIO ? 'avancado' : 'chave');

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

/** Abrir e fechar o Ollama junto com o app. Só aparece onde o app faz isso: na janela do Windows. */
function OllamaJunto({ ligado, onMudou }) {
  const { t } = useI18n();
  const [ocupado, setOcupado] = useState(false);
  const [erro, setErro] = useState('');
  async function mudar() {
    setOcupado(true); setErro('');
    try {
      onMudou(await (await apiFetch('/ia/ollama', {
        method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ ligado: !ligado }),
      })).json());
    } catch (e) { setErro(e.message); }
    finally { setOcupado(false); }
  }
  return (
    <div className="flex items-center gap-3 rounded-lg border border-linha px-3 py-2">
      <div className="mr-auto min-w-0">
        <p id="ollama-junto" className="font-semibold text-slate-200">{t('passos.ollamaJunto')}</p>
        <p id="ollama-junto-dica" className="text-slate-400">{t('passos.ollamaJuntoDica')}</p>
        <p role="alert" className="text-amber-400 empty:hidden">{erro}</p>
      </div>
      <button type="button" role="switch" aria-checked={ligado} aria-labelledby="ollama-junto" aria-describedby="ollama-junto-dica"
        disabled={ocupado} onClick={mudar}
        className={`relative h-6 w-11 shrink-0 rounded-full border transition-colors focus-visible:outline-2 focus-visible:outline-cyan-400 disabled:opacity-60 ${ligado ? 'border-cyan-400/60 bg-cyan-600' : 'border-linha-forte bg-interruptor'}`}>
        <span className={`absolute left-0.5 top-0.5 h-[18px] w-[18px] rounded-full bg-white shadow transition-transform ${ligado ? 'translate-x-5' : ''}`} />
      </button>
    </div>
  );
}

function ModelCard({ estadoOllama }) {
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
  const { erro: erroTroca, trocar } = useTrocaPorAba('/ia/provedor', info, novo => {
    setInfo(novo);
    setEscolhido(novo.modelo_id);
    avisarMudancaDaIA();
  });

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
  // O Ollama terminou de abrir com esta página na tela: agora a lista de modelos existe.
  const abrindo = estadoOllama === 'abrindo';
  const estavaAbrindo = useRef(abrindo);
  useEffect(() => {
    const terminou = estavaAbrindo.current && !abrindo;
    estavaAbrindo.current = abrindo;
    if (!terminou) return undefined;
    const timer = setTimeout(carregar, 0);
    return () => clearTimeout(timer);
  }, [abrindo]);

  /** Abrir uma aba passa a usar a IA dela. Sem chave ou conta guardada, a aba só mostra como começar. */
  function abrirAba(id) {
    setAba(id); setMensagem('');
    trocar(dados => {
      // Com chave em mais de um serviço, volta o último usado. O endereço próprio vale só na aba Avançado.
      const servicos = dados.servicos || [];
      const comChave = servicos.filter(s => s.chave_final && s.id !== PROPRIO);
      return { local: 'ollama', chave: (comChave.find(s => s.id === dados.servico_chave) || comChave[0])?.id,
        conta: dados.chatgpt?.conectado && dados.chatgpt.id,
        avancado: servicos.find(s => s.id === PROPRIO && s.endereco)?.id }[id];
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
      <div className="flex min-h-9 items-center gap-2 max-md:flex-wrap">
        <h3 className="mr-auto text-base font-bold text-slate-200">{t('passos.modeloTitulo')}</h3>
        <BotaoComoFunciona secao="ia" className="shrink-0" />
        {aba === 'local' && <><button disabled={!info || salvando || semMudanca} onClick={salvar}
          className="h-9 rounded-lg bg-purple-700 px-4 font-semibold hover:bg-purple-600 disabled:opacity-50 disabled:hover:bg-purple-700">
          {salvando ? t('passos.salvando') : !info || semMudanca ? t('passos.selecionado') : t('passos.selecionar')}
        </button>
        {botaoAtualizar}</>}
      </div>
      <AbasEmUso grupo="ia" rotulo={t('passos.modeloTitulo')} aba={aba} onAba={abrirAba} emUso={info ? abaEmUso : null}
        abas={ABAS.map(id => ({ id, nome: t(`passos.abasIA.${id}`) }))} />
      <p role="alert" className="text-amber-400 empty:hidden">{erroTroca}</p>
      <div className="grid flex-1">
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
      {info && typeof info.abrir_ollama === 'boolean' && !NO_CELULAR && (
        <OllamaJunto ligado={info.abrir_ollama} onMudou={dados => { setInfo(dados); avisarMudancaDaIA(); }} />
      )}
      {info && !info.ollama_online && (abrindo
        ? <p role="status" className="text-slate-300">{t('passos.ollamaAbrindo')}</p>
        : <p className="text-amber-400">{t('passos.ollamaOffline')}</p>)}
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

  // À esquerda, as duas escolhas lado a lado (a IA da curadoria e quem transcreve), uma sobre a outra quando
  // a coluna é estreita, e embaixo o convite para o Como Usar; numa coluna estreita à direita, Hardware &
  // Pastas, checklist, dicas e dependências, um sobre o outro.
  return (
    <>
      <TituloCompacto titulo={t('passos.titulo')} subtitulo={t('passos.subtitulo')} />
      <div className="grid grid-cols-1 items-start gap-4 lg:grid-cols-[minmax(0,1fr)_340px]">
        <div className="@container flex min-w-0 flex-col gap-4">
          <div className="grid grid-cols-1 gap-4 @min-[1040px]:grid-cols-2">
            <ModelCard estadoOllama={estadoOllama} />
            <CartaoTranscricao className={CARTAO} />
          </div>
          {proximo}
        </div>
        <div className="flex flex-col gap-4">
          <PainelHardware statusInfo={statusInfo} estadoOllama={estadoOllama} />
          {checklist}{dicas}{dependencias}
        </div>
      </div>
    </>
  );
}
