import { useEffect, useId, useRef, useState } from 'react';
import { useI18n } from '../../i18n/useI18n';
import { useDialog } from './useDialog';
import { BellIcon } from '../icons/Icons';

// Marcado em "Já apoiei": o aviso deixa de abrir sozinho ao abrir o app (o sino continua abrindo).
const CHAVE_APOIOU = 'clippro_apoio_github';
// O convite do fork: "feito" (Já fiz), "dispensado" (Não mostrar mais) ou "visto". Quem já deu a estrela vê o
// painel abrir sozinho uma única vez por causa dele; quem resolveu (fez ou dispensou) não o vê abrir de novo.
const CHAVE_FORK = 'clippro_fork_github';
const URL_GITHUB = 'https://github.com/denishark333/SerialClipPRO-Local-AI';
// Espera a tela montar antes de abrir sozinho, para a animação ser vista.
const ESPERA_ABERTURA = 1200;

// Desenho do botão Star da página do GitHub (sem a contagem, que exigiria consultar a internet),
// para o usuário saber o que procurar ao chegar lá. É só ilustração: não é clicável.
function BotaoEstrelaGithub() {
  return <span aria-hidden="true" className="notificacao-estrela inline-flex shrink-0 items-stretch overflow-hidden rounded-md border border-[#3d444d] bg-[#212830] text-xs font-semibold text-[#f0f6fc]">
    <span className="flex items-center gap-1.5 px-2.5 py-1">
      <svg viewBox="0 0 16 16" className="h-3.5 w-3.5" fill="currentColor"><path d="M8 .25a.75.75 0 0 1 .673.418l1.882 3.815 4.21.612a.75.75 0 0 1 .416 1.279l-3.046 2.97.719 4.192a.751.751 0 0 1-1.088.791L8 12.347l-3.766 1.98a.75.75 0 0 1-1.088-.79l.72-4.194L.818 6.374a.75.75 0 0 1 .416-1.28l4.21-.611L7.327.668A.75.75 0 0 1 8 .25Zm0 2.445L6.615 5.5a.75.75 0 0 1-.564.41l-3.097.45 2.24 2.184a.75.75 0 0 1 .216.664l-.528 3.084 2.769-1.456a.75.75 0 0 1 .698 0l2.77 1.456-.53-3.084a.75.75 0 0 1 .216-.664l2.24-2.183-3.096-.45a.75.75 0 0 1-.564-.41L8 2.694Z" /></svg>
      Star
    </span>
    <span className="flex items-center border-l border-[#3d444d] px-1.5">
      <svg viewBox="0 0 16 16" className="h-3 w-3" fill="currentColor"><path d="m4.427 7.427 3.396 3.396a.25.25 0 0 0 .354 0l3.396-3.396A.25.25 0 0 0 11.396 7H4.604a.25.25 0 0 0-.177.427Z" /></svg>
    </span>
  </span>;
}

// Desenho do botão Fork da página do GitHub, pelo mesmo motivo do da estrela.
function BotaoForkGithub() {
  return <span aria-hidden="true" className="notificacao-estrela inline-flex shrink-0 items-center gap-1.5 rounded-md border border-[#3d444d] bg-[#212830] px-2.5 py-1 text-xs font-semibold text-[#f0f6fc]">
    <svg viewBox="0 0 16 16" className="h-3.5 w-3.5" fill="currentColor"><path d="M5 5.372v.878c0 .414.336.75.75.75h4.5a.75.75 0 0 0 .75-.75v-.878a2.25 2.25 0 1 1 1.5 0v.878a2.25 2.25 0 0 1-2.25 2.25h-1.5v2.128a2.251 2.251 0 1 1-1.5 0V8.5h-1.5A2.25 2.25 0 0 1 3.5 6.25v-.878a2.25 2.25 0 1 1 1.5 0ZM5 3.25a.75.75 0 1 0-1.5 0 .75.75 0 0 0 1.5 0Zm6.75.75a.75.75 0 1 0 0-1.5.75.75 0 0 0 0 1.5Zm-3 8.75a.75.75 0 1 0-1.5 0 .75.75 0 0 0 1.5 0Z" /></svg>
    Fork
  </span>;
}

function ler(chave) {
  try { return localStorage.getItem(chave); } catch { return null; }
}

function gravar(chave, valor) {
  try { localStorage.setItem(chave, valor); } catch { /* sem armazenamento: vale só nesta sessão */ }
}

const lerApoiou = () => ler(CHAVE_APOIOU) === '1';

