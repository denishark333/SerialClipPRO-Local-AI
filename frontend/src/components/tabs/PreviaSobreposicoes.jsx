import { useEffect, useRef, useState } from 'react';
import { API_BASE_URL, apiFetch } from '../../api';
import { useI18n } from '../../i18n/useI18n';
import { DESCIDA, DESENHO_CIRCULO, DIGITACAO_MAXIMA, GLITCH_TITULO, RAIO_CIRCULO, SOBREPOSICAO } from '../../efeitosCorte';
import { FONTES_LEGENDA, letraNoCorte, margemLateralPct } from '../../legendas';
import { ALTURA, FORMAS_CONTINUA, LEMBRAR_AUDIO, audioLembrado, LARGURA, PONTA_CONTINUA, caminhoDoCirculo, setaNoTempo } from '../../sobreposicoes';
import { useTelaPequena } from '../../telaPequena';
import { aparenciaNoTemplate } from '../../templatesVertical';
import { acompanharPonteiro } from '../studio/gestos';
import { MontagemCorte } from '../studio/MontagemCorte';
import { RecorteDaPessoa } from '../studio/recorteDaPessoa';
import { porTras } from '../../textoAnimado';
import { TextoAnimado } from './efeitos/TextoAnimado';
import { ConteudoTitulo } from './TituloNoVideo';

/** Título temporário na prévia: o estilo do título da Marca do Canal, na altura dele, com a entrada. */
function TituloTemporario({ efeito, agora, aparencia }) {
  const passado = agora - efeito.inicio;
  const fonte = FONTES_LEGENDA.find(f => f.id === aparencia?.fonte_legenda) || FONTES_LEGENDA[0];
  const fonteTitulo = FONTES_LEGENDA.find(f => f.id === aparencia?.fonte_titulo) || fonte;
  const texto = String(efeito.texto || '').trim();
  if (!texto) return null;
  let mostrado = texto;
  let digitadas = null;
  let estilo = {};
  if (efeito.entrada === 'digitando') {
    const duracao = Math.min(DIGITACAO_MAXIMA, (efeito.fim - efeito.inicio) * 0.6);
    digitadas = Math.max(1, Math.ceil(Math.min(1, passado / duracao) * texto.length));
    // Na faixa rasgada o papel entra inteiro, como no vídeo, e só as letras aparecem aos poucos.
    if (aparencia?.estilo_titulo !== 'faixa') mostrado = texto.slice(0, digitadas);
  } else if (efeito.entrada === 'descendo') {
    const progresso = Math.min(1, passado / DESCIDA);
    estilo = { translate: `0 ${-(1 - progresso) * 700}%`, opacity: Math.min(1, passado / 0.35) };
  }
  const glitch = efeito.entrada === 'glitch' && passado < GLITCH_TITULO;
  return <span data-testid="previa-texto" className={`pointer-events-none absolute text-center ${glitch ? 'previa-glitch' : ''}`}
    style={{ fontFamily: `'${fonteTitulo.corte}', sans-serif`, ...letraNoCorte(aparencia?.tamanho_titulo), left: `${margemLateralPct(100)}%`, right: `${margemLateralPct(100)}%`,
      top: `${aparencia?.altura_titulo ?? 22}%`, transform: 'translateY(-50%)', ...estilo }}>
    <ConteudoTitulo aparencia={aparencia} texto={mostrado} digitadas={digitadas} fonte={fonteTitulo} margemTela={margemLateralPct(100)} />
  </span>;
}

const TextosAnimados = ({ efeitos, agora, ...resto }) => efeitos.filter(e => e.tipo === 'animado' && agora >= e.inicio && agora < e.fim)
  .map(e => <TextoAnimado key={`animado-${e.inicio}`} efeito={e} agora={agora} {...resto} />);

/** Os desenhos dos efeitos no instante ``agora`` (tempo do original), sobre uma tela 9:16: seta, círculo, texto
 *  animado e título temporário, com as mesmas contas do render. ``parado``: o vídeo está em pausa. */
