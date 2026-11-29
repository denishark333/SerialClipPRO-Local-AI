import React, { useState, useRef, useEffect } from 'react';

import { API_BASE_URL } from '../../api';
import { useI18n } from '../../i18n/useI18n';
import { PROPORCAO_PESSOA } from './enquadramento';

// Cores e nomes dos quadros do Podcast: as mesmas no vídeo e em volta de cada parte da montagem.
const CORES_QUADRO = {
  esquerda: { borda: 'border-cyan-300', anel: 'ring-cyan-300', fundo: 'bg-cyan-400/5' },
  direita: { borda: 'border-amber-300', anel: 'ring-amber-300', fundo: 'bg-amber-400/5' },
  centro: { borda: 'border-fuchsia-400', anel: 'ring-fuchsia-400', fundo: 'bg-fuchsia-400/5' },
};

// Trecho da mídia recortado numa área: usado pela lupa da webcam e pela prévia do Podcast.
function RecorteMidia({ box, mediaUrl, videoRef, onError }) {
  return (
    <video
      ref={videoRef}
      src={mediaUrl}
      autoPlay loop muted playsInline
      className="absolute max-w-none"
      style={{
        width: `${100 * (100 / box.width)}%`,
        height: `${100 * (100 / box.height)}%`,
        left: `-${box.x * (100 / box.width)}%`,
        top: `-${box.y * (100 / box.height)}%`,
      }}
      onError={onError}
    />
  );
}