export function Notificacao() {
  const { t } = useI18n();
  const { notify } = useDialog();
  const [aberto, setAberto] = useState(false);
  const [automatico, setAutomatico] = useState(false);
  const [apoiou, setApoiou] = useState(lerApoiou);
  const [fork, setFork] = useState(() => ler(CHAVE_FORK) || '');
  const raiz = useRef(null);
  const botao = useRef(null);
  const painel = useRef(null);
  const id = useId();

  useEffect(() => {
    const forkPendente = !ler(CHAVE_FORK);
    if (lerApoiou() && !forkPendente) return undefined;
    const espera = setTimeout(() => {
      setAutomatico(true); setAberto(true);
      if (forkPendente) { gravar(CHAVE_FORK, 'visto'); setFork('visto'); }
    }, ESPERA_ABERTURA);
    return () => clearTimeout(espera);
  }, []);

  useEffect(() => {
    if (!aberto) return undefined;
    // Aberto pelo clique, o foco vai para o painel; aberto sozinho, não tira o foco do que o usuário faz.
    if (!automatico) painel.current?.focus();
    const fora = event => {
      if (!raiz.current?.contains(event.target)) setAberto(false);
    };
    const teclado = event => {
      if (event.key === 'Escape') {
        event.preventDefault();
        setAberto(false);
        botao.current?.focus();
      }
    };
    document.addEventListener('pointerdown', fora);
    document.addEventListener('keydown', teclado);
    return () => {
      document.removeEventListener('pointerdown', fora);
      document.removeEventListener('keydown', teclado);
    };
  }, [aberto, automatico]);

  function marcarApoio(valor) {
    setApoiou(valor);
    gravar(CHAVE_APOIOU, valor ? '1' : '0');
  }

  function marcarFork(valor) {
    setFork(valor);
    gravar(CHAVE_FORK, valor);
  }

  async function irParaGithub(pagina = '') {
    if (!window.pywebview?.api?.abrir_github) {
      window.open(pagina ? `${URL_GITHUB}/${pagina}` : URL_GITHUB, '_blank', 'noopener');
      return;
    }
    try {
      if (!await window.pywebview.api.abrir_github(pagina)) notify(t('cabecalho.navegadorFalhou'), t('notificacao.titulo'));
    } catch (error) { notify(error.message, t('notificacao.titulo')); }
  }

  return <div ref={raiz} className="relative">
    <button ref={botao} type="button" title={t('notificacao.titulo')} aria-label={t('notificacao.titulo')}
      aria-haspopup="dialog" aria-expanded={aberto} aria-controls={aberto ? id : undefined}
      onClick={() => { setAutomatico(false); setAberto(value => !value); }}
      className={`flex h-9 w-9 items-center justify-center rounded-xl border bg-barra transition focus-visible:outline-2 focus-visible:outline-cyan-400 ${aberto ? 'border-cyan-400/60' : 'border-linha-fraca hover:border-purple-500/60'}`}>
      <span className={aberto && automatico ? 'notificacao-sino' : undefined}><BellIcon className="h-5 w-5" metallic /></span>
    </button>
    {aberto && <div ref={painel} id={id} role="dialog" aria-label={t('notificacao.titulo')} tabIndex={-1}
      className="notificacao-painel absolute right-full top-0 z-40 mr-2 w-80 max-w-[calc(100vw-4rem)] rounded-xl border border-purple-500/50 bg-card p-4 shadow-xl shadow-black/50 outline-none">
      <h2 className="text-sm font-bold text-purple-100">{t('notificacao.titulo')}</h2>
      <div className="mt-3 flex items-center justify-between gap-3 rounded-lg border border-purple-900/60 bg-recuo/30 px-3 py-2">
        <span className="text-[11px] leading-snug text-slate-400">{t('notificacao.dica')}</span>
        <BotaoEstrelaGithub />
      </div>
      <div className="mt-3 flex items-end gap-3">
        <div className="flex-1">
          <p className="text-xs leading-relaxed text-slate-300">{t('notificacao.texto')}</p>
          <label className="mt-2 flex cursor-pointer items-center gap-2 text-xs text-slate-300">
            <input type="checkbox" checked={apoiou} onChange={e => marcarApoio(e.target.checked)}
              className="h-4 w-4 accent-cyan-400" />
            {t('notificacao.jaApoiei')}
          </label>
        </div>
        <button type="button" onClick={() => irParaGithub()}
          className="shrink-0 rounded-lg border border-purple-400/60 bg-purple-700 px-3 py-2 text-xs font-bold text-white hover:bg-purple-600 focus-visible:outline-2 focus-visible:outline-cyan-400">
          {t('notificacao.irGithub')}
        </button>
      </div>

      <section aria-labelledby={`${id}-fork`} className="mt-4 border-t border-purple-900/60 pt-4">
        <h3 id={`${id}-fork`} className="text-sm font-bold text-purple-100">{t('notificacao.fork.titulo')}</h3>
        <div className="mt-3 flex items-center justify-between gap-3 rounded-lg border border-purple-900/60 bg-recuo/30 px-3 py-2">
          <span className="text-[11px] leading-snug text-slate-400">{t('notificacao.dica')}</span>
          <BotaoForkGithub />
        </div>
        <p className="mt-3 text-xs leading-relaxed text-slate-300">{t('notificacao.fork.texto')}</p>
        <p className="mt-2 text-xs leading-relaxed text-slate-300">{t('notificacao.fork.codigo')}</p>
        <p className="mt-2 text-[11px] text-slate-400">{t('notificacao.fork.conta')}</p>
        <div className="mt-3 flex items-end gap-3">
          <div className="flex flex-1 flex-col items-start gap-2">
            <label className="flex cursor-pointer items-center gap-2 text-xs text-slate-300">
              <input type="checkbox" checked={fork === 'feito'} onChange={e => marcarFork(e.target.checked ? 'feito' : 'visto')}
                className="h-4 w-4 accent-cyan-400" />
              {t('notificacao.fork.jaFiz')}
            </label>
            {fork !== 'feito' && fork !== 'dispensado' && (
              <button type="button" onClick={() => { marcarFork('dispensado'); setAberto(false); botao.current?.focus(); }}
                className="text-[11px] text-slate-400 underline underline-offset-2 hover:text-slate-200 focus-visible:outline-2 focus-visible:outline-cyan-400">
                {t('notificacao.fork.naoMostrar')}
              </button>
            )}
          </div>
          <button type="button" onClick={() => irParaGithub('fork')}
            className="shrink-0 rounded-lg border border-purple-400/60 bg-purple-700 px-3 py-2 text-xs font-bold text-white hover:bg-purple-600 focus-visible:outline-2 focus-visible:outline-cyan-400">
            {t('notificacao.fork.botao')}
          </button>
        </div>
      </section>
    </div>}
  </div>;
}
