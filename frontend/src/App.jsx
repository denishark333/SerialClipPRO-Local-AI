import { useDialog } from './components/layout/useDialog';
import React, { useState, useEffect, useRef } from 'react';

import { apiFetch } from './api';
import { useI18n, useTAtual } from './i18n/useI18n';

import { GalleryDialog } from './components/layout/GalleryDialog';
import { Footer } from './components/layout/Footer';
import { tamanho } from './tamanho';
import { usePreferencia, so } from './preferencias';
import { aceita, ehArquivo, painel, useCompartilhado } from './painel';
import { NO_CELULAR } from './noCelular';
import { useVoltarNoCelular } from './voltarNoCelular';
import { DURACAO_MONTAGEM, IDIOMAS_LIVE, LIMITE_AMOSTRAS, LIMITE_CORTES, MODOS_CURADORIA, ORIGENS, TAMANHO_TEXTO, trechosDoPedido } from './opcoesPipeline';
import { useEstadoOllama } from './useEstadoOllama';
import { PipelineTab } from './components/tabs/PipelineTab';
import { FilaTab } from './components/tabs/FilaTab';
import { LivreTab } from './components/tabs/LivreTab';
import { campoAtual, rascunhosIniciais, useFila } from './fila';
import { separarPorVideo } from './galeria';
import { useLivre } from './livre';
import { tomDaPagina } from './components/pipeline/coresModo';
import { StepsTab } from './components/tabs/StepsTab';
import { SocialTab } from './components/tabs/SocialTab';
import { BrandTab } from './components/tabs/BrandTab';
import { ReviewTab } from './components/tabs/ReviewTab';
import { CelularTab } from './components/tabs/CelularTab';
import { CopyrightTab } from './components/tabs/CopyrightTab';
import { GuideTab } from './components/tabs/GuideTab';
import { TituloCompacto } from './components/layout/TituloCompacto';
import { NovidadesTab } from './components/tabs/NovidadesTab';
import { TelaDeErro } from './components/layout/TelaDeErro';
import { BarraSuperior } from './components/layout/BarraSuperior';
import { BarraLateral } from './components/layout/BarraLateral';

// O preview e a cópia do player do vídeo aberto, e dos outros do Juntar os trechos, não entram na limpeza.
const consultaCache = (entrada, videos) => {
  const abertos = new URLSearchParams([...(entrada.trim() ? [['entrada', entrada.trim()]] : []), ...videos.map(video => ['video', video])]).toString();
  return abertos && `?${abertos}`;
};

const PAGINAS_SEM_TITULO = ['pipeline', 'fila'];

const CONFERIR = {
  maxCortes: so.inteiro(LIMITE_CORTES.minimo, LIMITE_CORTES.maximo), ignorarInicio: so.numero(0), modo: so.opcao(MODOS_CURADORIA),
  amostras: so.inteiro(LIMITE_AMOSTRAS.minimo, LIMITE_AMOSTRAS.maximo), idioma: so.opcao(IDIOMAS_LIVE), texto: so.texto(TAMANHO_TEXTO),
};
/** Uma escolha lembrada neste navegador e igual nas outras telas abertas. */
function useEscolha(chave, guardada, padrao, conferir) {
  const [valor, setValor] = usePreferencia(guardada, padrao, conferir);
  useCompartilhado(chave, valor, setValor, aceita.preferencia(conferir));
  return [valor, setValor];
}

