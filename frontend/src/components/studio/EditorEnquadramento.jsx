import React, { useState, useRef, useEffect, useLayoutEffect } from 'react';

import { useI18n } from '../../i18n/useI18n';
import { ENQUADRAMENTO_PADRAO } from './enquadramento';
import { arrastarMoldura, iniciarArraste } from './gestos';
import { BotaoComoFunciona, LarguraWebcam, LupaWebcam, QuadroLupa, StatusCena } from './LupaWebcam';
import { MontagensWebcam } from './MontagensWebcam';
import { CelularesPodcast, PreviaPodcast } from './PreviaPodcast';
import { QuadrosNoVideo } from './QuadrosNoVideo';
import { RecorteDaTela } from './RecorteDaTela';
import { usePlanosPreview } from './usePlanosPreview';
import { CelularVertical, SeletorVertical } from './VideoInteiro';
import { BrandRange } from '../tabs/BrandRange';

// Editor controlado do enquadramento: retângulo da webcam, lupa PIP e posição do recorte
// vertical do conteúdo, ou as duas pessoas do Modo Podcast. Não carrega nem salva nada;
// quem usa decide onde guardar `value`.
// Usado pelo Modo Estúdio (preset global) e pela revisão (ajuste de um corte).
// Partes: usePlanosPreview (análise do backend), gestos (arrastes), PreviaPodcast, LupaWebcam e
// QuadrosNoVideo; aqui ficam o estado, o vídeo principal e as contas que ligam as partes.
// Estúdio horizontal (modo Compacto): vídeo à esquerda, celulares (e a lupa) à direita, tudo pela
// altura que o card tem. A largura é sempre a da Webcam + Conteúdo, a mais larga: trocar de tipo não
// mexe nos outros cards. Medidas em px: espaço do rótulo e do "Este plano" acima e abaixo do celular,
// coluna da lupa e espaços entre as peças.
const RESERVA_ROTULOS = 44;
const COLUNA_LUPA = 150;
const ESPACO = 12;
const ESPACO_CELULARES = 8;
// As duas setas do celular do corte vertical (28 px cada) e o espaço entre elas e o celular.
const ESPACO_SETAS = 2 * 28 + 2 * 8;
// Botões do Podcast na coluna da lupa: mesma cor do Pausar Preview, em largura cheia.
const BOTAO_COLUNA = 'w-full rounded-xl border border-cyan-400/40 px-3 py-1.5 text-center text-[11px] font-bold leading-tight text-cyan-300 hover:bg-cyan-950/40 aria-pressed:bg-cyan-950/50';
const larguraCelularPara = (altura) => Math.max(0, altura - RESERVA_ROTULOS) * 9 / 16;
// Webcam + Conteúdo: vídeo, dois celulares e a lupa.
const larguraHorizontal = (altura, proporcao) =>
  altura * proporcao + ESPACO + 2 * larguraCelularPara(altura) + ESPACO_CELULARES + ESPACO + COLUNA_LUPA;
const ALTURA_MAXIMA = 360;
const FIXO_HORIZONTAL = 2 * ESPACO + ESPACO_CELULARES + COLUNA_LUPA - RESERVA_ROTULOS * 9 / 8;

