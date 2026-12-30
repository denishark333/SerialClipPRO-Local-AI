import { useDialog } from '../layout/useDialog';
import React, { useEffect, useRef, useState } from 'react';
import { apiFetch, API_BASE_URL } from '../../api';
import { useI18n } from '../../i18n/useI18n';
import { useCompartilhado } from '../../painel';
import { useTelaPequena } from '../../telaPequena';
import { acompanharPonteiro } from '../studio/gestos';
import { TituloCompacto } from '../layout/TituloCompacto';
import { AbasEmUso } from './AbasEmUso';
import { BrandRange } from './BrandRange';
import { CONTORNO_NO_CORTE, CORES_LEGENDA, FONTES_LEGENDA as FONTES, letraNoCorte, limitarAltura, margemLateralPct, posicaoLegendaCss } from '../../legendas';
import { BlocoDeExemplo, ExemploDaFala, MiniaturaDaFala, PessoaDeExemplo } from './FalaNaCena';
import { useFalaDeExemplo } from './useFalaNaCena';
import { FotoDePerfil, NomesDoCanal } from './FotoDePerfil';
import { LegendaForte } from './LegendaForte';
import { ConteudoTitulo } from './TituloNoVideo';
import { ESTILOS_TITULO } from '../../tituloEstilos';
import { centroDaFala } from '../../falaNaCena';
import { ZONAS_PLATAFORMAS, centroDaLegenda, conflitoDaLegenda } from '../../zonasPlataformas';

// Textos em marca.estilos.*; o exemplo é "antes / palavra falada / depois" para destacar a do meio.
const ESTILOS_LEGENDA = ['classico', 'destaque', 'forte', 'cena'];
const POSICOES = ['divisao', 'manual', 'topo'];
const CORES = CORES_LEGENDA;
const POSICOES_LEGENDA = ['embaixo', 'divisao', 'topo', 'automatica', 'manual'];
const ABAS = ['canal', 'legendas'];
// A última subaba aberta fica neste navegador.
const CHAVE_ABA = 'clippro.abaMarca';
// A plataforma vista na simulação fica neste navegador: é só para conferir, não vai para o corte.
const CHAVE_ZONA = 'clippro.zonaPlataforma';
// Margem do topo no corte de 1920 px (MARGEM_TOPO_PODCAST no backend), em % da altura.
const TOPO_PCT = 48 / 1920 * 100;

const CARTAO = 'flex min-w-0 flex-col rounded-xl border border-purple-800/60 bg-purple-950/20 p-4 pt-2 max-md:w-full';
const LARGURA = { canal: 'mx-auto max-w-[112rem]', legendas: 'mx-auto max-w-[82rem]' };
const NOME_DO_CARTAO = 'px-2 text-base font-bold';
// O que a simulação mostra e se ajusta na outra subaba.
const SO_PARA_VER = { 'aria-hidden': true };
const textoArrastavel = arrastando => `touch-none rounded outline-dashed outline-1 focus-visible:outline-cyan-300 ${arrastando
  ? 'cursor-grabbing outline-cyan-300' : 'cursor-ns-resize outline-transparent hover:outline-cyan-300/70'}`;

const exemploDaLegenda = t => ['antes', 'palavra', 'depois'].map(parte => t(`marca.exemplo.${parte}`));

function ExemploLegenda({ id, t }) {
  const [antes, palavra, depois] = exemploDaLegenda(t);
  // A frase pequena é sempre branca; a cor escolhida fica na palavra forte.
  if (id === 'forte') return <span className="block leading-none">
    <span className="block text-[0.85em] text-white">{antes} {palavra}</span><span className="block text-[1.8em] leading-[0.95]">{depois}</span></span>;
  if (id !== 'destaque') return `${antes} ${palavra} ${depois}`;
  return <>{antes} <span className="inline-block text-[1.22em] leading-none">{palavra}</span> {depois}</>;
}

/** Chave de ligar e desligar, com o nome ao lado. */
function Chave({ ligada, disabled, onMudar, className = '', children }) {
  return <button type="button" role="switch" aria-checked={ligada} disabled={disabled} onClick={() => onMudar(!ligada)}
    className={`${className} flex items-center gap-2 text-left text-xs font-semibold text-slate-300 disabled:opacity-60`}>
    <span aria-hidden="true" className={`relative inline-block h-5 w-9 shrink-0 rounded-full border transition ${ligada ? 'border-cyan-400 bg-cyan-500/40' : 'border-slate-600 bg-slate-800'}`}>
      <span className={`absolute top-0.5 h-3.5 w-3.5 rounded-full bg-white transition-all ${ligada ? 'left-[18px]' : 'left-0.5'}`} />
    </span>
    {children}
  </button>;
}