export function DesenhosNaTela({ efeitos, agora, aparencia, parado = false }) {
  const visiveis = efeitos.filter(e => SOBREPOSICAO.includes(e.tipo) && agora >= e.inicio && agora < e.fim);
  return <>
    <svg aria-hidden="true" viewBox={`0 0 ${LARGURA} ${ALTURA}`} className="pointer-events-none absolute inset-0 h-full w-full">
      {/* Como no vídeo: o texto animado fica embaixo dos outros desenhos. */}
      <TextosAnimados efeitos={visiveis} agora={agora} parado={parado} camada="frente" />
      {visiveis.map(e => {
        const x = (e.x ?? 50) / 100 * LARGURA;
        const y = (e.y ?? 50) / 100 * ALTURA;
        const t = agora - e.inicio;
        if (e.tipo === 'seta') {
          return <polygon key={`seta-${e.inicio}`} data-testid="previa-seta" points={setaNoTempo(x, y, t)}
            fill="#ff1a1a" stroke="#000" strokeWidth="22" strokeLinejoin="round" paintOrder="stroke" />;
        }
        if (e.tipo === 'circulo') {
          const desenho = Math.min(DESENHO_CIRCULO, (e.fim - e.inicio) / 2);
          return <path key={`circulo-${e.inicio}`} data-testid="previa-circulo" d={caminhoDoCirculo(x, y, RAIO_CIRCULO[e.tamanho || 'medio'] * LARGURA)}
            fill="none" stroke="#f02020" strokeWidth="26" strokeLinecap="round" pathLength="1" strokeDasharray="1"
            strokeDashoffset={1 - Math.min(1, t / desenho)} />;
        }
        return null;
      })}
    </svg>
    {visiveis.filter(e => e.tipo === 'texto').map(e => <TituloTemporario key={`texto-${e.inicio}`} efeito={e} agora={agora} aparencia={aparencia} />)}
  </>;
}

/** Seta do To Be Continued por cima de uma prévia (em % da tela dela), entrando pela direita. */
export function SetaContinua({ vertical = false }) {
  const [px, py] = PONTA_CONTINUA;
  const caixa = vertical ? `0 0 ${LARGURA} ${ALTURA}` : '0 0 1920 1080';
  // No vídeo deitado, como no meme: embaixo, à esquerda, com quase metade da largura.
  const deslocamento = vertical ? `translate(${px} ${py})` : 'translate(70 912)';
  return <svg aria-hidden="true" data-testid="previa-continua" viewBox={caixa} className="previa-continua pointer-events-none absolute inset-0 h-full w-full">
    <g transform={deslocamento}>
      {FORMAS_CONTINUA.map(pontos => <polygon key={pontos} points={pontos} fill="#000" stroke="#fff" strokeWidth="12" strokeLinejoin="round" paintOrder="stroke" />)}
      <text x="452" y="26" textAnchor="middle" fill="#fff" fontSize="100" fontFamily="'Schoolbell', cursive">To Be Continued</text>
    </g>
  </svg>;
}

/** Filtro da imagem congelada do To Be Continued na prévia: papel velho. */
export const FILTRO_CONTINUA = 'sepia(1) contrast(.85) brightness(1.06) saturate(.85)';

/**
 * A tela vertical do corte (o enquadramento dele), pequena, no instante ``agora``: mostra a seta, o círculo e
 * o título como vão sair. Com ``onPonto``, tocar nela escolhe o ponto (% da tela) e uma mira marca o atual; arrastar o
 * dedo leva o ponto junto a partir de onde ele está, sem a mão tampar o lugar. ``comMira`` desligada: o próprio texto mostra onde está.
 * A imagem são os quadros do vídeo da prévia (FonteDoVideo). ``recorte``: o da pessoa (usePessoa), por cima dos textos que passam
 * por trás dela; enquanto ele não chega, eles aparecem na frente.
 */
