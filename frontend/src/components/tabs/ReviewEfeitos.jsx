import { useEffect, useRef, useState } from 'react';
import { API_BASE_URL, apiFetch } from '../../api';
import { NavIcon } from '../icons/Icons';
import { IMAGENS, SOBREPOSICAO, TREMOR, TREMOR_RAIVA, ehPonto, limitarBorda, novoEfeito, previaNoTempo, problemaNoIntervalo, variante } from '../../efeitosCorte';
import { FonteDoVideo, useFonteDoVideo } from '../studio/fonteDoVideo';
import { FILTRO_CONTINUA, SetaContinua, TelaVertical } from './PreviaSobreposicoes';
import { FONTES_LEGENDA } from '../../legendas';
import { audioLembrado } from '../../sobreposicoes';
import { porTras } from '../../textoAnimado';
import { useTelaPequena } from '../../telaPequena';
import { BibliotecaEfeitos } from './efeitos/BibliotecaEfeitos';
import { LinhaDoTempo } from './efeitos/LinhaDoTempo';
import { OpcoesDoEfeito } from './efeitos/OpcoesDoEfeito';
import { PreviaRaiva } from './efeitos/PreviaRaiva';
import { botaoEfeito } from './efeitos/estilos';
import { temExplicacao } from './efeitos/explicacao';
import { trechosPorTras, usePessoa } from './efeitos/usePessoa';
import { usePreviaEfeitos } from './efeitos/usePreviaEfeitos';
import { useTextosEfeitos } from './efeitos/useTextosEfeitos';

/**
 * Aba ③ Efeitos do Editar Corte: player do corte com a prévia instantânea, a linha do tempo dos efeitos
 * (faixa Tempo: velocidade, remover, replay e congelar; faixa Imagem: zoom e tremor; faixa Transição; faixa
 * Clima: raiva) e a biblioteca, cada parte num arquivo da pasta efeitos/. A prévia é simulada no navegador sobre o original (ritmo do player, pulo dos pedaços removidos,
 * volta do replay, pausa do congelar, zoom, tremor e glitch por CSS); o vídeo final, com a legenda e o
 * enquadramento, sai no Aplicar. Os tempos ficam no relógio do original da base.
 * No celular a prévia e o Tocar ficam sempre em cima; embaixo rolam a linha do tempo, as opções do efeito escolhido e a biblioteca.
 */