export function EditorEnquadramento({
  value, onChange, mediaUrl, isVideo, hasMediaError, onMediaError, onReadyChange,
  horizontal = false, larguraMaxima = Infinity, onLargura, semDica = false,
}) {
  const { t } = useI18n();
  const { ativo, webcam: webcamBox, foco, layout = 'webcam', esquerda, direita, direitaEmCima = false,
    vertical = 'preencher', template = 'moldura_branca', fundo = 'desfocado',
    recorteAtivo = false, recorte = ENQUADRAMENTO_PADRAO.recorte } = value;
  // Podcast: o app escolhe sozinho, a cada troca de câmera, close ou tela dividida pelos rostos.
  // O editor só ajusta as áreas da tela dividida (opcionais: no padrão, o app dá zoom no rosto).
  const podcast = ativo && layout === 'podcast';
  // Sem o estúdio, o corte vertical pode mostrar o vídeo inteiro: sem moldura nem posição.
  const verInteiro = !ativo && vertical === 'inteiro';
  // Ou um template: o vídeo inteiro numa moldura lisa, com o título em cima e a legenda embaixo.
  const verTemplate = !ativo && vertical === 'template';
  // O recorte da tela vale nos templates: a parte escolhida aparece acima do vídeo.
  const verRecorte = verTemplate && recorteAtivo;
  const [tempo, setTempo] = useState(0);
  // Mostra as áreas arrastáveis da tela dividida no lugar dos quadros do plano atual.
  const [ajustarAreas, setAjustarAreas] = useState(false);
  const [isInteracting, setIsInteracting] = useState(false);
  const [mediaAspect, setMediaAspect] = useState(16 / 9);
  // A mídia está pronta quando a URL atual carregou; trocar a URL volta a "não pronta".
  const [urlCarregada, setUrlCarregada] = useState(null);
  const mediaReady = urlCarregada === mediaUrl;
  const mostrarMidia = isVideo && mediaReady && !hasMediaError;
  const sourceVideoRef = useRef(null);
  // Vídeos recortados (lupa e montagens do Podcast), sincronizados com o principal.
  const pipVideoRef = useRef(null);
  const pipFundoRef = useRef(null);
  const podcastVideo1Ref = useRef(null);
  const podcastVideo2Ref = useRef(null);
  const podcastVideo3Ref = useRef(null);
  // Montagens da Webcam + Conteúdo e do React: webcam (e o fundo desfocado), conteúdo e cena sem webcam.
  const montagemWebcamRef = useRef(null);
  const montagemWebcamFundoRef = useRef(null);
  const montagemConteudoRef = useRef(null);
  const montagemSemWebcamRef = useRef(null);
  const inteiroFundoRef = useRef(null);
  const inteiroFrenteRef = useRef(null);
  const recorteLupaRef = useRef(null);
  const recorteTelaRef = useRef(null);
  const containerRef = useRef(null);
  const boxRef = useRef(null);

  useEffect(() => { onReadyChange?.(mediaReady); }, [mediaReady, onReadyChange]);

  // Horizontal: a altura vem do card (a da linha do Pipeline). O vídeo e os celulares encolhem para
  // caber nela e na largura máxima do Estúdio, com um teto para telas muito largas.
  const corpoRef = useRef(null);
  const [alturaCorpo, setAlturaCorpo] = useState(ALTURA_MAXIMA);
  // Medidas antes da pintura (useLayoutEffect): o card não aparece num tamanho provisório e pula depois.
  useLayoutEffect(() => {
    const corpo = corpoRef.current;
    if (!horizontal || !corpo || typeof ResizeObserver === 'undefined') return undefined;
    const medir = () => setAlturaCorpo(atual => Math.abs(atual - corpo.clientHeight) > 1 ? corpo.clientHeight : atual);
    medir();
    const observador = new ResizeObserver(medir);
    observador.observe(corpo);
    return () => observador.disconnect();
    // Com e sem o estúdio, o corpo é outro elemento: ligar ou desligar mede de novo.
  }, [horizontal, ativo]);
  // Sem o estúdio, o celular do corte vertical ocupa a altura toda da sua coluna (o vídeo e a linha da
  // pausa ao lado), limitado pela largura dela, com o espaço das setas.
  const colunaCelularRef = useRef(null);
  const [colunaCelular, setColunaCelular] = useState({ largura: 0, altura: 0 });
  useLayoutEffect(() => {
    const coluna = colunaCelularRef.current;
    if (!horizontal || ativo || !coluna || typeof ResizeObserver === 'undefined') return undefined;
    const medir = () => setColunaCelular(atual => (Math.abs(atual.largura - coluna.clientWidth) > 1 || Math.abs(atual.altura - coluna.clientHeight) > 1)
      ? { largura: coluna.clientWidth, altura: coluna.clientHeight } : atual);
    medir();
    const observador = new ResizeObserver(medir);
    observador.observe(coluna);
    return () => observador.disconnect();
  }, [horizontal, ativo]);
  const larguraCelularVertical = Math.max(60, Math.min(larguraCelularPara(colunaCelular.altura), colunaCelular.largura - ESPACO_SETAS));
  const proporcaoQuadro = isVideo ? mediaAspect : 16 / 9;
  // A largura do Estúdio vem só do espaço da grade: um aviso que ocupa altura (erro do preview, por
  // exemplo) diminui o vídeo, mas não estreita o card nem estica os outros.
  const alturaPelaLargura = Math.max(140, Math.floor(Math.min(ALTURA_MAXIMA,
    (larguraMaxima - FIXO_HORIZONTAL) / (proporcaoQuadro + 9 / 8))));
  const alturaQuadro = Math.max(100, Math.min(alturaPelaLargura, alturaCorpo));
  const larguraCelular = larguraCelularPara(alturaQuadro);
  const larguraTotal = Math.ceil(larguraHorizontal(alturaPelaLargura, proporcaoQuadro));
  useLayoutEffect(() => { if (horizontal) onLargura?.(larguraTotal); }, [horizontal, larguraTotal, onLargura]);

  // Num arrasto só muda o campo arrastado, então o valor do início do gesto basta para o resto.
  const atualizar = (parcial) => onChange({ ...value, ...parcial });
  // O container é lido no evento, não durante a renderização.
  const editor = () => ({ container: containerRef.current, value, atualizar, setIsInteracting });

  const videosRecortados = () => [pipVideoRef, pipFundoRef, podcastVideo1Ref, podcastVideo2Ref, podcastVideo3Ref,
    montagemWebcamRef, montagemWebcamFundoRef, montagemConteudoRef, montagemSemWebcamRef, inteiroFundoRef, inteiroFrenteRef,
    recorteLupaRef, recorteTelaRef].map(ref => ref.current).filter(Boolean);
  const syncPreview = () => {
    const sourceVideo = sourceVideoRef.current;
    if (sourceVideo) setTempo(sourceVideo.currentTime || 0);
    for (const pipVideo of videosRecortados()) {
      if (sourceVideo && Math.abs(sourceVideo.currentTime - pipVideo.currentTime) > 0.12) {
        pipVideo.currentTime = sourceVideo.currentTime;
      }
    }
  };

  // Pausar o preview para enquadrar com calma: o vídeo principal e todos os recortes param no mesmo quadro.
  const [pausado, setPausado] = useState(false);
  const alternarPausa = () => {
    const sourceVideo = sourceVideoRef.current;
    if (!sourceVideo) return;
    if (sourceVideo.paused) sourceVideo.play().catch(() => {});
    else sourceVideo.pause();
  };
  useEffect(() => {
    // Também vale para os recortes que aparecem depois (trocar de aba, mudar de cena).
    const sourceVideo = sourceVideoRef.current;
    for (const pipVideo of videosRecortados()) {
      if (pausado) {
        pipVideo.pause();
        if (sourceVideo) pipVideo.currentTime = sourceVideo.currentTime;
      } else if (pipVideo.paused) {
        pipVideo.play().catch(() => {});
      }
    }
  });

  // Formato do quadro da webcam em px da imagem. Até 3% fora do 16:9 preenche o espaço; além disso,
  // a webcam entra inteira e as sobras ficam desfocadas (mesma regra de core/composition.py).
  const proporcaoWebcam = webcamBox.height > 0 ? webcamBox.width / webcamBox.height * mediaAspect : 16 / 9;
  const webcamPreenche = Math.abs(proporcaoWebcam / (16 / 9) - 1) <= 0.03;
  // Mesma conta de core/composition.py: com webcam, o conteúdo ocupa 1080 x (1920 - 608).
  const proporcaoConteudo = !ativo || podcast || webcamBox.width <= 0 ? 1080 / 1920 : 1080 / (1920 - 608);
  const larguraMoldura = Math.min(100, proporcaoConteudo / mediaAspect * 100);
  const esquerdaEscolhida = (100 - larguraMoldura) * foco / 100;

  const rotuloLado = (lado) => t(lado === 'esquerda' ? 'estudio.ladoEsquerdo' : 'estudio.ladoDireito', {
    posicao: t((lado === 'direita') === direitaEmCima ? 'estudio.emCima' : 'estudio.embaixo'),
  });

  const { planos, analisando, erroAnalise } = usePlanosPreview({
    analisavel: ativo && isVideo && mediaReady && !hasMediaError && (podcast || webcamBox.width > 0),
    mediaUrl, layout, esquerda, direita, webcam: webcamBox, t,
  });
  const planoAtual = planos?.length ? (planos.find(plano => tempo < plano.fim) || planos[planos.length - 1]) : null;
  const closeAtual = planoAtual?.perfil === 'centralizado';
  const verQuadros = podcast && Boolean(planoAtual) && !ajustarAreas;
  // Montagens: a do plano atual com os quadros dele; a outra, com as áreas da tela dividida ou o close no centro.
  const larguraClose = Math.min(100, 9 / 16 / mediaAspect * 100);
  const quadroClose = closeAtual ? planoAtual.quadros.centro : { x: (100 - larguraClose) / 2, y: 0, width: larguraClose, height: 100 };
  const quadrosDivididos = podcast && planoAtual && !closeAtual && !ajustarAreas ? planoAtual.quadros : { esquerda, direita };
  // Webcam desta cena: reencontrada pelo rosto, ou a desenhada (também durante o arraste).
  const sugestao = !podcast && !isInteracting && planoAtual?.perfil === 'webcam' && planoAtual.movida ? planoAtual.quadros.webcam : null;
  // Sugestão no mesmo lugar do quadro atual (por exemplo, logo depois de usá-la) não aparece.
  const webcamMovida = sugestao && (Math.abs(sugestao.x - webcamBox.x) > 1 || Math.abs(sugestao.y - webcamBox.y) > 1) ? sugestao : null;
  // Cenas sem a webcam: câmera em tela cheia (close no rosto) ou só conteúdo; a lupa fica apagada.
  const cenaSemWebcam = !podcast && !isInteracting && ['close', 'conteudo'].includes(planoAtual?.perfil) ? planoAtual : null;
  // Ordem no corte vertical: a metade de cima primeiro.
  const ordemCorte = direitaEmCima ? [['direita', quadrosDivididos.direita], ['esquerda', quadrosDivididos.esquerda]]
    : [['esquerda', quadrosDivididos.esquerda], ['direita', quadrosDivididos.direita]];
  const montagemAtiva = (tipo) => !planoAtual || ajustarAreas ? tipo === 'dividido' : (tipo === 'close') === closeAtual;
  const nomeQuadro = (chave) => chave === 'centro' ? t('estudio.quadroClose') : rotuloLado(chave);
  // Na cena em tela cheia o corte é o close no rosto: a moldura do conteúdo não vale ali.
  const verMoldura = mediaReady && !hasMediaError && larguraMoldura < 100 && !podcast && !verInteiro && !verTemplate && cenaSemWebcam?.perfil !== 'close';
  // React: na cena com rosto no conteúdo, o render centraliza o corte nele, e a moldura vai junto.
  // Ao arrastar, vale a posição escolhida, que segue sendo a das cenas sem rosto.
  const focoNoRosto = layout === 'react' && !isInteracting && Number.isFinite(planoAtual?.foco_conteudo) ? planoAtual.foco_conteudo : null;
  const esquerdaMoldura = focoNoRosto === null ? esquerdaEscolhida
    : Math.min(100 - larguraMoldura, Math.max(0, focoNoRosto - larguraMoldura / 2));
  // Celulares da Webcam + Conteúdo e do React. O conteúdo é a área da moldura; a cena sem webcam é a
  // atual, se for uma, ou a primeira do vídeo: close no rosto ou o corte vertical inteiro.
  const planoSemWebcam = planoAtual && planoAtual.perfil !== 'webcam' ? planoAtual
    : planos?.find(plano => plano.perfil !== 'webcam') || null;
  const perfilSemWebcam = planoSemWebcam?.perfil === 'close' ? 'close' : 'conteudo';
  const focoSemWebcam = layout === 'react' && Number.isFinite(planoSemWebcam?.foco_conteudo) ? planoSemWebcam.foco_conteudo : null;
  const semWebcamBox = perfilSemWebcam === 'close' && planoSemWebcam.quadros?.centro ? planoSemWebcam.quadros.centro : {
    x: focoSemWebcam === null ? (100 - larguraClose) * foco / 100
      : Math.min(100 - larguraClose, Math.max(0, focoSemWebcam - larguraClose / 2)),
    y: 0, width: larguraClose, height: 100,
  };

  // O vídeo, com a moldura e os quadros arrastáveis por cima.
  const quadroVideo = (estilo, classe) => (
    <div
      ref={containerRef}
      style={estilo}
      className={`sempre-escuro relative ${classe} bg-black outline outline-[#221838] rounded-xl overflow-hidden select-none flex items-center justify-center shadow-inner`}
    >
      {isVideo ? (
        <video
          key={mediaUrl}
          ref={sourceVideoRef}
          onLoadedMetadata={event => { setMediaAspect(event.currentTarget.videoWidth / event.currentTarget.videoHeight); setUrlCarregada(mediaUrl); }}
          onTimeUpdate={syncPreview}
          onSeeked={syncPreview}
          onPlay={() => setPausado(false)}
          onPause={() => setPausado(true)}
          src={mediaUrl}
          autoPlay
          loop
          muted
          playsInline
          className="absolute inset-0 w-full h-full object-contain"
          onError={onMediaError}
        />
      ) : !hasMediaError ? (
        <img
          key={mediaUrl}
          ref={sourceVideoRef}
          src={mediaUrl}
          alt={t('estudio.altPreview')}
          className="absolute inset-0 w-full h-full object-contain bg-black"
          onError={onMediaError}
        />
      ) : (
        <div className="absolute inset-0 flex flex-col items-center justify-center bg-[#07050f] p-4">
          <img
            src="/serial-healer.png"
            alt="Placeholder"
            className="w-24 h-24 object-contain opacity-75 mb-2 drop-shadow-lg"
          />
          {/* Só aparece quando a mídia falhou: o motivo está no aviso acima do editor. */}
          <span className="text-[10px] font-mono tracking-widest text-rose-300/80 uppercase">
            {t('estudio.previewIndisponivel')}
          </span>
        </div>
      )}

      <div className="absolute inset-0 opacity-10 bg-[radial-gradient(#b3ff33_1px,transparent_1px)] [background-size:20px_20px] pointer-events-none"></div>

      <QuadrosNoVideo
        moldura={verMoldura ? { esquerda: esquerdaMoldura, largura: larguraMoldura, noRosto: focoNoRosto !== null } : null}
        onArrastarMoldura={(e) => arrastarMoldura(e, larguraMoldura, editor())}
        quadrosPlano={verQuadros ? planoAtual.quadros : null} nomeQuadro={nomeQuadro}
        areasPodcast={podcast && !verQuadros ? { esquerda, direita } : null} rotuloLado={rotuloLado}
        iniciarArraste={(e, modo, chave = 'webcam') => iniciarArraste(e, modo, chave, editor())}
        webcamMovida={webcamMovida}
        onUsarWebcamMovida={() => atualizar({ webcam: { x: webcamMovida.x, y: webcamMovida.y, width: webcamMovida.width, height: webcamMovida.height } })}
        cenaSemWebcam={cenaSemWebcam}
        webcamBox={ativo && !podcast ? webcamBox : null} boxRef={boxRef}
        recorteBox={verRecorte && mediaReady && !hasMediaError ? recorte : null}
      />
    </div>
  );
  const botaoPausa = isVideo && mediaReady && !hasMediaError && (
    <button type="button" onClick={alternarPausa} aria-pressed={pausado}
      className="rounded-full border border-cyan-400/40 px-3 py-0.5 text-[11px] font-bold text-cyan-300 hover:bg-cyan-950/40">
      {pausado ? `▶ ${t('estudio.continuarPreview')}` : `⏸ ${t('estudio.pausarPreview')}`}
    </button>
  );
  const seletorLayout = ativo && (
    <div role="radiogroup" aria-label={t('estudio.layout')} className="flex items-center justify-center gap-1 rounded-xl border border-linha-fraca bg-trilho/80 p-1">
      {['webcam', 'react', 'podcast'].map(opcao => (
        <button key={opcao} type="button" role="radio" aria-checked={layout === opcao} onClick={() => atualizar({ layout: opcao })}
          className={`flex-1 rounded-lg px-3 py-1.5 text-xs font-bold transition ${layout === opcao
            ? 'bg-gradient-to-r from-[#9333ea]/40 to-[#00ffff]/25 text-forte shadow'
            : 'text-slate-400 hover:bg-card hover:text-slate-200'}`}>
          {t({ webcam: 'estudio.layoutWebcam', react: 'estudio.layoutReact', podcast: 'estudio.layoutPodcast' }[opcao])}
        </button>
      ))}
    </div>
  );
  const posicaoConteudo = mediaReady && !hasMediaError && !podcast && !verInteiro && !verTemplate && (
    <div>
      <BrandRange label={t('estudio.posicaoConteudo', { lado: t(Math.abs(foco - 50) < 2 ? 'estudio.centro' : foco < 50 ? 'estudio.esquerda' : 'estudio.direita'), valor: foco.toFixed(0) })}
        min={0} max={100} step={0.5} value={foco} showValue={false} onChange={value => atualizar({ foco: value })}
        action={<button type="button" onClick={() => atualizar({ foco: 50 })} disabled={foco === 50}
          className="text-[11px] text-cyan-300 hover:text-cyan-200 disabled:opacity-40 disabled:cursor-default">{t('estudio.centralizar')}</button>} />
      <span className="mt-1 block text-[11px] text-slate-500">{t('estudio.dicaMoldura')}</span>
    </div>
  );
  // Sem o estúdio, o celular do corte vertical aparece nos três modos, sempre no mesmo lugar.
  const celularVertical = (larguraDoCelular) => isVideo && (
    <CelularVertical vertical={vertical} template={template} fundo={fundo} foco={foco} aspecto={proporcaoQuadro}
      mostrarMidia={mostrarMidia} mediaUrl={mediaUrl} onMediaError={onMediaError}
      recorte={verRecorte ? recorte : null}
      videoRefs={[inteiroFundoRef, inteiroFrenteRef, recorteTelaRef]} atualizar={atualizar} larguraCelular={larguraDoCelular} />
  );
  const recorteDaTela = isVideo && (
    <RecorteDaTela ligado={recorteAtivo} recorte={recorte} aspecto={proporcaoQuadro} disponivel={verTemplate}
      mostrarMidia={mostrarMidia} mediaUrl={mediaUrl} videoRef={recorteLupaRef} onMediaError={onMediaError} atualizar={atualizar} />
  );
  const dicaVertical = t(verRecorte ? 'estudio.dicaRecorte' : verTemplate ? 'estudio.dicaTemplate' : verInteiro ? 'estudio.dicaInteiro' : 'estudio.dicaMoldura');
  const alternarAreas = () => setAjustarAreas(valor => !valor);
  const inverterPessoas = () => atualizar({ direitaEmCima: !direitaEmCima });
  const propsPodcast = {
    montagemAtiva, ordemCorte, quadroClose, mostrarMidia, mediaUrl, onMediaError,
    videoRefs: [podcastVideo1Ref, podcastVideo2Ref, podcastVideo3Ref], rotuloLado,
    planoAtual, planos, analisando, erroAnalise, ajustarAreas,
    onAlternarAreas: alternarAreas, onInverterPessoas: inverterPessoas,
  };
  const montagensWebcam = (larguraDoCelular) => isVideo && (
    <MontagensWebcam
      mostrarMidia={mostrarMidia} mediaUrl={mediaUrl} onMediaError={onMediaError}
      videoRefs={[montagemWebcamRef, montagemWebcamFundoRef, montagemConteudoRef, montagemSemWebcamRef]}
      webcamBox={webcamMovida || webcamBox} webcamPreenche={webcamPreenche} proporcaoWebcam={proporcaoWebcam}
      conteudoBox={{ x: esquerdaMoldura, y: 0, width: larguraMoldura, height: 100 }}
      semWebcamBox={semWebcamBox} perfilSemWebcam={perfilSemWebcam} planoAtual={planoAtual}
      larguraCelular={larguraDoCelular}
    />
  );

  if (horizontal && !ativo) {
    const larguraVideo = alturaQuadro * proporcaoQuadro;
    return (
      <>
        {/* Sem o estúdio: o vídeo com a linha da pausa embaixo, o celular no meio usando a altura toda e as
            opções à direita. As opções que não valem no modo escolhido ficam apagadas, sem sumir. */}
        <div className="flex min-h-0 flex-1" style={{ gap: ESPACO }}>
          <div className="flex shrink-0 flex-col" style={{ width: larguraVideo }}>
            {/* Vídeo, celular e opções começam na mesma altura, no topo da linha. */}
            <div ref={corpoRef} className="flex min-h-0 flex-1 items-start">
              {quadroVideo({ width: larguraVideo, height: alturaQuadro }, 'shrink-0')}
            </div>
            <div className="grid h-14 shrink-0 grid-cols-[1fr_auto] items-center gap-4">
              <div className="min-w-0">
                {vertical === 'preencher' && mediaReady && !hasMediaError && (
                  <BrandRange label={t('estudio.posicaoConteudo', { lado: t(Math.abs(foco - 50) < 2 ? 'estudio.centro' : foco < 50 ? 'estudio.esquerda' : 'estudio.direita'), valor: foco.toFixed(0) })}
                    min={0} max={100} step={0.5} value={foco} showValue={false} onChange={value => atualizar({ foco: value })}
                    action={<button type="button" onClick={() => atualizar({ foco: 50 })} disabled={foco === 50}
                      className="text-[11px] text-cyan-300 hover:text-cyan-200 disabled:opacity-40 disabled:cursor-default">{t('estudio.centralizar')}</button>} />
                )}
              </div>
              <div>{botaoPausa}</div>
            </div>
          </div>
          <div ref={colunaCelularRef} className="flex min-h-0 min-w-0 flex-1 items-start justify-center">
            {colunaCelular.altura > 0 && celularVertical(larguraCelularVertical)}
          </div>
          <div className="flex shrink-0 flex-col gap-2" style={{ width: COLUNA_LUPA }}>
            <SeletorVertical vertical={vertical} fundo={fundo} atualizar={atualizar} empilhado />
            {recorteDaTela}
          </div>
        </div>
        {!semDica && <div className="flex h-10 shrink-0 items-center justify-center">
          <span className="text-center text-[11px] text-slate-500">{dicaVertical}</span>
        </div>}
      </>
    );
  }

  if (horizontal) {
    return (
      <>
        {ativo && (
          <div className="flex items-center gap-3">
            <div className="flex-1">{seletorLayout}</div>
            <BotaoComoFunciona secao={layout} className="shrink-0" />
          </div>
        )}
        {/* Vídeo à esquerda, celulares à direita; na Webcam + Conteúdo e no React, a lupa no fim.
            Os celulares aparecem mesmo antes do vídeo, para o Estúdio não mudar de forma. */}
        {/* Ocupa a altura que sobra no card, a mesma nos três tipos: a linha da pausa não pula ao trocar. */}
        {/* Vídeo encostado à esquerda e a última coluna à direita; o espaço que sobra (quando a altura
            limita o vídeo) fica dividido entre as colunas, igual nas três abas. */}
        <div ref={corpoRef} className="flex min-h-0 flex-1 items-center justify-between" style={{ gap: ESPACO }}>
          {quadroVideo({ width: alturaQuadro * proporcaoQuadro, height: alturaQuadro }, 'shrink-0')}
          {podcast && <CelularesPodcast {...propsPodcast} larguraCelular={larguraCelular} />}
          {/* Podcast: os botões ficam um sobre o outro no lugar da lupa. As três abas têm as mesmas colunas. */}
          {podcast && (
            <div className="flex shrink-0 flex-col gap-2 pt-4" style={{ width: COLUNA_LUPA }}>
              <button type="button" onClick={inverterPessoas} className={BOTAO_COLUNA}>⇅ {t('estudio.inverterPessoas')}</button>
              {planoAtual && (
                <button type="button" onClick={alternarAreas} aria-pressed={ajustarAreas} className={BOTAO_COLUNA}>
                  {t(ajustarAreas ? 'estudio.verAutomatico' : 'estudio.ajustarAreas')}
                </button>
              )}
            </div>
          )}
          {ativo && !podcast && (
            <MontagensWebcam
              mostrarMidia={mostrarMidia} mediaUrl={mediaUrl} onMediaError={onMediaError}
              videoRefs={[montagemWebcamRef, montagemWebcamFundoRef, montagemConteudoRef, montagemSemWebcamRef]}
              webcamBox={webcamMovida || webcamBox} webcamPreenche={webcamPreenche} proporcaoWebcam={proporcaoWebcam}
              conteudoBox={{ x: esquerdaMoldura, y: 0, width: larguraMoldura, height: 100 }}
              semWebcamBox={semWebcamBox} perfilSemWebcam={perfilSemWebcam} planoAtual={planoAtual}
              larguraCelular={larguraCelular}
            />
          )}
          {ativo && !podcast && (
            <div className="flex shrink-0 flex-col gap-2 pt-4" style={{ width: COLUNA_LUPA }}>
              <QuadroLupa isInteracting={isInteracting} isVideo={isVideo} mediaUrl={mediaUrl} webcamLupa={webcamMovida || webcamBox}
                webcamPreenche={webcamPreenche} proporcaoWebcam={proporcaoWebcam} cenaSemWebcam={cenaSemWebcam}
                pipVideoRef={pipVideoRef} pipFundoRef={pipFundoRef} onMediaError={onMediaError} largura={COLUNA_LUPA - 4}
                titulo={t('estudio.lupaCurta')} dica={t(webcamPreenche ? 'estudio.webcam169' : 'estudio.webcamLivre')} />
              <LarguraWebcam webcamBox={webcamBox} mediaReady={mediaReady} atualizar={atualizar} />
            </div>
          )}
        </div>
        {/* Controles embaixo. A linha da pausa é a mesma nos três tipos: pausa no centro, altura fixa,
            logo abaixo do vídeo; à esquerda e à direita, o que é de cada tipo. Trocar de tipo não a move. */}
        <div className="grid h-14 shrink-0 grid-cols-[1fr_auto_1fr] grid-rows-[3.5rem] items-center gap-4">
          <div className="min-w-0">
            {!podcast && !verInteiro && !verTemplate && mediaReady && !hasMediaError && (
              <BrandRange label={t('estudio.posicaoConteudo', { lado: t(Math.abs(foco - 50) < 2 ? 'estudio.centro' : foco < 50 ? 'estudio.esquerda' : 'estudio.direita'), valor: foco.toFixed(0) })}
                min={0} max={100} step={0.5} value={foco} showValue={false} onChange={value => atualizar({ foco: value })}
                action={<button type="button" onClick={() => atualizar({ foco: 50 })} disabled={foco === 50}
                  className="text-[11px] text-cyan-300 hover:text-cyan-200 disabled:opacity-40 disabled:cursor-default">{t('estudio.centralizar')}</button>} />
            )}
          </div>
          <div title={ativo && !podcast ? t('estudio.dicaPosicionarWebcam') : undefined}>{botaoPausa}</div>
          {podcast ? <span /> : <span className="text-[11px] text-slate-500">{t(verTemplate ? 'estudio.dicaTemplate' : verInteiro ? 'estudio.dicaInteiro' : 'estudio.dicaMoldura')}</span>}
        </div>
        {/* Linha de baixo com altura fixa nos três tipos. Com o erro do preview no topo do card, ela sai
            (sem vídeo, a dica não ajuda): o erro ocupa a mesma altura, e o vídeo e os celulares não encolhem. */}
        {!semDica && <div className="flex h-10 shrink-0 items-center justify-center">
          {/* Sem o Estúdio não há dica nesta linha: o atalho para a seção Templates usa o lugar dela. */}
          {!ativo && <BotaoComoFunciona secao="templates" />}
          {podcast ? (
            // Enquanto a análise dos rostos tem algo a dizer (andamento, erro), ela ocupa o lugar da dica.
            <span className={`text-center text-[11px] ${erroAnalise ? 'text-rose-300' : 'text-slate-400'}`}>
              {erroAnalise || (analisando && !planos ? t('estudio.analisandoRostos') : planos && !planos.length ? t('estudio.semRostosPreview')
                : t(ajustarAreas || !planoAtual ? 'estudio.dicaPodcast' : 'estudio.dicaPodcastRostos'))}
            </span>
          ) : ativo && (mediaReady
            /* Antes do vídeo, o passo a passo da webcam; com ele, o que acontece na cena atual. */
            ? <StatusCena webcamMovida={webcamMovida} cenaSemWebcam={cenaSemWebcam} compacto />
            : <span className="text-center text-[11px] text-slate-400">{t('estudio.dicaPosicionarWebcam')}</span>)}
        </div>}
      </>
    );
  }

  return (
    <>
      {/* Seletor do tipo de enquadramento */}
      {seletorLayout}

      {podcast && <PreviaPodcast {...propsPodcast} />}

      {ativo && !podcast && (
        <LupaWebcam
          isInteracting={isInteracting} isVideo={isVideo} mediaUrl={mediaUrl} mediaReady={mediaReady}
          webcamBox={webcamBox} webcamLupa={webcamMovida || webcamBox} webcamPreenche={webcamPreenche}
          proporcaoWebcam={proporcaoWebcam} webcamMovida={webcamMovida} cenaSemWebcam={cenaSemWebcam}
          pipVideoRef={pipVideoRef} pipFundoRef={pipFundoRef} onMediaError={onMediaError} atualizar={atualizar}
          secaoGuia={layout === 'react' ? 'react' : 'webcam'}
          montagens={montagensWebcam()}
        />
      )}

      {!ativo && <BotaoComoFunciona secao="templates" className="self-end" />}
      {!ativo && <SeletorVertical vertical={vertical} fundo={fundo} atualizar={atualizar} />}
      {!ativo && recorteDaTela}
      {!ativo && (
        <div className="flex flex-col items-center gap-2">
          {celularVertical()}
          {(verInteiro || verTemplate) && <span className="text-center text-[11px] text-slate-500">{dicaVertical}</span>}
        </div>
      )}

      {posicaoConteudo}

      {/* Container 16:9 Principal */}
      <div className="w-full flex items-center justify-center py-1">
        {quadroVideo({ aspectRatio: proporcaoQuadro }, 'w-full max-w-[560px]')}
      </div>
      {/* Fora do vídeo, para não disputar espaço com a moldura e os quadros arrastáveis. */}
      {botaoPausa && <div className="-mt-1 flex justify-center">{botaoPausa}</div>}
    </>
  );
}