export function BrandTab() {
  const { ask } = useDialog();
  const { t } = useI18n();
  const [config, setConfig] = useState(null);
  const [message, setMessage] = useState('');
  const [busy, setBusy] = useState(false);
  const [revision, setRevision] = useState(0);
  const [aspect, setAspect] = useState(1);
  const pequena = useTelaPequena();
  const simulacaoRef = useRef(null);
  const [arrastando, setArrastando] = useState(false);
  const [arrastandoLegenda, setArrastandoLegenda] = useState(false);
  const [arrastandoTitulo, setArrastandoTitulo] = useState(false);
  const [aba, setAba] = useState(() => {
    try { const salva = localStorage.getItem(CHAVE_ABA); return ABAS.includes(salva) ? salva : ABAS[0]; } catch { return ABAS[0]; }
  });
  const noCanal = aba === 'canal';
  const escolherAba = id => {
    setAba(id);
    try { localStorage.setItem(CHAVE_ABA, id); } catch { /* sem armazenamento: só não lembra */ }
  };
  const [zona, setZona] = useState(() => {
    try { const salva = localStorage.getItem(CHAVE_ZONA); return ZONAS_PLATAFORMAS[salva] ? salva : ''; } catch { return ''; }
  });
  const escolherZona = id => {
    setZona(id);
    try { if (id) localStorage.setItem(CHAVE_ZONA, id); else localStorage.removeItem(CHAVE_ZONA); } catch { /* sem armazenamento: só não lembra */ }
  };
  useEffect(() => {
    let active = true;
    apiFetch('/marca').then(r => r.json()).then(data => { if (active) guardar(data); })
      .catch(e => { if (active) setMessage(e.message); });
    return () => { active = false; };
  }, []);
  // O que está salvo; o que a tela tem de diferente é ajuste da pessoa, ainda sem salvar.
  const salva = useRef(null);
  const imagem = useRef(null);
  const [versaoDoPerfil, setVersaoDoPerfil] = useState(0);
  function guardar(data) { salva.current = data; setConfig(data); }
  // Salva na outra tela (PC ou celular): entra aqui, sem tirar o que está sendo ajustado nesta.
  useCompartilhado('marca_salva', undefined, ({ imagem: versao, perfil, ...nova }) => {
    const antes = salva.current;
    salva.current = nova;
    setConfig(atual => atual && antes
      ? Object.fromEntries(Object.entries(nova).map(([chave, valor]) => [chave, atual[chave] === antes[chave] ? valor : atual[chave]])) : nova);
    if (imagem.current !== versao) setRevision(versao);
    imagem.current = versao;
    setVersaoDoPerfil(perfil ?? 0);
  });
  async function action(callback, success) {
    setBusy(true); setMessage('');
    try { guardar(await (await callback()).json()); setRevision(Date.now()); setMessage(success); }
    catch (e) { setMessage(e.message); }
    finally { setBusy(false); }
  }
  // Só o que não é da logo (a legenda, o título e a foto de perfil) entra na tela: os ajustes da marca ainda não confirmados ficam.
  function semMexerNaMarca(salvo) {
    salva.current = salvo;
    setConfig(prev => ({ ...prev, ...Object.fromEntries(Object.entries(salvo).filter(([chave]) => /_(legenda|titulo|perfil)$/.test(chave))) }));
  }
  async function trocarPerfil(opcoes, sucesso) {
    setBusy(true); setMessage('');
    try {
      semMexerNaMarca(await (await apiFetch('/marca/perfil', opcoes)).json());
      setVersaoDoPerfil(Date.now());
      setMessage(sucesso);
    } catch (e) { setMessage(e.message); }
    finally { setBusy(false); }
  }
  // Salva só a legenda, o título ou a foto de perfil, preservando ajustes da marca ainda não confirmados na tela.
  // ``quieto``: sem travar os controles, para salvar enquanto a pessoa escreve.
  async function salvarLegenda(ajustes, quieto = false) {
    if (!quieto) setBusy(true);
    setMessage('');
    try {
      const atual = await (await apiFetch('/marca')).json();
      const salvo = await (await apiFetch('/marca', { method: 'PUT', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ ...atual, ...ajustes }) })).json();
      semMexerNaMarca(salvo);
    } catch (e) { setMessage(e.message); }
    finally { if (!quieto) setBusy(false); }
  }
  const width = config ? config.largura_pct : 35;
  const height = Math.min(100, width * 9 / 16 / aspect);
  const effectiveWidth = Math.min(width, height * 16 / 9 * aspect);
  const left = config ? (100 - effectiveWidth) * config.x_pct / 100 : 0;
  const top = !config ? 0 : config.posicao === 'topo' ? TOPO_PCT
    : config.posicao === 'divisao' ? Math.max(0, Math.min(100 - height, 31.640625 - height / 2)) : (100 - height) * config.y_pct / 100;
  const fonteAtual = FONTES.find(f => f.id === config?.fonte_legenda) || FONTES[0];
  // "igual" (o padrão): o título usa a fonte da legenda.
  const fonteTitulo = FONTES.find(f => f.id === config?.fonte_titulo) || fonteAtual;
  const estiloTitulo = ESTILOS_TITULO.includes(config?.estilo_titulo) ? config.estilo_titulo : 'simples';
  const corAtual = CORES[config?.cor_legenda] || CORES.amarelo;
  const estiloExemplo = fonte => ({ fontFamily: `'${fonte.familia}', sans-serif`, fontWeight: fonte.peso,
    color: corAtual, WebkitTextStroke: '0.65px #000', paintOrder: 'stroke fill', textShadow: '1px 2px 0 #000' });
  // Arrastar a marca na simulação: o horizontal vale em todas as posições (como o controle X);
  // o vertical, só no Manual (Topo e Divisão têm a altura definida por regra).
  const arrastarMarca = (evento) => {
    const caixa = simulacaoRef.current?.getBoundingClientRect();
    if (!caixa || busy || evento.isPrimary === false) return;
    evento.preventDefault();
    evento.currentTarget.setPointerCapture(evento.pointerId);
    setArrastando(true);
    const inicio = { x: evento.clientX, y: evento.clientY, left, top };
    const livreX = 100 - effectiveWidth, livreY = 100 - height;
    acompanharPonteiro(evento, (e) => {
      const novoLeft = inicio.left + (e.clientX - inicio.x) / caixa.width * 100;
      const novoTop = inicio.top + (e.clientY - inicio.y) / caixa.height * 100;
      setConfig(atual => ({
        ...atual,
        x_pct: livreX > 0 ? Math.round(Math.max(0, Math.min(100, novoLeft / livreX * 100))) : atual.x_pct,
        y_pct: atual.posicao === 'manual' && livreY > 0 ? Math.round(Math.max(0, Math.min(100, novoTop / livreY * 100))) : atual.y_pct,
      }));
    }, () => setArrastando(false));
  };
  // Arrastar a legenda ou o título: só na vertical (os dois são sempre centralizados). Salva ao soltar.
  const arrastarAltura = (evento, centro, ajustes, setArrastandoTexto) => {
    const caixa = simulacaoRef.current?.getBoundingClientRect();
    if (!caixa?.height || busy || evento.isPrimary === false) return;
    evento.preventDefault();
    evento.currentTarget.setPointerCapture?.(evento.pointerId);
    setArrastandoTexto(true);
    const inicio = { y: evento.clientY, centro };
    let altura = inicio.centro;
    acompanharPonteiro(evento, (e) => {
      altura = limitarAltura(inicio.centro + (e.clientY - inicio.y) / caixa.height * 100);
      setConfig(atual => ({ ...atual, ...ajustes(altura) }));
    }, () => {
      setArrastandoTexto(false);
      salvarLegenda(ajustes(altura));
    });
  };
  // A legenda arrastada vira "Personalizada".
  const legendaNaAltura = altura => ({ posicao_legenda: 'manual', altura_legenda: altura });
  const tituloNaAltura = altura => ({ altura_titulo: altura });
  const arrastarLegenda = evento => arrastarAltura(evento, centroLegenda, legendaNaAltura, setArrastandoLegenda);
  const arrastarTitulo = evento => arrastarAltura(evento, config.altura_titulo ?? 22, tituloNaAltura, setArrastandoTitulo);
  const tituloPeloTeclado = (evento) => {
    const passo = { ArrowUp: -1, ArrowDown: 1 }[evento.key];
    if (!passo || busy) return;
    evento.preventDefault();
    setConfig(atual => ({ ...atual, altura_titulo: limitarAltura((atual.altura_titulo ?? 22) + passo * (evento.shiftKey ? 5 : 1)) }));
  };
  const salvarTituloDoTeclado = (evento) => {
    if (evento.key === 'ArrowUp' || evento.key === 'ArrowDown') salvarLegenda({ altura_titulo: config.altura_titulo });
  };
  // Pelo teclado: setas mudam 1% (com Shift, 5%) e salvam ao soltar a tecla.
  const alturaPeloTeclado = (evento) => {
    const passo = { ArrowUp: -1, ArrowDown: 1 }[evento.key];
    if (!passo || busy) return;
    evento.preventDefault();
    const altura = limitarAltura(centroLegenda + passo * (evento.shiftKey ? 5 : 1));
    setConfig(atual => ({ ...atual, posicao_legenda: 'manual', altura_legenda: altura }));
  };
  const salvarAlturaDoTeclado = (evento) => {
    if (evento.key === 'ArrowUp' || evento.key === 'ArrowDown') {
      salvarLegenda({ posicao_legenda: 'manual', altura_legenda: config.altura_legenda });
    }
  };
  const mostrarLegenda = config?.mostrar_legenda !== false;
  const estiloLegenda = config?.estilo_legenda || 'destaque';
  // Fala na cena: a simulação tem alguém na webcam, com uma palavra atrás da cabeça e o bloco da frente na divisão.
  const naCena = estiloLegenda === 'cena';
  const [antes, palavra, depois] = exemploDaLegenda(t);
  const daFala = useFalaDeExemplo(config, [antes, palavra, depois]);
  const pequenas = `${antes} ${palavra}`;
  const marcaNaDivisao = config?.posicao === 'divisao' && config.ativo && config.tem_imagem;
  const centroLegenda = naCena ? centroDaFala(config, daFala.bloco, marcaNaDivisao ? top + height : null) : centroDaLegenda(config);
  const mostrarTitulo = config?.mostrar_titulo === true;
  const tamanhoTitulo = config?.tamanho_titulo || 100;
  const zonaAtual = ZONAS_PLATAFORMAS[zona];
  const tamanhoLegenda = config?.tamanho_legenda || 100;
  const margemLegenda = margemLateralPct(tamanhoLegenda);
  const conflito = zonaAtual && mostrarLegenda
    ? conflitoDaLegenda(zonaAtual, centroLegenda, { tamanho: tamanhoLegenda, margem: margemLegenda, forte: estiloLegenda === 'forte',
      ...(naCena && { meia: daFala.bloco.total / 38.4 }) }) : null;
  const conflitoTitulo = zonaAtual && mostrarTitulo
    ? conflitoDaLegenda(zonaAtual, config.altura_titulo ?? 22, { tamanho: tamanhoTitulo, margem: margemLateralPct(100) }) : null;
  const posicaoExemplo = posicaoLegendaCss(config);
  // O cartão de cada estilo e o de cada fonte: o nome em cima e o exemplo embaixo.
  const cartao = marcado => `min-w-0 cursor-pointer rounded-lg border p-2 max-md:p-1.5 flex flex-col gap-1.5 focus-within:outline focus-within:outline-cyan-300 ${marcado ? 'border-cyan-400 bg-cyan-950/30' : 'border-contorno-roxo/60 bg-realce hover:border-purple-500'}`;
  const nomeDoCartao = 'flex min-w-0 items-center gap-1.5 text-xs font-semibold max-md:justify-center max-md:text-center max-md:text-[11px] max-md:leading-tight';
  const exemploDoCartao = 'sempre-escuro flex flex-1 items-center justify-center overflow-hidden rounded-md bg-slate-800 px-1 py-1 text-center leading-[1.2]';
  // Como arrastar o que esta subaba ajusta.
  const dicas = noCanal
    ? [mostrarTitulo && (pequena ? 'arrastarTituloComODedo' : 'arrastarTitulo'),
      config?.tem_imagem && (pequena ? 'arrastarMarcaComODedo' : config.posicao === 'manual' ? 'arrastarManual' : 'arrastarHorizontal')].filter(Boolean)
    : mostrarLegenda ? [pequena ? 'arrastarLegendaComODedo' : 'arrastarLegenda'] : [];
  // No celular a simulação fica à vista enquanto os controles rolam, com o aviso ao lado dela.
  const aviso = <p role="status" className="text-sm text-cyan-300 max-md:text-xs max-md:font-semibold">{message}</p>;
  // Sem card externo: os cards de dentro ficam direto na página, com o título padrão.
  const mudarNaTela = ajustes => setConfig(prev => ({ ...prev, ...ajustes }));
  return <section>
    <TituloCompacto titulo={t('marca.titulo')} subtitulo={t('marca.descricao')} secao="marca" />
    {!pequena && aviso}
    {config && <>
    <div className="mx-auto mt-2 max-w-md max-md:max-w-none"><AbasEmUso grupo="marca" rotulo={t('marca.abas.titulo')} aba={aba} onAba={escolherAba}
      abas={ABAS.map(id => ({ id, nome: t(`marca.abas.${id}`) }))} /></div>
    {/* Largura máxima: numa tela larga, os cartões e os exemplos das fontes não esticam.
        A simulação tem o mesmo tamanho nas duas abas e fica à vista enquanto os cartões rolam. */}
    <div id={`painel-marca-${aba}`} role="tabpanel" aria-labelledby={`aba-marca-${aba}`} className={`${LARGURA[aba]} mt-4 grid items-start gap-4 max-md:flex max-md:flex-col md:grid-cols-[minmax(0,1fr)_18rem] ${noCanal ? 'md:gap-6' : ''}`}>
      {/* Primeiro quem é o canal, depois o que vai no vídeo. As colunas seguem o espaço que sobra, com o menu aberto ou recolhido. */}
      {noCanal ? <div className="@container min-w-0 max-md:contents">
        <div className="grid items-start gap-6 max-md:contents @min-[40rem]:grid-cols-2 @min-[78rem]:grid-cols-[1fr_1.15fr_.85fr_1.1fr]">
          <fieldset disabled={busy} className={`${CARTAO} gap-5`}>
            <legend className={NOME_DO_CARTAO}>{t('marca.logo')}</legend>
            <label>{t('marca.imagem')}
              <input aria-label={t('marca.selecionarImagem')} type="file" accept="image/png" className="block w-full mt-3 text-sm text-slate-300 file:mr-3 file:rounded-lg file:border file:border-cyan-400/50 file:bg-purple-700 file:px-4 file:py-3 file:font-bold file:text-white hover:file:bg-purple-600 cursor-pointer" onChange={event => {
                const file = event.target.files[0];
                if (!file) return;
                if (file.size > 5 * 1024 * 1024) { setMessage(t('marca.limite')); return; }
                action(() => apiFetch('/marca/imagem', { method: 'PUT', headers: { 'Content-Type': 'image/png' }, body: file }), t('marca.imagemEnviada'));
                event.target.value = '';
              }} />
            </label>
            <label><input type="checkbox" checked={config.ativo} disabled={!config.tem_imagem} onChange={e => setConfig({ ...config, ativo: e.target.checked })} /> {t('marca.aplicar')}</label>
            <div role="radiogroup" aria-label={t('marca.posicao')} className="flex flex-col gap-2">
              <span>{t('marca.posicao')}</span>
              <div className="grid grid-cols-3 gap-1 rounded-xl border border-purple-800/60 bg-trilho/80 p-1">
                {POSICOES.map(opcao => (
                  <button key={opcao} type="button" role="radio" aria-checked={config.posicao === opcao}
                    onClick={() => setConfig({ ...config, posicao: opcao })}
                    className={`rounded-lg px-2 py-1.5 max-md:py-2.5 text-xs font-bold whitespace-nowrap transition ${config.posicao === opcao
                      ? 'bg-gradient-to-r from-[#9333ea]/40 to-[#00ffff]/25 text-forte shadow'
                      : 'text-slate-400 hover:bg-card hover:text-slate-200'}`}>
                    {t(`marca.${opcao}`)}
                  </button>
                ))}
              </div>
              <span className="text-xs text-slate-400">{t(`marca.dicas.${config.posicao}`)}</span>
            </div>
            {[['largura_pct', 5, 80], ['x_pct', 0, 100], ['y_pct', 0, 100]].map(([key, min, max]) =>
              <BrandRange key={key} label={t(`marca.controles.${key}`)} min={min} max={max} value={config[key]}
                disabled={key === 'y_pct' && config.posicao === 'topo'}
                onChange={value => setConfig(prev => ({ ...prev, [key]: value }))} />)}
            <button className="bg-gradient-to-r from-purple-600 to-cyan-600 rounded-xl p-3 font-bold hover:brightness-110" onClick={() => action(() => apiFetch('/marca', { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(config) }), config.ativo ? t('marca.salvaAtiva') : t('marca.salvaInativa'))}>{t('marca.salvar')}</button>
            <button disabled={!config.tem_imagem} onClick={async () => { if (await ask(t('marca.removerPergunta'), t('marca.titulo'))) action(() => apiFetch('/marca', { method: 'DELETE' }), t('marca.removida')); }}>{t('marca.remover')}</button>
          </fieldset>
          <fieldset disabled={busy} className={CARTAO}>
            <legend id="perfil-do-canal" className={NOME_DO_CARTAO}>{t('marca.perfil.secao')}</legend>
            <NomesDoCanal config={config} ocupado={busy} mudar={mudarNaTela} salvar={salvarLegenda} />
          </fieldset>
          <fieldset disabled={busy} className={CARTAO}>
            <legend className={NOME_DO_CARTAO}>{t('marca.perfil.titulo')}</legend>
            <FotoDePerfil config={config} versao={versaoDoPerfil} ocupado={busy} avisar={setMessage} mudar={mudarNaTela} salvar={salvarLegenda}
              enviar={foto => trocarPerfil({ method: 'PUT', headers: { 'Content-Type': foto.type || 'application/octet-stream' }, body: foto }, t('marca.perfil.enviada'))}
              remover={async () => { if (await ask(t('marca.perfil.removerPergunta'), t('marca.perfil.titulo'))) trocarPerfil({ method: 'DELETE' }, t('marca.perfil.removida')); }} />
          </fieldset>
          {/* Título no vídeo: liga, cor e tamanho. O texto é de cada corte (Revisão). */}
          <fieldset disabled={busy} className={`${CARTAO} gap-3`}>
            <legend className={NOME_DO_CARTAO}>{t('marca.tituloVideo')}</legend>
            <Chave ligada={mostrarTitulo} disabled={busy} onMudar={mostrar_titulo => salvarLegenda({ mostrar_titulo })} className="self-start">{t('marca.mostrarTitulo')}</Chave>
            <p className="text-xs text-slate-400">{t('marca.tituloTexto')}</p>
            {mostrarTitulo && <div className="flex flex-col gap-3">
              {/* Estilo do título: cada opção mostra o título já no estilo, com a fonte e a cor escolhidas. */}
              <div role="radiogroup" aria-label={t('marca.estiloTituloVideo')} className="grid grid-cols-3 gap-1.5 py-1">
                <span className="col-span-3 text-xs text-slate-400">{t('marca.estiloTituloVideo')}</span>
                {ESTILOS_TITULO.map(id => {
                  const marcado = estiloTitulo === id;
                  return <button key={id} type="button" role="radio" aria-checked={marcado} disabled={busy}
                    aria-label={t(`marca.estilosTitulo.${id}`)} title={t(`marca.estilosTitulo.${id}`)}
                    onClick={() => salvarLegenda({ estilo_titulo: id })}
                    className={`min-w-0 flex flex-col items-stretch gap-1 rounded-lg border p-1 transition focus-visible:outline focus-visible:outline-cyan-300 ${marcado
                      ? 'border-cyan-400 bg-cyan-950/30' : 'border-contorno-roxo/60 bg-realce hover:border-purple-500'}`}>
                    <span aria-hidden="true" className="sempre-escuro flex h-9 items-center justify-center overflow-hidden rounded-md bg-slate-800 text-center leading-none"
                      style={{ fontSize: `${(11 / fonteTitulo.ajuste).toFixed(2)}px` }}>
                      <ConteudoTitulo aparencia={{ ...config, estilo_titulo: id }} texto={t('marca.miniaturaTitulo')} fonte={fonteTitulo} />
                    </span>
                    <span className={`truncate text-[10px] font-semibold ${marcado ? 'text-cyan-200' : 'text-slate-400'}`}>{t(`marca.estilosTitulo.${id}`)}</span>
                  </button>;
                })}
              </div>
              <Chave ligada={config.maiusculas_titulo === true} disabled={busy} onMudar={maiusculas_titulo => salvarLegenda({ maiusculas_titulo })} className="self-start">{t('marca.maiusculasTitulo')}</Chave>
              {estiloTitulo === 'tarja' && <p className="text-xs text-slate-400">{t('marca.dicaTarja')}</p>}
              <div role="radiogroup" aria-label={t('marca.corTitulo')} className="flex items-center flex-wrap gap-2 py-1">
                <span className="w-full text-xs text-slate-400">{t(`marca.corTituloPor.${estiloTitulo}`)}</span>
                {Object.entries(CORES).map(([id, cor]) => <button key={id} type="button" role="radio" disabled={busy}
                  aria-label={t(`marca.coresLegenda.${id}`)} title={t(`marca.coresLegenda.${id}`)}
                  aria-checked={(config.cor_titulo || 'branco') === id}
                  onClick={() => salvarLegenda({ cor_titulo: id })}
                  className={`w-5 h-5 max-md:w-8 max-md:h-8 rounded-full border-2 transition hover:scale-110 focus-visible:outline focus-visible:outline-cyan-300 ${(config.cor_titulo || 'branco') === id ? 'border-white ring-2 ring-cyan-400 ring-offset-2 ring-offset-realce' : 'border-slate-900'}`}
                  style={{ backgroundColor: cor }} />)}
              </div>
              <div role="radiogroup" aria-label={t('marca.fonteTitulo')} className="flex flex-wrap gap-1.5 py-1">
                <span className="w-full text-xs text-slate-400">{t('marca.fonteTitulo')}</span>
                {[{ id: 'igual', nome: t('marca.fonteIgual') }, ...FONTES].map(fonte => {
                  const marcada = (config.fonte_titulo || 'igual') === fonte.id;
                  return <button key={fonte.id} type="button" role="radio" aria-checked={marcada} disabled={busy}
                    onClick={() => salvarLegenda({ fonte_titulo: fonte.id })}
                    style={fonte.familia ? { fontFamily: `'${fonte.familia}', sans-serif`, fontWeight: fonte.peso } : undefined}
                    className={`h-6 max-md:h-9 rounded-full border px-2.5 text-xs transition focus-visible:outline focus-visible:outline-cyan-300 ${marcada
                      ? 'border-cyan-400/70 bg-cyan-950/30 text-cyan-200' : 'border-contorno-roxo/60 bg-realce text-slate-300 hover:border-purple-500'}`}>
                    {fonte.nome}
                  </button>;
                })}
              </div>
              <BrandRange label={t('marca.tamanhoTitulo')} min={50} max={130} step={5} value={tamanhoTitulo}
                onChange={value => setConfig(prev => ({ ...prev, tamanho_titulo: value }))}
                onCommit={value => salvarLegenda({ tamanho_titulo: value })} />
            </div>}
          </fieldset>
        </div>
      </div>
      : <fieldset disabled={busy || !mostrarLegenda} className={`${CARTAO} self-stretch`}>
        {/* A chave fica na legenda do fieldset: assim continua clicável com os controles desligados. */}
        <legend className={`${NOME_DO_CARTAO} flex flex-wrap items-center gap-x-4 gap-y-1`}>
          {t('marca.estiloTitulo')}
          <Chave ligada={mostrarLegenda} disabled={busy} onMudar={mostrar_legenda => salvarLegenda({ mostrar_legenda })}>{t('marca.mostrarLegenda')}</Chave>
        </legend>
        {!mostrarLegenda && <p role="status" className="text-xs text-amber-300 mb-3 font-semibold">{t('marca.semLegendaAviso')}</p>}
        <div className={`flex flex-col flex-1 ${mostrarLegenda ? '' : 'opacity-40'}`}>
        <p className="text-xs text-slate-400 mb-3">{t('marca.estiloTexto')}</p>
        <div role="radiogroup" aria-label={t('marca.posicaoLegenda')} className="grid grid-cols-[repeat(auto-fit,minmax(6.5rem,1fr))] gap-1 rounded-xl border border-purple-800/60 bg-trilho/80 p-1 mb-4">
          {POSICOES_LEGENDA.map(id => <button key={id} type="button" role="radio"
            aria-checked={(config.posicao_legenda || 'automatica') === id}
            onClick={() => salvarLegenda({ posicao_legenda: id })}
            className={`rounded-lg px-2 py-2 text-xs font-bold transition ${(config.posicao_legenda || 'automatica') === id
              ? 'bg-gradient-to-r from-[#9333ea]/40 to-[#00ffff]/25 text-forte shadow'
              : 'text-slate-400 hover:bg-card hover:text-slate-200'}`}>
            {t(`marca.posicoesLegenda.${id}`)}
          </button>)}
        </div>
        <div className="flex items-center justify-between flex-wrap gap-x-5 gap-y-3 mb-4">
        <div role="radiogroup" aria-label={t('marca.corLegenda')} className="flex items-center flex-wrap gap-2.5 py-1">
          <span className="text-xs text-slate-400 mr-1">{t('marca.corLegenda')}</span>
          {Object.entries(CORES).map(([id, cor]) => <button key={id} type="button" role="radio"
            aria-label={t(`marca.coresLegenda.${id}`)} title={t(`marca.coresLegenda.${id}`)}
            aria-checked={(config.cor_legenda || 'amarelo') === id}
            onClick={() => salvarLegenda({ cor_legenda: id })}
            className={`w-6 h-6 max-md:w-8 max-md:h-8 rounded-full border-2 transition hover:scale-110 focus-visible:outline focus-visible:outline-cyan-300 ${(config.cor_legenda || 'amarelo') === id ? 'border-white ring-2 ring-cyan-400 ring-offset-2 ring-offset-realce' : 'border-slate-900'}`}
            style={{ backgroundColor: cor }} />)}
          {/* Só a palavra forte brilha: nos outros estilos a chave não aparece. */}
          {estiloLegenda === 'forte' && <Chave ligada={config.brilho_legenda === true} onMudar={brilho_legenda => salvarLegenda({ brilho_legenda })} className="ml-2 max-md:ml-0">{t('marca.brilhoLegenda')}</Chave>}
          {/* Na Fala na cena, a imagem se aproxima da pessoa em algumas palavras fortes. */}
          {estiloLegenda === 'cena' && <Chave ligada={config.zoom_legenda !== false} onMudar={zoom_legenda => salvarLegenda({ zoom_legenda })} className="ml-2 max-md:ml-0">{t('marca.zoomLegenda')}</Chave>}
        </div>
        <div className="min-w-0 max-w-[202px] flex-[1_1_170px] ml-auto max-md:ml-0 max-md:max-w-none max-md:flex-[1_1_100%]">
          <BrandRange label={t('marca.tamanhoLegenda')} min={50} max={130} step={5} value={config.tamanho_legenda || 100}
            onChange={value => setConfig(prev => ({ ...prev, tamanho_legenda: value }))}
            onCommit={value => salvarLegenda({ tamanho_legenda: value })} />
        </div>
        </div>
        {/* Primeiro o estilo, depois a fonte: os exemplos das fontes já aparecem no estilo escolhido. */}
        <div role="radiogroup" aria-label={t('marca.estiloLegenda')}>
          <p className="mb-1.5 text-xs font-semibold text-cyan-200">{t('marca.estiloLegenda')}</p>
          <div className="grid grid-cols-2 gap-2 lg:grid-cols-4">
            {ESTILOS_LEGENDA.map(id => <label key={id} className={cartao(estiloLegenda === id)}>
              <span className={nomeDoCartao}>
                <input type="radio" name="estilo_legenda" value={id} className="shrink-0 max-md:sr-only" aria-label={t(`marca.estilos.${id}.nome`)} checked={estiloLegenda === id} onChange={() => salvarLegenda({ estilo_legenda: id })} />
                {t(`marca.estilos.${id}.nome`)}
              </span>
              <span aria-hidden="true" className={`${exemploDoCartao} min-h-20`} style={{ ...estiloExemplo(fonteAtual), fontSize: pequena ? '19px' : '15px' }}><span>
                {id === 'cena' ? <MiniaturaDaFala aparencia={config} pequenas={pequenas} grande={depois} /> : <ExemploLegenda id={id} t={t} />}</span></span>
            </label>)}
          </div>
          <p className="mt-1.5 text-[11px] text-slate-400 leading-snug"><span className="font-semibold">{t(`marca.estilos.${estiloLegenda}.nome`)}:</span> {t(`marca.estilos.${estiloLegenda}.descricao`)}</p>
        </div>
        <div role="radiogroup" aria-label={t('marca.fonteLegenda')} className="mt-4">
          <p className="mb-1.5 text-xs font-semibold text-cyan-200">{t(naCena ? 'marca.fonteDasGrandes' : 'marca.fonteLegenda')}
            {naCena && <span className="font-normal text-slate-400"> · {t('marca.pequenasDePincel')}</span>}</p>
          <div className="grid grid-cols-3 gap-2 md:grid-cols-[repeat(auto-fill,minmax(12.5rem,1fr))]">
            {FONTES.map(fonte => <label key={fonte.id} className={cartao(fonteAtual.id === fonte.id)}>
              <span className={nomeDoCartao}>
                <input type="radio" name="fonte_legenda" value={fonte.id} className="shrink-0 max-md:sr-only" aria-label={fonte.nome} checked={fonteAtual.id === fonte.id} onChange={() => salvarLegenda({ fonte_legenda: fonte.id })} />
                <span style={{ fontFamily: `'${fonte.familia}', sans-serif`, fontWeight: fonte.peso }} className="flex h-6 min-w-0 items-center text-base leading-none max-md:h-8 max-md:text-[13px] max-md:leading-[1.2]">{fonte.nome}</span>
              </span>
              <span aria-hidden="true" className={`${exemploDoCartao} min-h-[72px]`} style={{ ...estiloExemplo(fonte), fontSize: pequena ? '11.5px' : '16px' }}><span>
                {naCena ? <ExemploDaFala fonte={fonte} cor={corAtual} pequenas={pequenas} grande={depois} /> : <ExemploLegenda id={estiloLegenda} t={t} />}</span></span>
            </label>)}
          </div>
        </div>
        <p className="text-xs text-slate-400 leading-relaxed text-center mt-auto pt-4">{t(`marca.dicasLegenda.${config.posicao_legenda || 'automatica'}`)}</p>
        </div>
      </fieldset>}
      <div className="max-md:sticky max-md:-top-4 max-md:z-20 max-md:order-first max-md:-mx-3 max-md:grid max-md:w-[calc(100%+1.5rem)] max-md:grid-cols-[auto_minmax(0,1fr)] max-md:grid-rows-[auto_1fr] max-md:gap-x-3 max-md:border-b max-md:border-purple-800/60 max-md:bg-fundo max-md:px-3 max-md:py-2 md:sticky md:top-0 md:text-center">
      <div role="radiogroup" aria-label={t('marca.zonas.titulo')} className="max-w-72 mx-auto mb-2 max-md:col-start-2 max-md:mx-0 max-md:w-full">
        <div className="flex max-md:grid max-md:grid-cols-2 gap-0.5 max-md:gap-1 rounded-xl border border-purple-800/60 bg-trilho/80 p-1">
          {['', ...Object.keys(ZONAS_PLATAFORMAS)].map(id => <button key={id || 'nenhuma'} type="button" role="radio"
            aria-checked={zona === id} onClick={() => escolherZona(id)}
            className={`flex-auto whitespace-nowrap rounded-lg px-1 py-1 max-md:py-2.5 text-[10px] max-md:text-xs font-bold leading-tight transition ${zona === id
              ? 'bg-gradient-to-r from-[#9333ea]/40 to-[#00ffff]/25 text-forte shadow'
              : 'text-slate-400 hover:bg-card hover:text-slate-200'}`}>
            {id ? ZONAS_PLATAFORMAS[id].rotulo : t('marca.zonas.nenhuma')}
          </button>)}
        </div>
      </div>
      <div ref={simulacaoRef} style={{ containerType: 'inline-size' }} className="sempre-escuro relative w-full max-w-72 mx-auto max-md:col-start-1 max-md:row-span-2 max-md:row-start-1 max-md:mx-0 max-md:w-[21.5dvh] aspect-[9/16] bg-slate-900 overflow-hidden rounded-xl border border-purple-500/40">
        {config.posicao === 'divisao' && <div className="absolute top-0 w-full aspect-video bg-slate-700 flex items-center justify-center text-xs">{!(naCena && mostrarLegenda) && t('marca.webcamIlustrativa')}</div>}
        <span className="absolute inset-x-0 bottom-1/3 text-center text-slate-500 text-xs">{t('marca.conteudoCorte')}</span>
        {zonaAtual && <div data-testid="zonas-plataforma" aria-hidden="true" className="absolute inset-0 z-[5] pointer-events-none text-[9px] font-bold text-white/90">
          {[['topo', { top: 0, left: 0, right: 0, height: `${zonaAtual.topo}%` }],
            ['base', { bottom: 0, left: 0, right: 0, height: `${zonaAtual.base}%` }],
            ['coluna', { right: 0, top: `${zonaAtual.coluna.inicio}%`, bottom: `${zonaAtual.base}%`, width: `${zonaAtual.coluna.largura}%` }]]
            .map(([parte, estilo]) => <div key={parte} data-zona={parte} style={estilo}
              className={`absolute flex justify-center overflow-hidden border border-dashed border-rose-300/80 bg-rose-500/25 p-0.5 text-center leading-tight ${{ topo: 'items-start', base: 'items-end', coluna: 'items-center' }[parte]}`}>
              <span className={parte === 'coluna' ? '[writing-mode:vertical-rl]' : ''}>{t(`marca.zonas.${parte}`)}</span>
            </div>)}
        </div>}
        {mostrarLegenda && naCena && <PessoaDeExemplo exemplo={daFala} comPalavra={config.posicao_legenda !== 'topo'} />}
        {mostrarLegenda && <span {...(noCanal ? SO_PARA_VER : { role: 'slider', tabIndex: 0, title: t('marca.arrastarLegenda'), 'aria-label': t('marca.alturaLegenda'),
          'aria-valuemin': 5, 'aria-valuemax': 95, 'aria-valuenow': Math.round(centroLegenda), 'aria-valuetext': `${Math.round(centroLegenda)}%`,
          onPointerDown: arrastarLegenda, onKeyDown: alturaPeloTeclado, onKeyUp: salvarAlturaDoTeclado })}
          className={`absolute z-10 text-center select-none ${noCanal ? 'pointer-events-none' : textoArrastavel(arrastandoLegenda)}`}
          style={{ ...estiloExemplo(fonteAtual), fontFamily: `'${fonteAtual.corte}', sans-serif`, ...CONTORNO_NO_CORTE, ...letraNoCorte(tamanhoLegenda), left: `${margemLegenda}%`, right: `${margemLegenda}%`, ...posicaoExemplo,
            ...(naCena && { left: 0, right: 0, top: `${centroLegenda}%`, bottom: 'auto', transform: 'translateY(-50%)' }) }}>
          {naCena ? <BlocoDeExemplo exemplo={daFala} /> : estiloLegenda === 'forte' ? <LegendaForte frase={{ text: `${pequenas} ${depois}` }} aparencia={config} />
            : <ExemploLegenda id={estiloLegenda} t={t} />}
        </span>}
        {mostrarTitulo && <span {...(!noCanal ? SO_PARA_VER : { role: 'slider', tabIndex: 0, title: t('marca.arrastarTitulo'), 'aria-label': t('marca.alturaTitulo'),
          'aria-valuemin': 5, 'aria-valuemax': 95, 'aria-valuenow': Math.round(config.altura_titulo ?? 22), 'aria-valuetext': `${Math.round(config.altura_titulo ?? 22)}%`,
          onPointerDown: arrastarTitulo, onKeyDown: tituloPeloTeclado, onKeyUp: salvarTituloDoTeclado })}
          className={`absolute z-10 text-center select-none ${noCanal ? textoArrastavel(arrastandoTitulo) : 'pointer-events-none'}`}
          style={{ fontFamily: `'${fonteTitulo.corte}', sans-serif`, ...letraNoCorte(tamanhoTitulo),
            left: `${margemLateralPct(100)}%`, right: `${margemLateralPct(100)}%`, top: `${config.altura_titulo ?? 22}%`, transform: 'translateY(-50%)' }}>
          <ConteudoTitulo aparencia={config} texto={t('marca.exemploTitulo')} fonte={fonteTitulo} margemTela={margemLateralPct(100)} />
        </span>}
        {config.tem_imagem && <img src={`${API_BASE_URL}/marca/imagem?t=${revision}`} alt={t('marca.altMarca')} onLoad={e => setAspect(e.currentTarget.naturalWidth / e.currentTarget.naturalHeight)} draggable={false}
          {...(noCanal && { onPointerDown: arrastarMarca, title: t('marca.arrastar') })}
          className={`absolute select-none ${!noCanal ? 'pointer-events-none' : `touch-none outline-dashed outline-1 ${arrastando ? 'cursor-grabbing outline-cyan-300' : 'cursor-grab outline-transparent hover:outline-cyan-300/70'}`}`}
          style={{ width: `${effectiveWidth}%`, height: `${height}%`, left: `${left}%`, top: `${top}%`, opacity: config.ativo ? 1 : 0.35 }} />}
      </div>
      <div className="max-md:col-start-2 max-md:min-w-0 max-md:text-left">
      {pequena && aviso}
      {zonaAtual && !noCanal && mostrarLegenda && <p role="status" className={`text-xs max-w-72 mx-auto mt-2 font-semibold ${conflito ? 'text-amber-300' : 'text-emerald-300'}`}>
        {conflito ? t(`marca.zonas.conflito.${conflito}`, { plataforma: zonaAtual.nome }) : t('marca.zonas.livre', { plataforma: zonaAtual.nome })}
      </p>}
      {zonaAtual && noCanal && mostrarTitulo && <p role="status" className={`text-xs max-w-72 mx-auto mt-2 font-semibold ${conflitoTitulo ? 'text-amber-300' : 'text-emerald-300'}`}>
        {t(conflitoTitulo ? 'marca.zonas.conflitoTitulo' : 'marca.zonas.livreTitulo', { plataforma: zonaAtual.nome })}
      </p>}
      {zonaAtual && <p className="text-[11px] text-slate-500 max-w-72 mx-auto mt-1">{t('marca.zonas.aviso')}</p>}
      {dicas.map(dica => <p key={dica} className="mx-auto mt-2 max-w-72 text-xs text-cyan-300 max-md:text-slate-400">{t(`marca.${dica}`)}</p>)}
      {!pequena && noCanal && <p className="mx-auto mt-2 max-w-72 text-xs text-slate-400">{t('marca.simulacao')}</p>}
      {(noCanal ? mostrarLegenda : mostrarTitulo || config.tem_imagem) && <p className="mx-auto mt-2 max-w-72 text-xs text-slate-400">{t(noCanal ? 'marca.legendaSoParaVer' : 'marca.canalSoParaVer')}</p>}
      </div>
      </div>
    </div>
    <aside className={`${LARGURA[aba]} mt-6 rounded-xl border border-cyan-800/50 bg-gradient-to-br from-purple-950/40 to-cyan-950/20 p-5 text-sm text-slate-300 leading-relaxed`}>
      <h3 className="text-lg font-bold text-cyan-200 mb-4">{t(noCanal ? 'marca.identidade' : 'marca.explicacaoLegendasTitulo')}</h3>
      {noCanal ? <div className="grid gap-6 md:grid-cols-2">
        <div className="space-y-3">
          <h4 className="font-semibold text-slate-100">{t('marca.titulo')}</h4>
          <p>{t('marca.identidadeTexto')}</p>
          <ol className="list-decimal pl-5 space-y-2"><li>{t('marca.passo1')}</li><li>{t('marca.passo2')}</li><li>{t('marca.passo3')}</li></ol>
        </div>
        <div className="space-y-3">
          <h4 className="font-semibold text-slate-100">{t('marca.explicacaoPosicoesTitulo')}</h4>
          <p>{t('marca.automatica')}</p>
          <p>{t('marca.podcast')}</p>
          <p className="rounded-lg border border-purple-600/40 bg-purple-950/40 p-3">{t('marca.mudancas')}</p>
        </div>
      </div> : <div className="grid gap-3 md:grid-cols-3 md:gap-6">
        <p>{t('marca.legendasAutomaticas')}</p>
        <p>{t('marca.podcastLegenda')}</p>
        <p>{t('marca.legendasAplicacao')}</p>
      </div>}
    </aside></>}
  </section>;
}
