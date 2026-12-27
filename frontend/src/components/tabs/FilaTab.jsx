import { useEffect, useRef, useState } from 'react';
import { apiFetch } from '../../api';
import { useI18n } from '../../i18n/useI18n';
import { useCompartilhado } from '../../painel';
import { DURACAO_MONTAGEM, plataformaDoLink } from '../../opcoesPipeline';
import { LIMITE_CAMPOS, campoAtual, campoDoItem, campoNovo, comEntrada, pedidoDoCampo } from '../../fila';
import { useDialog } from '../layout/useDialog';
import { CampoVideo } from '../fila/CamposFila';
import { ListaFila } from '../fila/ListaFila';
import { CarrosselModos } from '../pipeline/CarrosselModos';
import { PainelConfiguracoes } from '../pipeline/PainelConfiguracoes';
import { AvisoForaDoPc } from '../pipeline/AvisoForaDoPc';
import { PainelMonitoramento } from '../pipeline/PainelMonitoramento';
import { estiloModo } from '../pipeline/coresModo';
import { StudioCropper } from '../studio/StudioCropper';
import { configParaEnquadramento } from '../studio/enquadramento';
import { useLargura, useTelaLarga } from '../studio/useEstudioHorizontal';
import { usePreview } from '../studio/usePreview';

const link = 'shrink-0 rounded-md text-xs font-semibold text-cyan-300 underline-offset-2 hover:underline focus-visible:outline-2 focus-visible:outline-cyan-400';

/**
 * Fila de vídeos: a tela do Pipeline, com vários campos no lugar de um e a lista no lugar da Galeria.
 * O carrossel, as escolhas e o Modo Estúdio são os mesmos, e mostram os do campo ativo (ou do vídeo da
 * lista que está sendo ajustado). ``padrao``: as escolhas atuais do Pipeline, de onde cada campo parte.
 * ``rascunhos`` fica no App: trocar de aba não perde os vídeos digitados.
 */