function App() {
  const { notify, ask } = useDialog();
  const { t } = useI18n();
  const tAtual = useTAtual();
  const estadoOllama = useEstadoOllama();
  // Remove só o que nenhum corte usa; o preview do vídeo aberto no estúdio fica.
  async function limparCache() {
    try {
      const dados = await (await apiFetch(`/revisao/cache${consulta}`)).json();
      const total = dados.bytes_bases + dados.bytes_temporarios + dados.bytes_registros + (dados.bytes_antigos || 0) + (dados.bytes_navegador || 0);
      setDescartavel(total);
      setDisco(dados.disco || null);
      if (!total && !dados.bases) { notify(t('app.limparCacheVazio')); return; }
      // Cada linha só aparece quando há algo dela para apagar.
      const itens = [
        dados.bases && t('app.limparCacheBases', { bases: dados.bases, tamanho: tamanho(dados.bytes_bases) }),
        dados.bytes_temporarios && t('app.limparCacheTemporarios', { tamanho: tamanho(dados.bytes_temporarios) }),
        dados.bytes_registros && t('app.limparCacheRegistros', { tamanho: tamanho(dados.bytes_registros) }),
        dados.bytes_antigos && t('app.limparCacheAntigos', { tamanho: tamanho(dados.bytes_antigos) }),
        dados.bytes_navegador && t('app.limparCacheNavegador', { tamanho: tamanho(dados.bytes_navegador) }),
      ].filter(Boolean).join('');
      if (!await ask(t('app.limparCachePergunta', { total: tamanho(total), mantidas: dados.mantidas, itens }),
        t('app.limparCacheTitulo'))) return;
      const resultado = await (await apiFetch(`/revisao/cache${consulta}`, { method: 'DELETE' })).json();
      notify(resultado.mensagem);
    } catch (e) { notify(e.message); }
    setRemedir(vez => vez + 1);
  }
  const [entrada, setEntrada] = useState('');
  // As escolhas do pipeline costumam se repetir entre lives: ficam lembradas neste navegador, conferidas
  // na leitura (um valor fora do limite volta ao padrão). O vídeo escolhido não: muda a cada execução.
  // Com o celular conectado, são as mesmas nas duas telas (painel.js).
  const [maxCortes, setMaxCortes] = useEscolha('max_cortes', 'clippro_pipeline_max_cortes', LIMITE_CORTES.padrao, CONFERIR.maxCortes);
  const [ignorarInicio, setIgnorarInicio] = useEscolha('ignorar_inicio', 'clippro_pipeline_ignorar_inicio', 0, CONFERIR.ignorarInicio);
  const [modoCuradoria, setModoCuradoria] = useEscolha('modo', 'clippro_pipeline_modo', 'hibrido', CONFERIR.modo);
  const [limiteAmostras, setLimiteAmostras] = useEscolha('amostras', 'clippro_pipeline_amostras', LIMITE_AMOSTRAS.padrao, CONFERIR.amostras);
  const [termosJogo, setTermosJogo] = useEscolha('termos', 'clippro_pipeline_termos', '', CONFERIR.texto);
  const [idioma, setIdioma] = useEscolha('idioma', 'clippro_idioma', 'pt', CONFERIR.idioma);
  const [foco, setFoco] = useEscolha('foco', 'clippro_foco', '', CONFERIR.texto);
  // Ordem da galeria e da Revisão de Legendas (geração ou nota da IA).
  const [ordenarPorNota, setOrdenarPorNota] = usePreferencia('clippro_ordenar_nota', false, so.booleano);
  const [detalhesClips, setDetalhesClips] = useState({});
  // Trechos marcados à mão: valem para o vídeo em que foram marcados (trocar o vídeo começa uma lista nova).
  // Com "Juntar os trechos num vídeo só", outros vídeos do computador entram na mesma lista (videos).
  const [trechosDe, setTrechosDe] = useState({ entrada: '', lista: [], juntar: false, videos: [] });
  useCompartilhado('trechos', trechosDe, setTrechosDe, aceita.trechos);
  const [trechosAbertos, setTrechosAbertos] = useState(false);
  const doVideo = trechosDe.entrada === entrada ? trechosDe : { lista: [], juntar: false, videos: [] };
  const mudarTrechos = (campo, mudar) => setTrechosDe(atual => {
    const valendo = atual.entrada === entrada ? atual : { entrada, lista: [], juntar: false, videos: [] };
    return { ...valendo, [campo]: typeof mudar === 'function' ? mudar(valendo[campo]) : mudar };
  });
  const manual = {
    trechos: doVideo.lista, setTrechos: mudar => mudarTrechos('lista', mudar),
    juntar: doVideo.juntar, setJuntar: mudar => mudarTrechos('juntar', mudar),
    videos: doVideo.videos, setVideos: mudar => mudarTrechos('videos', mudar),
    aberto: trechosAbertos, setAberto: setTrechosAbertos,
  };
  // Fila de vídeos: o estado vem do backend; os campos ainda não enviados ficam aqui, para trocar de aba não perdê-los.
  const { estado: fila, pedir: pedirFila } = useFila();
  const [rascunhos, setRascunhos] = useState(rascunhosIniciais);
  useCompartilhado('fila', rascunhos, setRascunhos, aceita.fila);
  const escolhasPadrao = { modoCuradoria, maxCortes, ignorarInicio, limiteAmostras, termosJogo, idioma, foco };
  const executandoRef = useRef(false);
  const [statusInfo, setStatusInfo] = useState({ 
    status: 'Awaiting', 
    progresso_pct: 0, 
    videos: [],
    tempo_decorrido: '00:00',
    tempo_total: '00:00'
  });
  const [carregando, setCarregando] = useState(false);
  const [origemEscolhida, setModoInput] = usePreferencia('clippro_pipeline_origem', 'arquivo', so.opcao(ORIGENS));
  // No celular vale um link, ou o arquivo que já foi escolhido no PC.
  const modoInput = !NO_CELULAR ? origemEscolhida : ehArquivo(entrada) ? 'arquivo' : 'url';
  useCompartilhado('entrada', entrada, novo => {
    setEntrada(novo);
    if (novo.trim()) setModoInput(ehArquivo(novo) ? 'arquivo' : 'url');
  }, aceita.video);
  const [abaAtiva, setAbaAtiva] = useState('pipeline');
  const livre = useLivre(abaAtiva === 'livre');
  const [menuAberto, setMenuAberto] = useState(false);
  const modoDaPagina = { pipeline: modoCuradoria, fila: campoAtual(rascunhos).escolhas.modoCuradoria ?? modoCuradoria }[abaAtiva];
  // Espaço que Limpar cache liberaria; medido a cada troca de aba, só para mostrar no botão.
  const [descartavel, setDescartavel] = useState(0);
  const [disco, setDisco] = useState(null);
  const [remedir, setRemedir] = useState(0);
  // Seção do Como usar pedida por um botão "?"; o contador força rolar de novo ao repetir o clique.
  const [secaoGuia, setSecaoGuia] = useState(null);
  useEffect(() => {
    const abrir = (evento) => { setAbaAtiva('comoUsar'); setSecaoGuia({ id: evento.detail, vez: Date.now() }); };
    window.addEventListener('clippro:como-usar', abrir);
    return () => window.removeEventListener('clippro:como-usar', abrir);
  }, []);
  // Revisar ou Editar num card da galeria: vai para a página e abre aquele corte.
  const [corteParaAbrir, setCorteParaAbrir] = useState(null);
  const irParaPagina = id => { setMenuAberto(false); setCorteParaAbrir(null); setAbaAtiva(id); };
  useVoltarNoCelular(abaAtiva, irParaPagina);
  useEffect(() => {
    const abrir = ({ detail }) => {
      if (!['revisao', 'edicao'].includes(detail?.pagina)) return;
      setCorteParaAbrir({ nome: detail.nome, pagina: detail.pagina, vez: Date.now() });
      setAbaAtiva(detail.pagina);
    };
    window.addEventListener('clippro:abrir-corte', abrir);
    return () => window.removeEventListener('clippro:abrir-corte', abrir);
  }, []);

  const [dialog, setDialog] = useState(null);
  const [excluindo, setExcluindo] = useState(false);
  const exclusaoRef = useRef(false);
  const [selecionados, setSelecionados] = useState({});
  // Galeria por vídeo. ``videoEscolhido``: a origem ('' = sem origem guardada) ou null para todos. Um vídeo
  // que ficou sem cortes, ou o único que resta, volta a mostrar todos.
  const [origens, setOrigens] = useState({});
  const [videoEscolhido, setVideoEscolhido] = useState(null);
  const [mostrarGaleria, setMostrarGaleria] = useState(false);
  const gruposDaGaleria = separarPorVideo(statusInfo.videos, origens);
  const grupoEscolhido = gruposDaGaleria.length > 1 ? gruposDaGaleria.find(({ origem }) => origem === videoEscolhido) : undefined;
  // Marcar todos, exportar e excluir valem só para o que está à vista.
  const cortesDaGaleria = grupoEscolhido?.videos ?? statusInfo.videos;
  const marcadosDaGaleria = cortesDaGaleria.filter(url => selecionados[url]);
  /** Leva à Galeria: com os cortes de um vídeo da fila, ou com todos. */
  const verCortes = item => {
    const url = item?.cortes.map(nome => `/videos/${nome}`).find(corte => origens[corte]);
    setVideoEscolhido(item ? origens[url] ?? item.entrada : null);
    setMostrarGaleria(true);
    setAbaAtiva('pipeline');
  };

  // 📂 Função para buscar os clipes físicos salvos na pasta (com sincronização instantânea em tempo real)
  const carregarClipsSalvos = async () => {
    try {
      const res = await apiFetch('/clips');
      const data = await res.json();
      
      const listaClips = data.clips || [];
      setDetalhesClips(Object.fromEntries(listaClips.map(c => [`/videos/${c.nome}`, c.curadoria])));
      setOrigens(Object.fromEntries(listaClips.map(c => [`/videos/${c.nome}`, c.origem || ''])));
      const pathsClips = listaClips.map(c => {
        const nomeArquivo = typeof c === 'string' ? c : (c.nome || c.filename);
        if (nomeArquivo.startsWith('/videos/')) return nomeArquivo;
        return `/videos/${nomeArquivo.replace(/^\/+/, '')}`;
      });

      setStatusInfo(prev => ({
        ...prev,
        videos: pathsClips
      }));
    } catch (e) {
      console.error("Erro ao carregar clipes salvos da pasta:", e);
    }
  };

  // O tamanho no botão Limpar cache acompanha a aba e o vídeo aberto (cujo preview fica).
  const consulta = consultaCache(entrada, doVideo.videos);
  useEffect(() => {
    const medicao = setTimeout(async () => {
      try {
        const dados = await (await apiFetch(`/revisao/cache${consulta}`)).json();
        setDescartavel(dados.bytes_bases + dados.bytes_temporarios + dados.bytes_registros + (dados.bytes_antigos || 0) + (dados.bytes_navegador || 0));
        setDisco(dados.disco || null);
      } catch { setDescartavel(0); setDisco(null); }
    }, 400);
    return () => clearTimeout(medicao);
    // Mede de novo quando cortes chegam ou saem da galeria: é o que mais muda o espaço livre.
  }, [abaAtiva, consulta, remedir, statusInfo.videos.length]);

  // Carrega os clipes salvos assim que a aplicação é montada. Na fila, um vídeo começa logo depois do outro:
  // os cortes de cada um chegam à Galeria quando ele termina.
  useEffect(() => {
    const timer = setTimeout(carregarClipsSalvos, 0);
    return () => clearTimeout(timer);
  }, [abaAtiva, fila.rodada.feitos, fila.rodada.cortes]);

  // Recupera também execuções iniciadas antes de recarregar a página.
  useEffect(() => {
    let disposed = false;
    let timer;
    const consultar = async () => {
      try {
        const res = await apiFetch('/status');
        const data = await res.json();
        if (disposed) return;
        painel.conferir(data.painel);
        const terminou = executandoRef.current && !data.executando;
        executandoRef.current = Boolean(data.executando);
        setCarregando(Boolean(data.executando));
        setStatusInfo(prev => ({ ...data, videos: prev.videos }));
        if (terminou) await carregarClipsSalvos();
      } catch (e) {
        if (!disposed) setStatusInfo(prev => ({ ...prev, status: e.message, semComunicacao: true }));
      } finally {
        if (!disposed) timer = setTimeout(consultar, 1000);
      }
    };
    consultar();
    // Com a tela apagada ou a janela minimizada o navegador espaça as consultas: ao voltar, busca na hora.
    const voltou = () => { if (!document.hidden) painel.buscar(); };
    document.addEventListener('visibilitychange', voltou);
    return () => { disposed = true; clearTimeout(timer); document.removeEventListener('visibilitychange', voltou); };
  }, [tAtual]);

  const iniciarGeracao = async () => {
    if (!entrada) {
      notify(t('app.semEntrada'));
      return;
    }
    // Modo manual: sem trecho, ou com algum por arrumar, abre a lista em vez de iniciar.
    const pedidoManual = modoCuradoria === 'manual' ? trechosDoPedido(manual.trechos, manual.juntar) : null;
    if (pedidoManual?.erro) {
      notify(t(`pipeline.manual.${pedidoManual.erro}`, { maximo: DURACAO_MONTAGEM / 60 }));
      setTrechosAbertos(true);
      return;
    }
    setCarregando(true);
    try {
      await apiFetch('/iniciar-pipeline', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ entrada, max_cortes: Number(maxCortes), ignorar_inicio_segundos: Number(ignorarInicio),
          modo_curadoria: modoCuradoria, termos_jogo: termosJogo, limite_amostras: Number(limiteAmostras),
          idioma, foco,
          ...(pedidoManual && { trechos: pedidoManual.trechos, juntar: manual.juntar }) })
      });
      executandoRef.current = true;
    } catch (e) {
      notify(t('app.erroIniciar', { erro: e.message }));
      setCarregando(false);
    }
  };

  const toggleCheckbox = (vidUrl) => {
    setSelecionados(prev => ({
      ...prev,
      [vidUrl]: !prev[vidUrl]
    }));
  };

  // Marca vários cortes de uma vez (Shift + clique na galeria), sem desmarcar os outros.
  const marcarVarios = (urls) => {
    setSelecionados(prev => ({ ...prev, ...Object.fromEntries(urls.map(url => [url, true])) }));
  };

  const selecionarTodos = () => {
    marcarVarios(cortesDaGaleria);
  };

  const limparSelecao = () => setSelecionados(prev => ({ ...prev, ...Object.fromEntries(cortesDaGaleria.map(url => [url, false])) }));

  const exportarSelecionados = async () => {
    const listaParaExportar = marcadosDaGaleria;
    if (listaParaExportar.length === 0) {
      notify(t('app.semSelecaoExportar'));
      return;
    }

    try {
      const res = await apiFetch('/exportar-selecionados', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ videos: listaParaExportar })
      });
      const data = await res.json();
      const mensagem = t('app.exportado', { mensagem: data.mensagem, pasta: data.pasta_destino });
      // Cada corte tem o próprio resultado: os que falharam aparecem com o motivo, sem esconder os que deram certo.
      if (data.falhas?.length) setDialog({ title: t('app.exportacaoPendencias'), message: mensagem, details: data.falhas });
      else notify(mensagem, t('app.exportacaoConcluida'));
    } catch (e) {
      notify(t('app.erroExportar', { erro: e.message }));
    }
  };

  // 🗑️ Exclui os cortes selecionados com proteção client-side para libertação de streams
  const deletarSelecionados = () => {
    const videos = marcadosDaGaleria;
    setDialog(videos.length ? {
      title: t('app.excluirTitulo'),
      message: t('app.excluirPergunta', { total: videos.length }),
      confirm: true, videos,
    } : { title: t('app.nenhumSelecionado'), message: t('app.marqueParaExcluir') });
  };

  const confirmarExclusao = async () => {
    if (exclusaoRef.current || !dialog?.confirm) return;
    exclusaoRef.current = true;
    setExcluindo(true);
    const videos = dialog.videos;
    document.querySelectorAll('video[data-clip-url]').forEach(player => {
      if (!videos.includes(player.dataset.clipUrl)) return;
      player.pause();
      player.removeAttribute('src');
      player.querySelectorAll('source').forEach(source => source.removeAttribute('src'));
      player.load();
    });
    setStatusInfo(prev => ({ ...prev, videos: prev.videos.filter(url => !videos.includes(url)) }));
    try {
      await new Promise(resolve => setTimeout(resolve, 150));
      const res = await apiFetch('/deletar-selecionados', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ videos }),
      });
      const data = await res.json();
      const removidos = new Set([...(data.arquivos || []), ...(data.ausentes || [])]);
      setSelecionados(prev => Object.fromEntries(Object.entries(prev).filter(([url]) => !removidos.has(url.split('/').pop()))));
      const problemas = [...(data.falhas || []), ...(data.avisos || [])];
      setDialog({ title: problemas.length ? t('app.exclusaoPendencias') : t('app.galeriaAtualizada'),
        message: data.mensagem, details: problemas });
    } catch (e) {
      setDialog({ title: t('app.erroExcluir'), message: e.message });
    } finally {
      await carregarClipsSalvos();
      setExcluindo(false);
      exclusaoRef.current = false;
    }
  };

  const conteudo = (
    /* Uma aba que quebra mostra o aviso só nela; trocar de aba (key) começa do zero. */
    <TelaDeErro key={abaAtiva} onde={abaAtiva}>
      {abaAtiva === 'pipeline' && (
        <PipelineTab
          modoInput={modoInput} setModoInput={setModoInput}
          entrada={entrada} setEntrada={setEntrada}
          maxCortes={maxCortes} setMaxCortes={setMaxCortes}
          ignorarInicio={ignorarInicio} setIgnorarInicio={setIgnorarInicio}
          modoCuradoria={modoCuradoria} setModoCuradoria={setModoCuradoria}
          limiteAmostras={limiteAmostras} setLimiteAmostras={setLimiteAmostras} manual={manual}
          termosJogo={termosJogo} setTermosJogo={setTermosJogo} detalhesClips={detalhesClips}
          ordenarPorNota={ordenarPorNota} setOrdenarPorNota={setOrdenarPorNota}
          idioma={idioma} setIdioma={setIdioma} foco={foco} setFoco={setFoco}
          carregando={carregando} iniciarGeracao={iniciarGeracao}
          statusInfo={statusInfo} estadoOllama={estadoOllama}
          selecionados={selecionados} toggleCheckbox={toggleCheckbox} marcarVarios={marcarVarios}
          selecionarTodos={selecionarTodos} limparSelecao={limparSelecao}
          exportarSelecionados={exportarSelecionados}
          deletarSelecionados={deletarSelecionados}
          fila={fila} abrirFila={() => setAbaAtiva('fila')} verCortes={verCortes}
          porVideo={{ grupos: gruposDaGaleria, escolhido: grupoEscolhido?.origem ?? null, escolher: setVideoEscolhido, cortes: cortesDaGaleria }}
          mostrarGaleria={mostrarGaleria} aoMostrarGaleria={() => setMostrarGaleria(false)}
        />
      )}
      {abaAtiva === 'livre' && <LivreTab livre={livre} idioma={idioma} setIdioma={setIdioma} ocupado={carregando || fila.rodando} estadoOllama={estadoOllama} />}
      {abaAtiva === 'fila' && <FilaTab rascunhos={rascunhos} setRascunhos={setRascunhos} padrao={escolhasPadrao}
        fila={fila} pedir={pedirFila} statusInfo={statusInfo} carregando={carregando} estadoOllama={estadoOllama} irPara={setAbaAtiva} verCortes={verCortes} />}
      {abaAtiva === 'passos' && <StepsTab statusInfo={statusInfo} estadoOllama={estadoOllama} />}
      {abaAtiva === 'social' && <SocialTab />}
      {abaAtiva === 'marca' && <BrandTab />}
      {/* Revisão e Edição usam o mesmo componente; a key monta cada uma do zero (e de novo a cada
          pedido da galeria), sem levar o corte aberto de uma para a outra. */}
      {['revisao', 'edicao'].includes(abaAtiva) && <ReviewTab key={`${abaAtiva}-${corteParaAbrir?.vez ?? 0}`} modo={abaAtiva}
        abrirCorte={corteParaAbrir} detalhesClips={detalhesClips} ordenarPorNota={ordenarPorNota} />}
      {abaAtiva === 'copyright' && <CopyrightTab />}
      {abaAtiva === 'celular' && <CelularTab />}
      {abaAtiva === 'comoUsar' && <GuideTab key={secaoGuia?.vez} secao={secaoGuia} />}
      {abaAtiva === 'novidades' && <NovidadesTab />}
    </TelaDeErro>
  );
  const dialogos = <GalleryDialog dialog={dialog} busy={excluindo} onClose={() => setDialog(null)} onConfirm={confirmarExclusao} />;

  // Uma interface só (a que se chamava Compacto): barra superior fina, barra lateral e uma página por vez.
  return (
    <div className="flex h-screen max-md:h-dvh flex-col overflow-hidden bg-fundo font-sans text-slate-100 selection:bg-[#9333ea] selection:text-white">
      <BarraSuperior estadoOllama={estadoOllama} abrirHardware={() => setAbaAtiva('passos')} abrirMenu={() => setMenuAberto(true)} />
      <div className="flex min-h-0 flex-1">
        <BarraLateral abaAtiva={abaAtiva} setAbaAtiva={irParaPagina} limparCache={limparCache} descartavel={descartavel} disco={disco} fila={fila}
          menuAberto={menuAberto} fecharMenu={() => setMenuAberto(false)} />
        {/* No Pipeline e na Fila, o tom da página acompanha a cor do modo escolhido no carrossel. */}
        {/* relative: os textos só para leitores de tela (absolute) contam na rolagem da página, não na da janela. */}
        <main className="relative flex min-w-0 flex-1 flex-col overflow-y-auto px-6 py-5 max-md:px-3 max-md:py-4"
          style={modoDaPagina ? { backgroundImage: tomDaPagina(modoDaPagina) } : undefined}>
          {/* Toda página abre com o mesmo título (TituloCompacto). O Pipeline não tem um
              próprio; as outras abas o desenham elas mesmas, com o Como Funciona de cada uma. */}
          {PAGINAS_SEM_TITULO.includes(abaAtiva) && (
            <TituloCompacto titulo={t(`compacto.paginas.${abaAtiva}.titulo`)} subtitulo={t(`compacto.paginas.${abaAtiva}.subtitulo`)} secao={abaAtiva === 'fila' ? 'fila' : undefined} />
          )}
          <div className="flex flex-col gap-6">{conteudo}</div>
          <div className="mt-auto pt-6"><Footer /></div>
        </main>
      </div>
      {dialogos}
    </div>
  );
}

export default App;