// Editor controlado do enquadramento: retângulo da webcam, lupa PIP e posição do recorte
// vertical do conteúdo, ou as duas pessoas do Modo Podcast. Não carrega nem salva nada;
// quem usa decide onde guardar `value`.
// Usado pelo Modo Estúdio (preset global) e pela revisão (ajuste de um corte).
export function EditorEnquadramento({ value, onChange, mediaUrl, isVideo, hasMediaError, onMediaError, onReadyChange }) {
  const { t } = useI18n();
  const { ativo, webcam: webcamBox, foco, layout = 'webcam', esquerda, direita, direitaEmCima = false } = value;
  const podcast = ativo && layout === 'podcast';
  // Podcast: o app escolhe sozinho, a cada troca de câmera, close ou tela dividida pelos rostos.
  // O editor só ajusta as áreas da tela dividida (opcionais: no padrão, o app dá zoom no rosto).
  const dividido = podcast;
  // Planos do vídeo como o render vai montá-los (backend: mesma análise de rostos e mesmas contas).
  const [planosPrevia, setPlanosPrevia] = useState(null);
  const [analisando, setAnalisando] = useState(false);
  const [erroAnalise, setErroAnalise] = useState('');
  const [tempo, setTempo] = useState(0);
  // Mostra as áreas arrastáveis da tela dividida no lugar dos quadros do plano atual.
  const [ajustarAreas, setAjustarAreas] = useState(false);
  const podcastVideo3Ref = useRef(null);
  const podcastVideo1Ref = useRef(null);
  const podcastVideo2Ref = useRef(null);
  const [isInteracting, setIsInteracting] = useState(false);
  const [mediaAspect, setMediaAspect] = useState(16 / 9);
  // A mídia está pronta quando a URL atual carregou; trocar a URL volta a "não pronta".
  const [urlCarregada, setUrlCarregada] = useState(null);
  const mediaReady = urlCarregada === mediaUrl;
  const sourceVideoRef = useRef(null);
  const pipVideoRef = useRef(null);
  const pipFundoRef = useRef(null);
  const containerRef = useRef(null);
  const boxRef = useRef(null);

  useEffect(() => { onReadyChange?.(mediaReady); }, [mediaReady, onReadyChange]);

  // Num arrasto só muda o campo arrastado, então o valor do início do gesto basta para o resto.
  const atualizar = (parcial) => onChange({ ...value, ...parcial });

  const syncPreview = () => {
    const sourceVideo = sourceVideoRef.current;
    if (sourceVideo) setTempo(sourceVideo.currentTime || 0);
    for (const pipVideo of [pipVideoRef.current, pipFundoRef.current, podcastVideo1Ref.current, podcastVideo2Ref.current, podcastVideo3Ref.current]) {
      if (sourceVideo && pipVideo && Math.abs(sourceVideo.currentTime - pipVideo.currentTime) > 0.12) {
        pipVideo.currentTime = sourceVideo.currentTime;
      }
    }
  };

  // Formato do quadro da webcam em px da imagem. Até 3% fora do 16:9 preenche o espaço; além disso,
  // a webcam entra inteira e as sobras ficam desfocadas (mesma regra de core/composition.py).
  const proporcaoWebcam = webcamBox.height > 0 ? webcamBox.width / webcamBox.height * mediaAspect : 16 / 9;
  const webcamPreenche = Math.abs(proporcaoWebcam / (16 / 9) - 1) <= 0.03;
  // Mesma conta de core/composition.py: com webcam, o conteúdo ocupa 1080 x (1920 - 608).
  const proporcaoConteudo = !ativo || podcast || webcamBox.width <= 0 ? 1080 / 1920 : 1080 / (1920 - 608);
  const larguraMoldura = Math.min(100, proporcaoConteudo / mediaAspect * 100);
  const esquerdaMoldura = (100 - larguraMoldura) * foco / 100;

  const arrastarMoldura = (e) => {
    if (!containerRef.current || larguraMoldura >= 100) return;
    e.preventDefault();
    setIsInteracting(true);
    const larguraContainer = containerRef.current.getBoundingClientRect().width;
    const inicioX = e.clientX;
    const focoInicial = foco;
    const livre = 100 - larguraMoldura;
    const onMouseMove = (moveEvent) => {
      const deslocamento = (moveEvent.clientX - inicioX) / larguraContainer * 100;
      const novo = Math.max(0, Math.min(100, focoInicial + deslocamento / livre * 100));
      // Ímã no centro: fica fácil voltar exatamente para o meio.
      atualizar({ foco: Math.abs(novo - 50) < 1.5 ? 50 : novo });
    };
    const onMouseUp = () => {
      window.removeEventListener('mousemove', onMouseMove);
      window.removeEventListener('mouseup', onMouseUp);
      setIsInteracting(false);
    };
    window.addEventListener('mousemove', onMouseMove);
    window.addEventListener('mouseup', onMouseUp);
  };

  // `chave`: 'webcam' (16:9) ou 'esquerda'/'direita' do Podcast (9:8, a proporção de cada metade do corte).
  // Cada lado do Podcast fica preso à sua metade do vídeo: as duas áreas nunca se sobrepõem.
  const initDragOrResize = (e, mode, chave = 'webcam') => {
    if (!ativo || !containerRef.current) return;
    e.stopPropagation();
    e.preventDefault();

    setIsInteracting(true);
    const containerRect = containerRef.current.getBoundingClientRect();
    const startX = e.clientX;
    const startY = e.clientY;
    const inicial = value[chave];
    // Altura / largura da área em pixels da imagem original.
    const proporcao = PROPORCAO_PESSOA;
    const larguraMaxima = 50;
    const [minX, maxX] = chave === 'esquerda' ? [0, 50] : chave === 'direita' ? [50, 100] : [0, 100];

    let currentX = inicial.x;
    let currentY = inicial.y;
    let currentW = inicial.width;
    let currentH = inicial.height;

    const onMouseMove = (moveEvent) => {
      const dxPercent = ((moveEvent.clientX - startX) / containerRect.width) * 100;
      const dyPercent = ((moveEvent.clientY - startY) / containerRect.height) * 100;

      if (mode === 'drag') {
        currentX = Math.max(minX, Math.min(maxX - currentW, inicial.x + dxPercent));
        currentY = Math.max(0, Math.min(100 - currentH, inicial.y + dyPercent));
      } else if (mode === 'resize' && chave === 'webcam') {
        currentW = Math.max(5, Math.min(100 - currentX, inicial.width + dxPercent));
        currentH = Math.max(5, Math.min(100 - currentY, inicial.height + dyPercent));
      } else if (mode === 'resize') {
        currentW = Math.max(10, Math.min(larguraMaxima, inicial.width + dxPercent));
        currentH = currentW * proporcao * (containerRect.width / containerRect.height);

        if (currentX + currentW > maxX) {
          currentW = maxX - currentX;
          currentH = currentW * proporcao * (containerRect.width / containerRect.height);
        }
        if (currentY + currentH > 100) {
          currentH = 100 - currentY;
          currentW = currentH / proporcao * (containerRect.height / containerRect.width);
        }
      }

      atualizar({ [chave]: {
        x: Number(currentX.toFixed(4)),
        y: Number(currentY.toFixed(4)),
        width: Number(currentW.toFixed(4)),
        height: Number(currentH.toFixed(4)),
      } });
    };

    const onMouseUp = () => {
      window.removeEventListener('mousemove', onMouseMove);
      window.removeEventListener('mouseup', onMouseUp);
      setIsInteracting(false);
    };

    window.addEventListener('mousemove', onMouseMove);
    window.addEventListener('mouseup', onMouseUp);
  };

  const trocarLayout = (novo) => atualizar({ layout: novo });

  const inverterPessoas = () => atualizar({ direitaEmCima: !direitaEmCima });
  const rotuloLado = (lado) => t(lado === 'esquerda' ? 'estudio.ladoEsquerdo' : 'estudio.ladoDireito', {
    posicao: t((lado === 'direita') === direitaEmCima ? 'estudio.emCima' : 'estudio.embaixo'),
  });
  // Recalcula os quadros quando a mídia ou as áreas mudam; a análise dos rostos fica em cache no backend.
  // Podcast: perfis e quadros de cada plano. Webcam + conteúdo: onde a webcam está em cada cena
  // (o quadro desenhado, ou onde o rosto foi reencontrado). Mesmo backend e mesma análise do render.
  const midiaAnalisavel = ativo && isVideo && mediaReady && !hasMediaError && (podcast || webcamBox.width > 0);
  const areasChave = JSON.stringify([layout, esquerda, direita, webcamBox]);
  useEffect(() => {
    if (!midiaAnalisavel) return undefined;
    const controller = new AbortController();
    const [layoutAtual, areaEsquerda, areaDireita, areaWebcam] = JSON.parse(areasChave);
    const paraBox = (a) => ({ x: a.x, y: a.y, w: a.width, h: a.height });
    const timer = setTimeout(async () => {
      setAnalisando(true);
      setErroAnalise('');
      try {
        const resposta = await fetch(`${API_BASE_URL}/studio/planos-preview`, {
          method: 'POST', signal: controller.signal, headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ midia: mediaUrl, layout_estudio: layoutAtual === 'podcast' ? 'podcast' : 'webcam',
            crop_esquerda: paraBox(areaEsquerda), crop_direita: paraBox(areaDireita), crop_webcam: paraBox(areaWebcam) }),
        });
        const dados = await resposta.json().catch(() => ({}));
        if (!resposta.ok) throw new Error(typeof dados.detail === 'string' ? dados.detail : t('estudio.erroAnalise'));
        setPlanosPrevia(dados.planos || []);
      } catch (erro) {
        if (!controller.signal.aborted) { setPlanosPrevia(null); setErroAnalise(erro.message); }
      } finally {
        if (!controller.signal.aborted) setAnalisando(false);
      }
    }, 250);
    return () => { controller.abort(); clearTimeout(timer); };
  }, [midiaAnalisavel, mediaUrl, areasChave, t]);

  // Sem mídia analisável (outro layout, imagem, erro), a resposta anterior não vale.
  // Resposta de outro layout (trocou de aba) não vale até a nova chegar.
  const planos = midiaAnalisavel && planosPrevia?.every(plano => (plano.layout === 'webcam') === !podcast) ? planosPrevia : null;
  const planoAtual = planos?.length ? (planos.find(plano => tempo < plano.fim) || planos[planos.length - 1]) : null;
  const closeAtual = planoAtual?.perfil === 'centralizado';
  const verQuadros = podcast && Boolean(planoAtual) && !ajustarAreas;
  // Montagens: a do plano atual com os quadros dele; a outra, com as áreas da tela dividida ou o close no centro.
  const larguraClose = Math.min(100, 9 / 16 / mediaAspect * 100);
  const quadroClose = closeAtual ? planoAtual.quadros.centro : { x: (100 - larguraClose) / 2, y: 0, width: larguraClose, height: 100 };
  const quadrosDivididos = podcast && planoAtual && !closeAtual && !ajustarAreas ? planoAtual.quadros : { esquerda, direita };
  // Webcam desta cena: reencontrada pelo rosto, ou a desenhada (também durante o arraste).
  const webcamMovida = !podcast && !isInteracting && planoAtual?.perfil === 'webcam' && planoAtual.movida ? planoAtual.quadros.webcam : null;
  // Cenas sem a webcam: câmera em tela cheia (close no rosto) ou só conteúdo; a lupa fica apagada.
  const cenaSemWebcam = !podcast && !isInteracting && ['close', 'conteudo'].includes(planoAtual?.perfil) ? planoAtual : null;
  const webcamLupa = webcamMovida || webcamBox;
  // Ordem no corte vertical: a metade de cima primeiro.
  const ordemCorte = direitaEmCima ? [['direita', quadrosDivididos.direita], ['esquerda', quadrosDivididos.esquerda]]
    : [['esquerda', quadrosDivididos.esquerda], ['direita', quadrosDivididos.direita]];
  const montagemAtiva = (tipo) => !planoAtual || ajustarAreas ? tipo === 'dividido' : (tipo === 'close') === closeAtual;
  const nomeQuadro = (chave) => chave === 'centro' ? t('estudio.quadroClose') : rotuloLado(chave);

  return (
    <>
      {/* Seletor do tipo de enquadramento */}
      {ativo && (
        <div role="radiogroup" aria-label={t('estudio.layout')} className="flex items-center justify-center gap-1 rounded-xl border border-[#1b1528] bg-[#05070b]/80 p-1">
          {['webcam', 'podcast'].map(opcao => (
            <button key={opcao} type="button" role="radio" aria-checked={layout === opcao} onClick={() => trocarLayout(opcao)}
              className={`flex-1 rounded-lg px-3 py-1.5 text-xs font-bold transition ${layout === opcao
                ? 'bg-gradient-to-r from-[#9333ea]/40 to-[#00ffff]/25 text-white shadow'
                : 'text-slate-400 hover:bg-[#0e0a1a] hover:text-slate-200'}`}>
              {t(opcao === 'webcam' ? 'estudio.layoutWebcam' : 'estudio.layoutPodcast')}
            </button>
          ))}
        </div>
      )}

      {/* Prévia do Podcast: as duas metades do corte vertical, com a legenda na emenda */}
      {podcast && (
        <div className="flex flex-col items-center gap-2 bg-gradient-to-b from-[#070512] to-[#040308] border border-[#1b1528] p-2 rounded-2xl shadow-2xl">
          <button type="button" onClick={() => window.dispatchEvent(new CustomEvent('clippro:como-usar', { detail: 'podcast' }))}
            className="self-end rounded-full border border-cyan-400/50 px-2.5 py-0.5 text-[11px] font-bold text-cyan-300 hover:bg-cyan-950/40">
            ? {t('estudio.comoFuncionaPodcast')}
          </button>
          <span className="text-center text-[11px] text-slate-400">{t('estudio.dicaPodcastRostos')}</span>
          <div className="flex w-full items-start justify-center gap-3">
            {['dividido', 'close'].map(tipo => {
              const ativa = montagemAtiva(tipo);
              return (
                <div key={tipo} className={`flex flex-col items-center gap-1 transition-opacity ${ativa ? '' : 'opacity-40'}`}>
                  <span className="text-[10px] font-mono text-slate-300 font-bold uppercase tracking-wider">
                    {t(tipo === 'close' ? 'estudio.montagemClose' : 'estudio.montagemDividida')}
                  </span>
                  <div className={`relative w-28 overflow-hidden rounded-[10px] bg-black outline outline-1 ${ativa ? 'outline-white/70' : 'outline-[#221838]'}`} style={{ aspectRatio: 9 / 16 }}>
                    {tipo === 'dividido' ? ordemCorte.map(([lado, box], indice) => (
                      <div key={lado} className={`relative h-1/2 w-full overflow-hidden ring-2 ring-inset ${CORES_QUADRO[lado].anel}`}>
                        {isVideo && mediaReady && !hasMediaError
                          ? <RecorteMidia box={box} mediaUrl={mediaUrl}
                              videoRef={indice ? podcastVideo2Ref : podcastVideo1Ref} onError={onMediaError} />
                          : <span className="absolute inset-0 flex items-center justify-center text-[10px] font-mono text-slate-500">{rotuloLado(lado)}</span>}
                      </div>
                    )) : (
                      <div className={`absolute inset-0 overflow-hidden ring-2 ring-inset ${CORES_QUADRO.centro.anel}`}>
                        {isVideo && mediaReady && !hasMediaError
                          ? <RecorteMidia box={quadroClose} mediaUrl={mediaUrl} videoRef={podcastVideo3Ref} onError={onMediaError} />
                          : <span className="absolute inset-0 flex items-center justify-center text-[10px] font-mono text-slate-500">{t('estudio.quadroClose')}</span>}
                      </div>
                    )}
                    <span className={`absolute left-1/2 -translate-x-1/2 whitespace-nowrap rounded bg-black/60 px-1.5 py-0.5 text-[9px] font-bold text-yellow-300 ${tipo === 'close' ? 'bottom-3' : 'top-1/2 -translate-y-1/2'}`}>{t('estudio.legendaAqui')}</span>
                  </div>
                  {ativa && planoAtual && !ajustarAreas && (
                    <span className="rounded-full bg-white/10 px-2 py-0.5 text-[10px] font-bold text-white">{t('estudio.estePlano')}</span>
                  )}
                </div>
              );
            })}
          </div>
          <span className={`text-center text-[11px] ${erroAnalise ? 'text-rose-300' : 'text-slate-500'}`}>
            {erroAnalise || (analisando && !planos ? t('estudio.analisandoRostos')
              : planos && !planos.length ? t('estudio.semRostosPreview') : '')}
          </span>
          <div className="flex flex-wrap items-center justify-center gap-x-4 gap-y-1">
            <button type="button" onClick={inverterPessoas}
              className="text-[11px] text-cyan-300 hover:text-cyan-200">⇅ {t('estudio.inverterPessoas')}</button>
            {planoAtual && (
              <button type="button" onClick={() => setAjustarAreas(valor => !valor)}
                className="text-[11px] text-cyan-300 hover:text-cyan-200">
                {t(ajustarAreas ? 'estudio.verAutomatico' : 'estudio.ajustarAreas')}
              </button>
            )}
          </div>
          {(ajustarAreas || !planoAtual) && <span className="text-center text-[11px] text-slate-500">{t('estudio.dicaPodcast')}</span>}
        </div>
      )}

      {/* 🔍 LUPA PIP */}
      {ativo && !podcast && (
        <div className="flex flex-col items-center justify-center bg-gradient-to-b from-[#070512] to-[#040308] border border-[#1b1528] p-2 rounded-2xl shadow-2xl">
          <button type="button" onClick={() => window.dispatchEvent(new CustomEvent('clippro:como-usar', { detail: 'webcam' }))}
            className="self-end mb-1 rounded-full border border-cyan-400/50 px-2.5 py-0.5 text-[11px] font-bold text-cyan-300 hover:bg-cyan-950/40">
            ? {t('estudio.comoFuncionaPodcast')}
          </button>
          <div className="flex items-center gap-2 mb-2">
            <span className={`w-2 h-2 rounded-full ${isInteracting ? 'bg-gradient-to-r from-pink-500 to-rose-500 animate-ping' : 'bg-gradient-to-r from-[#b3ff33] to-[#00ffcc]'}`}></span>
            <span className="text-[10px] font-mono text-slate-300 font-bold uppercase tracking-wider">
              {t('estudio.lupa')}
            </span>
          </div>

          <div className={`relative p-[2px] rounded-xl transition-all duration-300 ${
            isInteracting
              ? 'bg-gradient-to-r from-pink-500 via-fuchsia-500 to-rose-500 scale-105'
              : 'bg-gradient-to-r from-[#b3ff33] via-[#00ffcc] to-[#7be619] shadow-[0_0_20px_rgba(179,255,51,0.25)]'
          }`}>
            <div className={`w-48 rounded-[10px] overflow-hidden bg-black relative transition-[filter] ${cenaSemWebcam ? 'brightness-[.3] grayscale' : ''}`} style={{ aspectRatio: 16 / 9 }}>
              {isVideo ? (
                <>
                  {!webcamPreenche && (
                    <div className="absolute left-1/2 top-1/2 -translate-x-1/2 -translate-y-1/2 overflow-hidden blur-md brightness-90"
                      style={{ aspectRatio: proporcaoWebcam, ...(proporcaoWebcam > 16 / 9 ? { height: '100%' } : { width: '100%' }) }}>
                      <RecorteMidia box={webcamLupa} mediaUrl={mediaUrl} videoRef={pipFundoRef} onError={onMediaError} />
                    </div>
                  )}
                  <div className={`absolute overflow-hidden ${webcamPreenche ? 'inset-0' : 'left-1/2 top-1/2 -translate-x-1/2 -translate-y-1/2'}`}
                    style={webcamPreenche ? undefined
                      : { aspectRatio: proporcaoWebcam, ...(proporcaoWebcam > 16 / 9 ? { width: '100%' } : { height: '100%' }) }}>
                    <RecorteMidia box={webcamLupa} mediaUrl={mediaUrl} videoRef={pipVideoRef} onError={onMediaError} />
                  </div>
                </>
              ) : (
                <img
                  src={mediaUrl}
                  alt={t('estudio.altZoom')}
                  className="absolute inset-0 w-full h-full object-contain p-2"
                />
              )}
            </div>
          </div>
          <span className="mt-2 max-w-56 text-center text-[11px] text-slate-500">
            {t(webcamPreenche ? 'estudio.webcam169' : 'estudio.webcamLivre')}
          </span>
          {webcamMovida && (
            <span className="mt-1 max-w-56 text-center text-[11px] font-bold text-fuchsia-300">{t('estudio.webcamReencontradaDica')}</span>
          )}
          {cenaSemWebcam && (
            <span className="mt-1 max-w-56 text-center text-[11px] font-bold text-fuchsia-300">
              {t(cenaSemWebcam.perfil === 'close' ? 'estudio.cenaCloseDica' : 'estudio.cenaConteudoDica')}
            </span>
          )}
        </div>
      )}

      {ativo && !podcast && (
        <label className="block text-xs text-slate-300">{t('estudio.larguraWebcam', { valor: webcamBox.width.toFixed(1) })}
          <input type="range" min="5" max="80" step="0.1" value={webcamBox.width} disabled={!mediaReady}
            onChange={e => {
              const razao = webcamBox.height / webcamBox.width;
              const width = Math.min(Number(e.target.value), 100 - webcamBox.x, (100 - webcamBox.y) / razao);
              atualizar({ webcam: { ...webcamBox, width, height: width * razao } });
            }} className="mt-2 block w-full accent-cyan-400 disabled:opacity-40" />
        </label>
      )}

      {mediaReady && !hasMediaError && !dividido && (
        <label className="block text-xs text-slate-300">
          <span className="flex items-center justify-between">
            <span>{t('estudio.posicaoConteudo', { lado: t(Math.abs(foco - 50) < 2 ? 'estudio.centro' : foco < 50 ? 'estudio.esquerda' : 'estudio.direita'), valor: foco.toFixed(0) })}</span>
            <button type="button" onClick={() => atualizar({ foco: 50 })} disabled={foco === 50}
              className="text-[11px] text-cyan-300 hover:text-cyan-200 disabled:opacity-40 disabled:cursor-default">{t('estudio.centralizar')}</button>
          </span>
          <input type="range" min="0" max="100" step="0.5" value={foco} onChange={e => atualizar({ foco: Number(e.target.value) })}
            className="mt-2 block w-full accent-cyan-400" />
          <span className="mt-1 block text-[11px] text-slate-500">{t('estudio.dicaMoldura')}</span>
        </label>
      )}

      {/* Container 16:9 Principal */}
      <div className="w-full flex items-center justify-center py-1">
        <div
          ref={containerRef}
          style={{ aspectRatio: isVideo ? mediaAspect : 16 / 9 }}
          className="relative w-full max-w-[560px] bg-black outline outline-[#221838] rounded-xl overflow-hidden select-none flex items-center justify-center shadow-inner"
        >
          {isVideo ? (
            <video
              key={mediaUrl}
              ref={sourceVideoRef}
              onLoadedMetadata={event => { setMediaAspect(event.currentTarget.videoWidth / event.currentTarget.videoHeight); setUrlCarregada(mediaUrl); }}
              onTimeUpdate={syncPreview}
              onSeeked={syncPreview}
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
              <span className="text-[10px] font-mono tracking-widest text-slate-400">
                {t('estudio.aguardandoFrame')}
              </span>
            </div>
          )}

          <div className="absolute inset-0 opacity-10 bg-[radial-gradient(#b3ff33_1px,transparent_1px)] [background-size:20px_20px] pointer-events-none"></div>

          {/* Moldura do recorte vertical do conteúdo */}
          {/* Na cena em tela cheia o corte é o close no rosto: a moldura do conteúdo não vale ali. */}
          {mediaReady && !hasMediaError && larguraMoldura < 100 && !dividido && cenaSemWebcam?.perfil !== 'close' && (
            <>
              <div className="absolute inset-y-0 left-0 bg-black/55 pointer-events-none" style={{ width: `${esquerdaMoldura}%` }} />
              <div className="absolute inset-y-0 right-0 bg-black/55 pointer-events-none" style={{ width: `${100 - esquerdaMoldura - larguraMoldura}%` }} />
              <div
                onMouseDown={arrastarMoldura}
                style={{ left: `${esquerdaMoldura}%`, width: `${larguraMoldura}%` }}
                className="absolute inset-y-0 border-2 border-cyan-300/80 cursor-ew-resize z-[5] flex items-start justify-center"
                title={t('estudio.dicaMolduraCurta')}
              >
                <span className="mt-1 bg-black/50 px-2 py-0.5 rounded text-[10px] font-mono text-cyan-200 font-bold pointer-events-none">{t('estudio.corteVertical')}</span>
              </div>
            </>
          )}

          {/* Quadros do plano atual, como o render vai usar: só para ver, com o nome e a cor de cada um */}
          {verQuadros && Object.entries(planoAtual.quadros).map(([chave, box]) => (
            <div key={chave}
              style={{ left: `${box.x}%`, top: `${box.y}%`, width: `${box.width}%`, height: `${box.height}%` }}
              className={`absolute border-2 ${CORES_QUADRO[chave].borda} ${CORES_QUADRO[chave].fundo} rounded-lg pointer-events-none flex items-start justify-center z-10 transition-all duration-300`}>
              <span className="mt-1 bg-black/60 px-2 py-0.5 rounded text-[10px] font-mono text-white font-bold truncate">{nomeQuadro(chave)}</span>
            </div>
          ))}

          {/* Lados do Podcast: áreas 9:8, cada uma presa à sua metade do vídeo */}
          {dividido && !verQuadros && [['esquerda', esquerda, 'border-cyan-300/90 bg-cyan-400/5', 'from-cyan-300 to-sky-600'],
                       ['direita', direita, 'border-amber-300/90 bg-amber-400/5', 'from-amber-300 to-orange-600']]
            .map(([chave, box, borda, alca]) => (
            <div
              key={chave}
              onMouseDown={(e) => initDragOrResize(e, 'drag', chave)}
              style={{ left: `${box.x}%`, top: `${box.y}%`, width: `${box.width}%`, height: `${box.height}%` }}
              className={`absolute border-2 ${borda} rounded-lg cursor-move flex items-start justify-center z-10 box-border will-change-[left,top,width,height]`}
            >
              <span className="mt-1 bg-black/60 px-2 py-0.5 rounded text-[10px] font-mono text-white font-bold pointer-events-none truncate">{rotuloLado(chave)}</span>
              <div
                onMouseDown={(e) => initDragOrResize(e, 'resize', chave)}
                className={`absolute bottom-0 right-0 w-6 h-6 bg-gradient-to-br ${alca} rounded-tl-md cursor-se-resize hover:brightness-125 transition shadow-md`}
                title={t('estudio.dicaRedimensionarPessoa')}
              />
            </div>
          ))}

          {/* Webcam reencontrada pelo rosto nesta cena (o render usa este quadro nela). Um clique leva o
              quadro desenhado para lá: vira a nova referência. */}
          {webcamMovida && (
            <button type="button" title={t('estudio.webcamUsarAqui')}
              onClick={() => atualizar({ webcam: { x: webcamMovida.x, y: webcamMovida.y, width: webcamMovida.width, height: webcamMovida.height } })}
              style={{ left: `${webcamMovida.x}%`, top: `${webcamMovida.y}%`, width: `${webcamMovida.width}%`, height: `${webcamMovida.height}%` }}
              className="absolute border-2 border-dashed border-fuchsia-400 bg-fuchsia-400/10 hover:bg-fuchsia-400/25 rounded-lg cursor-pointer flex items-start justify-center z-20 transition-all duration-300">
              <span className="mt-1 bg-black/60 px-2 py-0.5 rounded text-[10px] font-mono text-white font-bold truncate">{t('estudio.webcamReencontrada')}</span>
            </button>
          )}

          {/* Câmera em tela cheia nesta cena: o corte vira um close vertical no rosto */}
          {cenaSemWebcam?.perfil === 'close' && cenaSemWebcam.quadros.centro && (
            <div style={{ left: `${cenaSemWebcam.quadros.centro.x}%`, top: `${cenaSemWebcam.quadros.centro.y}%`, width: `${cenaSemWebcam.quadros.centro.width}%`, height: `${cenaSemWebcam.quadros.centro.height}%` }}
              className="absolute border-2 border-fuchsia-400 bg-fuchsia-400/10 rounded-lg pointer-events-none flex items-start justify-center z-10 transition-all duration-300">
              <span className="mt-1 bg-black/60 px-2 py-0.5 rounded text-[10px] font-mono text-white font-bold truncate">{t('estudio.cenaClose')}</span>
            </div>
          )}
          {cenaSemWebcam?.perfil === 'conteudo' && (
            <span className="absolute left-1/2 bottom-2 -translate-x-1/2 z-10 rounded bg-black/70 px-2 py-0.5 text-[10px] font-mono font-bold text-fuchsia-200 pointer-events-none">{t('estudio.cenaConteudo')}</span>
          )}

          {/* 🎯 QUADRADO ROSA EM GRADIENTE */}
          {ativo && !podcast && (
            <div
              ref={boxRef}
              onMouseDown={(e) => initDragOrResize(e, 'drag')}
              style={{
                left: `${webcamBox.x}%`,
                top: `${webcamBox.y}%`,
                width: `${webcamBox.width}%`,
                height: `${webcamBox.height}%`
              }}
              className="absolute border border-pink-400/80 bg-pink-500/5 rounded-xl cursor-move flex items-center justify-center z-10 box-border will-change-[left,top,width,height]"
            >
              <div className="box-content bg-black/20 px-2 py-0.5 rounded pointer-events-none flex items-center gap-1 opacity-60">
                <span className="w-2 h-2 rounded-full bg-gradient-to-r from-pink-400 to-rose-400 animate-pulse shrink-0 shadow-[0_0_8px_#ec4899]"></span>
                <span className="text-[10px] font-mono text-pink-200 font-bold tracking-wide truncate">{t('estudio.webcam')}</span>
              </div>

              <div
                onMouseDown={(e) => initDragOrResize(e, 'resize')}
                className="absolute bottom-0 right-0 w-7 h-7 bg-gradient-to-br from-pink-400 to-rose-600 rounded-tl-md cursor-se-resize hover:brightness-125 transition flex items-center justify-center shadow-md"
                title={t('estudio.dicaRedimensionar')}
              >
                <div className="w-1.5 h-1.5 bg-black/60 rounded-full"></div>
              </div>
            </div>
          )}
        </div>
      </div>
    </>
  );
}