export function FilaTab({ rascunhos, setRascunhos, padrao, fila, pedir, statusInfo, carregando, estadoOllama = null, irPara, verCortes }) {
  const { t } = useI18n();
  const { notify } = useDialog();
  const { campos, edicao } = rascunhos;
  const campo = campoAtual(rascunhos);
  const escolhas = { ...padrao, ...campo.escolhas };
  const numero = edicao ? 0 : campos.indexOf(campo) + 1;
  const nomeDoCampo = edicao ? t('fila.ajuste.este') : t('fila.video', { numero });

  const [ocupado, setOcupado] = useState(false);
  const [trechosAbertos, setTrechosAbertos] = useState(false);
  const gradeRef = useRef(null);
  const telaLarga = useTelaLarga();
  const larguraGrade = useLargura(gradeRef, telaLarga);
  const { carregandoPreview, previewPronto, erroPreview } = usePreview(campo.entrada);

  // O enquadramento salvo no Pipeline: é o de todo campo em que a pessoa ainda não mexeu.
  const [enquadramentoSalvo, setEnquadramentoSalvo] = useState(null);
  useCompartilhado('estudio_salvo', undefined, config => setEnquadramentoSalvo(configParaEnquadramento(config)));
  useEffect(() => {
    let valendo = true;
    apiFetch('/studio-config').then(resposta => resposta.json())
      .then(dados => { if (valendo) setEnquadramentoSalvo(configParaEnquadramento(dados)); })
      .catch(erro => { if (valendo) { setEnquadramentoSalvo(configParaEnquadramento(null)); notify(erro.message); } });
    return () => { valendo = false; };
    // Uma vez ao abrir a aba.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const mudarCampo = (chave, mudar) => setRascunhos(atual => atual.edicao?.campo.chave === chave
    ? { ...atual, edicao: { ...atual.edicao, campo: mudar(atual.edicao.campo) } }
    : { ...atual, campos: atual.campos.map(item => item.chave === chave ? mudar(item) : item) });
  const mudar = parcial => mudarCampo(campo.chave, atual => ({ ...atual, ...(typeof parcial === 'function' ? parcial(atual) : parcial) }));
  const escolher = nome => valor => mudar(atual => ({ escolhas: { ...atual.escolhas, [nome]: valor } }));
  const lista = nome => valor => mudar(atual => ({ [nome]: typeof valor === 'function' ? valor(atual[nome]) : valor }));
  const selecionar = chave => setRascunhos(atual => atual.ativo === chave ? atual : { ...atual, ativo: chave });
  const nosOutros = parcial => setRascunhos(atual => ({ ...atual, campos: atual.campos.map(item => ({ ...item, ...parcial })) }));
  const tirarCampo = item => setRascunhos(atual => {
    // Com vídeo, o × limpa o campo; vazio, tira o campo, mas nunca os três primeiros.
    if (item.entrada) return { ...atual, campos: atual.campos.map(outro => outro.chave === item.chave ? comEntrada(outro, '') : outro) };
    const restantes = atual.campos.filter(outro => outro.chave !== item.chave);
    return { ...atual, campos: restantes, ativo: atual.ativo === item.chave ? restantes[0].chave : atual.ativo };
  });
  const maisUm = () => setRascunhos(atual => {
    const novo = campoNovo();
    return { ...atual, campos: [...atual.campos, novo], ativo: novo.chave };
  });

  const resumir = (o, total, enquadramento) => ({ modo: o.modoCuradoria, texto: [
    t(`pipeline.modosCurtos.${o.modoCuradoria}`),
    o.modoCuradoria === 'manual' ? t(total === 1 ? 'pipeline.manual.resumoUm' : 'pipeline.manual.resumo', { total })
      : t('pipeline.ateCortes', { total: o.maxCortes }),
    enquadramento && t(enquadramento.ativo ? `fila.enquadramentos.${enquadramento.layout}` : `fila.enquadramentos.${enquadramento.vertical}`),
  ].filter(Boolean).join(' · ') });
  const resumoDoCampo = item => resumir({ ...padrao, ...item.escolhas }, item.trechos.length, item.enquadramento ?? enquadramentoSalvo);
  const resumoDoItem = item => { const c = campoDoItem(item); return resumir({ ...padrao, ...c.escolhas }, c.trechos.length, c.enquadramento); };

  async function fazer(...pedido) {
    try { return await pedir(...pedido); } catch (erro) { notify(erro.message); return null; }
  }
  const trechosPorArrumar = (item, erro) => {
    if (!edicao) selecionar(item.chave);
    setTrechosAbertos(true);
    notify(t(`pipeline.manual.${erro}`, { maximo: DURACAO_MONTAGEM / 60 }));
  };

  const cheios = campos.filter(item => item.entrada.trim());
  /** Manda os campos preenchidos para a fila. O que não entrou fica no campo, com o motivo. */
  async function adicionar() {
    const pedidos = cheios.map(item => ({ item, ...pedidoDoCampo(item, padrao) }));
    const errado = pedidos.find(({ erro }) => erro);
    if (errado) { trechosPorArrumar(errado.item, errado.erro); return false; }
    const recusados = [];
    for (const { item, corpo } of pedidos) {
      try {
        await pedir('/itens', corpo);
        // O campo fica livre para outro vídeo, com as mesmas escolhas e o mesmo enquadramento.
        mudarCampo(item.chave, atual => comEntrada(atual, ''));
      } catch (erro) {
        recusados.push(item);
        mudarCampo(item.chave, atual => ({ ...atual, erro: erro.message }));
      }
    }
    if (recusados.length) { selecionar(recusados[0].chave); notify(t('fila.recusados', { total: recusados.length })); }
    return !recusados.length;
  }
  const ocupando = acao => async () => {
    if (ocupado) return;
    setOcupado(true);
    try { await acao(); } finally { setOcupado(false); }
  };
  const soAdicionar = ocupando(adicionar);
  const iniciar = ocupando(async () => { if (await adicionar()) await fazer('/iniciar'); });
  const ajustar = item => {
    setRascunhos(atual => ({ ...atual, edicao: { id: item.id, campo: campoDoItem(item) } }));
    gradeRef.current?.scrollIntoView?.({ behavior: 'smooth', block: 'start' });
  };
  const fecharAjuste = () => setRascunhos(atual => ({ ...atual, edicao: null }));
  const salvarAjuste = ocupando(async () => {
    const { corpo, erro } = pedidoDoCampo(campo, padrao);
    if (erro) { trechosPorArrumar(campo, erro); return; }
    if (await fazer(`/itens/${edicao.id}`, corpo, 'PUT')) fecharAjuste();
  });

  const { rodando, pausa } = fila;
  const esperando = fila.itens.filter(item => item.estado === 'aguardando');
  const paraRodar = esperando.length + cheios.length;
  const usaIa = [...cheios.map(item => item.escolhas.modoCuradoria ?? padrao.modoCuradoria), ...esperando.map(item => item.opcoes.modo_curadoria)]
    .some(modo => modo !== 'manual');
  const quantos = (chave, total) => t(`fila.${chave}${total === 1 ? 'Um' : ''}`, { total });

  const principal = 'flex w-full items-center justify-center rounded-xl py-3 text-sm font-black uppercase tracking-wider transition-all focus-visible:outline-2 focus-visible:outline-cyan-400 '
    + 'bg-[linear-gradient(90deg,var(--cor),var(--cor2))] text-[#05070b] shadow-[0_0_20px_-4px_var(--brilho)] hover:brightness-110 '
    + 'disabled:cursor-not-allowed disabled:bg-none disabled:bg-slate-800 disabled:text-slate-400 disabled:shadow-none disabled:hover:brightness-100';
  const secundario = 'flex w-full items-center justify-center rounded-xl border border-linha bg-card py-2.5 text-xs font-bold text-slate-200 transition hover:border-purple-500/60 hover:text-forte '
    + 'focus-visible:outline-2 focus-visible:outline-cyan-400 disabled:cursor-not-allowed disabled:opacity-40';

  const botoes = edicao ? <>
    <button type="button" onClick={salvarAjuste} disabled={ocupado || !campo.entrada.trim()} className={principal}>{t('fila.ajuste.salvar')}</button>
    <button type="button" onClick={fecharAjuste} disabled={ocupado} className={secundario}>{t('fila.ajuste.cancelar')}</button>
  </> : rodando ? <>
    <button type="button" onClick={soAdicionar} disabled={ocupado || !cheios.length} className={principal}>
      {cheios.length ? quantos('adicionarVideos', cheios.length) : t('fila.adicionar')}</button>
    <div className="grid grid-cols-2 gap-2.5">
      <button type="button" aria-pressed={fila.pausar_depois} disabled={fila.parando} onClick={() => fazer('/pausar', { ativo: !fila.pausar_depois })}
        className={`${secundario} ${fila.pausar_depois ? 'border-amber-400/70 bg-amber-950/30 text-amber-300' : ''}`}>
        {t(fila.pausar_depois ? 'fila.naoPausar' : 'fila.pausar')}</button>
      <button type="button" disabled={fila.parando} onClick={() => fazer('/parar')} title={t('fila.pararDica')}
        className="rounded-xl bg-gradient-to-r from-red-600 via-rose-600 to-orange-600 py-2.5 text-xs font-bold text-white hover:opacity-90 focus-visible:outline-2 focus-visible:outline-cyan-400 disabled:opacity-50">
        {t(fila.parando ? 'fila.parando' : 'fila.parar')}</button>
    </div>
  </> : <>
    <button type="button" data-iniciar onClick={iniciar} disabled={ocupado || !paraRodar} className={principal}>
      {paraRodar ? quantos(pausa ? 'continuarVideos' : 'iniciarVideos', paraRodar) : t('fila.iniciar')}</button>
    <button type="button" onClick={soAdicionar} disabled={ocupado || !cheios.length} className={secundario}>{t('fila.soAdicionar')}</button>
  </>;

  return (
    <div ref={gradeRef} className={`grid grid-cols-1 items-start gap-3 md:grid-cols-2 ${telaLarga
      ? 'xl:grid-cols-[minmax(0,1fr)_minmax(0,1fr)_auto]' : ''}`}>
      <CarrosselModos modoCuradoria={escolhas.modoCuradoria} setModoCuradoria={escolher('modoCuradoria')} carregando={false} />

      {/* 1. OS VÍDEOS E AS ESCOLHAS DE CADA UM */}
      <div data-card="campos-fila" style={estiloModo(escolhas.modoCuradoria)}
        className="relative flex min-w-0 flex-col justify-between gap-3 overflow-hidden rounded-2xl border-2 border-transparent p-4 [background:linear-gradient(var(--color-barra),var(--color-barra))_padding-box,linear-gradient(135deg,var(--cor),var(--cor2))_border-box] shadow-[0_0_28px_-8px_var(--brilho)] md:col-start-1 md:row-start-2 xl:min-h-[var(--altura-pipeline)]">
        <div className="flex flex-col gap-2">
          <h2 className={edicao ? 'text-sm font-bold uppercase tracking-wider text-slate-200' : 'sr-only'}>{t(edicao ? 'fila.ajuste.titulo' : 'fila.videos')}</h2>
          {edicao
            ? <CampoVideo ativo campo={campo} resumo={resumoDoCampo(campo)} mudarEntrada={valor => mudarCampo(campo.chave, atual => comEntrada(atual, valor))} />
            : <>
              {campos.map((item, i) => <CampoVideo key={item.chave} numero={i + 1} campo={item} resumo={resumoDoCampo(item)} ativo={item === campo}
                selecionar={() => selecionar(item.chave)} mudarEntrada={valor => mudarCampo(item.chave, atual => comEntrada(atual, valor))}
                remover={item.entrada || i >= 3 ? () => tirarCampo(item) : null} />)}
              {campos.length < LIMITE_CAMPOS && <button type="button" onClick={maisUm}
                className="rounded-lg border border-dashed border-cyan-400/70 bg-cyan-950/40 px-3 py-1.5 text-xs font-semibold text-cyan-200 hover:bg-cyan-900/50 focus-visible:outline-2 focus-visible:outline-cyan-400">
                + {t('fila.maisUm')}</button>}
            </>}
          <div className="mt-1 flex flex-wrap items-center justify-between gap-x-3 gap-y-1">
            <h3 className="text-xs font-bold uppercase tracking-wider text-slate-300">{t('fila.escolhasDe', { video: nomeDoCampo })}</h3>
            {/* Trechos marcados à mão são de um vídeo só: o modo não se copia para os outros. */}
            {!edicao && escolhas.modoCuradoria !== 'manual' && <button type="button" onClick={() => nosOutros({ escolhas })} title={t('fila.copiarEscolhasDica')} className={link}>
              {t('fila.usarNosOutros')}</button>}
          </div>
          <PainelConfiguracoes key={campo.chave} parte="escolhas" modoInput={plataformaDoLink(campo.entrada) ? 'url' : 'arquivo'} entrada={campo.entrada}
            modoCuradoria={escolhas.modoCuradoria} setModoCuradoria={escolher('modoCuradoria')} maxCortes={escolhas.maxCortes} setMaxCortes={escolher('maxCortes')}
            ignorarInicio={escolhas.ignorarInicio} setIgnorarInicio={escolher('ignorarInicio')} termosJogo={escolhas.termosJogo} setTermosJogo={escolher('termosJogo')}
            idioma={escolhas.idioma} setIdioma={escolher('idioma')} foco={escolhas.foco} setFoco={escolher('foco')}
            limiteAmostras={escolhas.limiteAmostras} setLimiteAmostras={escolher('limiteAmostras')} carregando={false} statusInfo={statusInfo}
            manual={{ trechos: campo.trechos, setTrechos: lista('trechos'), juntar: campo.juntar, setJuntar: lista('juntar'),
              videos: campo.videos, setVideos: lista('videos'), aberto: trechosAbertos, setAberto: setTrechosAbertos }} />
        </div>
        <div className="flex flex-col gap-2.5">
          {botoes}
          <AvisoForaDoPc estadoOllama={estadoOllama} usaIa={usaIa} />
        </div>
      </div>

      {/* 2. O ANDAMENTO E O AVISO DA MARCA */}
      <div className={`flex min-w-0 flex-col gap-3 md:col-start-2 md:row-start-2 ${rodando ? '' : 'max-md:order-1'}`}>
        {pausa && !rodando && esperando.length > 0 && <div role="status" className="rounded-2xl border border-amber-500/40 bg-amber-950/30 p-4 text-sm text-amber-200">
          <p className="font-bold">{t('fila.parou', { faltam: esperando.length, total: Math.max(fila.total, esperando.length) })}</p>
          <p className="mt-1 text-xs leading-relaxed">{t(`fila.motivos.${pausa.motivo}`)}</p>
          {pausa.mensagem && <p className="mt-1 text-xs leading-relaxed text-amber-200/80">{pausa.mensagem}</p>}
        </div>}
        <PainelMonitoramento statusInfo={statusInfo} carregando={carregando} fila={fila} verCortes={verCortes} />
        <div className="rounded-2xl border border-linha-fraca bg-barra p-4 shadow-xl">
          <h2 className="text-sm font-bold text-slate-200">{t('fila.marca.titulo')}</h2>
          <p className="mt-1 text-xs leading-relaxed text-slate-400">{t('fila.marca.texto')}{' '}
            <button type="button" onClick={() => irPara('marca')} className={link}>{t('fila.marca.abrir')}</button></p>
          <p className="mt-2 text-xs leading-relaxed text-slate-400">{t('fila.comoRoda')}</p>
        </div>
      </div>

      {/* 3. MODO ESTÚDIO DO VÍDEO ATIVO */}
      <div data-card="estudio" className="flex min-w-0 flex-col md:col-span-full xl:col-span-1 xl:col-start-3 xl:row-start-2 xl:h-[var(--altura-estudio)]">
        <StudioCropper source={campo.entrada} previewPronto={previewPronto} buscandoPreview={carregandoPreview} erroPreview={erroPreview}
          horizontal={telaLarga} larguraMaxima={larguraGrade ? larguraGrade / 2 : 800}
          controle={{ valor: campo.enquadramento ?? enquadramentoSalvo, mudar: valor => mudar({ enquadramento: valor }),
            rodape: <div className="flex items-center justify-between gap-3 rounded-lg border border-linha-fraca bg-card px-3 py-2">
              <p className="min-w-0 text-xs text-slate-400">{t('fila.enquadramentoDe', { video: nomeDoCampo })}</p>
              {!edicao && <button type="button" onClick={() => nosOutros({ enquadramento: campo.enquadramento ?? enquadramentoSalvo })}
                title={t('fila.copiarEnquadramentoDica')} className={link}>{t('fila.usarNosOutros')}</button>}
            </div> }} />
      </div>

      {/* 4. A FILA, no lugar da Galeria */}
      <ListaFila estado={fila} statusInfo={statusInfo} resumoDoItem={resumoDoItem} ajustando={edicao?.id} fazer={fazer} ajustar={ajustar} verCortes={verCortes} />
    </div>
  );
}