export function TelaVertical({ enquadramento, aspecto, agora, efeitos, aparencia, ponto, onPonto, comMira = true, congelado = false, parado = false, recorte = null }) {
  const { t } = useI18n();
  const tela = useRef(null);
  const comTextoAtras = efeitos.some(e => e.tipo === 'animado' && porTras(e.movimento));
  const ultimoToque = useRef(-1000);
  const limitar = valor => Math.round(Math.max(0, Math.min(100, valor)) * 10) / 10;
  const arrastarPonto = evento => {
    const caixa = tela.current?.getBoundingClientRect();
    if (!onPonto || !ponto || evento.pointerType !== 'touch' || evento.isPrimary === false || !caixa?.width) return;
    const { clientX, clientY } = evento;
    let andou = false;
    acompanharPonteiro(evento, dedo => {
      const x = dedo.clientX - clientX, y = dedo.clientY - clientY;
      if (!andou && Math.hypot(x, y) < 6) return;
      andou = true;
      onPonto({ x: limitar(ponto.x + x / caixa.width * 100), y: limitar(ponto.y + y / caixa.height * 100) });
    }, () => {
      // Sem arrastar, vale onde o dedo encostou: o clique que vem depois pode chegar alguns pixels para o lado.
      if (!andou) onPonto({ x: limitar((clientX - caixa.left) / caixa.width * 100), y: limitar((clientY - caixa.top) / caixa.height * 100) });
      ultimoToque.current = performance.now();
    });
  };
  const aparenciaNaTela = aparenciaNoTemplate(aparencia, enquadramento, aspecto);
  const escolher = evento => {
    const caixa = tela.current?.getBoundingClientRect();
    if (!onPonto || !caixa?.width || performance.now() - ultimoToque.current < 400) return;
    onPonto({ x: limitar((evento.clientX - caixa.left) / caixa.width * 100), y: limitar((evento.clientY - caixa.top) / caixa.height * 100) });
  };
  return <div className="flex shrink-0 flex-col items-center gap-1 max-md:col-start-2 max-md:row-span-2 max-md:row-start-1">
    <div ref={tela} data-testid="tela-vertical" onClick={escolher} onPointerDown={arrastarPonto} role={onPonto ? 'button' : undefined}
      aria-label={onPonto ? t('revisao.efeitos.escolherPonto') : undefined} tabIndex={onPonto ? 0 : undefined}
      className={`efeitos-previa-vertical sempre-escuro relative overflow-hidden rounded-lg bg-black outline outline-1 outline-white/60 ${onPonto ? 'cursor-crosshair touch-none' : ''}`}
      style={{ aspectRatio: '9 / 16', containerType: 'inline-size' }}>
      <div className="absolute inset-0" style={{ filter: congelado ? FILTRO_CONTINUA : undefined }}>
        {enquadramento && <MontagemCorte value={enquadramento} aspecto={aspecto} />}
        {comTextoAtras && <svg aria-hidden="true" viewBox={`0 0 ${LARGURA} ${ALTURA}`} className="pointer-events-none absolute inset-0 h-full w-full">
          <TextosAnimados efeitos={efeitos} agora={agora} parado={parado} camada="atras" />
        </svg>}
        {comTextoAtras && recorte && enquadramento && <div data-testid="pessoa-na-frente" className="absolute inset-0">
          <RecorteDaPessoa.Provider value={recorte}><MontagemCorte value={enquadramento} aspecto={aspecto} /></RecorteDaPessoa.Provider>
        </div>}
      </div>
      <DesenhosNaTela efeitos={efeitos} agora={agora} aparencia={aparenciaNaTela} parado={parado} />
      {congelado && <SetaContinua vertical />}
      {onPonto && ponto && comMira && <span aria-hidden="true" data-testid="mira" className="pointer-events-none absolute h-4 w-4 -translate-x-1/2 -translate-y-1/2 rounded-full border-2 border-cyan-300 shadow-[0_0_0_2px_rgba(0,0,0,.6)]"
        style={{ left: `${ponto.x}%`, top: `${ponto.y}%` }} />}
    </div>
    <span className="text-[10px] text-slate-400">{t('revisao.efeitos.telaVertical')}</span>
  </div>;
}

