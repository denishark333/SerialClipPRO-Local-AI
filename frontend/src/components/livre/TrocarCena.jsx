import { useEffect, useId, useRef, useState } from 'react';
import { useI18n } from '../../i18n/useI18n';
import { formatarTempo } from '../../opcoesPipeline';
import { REDES } from '../../redes';
import { NavIcon } from '../icons/Icons';
import { PRINCIPAL } from './Montagem';

const NENHUMA = 'nenhuma';
/** As formas que mostram o que está escrito na cena. */
const COM_TEXTO = ['fichas', 'numero', 'regua', 'placa', 'relogio', 'calendario', 'itens', 'carimbo', 'divisao', 'grafico', 'faixas', 'pilha', 'logos'];
/** Com tantas opções, elas ficam menores para caberem na janela. */
const MUITAS = opcoes => opcoes.length > 5;
/** Quanto a pessoa para de digitar (ms) antes de a amostra ser refeita. */
const ESPERA = 450;

/** O que a pessoa vê de cada opção: o próprio vídeo dela com a cena daquele jeito. */
function useAmostras(amostra, numero, opcoes, textos, foto) {
  const [amostras, setAmostras] = useState({});
  const texto = JSON.stringify(textos);
  const vez = useRef({});
  const primeira = useRef(true);
  const enderecos = useRef(new Set());
  const pedir = useRef(null);
  useEffect(() => {
    pedir.current = async forma => {
      const minha = vez.current[forma] = (vez.current[forma] ?? 0) + 1;
      let nova = { erro: true };
      try {
        const url = URL.createObjectURL(await amostra(numero, { forma, textos: JSON.parse(texto), ...(forma === 'foto' && { foto }) }));
        enderecos.current.add(url);
        nova = { url };
      } catch { /* sem a amostra, a opção continua valendo: só fica sem imagem */ }
      if (minha === vez.current[forma]) setAmostras(atuais => ({ ...atuais, [forma]: nova }));
    };
  }, [amostra, numero, texto, foto]);
  const lista = opcoes.join();
  useEffect(() => {
    const todas = lista.split(',');
    const quais = primeira.current ? todas.filter(forma => forma !== 'foto') : todas.filter(forma => COM_TEXTO.includes(forma) || forma === 'objetos');
    const espera = setTimeout(() => { primeira.current = false; quais.forEach(forma => pedir.current(forma)); }, primeira.current ? 0 : ESPERA);
    return () => clearTimeout(espera);
  }, [lista, texto]);
  useEffect(() => { if (foto) pedir.current('foto'); }, [foto]);
  useEffect(() => {
    const feitos = enderecos.current;
    return () => feitos.forEach(url => URL.revokeObjectURL(url));
  }, []);
  return amostras;
}

function Opcao({ forma, nome, escolhida, amostra, escolher, desligada = false }) {
  return <button type="button" role="radio" aria-checked={escolhida} disabled={desligada} onClick={escolher}
    className={`flex min-w-0 flex-col gap-1.5 rounded-xl border p-1.5 text-center text-xs font-bold focus-visible:outline-2 focus-visible:outline-cyan-400 ${escolhida
      ? 'border-cyan-300 bg-cyan-950/60 text-cyan-100' : 'border-contorno-roxo/60 bg-painel text-slate-200 hover:border-cyan-400/60'}`}>
    <span className="sempre-escuro relative flex aspect-[9/16] w-full items-center justify-center overflow-hidden rounded-lg bg-black max-md:aspect-auto max-md:h-36">
      {amostra?.url ? <img src={amostra.url} alt="" className="h-full w-full object-contain" />
        : forma === 'foto' ? <NavIcon nome="imagem" metallic={false} className="h-8 w-8 text-cyan-200" />
          : !amostra && <span className="h-6 w-6 animate-spin rounded-full border-2 border-cyan-300/30 border-t-cyan-300" />}</span>
    <span className="[overflow-wrap:anywhere]">{nome}</span></button>;
}

/** O que está escrito na cena, para corrigir um nome ou um número que o app ouviu errado. */
function Escrito({ tipo: daCena, campos, textos, mudar }) {
  const { t } = useI18n();
  const base = useId();
  const numeros = campos.filter(({ tipo }) => tipo === 'numero').length;
  const nomeDo = ({ id, tipo }) => {
    const n = Number(id.replace(/\D/g, '')) + 1;
    if (id.startsWith('link')) return t('livre.cenas.link', { numero: n });
    if (id.startsWith('item')) return t(daCena === 'lista' ? 'livre.cenas.item' : 'livre.cenas.lado', { numero: n });
    if (id === 'nome' || id === 'canal' || id === 'texto') return t({ nome: 'livre.cenas.seuNome', canal: 'livre.cenas.canal', texto: 'livre.cenas.carimbo' }[id]);
    if (REDES[id]) return REDES[id].nome;
    if (id === 'apelido') return t('livre.cenas.apelido');
    if (tipo === 'texto') return t('livre.cenas.nome');
    return numeros > 1 ? t('livre.cenas.numeroN', { numero: n }) : t('livre.cenas.numero');
  };
  return <fieldset className="flex flex-col gap-2 rounded-xl border border-linha bg-painel p-3">
    <legend className="px-1 text-xs font-bold text-purple-100">{t('livre.cenas.escrito')}</legend>
    <div className="grid grid-cols-2 gap-3 max-md:grid-cols-1">{campos.map(campo => <span key={campo.id} className="flex flex-col gap-1 text-xs text-slate-400">
      <label htmlFor={`${base}-${campo.id}`}>{nomeDo(campo)}</label>
      <span className="flex items-center gap-2 text-sm font-bold text-slate-300">{campo.antes}
        <input id={`${base}-${campo.id}`} value={textos[campo.id]} maxLength={campo.maximo ?? 22} inputMode={campo.tipo === 'numero' ? 'decimal' : 'text'} autoComplete="off"
          onChange={evento => mudar(campo.id, evento.target.value)}
          className="w-full min-w-0 rounded-lg border border-linha-forte bg-campo px-3 py-2 text-sm font-normal text-forte focus:border-cyan-400 focus:outline-none" />{campo.depois}</span>
    </span>)}</div>
  </fieldset>;
}