export function ReviewEfeitos({ corte, mediaUrl, efeitos, onChange, visivel, enquadramento = null, aparencia = null }) {
  const { t, relativo, numero, nome } = useTextosEfeitos(corte.inicio_corte);
  const [aspecto, setAspecto] = useState(16 / 9);
  const [ativo, setAtivo] = useState(null);
  const pequena = useTelaPequena();
  const topo = useRef(null);
  const [onda, setOnda] = useState(null);
  const [parado, setParado] = useState(true);
  const inicio = corte.inicio_corte;
  const fim = corte.fim_corte;
  const { video, musica, agora, aoSaltar, modo, irPara, tocar, pausar, segurar, soltar } = usePreviaEfeitos({ efeitos, inicio, fim, visivel });
  // A tela vertical desenha os quadros deste mesmo vídeo.
  const fonte = useFonteDoVideo(video, mediaUrl);
  const previa = previaNoTempo(efeitos, agora, inicio, fim);
  const problema = problemaNoIntervalo(efeitos, inicio, fim);
  const selecionado = ativo !== null && ativo < efeitos.length ? efeitos[ativo] : null;
  const comTelaVertical = selecionado !== null && SOBREPOSICAO.includes(selecionado.tipo);
  const musicaDoCorte = efeitos.find(e => e.tipo === 'continua' && e.audio)?.audio;
  const pessoa = usePessoa({ corte, pedidos: trechosPorTras(efeitos, ativo, inicio, fim), visivel });
  // Sem um lugar escolhido na tela, o texto que passa por trás da pessoa fica na cabeça que o app achou.
  const naTela = efeitos.map((e, n) => (e.tipo === 'animado' && porTras(e.movimento)
    ? { ...e, x: e.x ?? pessoa.andamento[n]?.cabeca?.x, y: e.y ?? pessoa.andamento[n]?.cabeca?.y } : e));
  // A tela vertical escolhe o ponto da Seta e do Círculo, a cabeça da pessoa e, no texto só da frente, a altura.
  const comPonto = selecionado !== null && (IMAGENS.includes(selecionado.tipo) || selecionado.tipo === 'animado');
  const emendas = (corte.emendas || []).filter(emenda => emenda > inicio && emenda < fim);

  // Onda do áudio: pedida quando a aba abre pela primeira vez; sem ela, a faixa só fica sem o desenho.
  useEffect(() => {
    if (!visivel || onda) return;
    let vivo = true;
    apiFetch(`/revisao/clips/${corte.id}/onda`).then(resposta => resposta.json())
      .then(dados => { if (vivo) setOnda(dados); }).catch(() => { if (vivo) setOnda({ picos: [] }); });
    return () => { vivo = false; };
  }, [visivel, onda, corte.id]);

  const alterar = (i, mudanca) => onChange(efeitos.map((e, n) => n === i ? { ...e, ...mudanca } : e));
  const adicionar = tipo => {
    const novo = novoEfeito(tipo, agora, inicio, fim);
    if (!novo) return;
    // To Be Continued começa com o último áudio escolhido (a pessoa troca ou tira no painel).
    const lembrado = tipo === 'continua' ? audioLembrado() : null;
    // O Texto animado começa com a letra da Marca do Canal.
    if (tipo === 'animado' && FONTES_LEGENDA.some(f => f.id === aparencia?.fonte_legenda)) novo.fonte = aparencia.fonte_legenda;
    const efeito = lembrado ? { ...novo, audio: lembrado.audio, nome_audio: lembrado.nome_audio,
      ...(lembrado.apice != null ? { apice: lembrado.apice } : {}) } : novo;
    onChange([...efeitos, efeito]);
    setAtivo(efeitos.length);
    // No celular a biblioteca fica embaixo: volta para a linha do tempo, onde o efeito acabou de entrar.
    if (pequena) requestAnimationFrame(() => topo.current?.scrollIntoView?.({ behavior: 'smooth', block: 'start' }));
  };
  const excluir = i => { onChange(efeitos.filter((_, n) => n !== i)); setAtivo(null); };
  const moverPara = valor => {
    const ponto = Math.round(Math.max(inicio, Math.min(valor, fim)) * 1000) / 1000;
    alterar(ativo, { inicio: ponto, fim: ponto });
  };
  const marcar = (lado, valor) => {
    if (!selecionado) return;
    alterar(ativo, { [lado]: limitarBorda(selecionado, lado, valor, inicio, fim, efeitos) });
  };

  // As opções do efeito escolhido: no PC, à vista ao lado das prévias (embaixo passavam despercebidas, fora da tela);
  // no celular, no card dele, logo abaixo da linha do tempo.
  const opcoes = selecionado && <OpcoesDoEfeito efeito={selecionado} pessoa={{ ...pessoa.andamento[ativo], falhou: pessoa.falhou, tentarDeNovo: pessoa.tentarDeNovo }} onChange={mudanca => alterar(ativo, mudanca)} onExcluir={() => excluir(ativo)}
    onVer={() => { irPara(Math.max(inicio, selecionado.inicio - 1)); tocar(); }} />;

  return <div className="grid gap-4 max-md:flex max-md:flex-col max-md:gap-3 lg:grid-cols-[minmax(0,1fr)_17rem]">
    <div className="flex min-w-0 flex-col gap-3 rounded-xl border border-contorno-roxo/60 bg-campo p-3 max-md:contents">
      {pequena && <span ref={topo} aria-hidden="true" className="-mb-3 scroll-mt-14" />}
      <div data-testid="previa-e-controles" className={`flex flex-col gap-3 max-md:sticky max-md:top-14 max-md:z-20 max-md:-mx-2 max-md:gap-2 max-md:border-b max-md:border-linha max-md:bg-card max-md:px-2 max-md:pb-2 ${comTelaVertical
        ? 'max-md:grid max-md:grid-cols-[minmax(0,1fr)_auto] max-md:grid-rows-[auto_1fr] max-md:items-start' : ''}`}>
      {/* O vídeo no tamanho dele e, com Seta, Círculo ou Título escolhido, a tela vertical do corte ao lado (onde
          se escolhe o ponto), da mesma altura: os dois centralizados. */}
      <div className={`previas-efeitos flex flex-col items-center gap-3 lg:flex-row lg:flex-wrap lg:items-start lg:justify-center xl:flex-nowrap ${comTelaVertical ? 'max-md:contents' : ''}`}>
      <div className={`sempre-escuro relative shrink-0 overflow-hidden rounded-lg bg-black max-lg:w-full ${!selecionado ? '' : comTelaVertical ? 'previas-efeitos__video' : temExplicacao(selecionado) ? 'xl:max-w-[calc(100%-32.5rem)]' : 'xl:max-w-[calc(100%-17.5rem)]'}`}>
        <video ref={video} src={mediaUrl} preload="metadata" playsInline aria-label={t('revisao.efeitos.video')}
          onLoadedMetadata={e => { e.currentTarget.currentTime = inicio; if (e.currentTarget.videoHeight) setAspecto(e.currentTarget.videoWidth / e.currentTarget.videoHeight); }}
          onSeeked={aoSaltar} onPlay={() => setParado(false)} onPause={() => setParado(true)} onClick={() => (video.current?.paused ? tocar() : video.current.pause())}
          style={{ transform: `scale(${previa.zoom})`, transformOrigin: previa.origem, transition: 'transform 120ms ease-out',
            '--tremor': previa.tremor ? `${TREMOR[previa.tremor] / 4}px` : previa.raiva ? `${TREMOR_RAIVA / 4}px` : '0px',
            filter: [previa.desfoque && `blur(${previa.desfoque * 0.6}px)`, previa.raiva && 'blur(0.8px) contrast(1.12) saturate(1.25)',
              modo === 'continua' && FILTRO_CONTINUA]
              .filter(Boolean).join(' ') || undefined }}
          className={`efeitos-previa block cursor-pointer ${previa.tremor || previa.raiva ? 'previa-tremor' : ''} ${previa.glitch ? 'previa-glitch' : ''}`} />
        {previa.raiva && <PreviaRaiva instante={agora} />}
        {modo === 'continua' && <SetaContinua />}
        {previa.brilho !== 0 && <div aria-hidden="true" data-testid="previa-brilho" className="pointer-events-none absolute inset-0"
          style={{ background: previa.brilho > 0 ? '#fff' : '#000', opacity: Math.abs(previa.brilho) }} />}
        <span className="pointer-events-none absolute left-2 top-2 rounded bg-black/70 px-2 py-0.5 text-[10px] font-semibold text-slate-200 max-md:left-1 max-md:top-1 max-md:mr-1 max-md:px-1.5 max-md:text-[9px]">{t('revisao.efeitos.previa')}</span>
      </div>
      {comTelaVertical &&
        <FonteDoVideo.Provider value={fonte}><TelaVertical enquadramento={enquadramento} aspecto={aspecto} agora={agora} efeitos={naTela} aparencia={aparencia} parado={parado} recorte={pessoa.recorte}
          comMira={selecionado.tipo !== 'animado'} ponto={comPonto ? { x: naTela[ativo].x ?? 50, y: naTela[ativo].y ?? 50 } : null}
          onPonto={comPonto ? ponto => alterar(ativo, selecionado.tipo === 'animado' && !porTras(selecionado.movimento) ? { y: ponto.y } : ponto) : null} /></FonteDoVideo.Provider>}
      {!pequena && opcoes}
      </div>
      <div className="flex flex-wrap items-center gap-2">
        <button type="button" onClick={tocar} className={`${botaoEfeito} flex items-center gap-1.5 border-lime-400/60 bg-lime-950/60 text-lime-100 hover:bg-lime-900/60`}><NavIcon nome="tocar" className="h-3.5 w-3.5" />{t('revisao.efeitos.tocar')}</button>
        <button type="button" onClick={pausar} className={`${botaoEfeito} flex items-center gap-1.5 border-purple-400/60 bg-purple-950 text-purple-100 hover:bg-purple-900`}><NavIcon nome="pausar" className="h-3.5 w-3.5" />{t('revisao.efeitos.pausar')}</button>
        <span className="font-mono text-sm text-lime-300">{relativo(agora)} / {relativo(fim)}</span>
        {!modo && previa.ritmo !== 1 && <span className="rounded-full border border-cyan-400/60 px-2 text-[11px] font-bold text-cyan-200">{numero(previa.ritmo)}x</span>}
        {modo === 'replay' && <span data-testid="previa-modo" className="rounded-full border border-fuchsia-400/70 px-2 text-[11px] font-bold text-fuchsia-200">{t('revisao.efeitos.emReplay')}</span>}
        {modo === 'continua' && <span data-testid="previa-modo" className="rounded-full border border-amber-300/70 px-2 text-[11px] font-bold text-amber-100">{t('revisao.efeitos.emContinua')}</span>}
        {musicaDoCorte && <audio ref={musica} src={`${API_BASE_URL}/revisao/audios/${musicaDoCorte}`} preload="auto" className="hidden" />}
        {modo === 'congelado' && <span data-testid="previa-modo" className="rounded-full border border-sky-300/70 px-2 text-[11px] font-bold text-sky-100">{t('revisao.efeitos.emPausa')}</span>}
      </div>
      </div>

      <LinhaDoTempo efeitos={efeitos} ativo={ativo} problema={problema} onda={onda} emendas={emendas} agora={agora} inicio={inicio} fim={fim}
        onEscolher={setAtivo} onAlterar={alterar} onIrPara={irPara} onSegurar={segurar} onSoltar={soltar} />

      {emendas.length > 0 && <p className="flex items-center gap-2 text-[11px] text-slate-400">
        <span aria-hidden="true" className="h-3 border-l-2 border-dashed border-amber-200/80" />{t('revisao.efeitos.emendas', { total: emendas.length })}</p>}

      {problema && <p role="alert" className="rounded-lg border border-amber-500/50 bg-amber-950/30 px-3 py-2 text-xs text-amber-200">
        {t(`revisao.efeitos.problemas.${problema.chave}`)}</p>}

      {/* Embaixo, perto da linha do tempo: o efeito escolhido e onde ele começa e termina. As opções dele ficam
          ao lado das prévias (no celular, aqui mesmo). */}
      {selecionado ? <div data-testid="efeito-escolhido" className="flex flex-wrap items-center gap-x-4 gap-y-2 rounded-lg border border-cyan-500/50 bg-cyan-950/20 p-3 text-xs">
        <p className="flex items-center gap-2 text-sm font-bold text-cyan-100"><NavIcon nome={variante(selecionado)} className="h-5 w-5 shrink-0" />{nome(variante(selecionado))}
          <span className="ml-2 font-mono font-normal text-slate-300">{ehPonto(selecionado) ? relativo(selecionado.inicio) : `${relativo(selecionado.inicio)} → ${relativo(selecionado.fim)}`}</span></p>
        <div className="flex flex-wrap items-center gap-2">
          {ehPonto(selecionado)
            ? <button type="button" onClick={() => moverPara(agora)} className={`${botaoEfeito} border-cyan-400/60 bg-cyan-950 text-cyan-100 hover:bg-cyan-900`}>{t('revisao.efeitos.moverAqui')}</button>
            : <>
              <button type="button" onClick={() => marcar('inicio', agora)} className={`${botaoEfeito} border-cyan-400/60 bg-cyan-950 text-cyan-100 hover:bg-cyan-900`}>[ {t('revisao.efeitos.inicioAqui')}</button>
              <button type="button" onClick={() => marcar('fim', agora)} className={`${botaoEfeito} border-cyan-400/60 bg-cyan-950 text-cyan-100 hover:bg-cyan-900`}>{t('revisao.efeitos.fimAqui')} ]</button>
            </>}
        </div>
        {pequena && <>{opcoes}
          <button type="button" onClick={() => setAtivo(null)} className={`${botaoEfeito} w-full border-cyan-400/60 bg-cyan-950 text-cyan-100`}>{t('revisao.efeitos.pronto')}</button></>}
      </div> : (!pequena || efeitos.length === 0) && <p className="text-xs text-slate-400">{t(efeitos.length ? 'revisao.efeitos.escolhaBloco' : 'revisao.efeitos.nenhum')}</p>}

    </div>

    <BibliotecaEfeitos onEscolher={adicionar} />
  </div>;
}