/** As explicações do To Be Continued (o efeito, o ápice e o aviso do Content ID), para a coluna de textos ao
 *  lado dos controles: embaixo deles, a coluna ficava comprida demais. */
export function TextosContinua({ efeito }) {
  const { t } = useI18n();
  return <>
    <p>{t('revisao.efeitos.dicaContinua')}</p>
    {efeito.audio && <p>{t('revisao.efeitos.dicaApice')}</p>}
    <p className="text-amber-200/90">{t('revisao.efeitos.avisoMusica')}</p>
  </>;
}

/**
 * Espaço do áudio do To Be Continued: arrastar o arquivo ou escolher pelo botão. O app guarda uma cópia e lembra
 * dele nas próximas vezes; a música não vem com o app. Com áudio, o ápice da música (s) acerta o congelamento.
 */
export function AudioContinua({ efeito, onChange }) {
  const { t } = useI18n();
  const pequena = useTelaPequena();
  const entrada = useRef(null);
  const [enviando, setEnviando] = useState(false);
  const [erro, setErro] = useState('');
  const [arrastando, setArrastando] = useState(false);
  const lembrado = audioLembrado();
  const duracao = efeito.audio && lembrado?.audio === efeito.audio ? lembrado.duracao : null;
  const ouvinte = useRef(null);
  const parar = useRef(0);
  // Ouvir a virada: 3 s antes do ápice até 1,5 s depois, para conferir de ouvido.
  const ouvir = () => {
    const som = ouvinte.current;
    if (!som || efeito.apice == null) return;
    clearTimeout(parar.current);
    som.currentTime = Math.max(0, efeito.apice - 3);
    som.play().catch(() => {});
    parar.current = setTimeout(() => som.pause(), (Math.min(3, efeito.apice) + 1.5) * 1000);
  };
  useEffect(() => () => clearTimeout(parar.current), []);
  const ajustar = passo => {
    const novo = Math.round(Math.max(0, (efeito.apice ?? 0) + passo) * 100) / 100;
    onChange({ apice: novo });
    if (efeito.audio && lembrado?.audio === efeito.audio) {
      try { localStorage.setItem(LEMBRAR_AUDIO, JSON.stringify({ ...lembrado, apice: novo })); } catch { /* só não lembra */ }
    }
  };
  const enviar = async arquivo => {
    if (!arquivo) return;
    setEnviando(true);
    setErro('');
    try {
      const resposta = await apiFetch(`/revisao/audios?nome=${encodeURIComponent(arquivo.name)}`, {
        method: 'POST', body: arquivo, headers: { 'Content-Type': 'application/octet-stream' } });
      const dados = await resposta.json();
      // A virada que o app achou vira o ápice (a pessoa ouve e ajusta); sem virada, fica vazio.
      const apice = dados.virada ?? undefined;
      const escolhido = { audio: dados.id, nome_audio: dados.nome, duracao: dados.duracao, apice };
      try { localStorage.setItem(LEMBRAR_AUDIO, JSON.stringify(escolhido)); } catch { /* sem espaço: só não lembra */ }
      onChange({ audio: dados.id, nome_audio: dados.nome, apice });
    } catch (falha) {
      setErro(falha.message);
    } finally {
      setEnviando(false);
    }
  };
  const botao = 'rounded-lg border px-2.5 py-1.5 text-xs font-bold focus-visible:outline-2 focus-visible:outline-cyan-400';
  return <div className="flex flex-col gap-2">
    <div data-testid="espaco-audio"
      onDragOver={e => { e.preventDefault(); setArrastando(true); }} onDragLeave={() => setArrastando(false)}
      onDrop={e => { e.preventDefault(); setArrastando(false); enviar(e.dataTransfer?.files?.[0]); }}
      className={`flex flex-col gap-2 rounded-lg border-2 border-dashed px-3 py-2 ${arrastando ? 'border-cyan-300 bg-cyan-950/40' : efeito.audio ? 'border-lime-400/60 bg-lime-950/20' : 'border-amber-300/70 bg-amber-950/20'}`}>
      {/* O nome do arquivo numa linha só, abreviado com reticências (o inteiro ao passar o mouse); os botões embaixo. */}
      <span title={efeito.audio ? efeito.nome_audio || efeito.audio : undefined} className="block min-w-0 truncate text-[12px] font-semibold text-forte">
        {enviando ? t('revisao.efeitos.audioEnviando') : efeito.audio ? `♪ ${efeito.nome_audio || efeito.audio}` : t(pequena ? 'revisao.efeitos.audioEscolha' : 'revisao.efeitos.audioArraste')}
      </span>
      <input ref={entrada} type="file" accept="audio/*,.mp3,.m4a,.aac,.wav,.ogg,.opus,.flac" className="hidden" data-testid="arquivo-audio"
        onChange={e => { enviar(e.target.files?.[0]); e.target.value = ''; }} />
      <div className="flex flex-wrap gap-2">
      <button type="button" disabled={enviando} onClick={() => entrada.current?.click()}
        className={`${botao} border-cyan-400/60 bg-cyan-950 text-cyan-100 hover:bg-cyan-900 disabled:opacity-40`}>
        {t(efeito.audio ? 'revisao.efeitos.audioTrocar' : 'revisao.efeitos.audioEscolher')}</button>
      {efeito.audio && <button type="button" onClick={() => onChange({ audio: undefined, nome_audio: undefined, apice: undefined })}
        className={`${botao} border-rose-400/60 bg-rose-950/50 text-rose-100 hover:bg-rose-900/60`}>{t('revisao.efeitos.audioRemover')}</button>}
      </div>
    </div>
    {erro && <p role="alert" className="text-[11px] text-rose-300">{erro}</p>}
    {efeito.audio && <div className="flex flex-col gap-1.5">
      <div className="flex flex-wrap items-center gap-2 text-[12px] text-slate-200">
        <label className="flex items-center gap-2"><span className="font-semibold">{t('revisao.efeitos.apice')}</span>
          <input type="number" min="0" max={duracao ?? 3600} step="0.05" aria-label={t('revisao.efeitos.apice')}
            value={efeito.apice ?? ''} placeholder={duracao ? String(Math.max(0, duracao - efeito.segundos).toFixed(1)) : ''}
            onChange={e => onChange({ apice: e.target.value === '' ? undefined : Math.max(0, Number(e.target.value)) })}
            className="w-20 rounded border border-contorno-roxo bg-card px-1.5 py-0.5 text-cyan-200" /></label>
        <button type="button" onClick={() => ajustar(-0.05)} aria-label={t('revisao.efeitos.apiceAntes')} title={t('revisao.efeitos.apiceAntes')}
          className={`${botao} border-contorno-roxo text-slate-200 hover:border-cyan-400`}>−0,05</button>
        <button type="button" onClick={() => ajustar(0.05)} aria-label={t('revisao.efeitos.apiceDepois')} title={t('revisao.efeitos.apiceDepois')}
          className={`${botao} border-contorno-roxo text-slate-200 hover:border-cyan-400`}>+0,05</button>
        <button type="button" onClick={ouvir} disabled={efeito.apice == null}
          className={`${botao} border-lime-400/60 bg-lime-950/60 text-lime-100 hover:bg-lime-900/60 disabled:opacity-40`}>{t('revisao.efeitos.ouvirVirada')}</button>
        <audio ref={ouvinte} src={`${API_BASE_URL}/revisao/audios/${efeito.audio}`} preload="auto" className="hidden" />
      </div>
    </div>}
  </div>;
}
