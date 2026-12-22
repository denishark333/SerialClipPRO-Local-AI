import { useEffect, useId, useRef, useState } from 'react';
import { apiFetch } from '../../api';
import { useI18n } from '../../i18n/useI18n';
import { tamanho } from '../../tamanho';

const pedir = (rota, corpo) => apiFetch(rota, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(corpo) });

const VAZIO = { fase: 'carregando', etapa: null, projeto: '', erro: '' };

/** Nome de um item do resumo: os efeitos usam o nome que têm na Edição de Cortes. */
const rotuloDoItem = (item, t) => item.startsWith('efeito_')
  ? t(`revisao.efeitos.tipos.${item.slice(7)}.nome`) : t(`capcut.itens.${item}`);

/**
 * Enviar para o CapCut (experimental): cria lá um projeto novo com o corte desmontado em faixas.
 *
 * A janela mostra antes o que vai e o que fica de fora daquele corte. Na Edição, ``edicao()`` devolve os
 * ``efeitos`` da tela e, com algo ainda não aplicado, a função ``aplicar``: o envio aplica primeiro, e o servidor
 * espera o corte ficar pronto antes de criar o projeto.
 */
export function EnviarCapCut({ nome, rotulo, edicao, className }) {
  const { t } = useI18n();
  const janela = useRef(null);
  const [aberto, setAberto] = useState(false);
  const [resumo, setResumo] = useState(null);
  const [aplicar, setAplicar] = useState(null);
  const [envio, setEnvio] = useState(VAZIO);
  const id = useId();

  useEffect(() => {
    const dialogo = janela.current;
    if (!dialogo) return;
    if (aberto && !dialogo.open) dialogo.showModal();
    if (!aberto && dialogo.open) dialogo.close();
  }, [aberto]);

  // Acompanha o envio enquanto a janela está aberta; fechar não o interrompe.
  const enviando = aberto && envio.fase === 'enviando';
  useEffect(() => {
    if (!enviando) return;
    let ativo = true;
    let timer;
    const consultar = async () => {
      try {
        const estado = await (await apiFetch('/capcut/status')).json();
        if (!ativo) return;
        if (!estado.executando) {
          setEnvio({ ...VAZIO, fase: estado.erro ? 'pronto' : 'criado', projeto: estado.projeto || '', erro: estado.erro || '' });
          return;
        }
        setEnvio(atual => ({ ...atual, etapa: estado.etapa }));
      } catch { /* O servidor não respondeu desta vez: tenta de novo. */ }
      if (ativo) timer = setTimeout(consultar, 1000);
    };
    consultar();
    return () => { ativo = false; clearTimeout(timer); };
  }, [enviando]);

  const abrir = async () => {
    setAberto(true);
    const naTela = edicao?.();
    setAplicar(() => naTela?.aplicar ?? null);
    setResumo(null); setEnvio(VAZIO);
    try {
      const [dados, estado] = await Promise.all([
        pedir('/capcut/resumo', { nome, ...(naTela && { efeitos: naTela.efeitos }) }).then(r => r.json()),
        apiFetch('/capcut/status').then(r => r.json()),
      ]);
      setResumo(dados);
      setEnvio({ ...VAZIO, fase: estado.executando && estado.nome === nome ? 'enviando' : 'pronto' });
    } catch (erro) { setEnvio({ ...VAZIO, fase: 'pronto', erro: erro.message }); }
  };

  const criar = async () => {
    setEnvio({ ...VAZIO, fase: 'aplicando', etapa: 'aplicando' });
    try {
      if (aplicar) {
        await aplicar();
        setAplicar(null);   // Já aplicado: tentar de novo só envia.
      }
      await pedir('/capcut/enviar', { nome });
      setEnvio({ ...VAZIO, fase: 'enviando', etapa: aplicar ? 'aplicando' : null });
    } catch (erro) { setEnvio({ ...VAZIO, fase: 'pronto', erro: erro.message }); }
  };

  const fechar = () => setAberto(false);
  const impedimento = resumo && !resumo.base ? 'semBase' : resumo && !resumo.capcut ? 'semCapcut' : null;
  const lista = (itens, sinal, cor) => <ul className="mt-1.5 flex flex-col gap-1 text-xs text-slate-200">
    {itens.map(item => <li key={item} className="flex gap-2"><span aria-hidden="true" className={`font-bold ${cor}`}>{sinal}</span>{rotuloDoItem(item, t)}</li>)}
  </ul>;

  return (
    <>
      <button type="button" onClick={abrir} className={className}>{t('capcut.abrir')}</button>
      <dialog ref={janela} onCancel={e => { e.preventDefault(); e.stopPropagation(); fechar(); }} aria-labelledby={`${id}-janela`}
        className="m-auto w-[94vw] max-w-lg max-h-[92vh] overflow-y-auto rounded-2xl border border-cyan-500 bg-card p-4 text-left text-forte shadow-2xl shadow-sombra-ciano/60 backdrop:bg-black/80 sm:p-6">
        {aberto && <div className="flex flex-col gap-4">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h3 id={`${id}-janela`} className="text-lg font-black">{t('capcut.titulo')}</h3>
              <span className="rounded-full border border-amber-500/50 bg-amber-950/30 px-2 py-0.5 text-[10px] font-bold text-amber-200">{t('capcut.experimental')}</span>
              {/* Na Edição não: sair para o Como Usar perderia o que ainda não foi aplicado. */}
              {!edicao && <button type="button" onClick={() => { fechar(); window.dispatchEvent(new CustomEvent('clippro:como-usar', { detail: 'capcut' })); }}
                className="ml-auto rounded-full border border-cyan-400/50 px-2.5 py-0.5 text-[11px] font-bold text-cyan-300 hover:bg-cyan-950/40">
                ? {t('estudio.comoFuncionaPodcast')}
              </button>}
            </div>
            <p className="text-xs text-slate-400">{rotulo}</p>
            {envio.fase !== 'criado' && <p className="mt-2 text-xs leading-relaxed text-slate-300">{t('capcut.dica')}</p>}
          </div>

          {envio.fase === 'carregando' && <p role="status" className="text-xs text-slate-400">{t('capcut.carregando')}</p>}
          {envio.erro && <p role="alert" className="rounded-lg border border-amber-500/40 bg-amber-950/30 px-3 py-2 text-xs text-amber-200">{envio.erro}</p>}

          {envio.fase === 'criado' ? <div role="status" className="rounded-lg border border-cyan-400/50 bg-cyan-950/30 px-3 py-3 text-sm text-cyan-100">
            <p className="font-bold">{t('capcut.pronto')}</p>
            <p className="mt-1 break-words font-semibold text-forte">{envio.projeto}</p>
            <p className="mt-2 text-xs leading-relaxed">{t('capcut.ondeAchar')}</p>
          </div> : resumo && envio.fase !== 'carregando' && <>
            {impedimento && <p className="rounded-lg border border-amber-500/40 bg-amber-950/30 px-3 py-2 text-xs leading-relaxed text-amber-200">{t(`capcut.${impedimento}`)}</p>}
            {aplicar && !impedimento && <p className="rounded-lg border border-amber-500/40 bg-amber-950/30 px-3 py-2 text-xs leading-relaxed text-amber-200">{t('capcut.aplicarAntes')}</p>}
            {resumo.vai.length > 0 && <div className={`grid gap-4 ${resumo.fora.length ? 'sm:grid-cols-2' : ''}`}>
              <section aria-label={t('capcut.vai')}>
                <h4 className="text-xs font-bold text-cyan-200">{t('capcut.vai')}</h4>
                {lista(resumo.vai, '✓', 'text-cyan-300')}
              </section>
              {resumo.fora.length > 0 && <section aria-label={t('capcut.fora')}>
                <h4 className="text-xs font-bold text-amber-200">{t('capcut.fora')}</h4>
                {lista(resumo.fora, '–', 'text-amber-300')}
              </section>}
            </div>}
            {!impedimento && <p className="text-xs leading-relaxed text-slate-400">
              {resumo.bytes ? t('capcut.espaco', { tamanho: tamanho(resumo.bytes) }) : t('capcut.semEspacoExtra')}
              {resumo.projeto && <span className="mt-1 block">{t('capcut.jaExiste', { nome: resumo.projeto })}</span>}
              {!resumo.versao_testada && <span className="mt-1 block text-amber-200">{t('capcut.versaoNova')}</span>}
            </p>}
          </>}

          <div className="flex flex-wrap items-center justify-between gap-3 border-t border-linha-fraca pt-4">
            <span role="status" className="flex items-center gap-2 text-xs text-cyan-300">
              {['aplicando', 'enviando'].includes(envio.fase) && <>
                <span aria-hidden="true" className="h-2 w-2 animate-pulse rounded-full bg-cyan-300 motion-reduce:animate-none" />
                {t(`capcut.etapas.${envio.etapa || 'analisando'}`)}
              </>}
            </span>
            <div className="flex gap-2">
              {resumo && !impedimento && envio.fase !== 'criado' && <button type="button" onClick={criar} disabled={envio.fase !== 'pronto'}
                className="rounded-lg bg-gradient-to-r from-cyan-600 to-blue-600 px-4 py-2 text-sm font-bold text-white shadow transition hover:brightness-110 disabled:opacity-50">
                {t(aplicar ? 'capcut.aplicarECriar' : 'capcut.criar')}
              </button>}
              <button type="button" onClick={fechar}
                className="rounded-lg border border-linha-forte px-4 py-2 text-sm font-bold text-slate-200 transition hover:border-purple-400">
                {t('comum.fechar')}
              </button>
            </div>
          </div>
        </div>}
      </dialog>
    </>
  );
}