/**
 * Trocar uma cena do vídeo pronto por outra, por uma foto ou por nenhuma, e corrigir o que está escrito nela.
 * ``usar`` recebe a escolha; ``amostra`` e ``enviarFoto`` vêm de useLivre.
 */
export function TrocarCena({ cena, numero, amostra, enviarFoto, usar, fechar }) {
  const { t } = useI18n();
  const id = useId();
  const janela = useRef(null);
  const arquivo = useRef(null);
  const atual = cena.forma === NENHUMA ? cena.volta ?? cena.formas[0] : cena.forma;
  const opcoes = [...cena.formas, NENHUMA];
  const [forma, setForma] = useState(atual);
  const [textos, setTextos] = useState(() => Object.fromEntries(cena.campos.map(campo => [campo.id, campo.texto])));
  const [foto, setFoto] = useState(cena.foto);
  const [ocupado, setOcupado] = useState(false);
  const [erro, setErro] = useState('');
  const amostras = useAmostras(amostra, numero, opcoes, textos, foto);
  useEffect(() => { if (!janela.current.open) janela.current.showModal(); }, []);

  const tentar = async acao => {
    setOcupado(true);
    setErro('');
    try { await acao(); } catch (falha) { setErro(falha.message); } finally { setOcupado(false); }
  };
  const escolher = qual => {
    if (qual === 'foto' && !foto) arquivo.current.click();
    else setForma(qual);
  };
  const receber = evento => {
    const [escolhida] = evento.target.files;
    evento.target.value = '';
    if (escolhida) tentar(async () => { setFoto(await enviarFoto(escolhida)); setForma('foto'); });
  };
  const confirmar = () => tentar(async () => {
    await usar({ forma, textos, ...(forma === 'foto' && { foto }) });
    fechar();
  });

  return <dialog ref={janela} onCancel={evento => { evento.preventDefault(); fechar(); }} aria-labelledby={`${id}-titulo`}
    className="m-auto max-h-[94vh] max-md:max-h-[94dvh] w-[94vw] max-w-2xl overflow-y-auto rounded-2xl border border-cyan-500/70 bg-card p-5 text-forte shadow-2xl shadow-sombra-roxa/60 backdrop:bg-black/80 max-md:mb-0 max-md:w-full max-md:max-w-none max-md:rounded-b-none max-md:p-4">
    <div className="flex flex-col gap-4">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0"><h2 id={`${id}-titulo`} className="text-base font-bold text-forte">{t('livre.cenas.trocarTitulo')}</h2>
          <p className="text-xs text-slate-400 [overflow-wrap:anywhere]">{formatarTempo(Math.floor(cena.inicio))} · “{cena.frase}”</p></div>
        <button type="button" onClick={fechar} aria-label={t('comum.fechar')}
          className="shrink-0 rounded-lg px-2.5 py-1 text-lg leading-none text-slate-400 hover:text-forte focus-visible:outline-2 focus-visible:outline-cyan-400 max-md:min-h-11">×</button></div>
      <div role="radiogroup" aria-label={t('livre.cenas.trocarTitulo')} className={`grid gap-2.5 ${MUITAS(opcoes) ? 'grid-cols-5 max-md:grid-cols-3 max-md:gap-2' : opcoes.length > 3 ? 'grid-cols-4 max-md:grid-cols-2' : 'grid-cols-3 max-md:grid-cols-2'}`}>
        {opcoes.map(qual => <Opcao key={qual} forma={qual} nome={t(`livre.cenas.formas.${qual}`)} escolhida={forma === qual} amostra={amostras[qual]}
          escolher={() => escolher(qual)} desligada={ocupado} />)}</div>
      <input ref={arquivo} type="file" accept="image/jpeg,image/png,image/webp" onChange={receber} aria-label={t('livre.cenas.escolherFoto')} className="hidden" />
      {forma === 'foto' && <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-slate-400">{t('livre.cenas.fotoDica')}
        <button type="button" disabled={ocupado} onClick={() => arquivo.current.click()}
          className="rounded-lg border border-linha-forte px-3 py-1.5 font-bold text-slate-200 hover:border-cyan-400 hover:text-cyan-200 disabled:opacity-40 max-md:min-h-11">{t('livre.cenas.outraFoto')}</button></div>}
      {cena.campos.length > 0 && (COM_TEXTO.includes(forma) || (forma === 'objetos' && cena.tipo === 'links'))
        && <Escrito tipo={cena.tipo} campos={cena.campos} textos={textos} mudar={(campo, valor) => setTextos(atuais => ({ ...atuais, [campo]: valor }))} />}
      {erro && <p role="alert" className="rounded-lg border border-rose-400/50 bg-rose-950/40 px-3 py-2.5 text-xs leading-relaxed text-rose-100">{erro}</p>}
      <button type="button" disabled={ocupado} onClick={confirmar} className={PRINCIPAL}>{t('livre.cenas.usar')}</button>
    </div>
  </dialog>;
}
