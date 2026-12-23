import React, { useEffect, useRef, useState } from 'react';
import { apiFetch } from '../../api';
import { useI18n } from '../../i18n/useI18n';
import { TituloCompacto } from '../layout/TituloCompacto';

const CARTAO = 'min-w-0 rounded-xl border border-linha bg-card p-5 text-sm flex flex-col gap-4';
const CONSULTA = 2000;
const NOVA_TENTATIVA = 5000;
const AJUDAS = ['firewall', 'convidados', 'repetidor', 'dados'];

const enviar = (metodo, corpo) => ({ method: metodo, headers: { 'Content-Type': 'application/json' }, body: corpo && JSON.stringify(corpo) });
const ler = async (rota, opcoes) => (await apiFetch(rota, opcoes)).json();

/** Quanto o QR Code da tela ainda vale. */
function Validade({ ate }) {
  const { t } = useI18n();
  const [falta, setFalta] = useState(() => ate - Date.now());
  useEffect(() => {
    const relogio = setInterval(() => setFalta(ate - Date.now()), 1000);
    return () => clearInterval(relogio);
  }, [ate]);
  const segundos = Math.max(0, Math.ceil(falta / 1000));
  return <p className="text-[13px] text-slate-400">
    {t('celular.validade', { tempo: `${Math.floor(segundos / 60)}:${String(segundos % 60).padStart(2, '0')}` })}
  </p>;
}

/** Página Celular: liga o acesso, mostra o QR Code e os celulares, com quem está usando agora. Só existe no PC. */
export function CelularTab() {
  const { t, idioma } = useI18n();
  const [info, setInfo] = useState(null);
  const [erro, setErro] = useState('');
  const [ocupado, setOcupado] = useState(false);
  const [codigo, setCodigo] = useState(null);
  // Com um celular em uso, o QR Code só volta quando a pessoa pede.
  const [outro, setOutro] = useState(false);
  const [recemChegado, setRecemChegado] = useState(null);
  const emUso = useRef(null);
  // Uma consulta que saiu antes de um clique não pode desfazer na tela o que o clique mudou.
  const mudancas = useRef(0);

  function receber(dados) {
    const agora = dados.aparelhos.filter(aparelho => aparelho.agora);
    const chegou = emUso.current && agora.find(({ id }) => !emUso.current.has(id));
    emUso.current = new Set(agora.map(({ id }) => id));
    if (chegou) { setRecemChegado(chegou.id); setOutro(false); }
    setInfo(dados);
  }

  useEffect(() => {
    let valendo = true, espera;
    const consultar = async () => {
      const antes = mudancas.current;
      try {
        const dados = await ler('/celular');
        if (valendo && antes === mudancas.current) receber(dados);
      } catch (e) { if (valendo) setErro(e.message); }
      finally { if (valendo) espera = setTimeout(consultar, CONSULTA); }
    };
    espera = setTimeout(consultar, 0);
    return () => { valendo = false; clearTimeout(espera); };
  }, [idioma]);

  // Sem ninguém usando (nenhum celular, ou o navegador fechado e a tela bloqueada), o QR Code já fica à mostra.
  // O código vence em 2 minutos; com o QR Code na tela, o próximo já vem sozinho.
  const alguemUsando = Boolean(info?.aparelhos.some(({ agora }) => agora));
  const mostrarCodigo = Boolean(info?.no_ar && (!alguemUsando || outro));
  const endereco = info?.endereco;
  useEffect(() => {
    if (!mostrarCodigo) return undefined;
    let valendo = true, espera;
    const gerar = async () => {
      try {
        const { qr, segundos } = await ler('/celular/codigo', enviar('POST'));
        if (!valendo) return;
        setCodigo({ qr, ate: Date.now() + segundos * 1000 });
        espera = setTimeout(gerar, segundos * 1000);
      } catch (e) {
        if (!valendo) return;
        setErro(e.message);
        espera = setTimeout(gerar, NOVA_TENTATIVA);
      }
    };
    espera = setTimeout(gerar, 0);
    return () => { valendo = false; clearTimeout(espera); setCodigo(null); };
  }, [mostrarCodigo, endereco]);

  async function mudar(rota, opcoes) {
    setOcupado(true); setErro('');
    mudancas.current += 1;
    try { receber(await ler(rota, opcoes)); }
    catch (e) { setErro(e.message); }
    finally { mudancas.current += 1; setOcupado(false); }
  }

  const ligado = info?.ligado === true;
  const aparelhos = info?.aparelhos ?? [];
  const data = instante => new Date(instante * 1000).toLocaleString(idioma, { dateStyle: 'short', timeStyle: 'short' });
  const conexao = ({ ip, tipo }) => `${t(`celular.conexao.${tipo}`)} · ${ip}`;
  const nome = aparelho => aparelho.nome || t('celular.semNome');
  const chegou = aparelhos.find(({ id, agora }) => agora && id === recemChegado);

  return (
    <section className="flex flex-col gap-5">
      <TituloCompacto titulo={t('celular.titulo')} subtitulo={t('celular.subtitulo')} secao="celular" />
      <div className="grid items-start gap-5 lg:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
        <div className={CARTAO}>
          <div className="flex items-center gap-3">
            <h2 id="acesso-celular" className="mr-auto text-base font-bold text-slate-200">{t('celular.acesso')}</h2>
            <span className={`text-[13px] font-semibold ${ligado ? 'text-cyan-300' : 'text-slate-400'}`}>{t(ligado ? 'celular.ligado' : 'celular.desligado')}</span>
            <button type="button" role="switch" aria-checked={ligado} aria-labelledby="acesso-celular" disabled={!info || ocupado}
              onClick={() => { setRecemChegado(null); mudar('/celular', enviar('PUT', { ligado: !ligado })); }}
              className={`relative h-6 w-11 shrink-0 rounded-full border transition-colors focus-visible:outline-2 focus-visible:outline-cyan-400 disabled:opacity-60 ${ligado ? 'border-cyan-400/60 bg-cyan-600' : 'border-linha-forte bg-interruptor'}`}>
              <span className={`absolute left-0.5 top-0.5 h-[18px] w-[18px] rounded-full bg-white shadow transition-transform ${ligado ? 'translate-x-5' : ''}`} />
            </button>
          </div>
          <p role="alert" className="text-amber-400 empty:hidden">{info?.erro || erro}</p>
          {!ligado && <p className="text-slate-300">{t('celular.comoLigar')}</p>}

          {mostrarCodigo && <div className="flex flex-wrap items-center gap-5">
            <div className="flex w-56 shrink-0 flex-col items-center gap-2 text-center">
              {codigo
                ? <img src={codigo.qr} alt={t('celular.qr')} className="h-56 w-56 rounded-lg bg-white" />
                : <div className="h-56 w-56 animate-pulse rounded-lg bg-chip" />}
              {codigo && <Validade key={codigo.ate} ate={codigo.ate} />}
            </div>
            <ol className="flex min-w-60 flex-1 flex-col gap-3 text-slate-300">
              {['rede', 'firewall', 'camera'].map((passo, indice) => (
                <li key={passo} className="flex gap-2.5">
                  <span aria-hidden="true" className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full border border-cyan-400/50 text-xs font-bold text-cyan-300">{indice + 1}</span>
                  <span>{t(`celular.passos.${passo}`)}</span>
                </li>
              ))}
            </ol>
          </div>}

          {ligado && info.enderecos.length > 1 && (
            <label className="flex flex-wrap items-center gap-2 text-slate-300">
              {t('celular.conexaoDoPc')}
              <select value={info.endereco ?? ''} disabled={ocupado} onChange={e => mudar('/celular/endereco', enviar('PUT', { ip: e.target.value }))}
                className="rounded-lg border border-linha-forte bg-campo px-2.5 py-1.5 text-slate-200">
                {info.enderecos.map(item => <option key={item.ip} value={item.ip}>{conexao(item)}</option>)}
              </select>
            </label>
          )}
          <p className="rounded-lg border border-linha p-3 text-[13px] text-slate-400">{t('celular.confianca')}</p>
        </div>

        <div className="flex min-w-0 flex-col gap-5">
          <div className={CARTAO}>
            <h2 className="text-base font-bold text-slate-200">{t('celular.aparelhos')}</h2>
            <p role="status" className="font-semibold text-cyan-300 empty:hidden">{chegou ? t('celular.conectou', { nome: nome(chegou) }) : ''}</p>
            {info && aparelhos.length === 0 && <p className="text-slate-400">{t('celular.nenhum')}</p>}
            {aparelhos.length > 0 && <ul className="flex flex-col divide-y divide-linha">
              {aparelhos.map(aparelho => (
                <li key={aparelho.id} className="flex items-center gap-3 py-2.5 first:pt-0 last:pb-0">
                  <div className="mr-auto min-w-0">
                    <p className="truncate font-semibold text-slate-200">{nome(aparelho)}</p>
                    <p className={`text-[13px] ${aparelho.agora ? 'text-cyan-300' : 'text-slate-400'}`}>
                      {aparelho.agora ? t('celular.usandoAgora') : t('celular.fora', { data: data(aparelho.visto) })}
                    </p>
                  </div>
                  <button type="button" disabled={ocupado} aria-label={t(aparelho.agora ? 'celular.desconectarNome' : 'celular.removerNome', { nome: nome(aparelho) })}
                    onClick={() => { setRecemChegado(null); mudar(`/celular/aparelhos/${aparelho.id}`, enviar('DELETE')); }}
                    className="shrink-0 rounded-lg border border-linha-forte px-3 py-1.5 text-[13px] font-semibold text-slate-300 hover:border-red-400 hover:text-red-300 disabled:opacity-60">
                    {t(aparelho.agora ? 'celular.desconectar' : 'celular.remover')}
                  </button>
                </li>
              ))}
            </ul>}
            {info?.no_ar && aparelhos.length > 0 && !alguemUsando && (
              <p className="text-[13px] text-slate-400">{t('celular.voltar', { link: info.link })}</p>
            )}
            {info?.no_ar && alguemUsando && !outro && (
              <button type="button" onClick={() => { setRecemChegado(null); setOutro(true); }}
                className="self-start rounded-lg border border-cyan-400/50 bg-cyan-950/40 px-3 py-1.5 font-semibold text-cyan-200 hover:bg-cyan-900/50">
                {t('celular.conectarOutro')}
              </button>
            )}
          </div>
          <details className="min-w-0 rounded-xl border border-linha bg-card p-5 text-sm">
            <summary className="cursor-pointer font-bold text-slate-200">{t('celular.ajuda.titulo')}</summary>
            <ul className="mt-3 flex list-disc flex-col gap-2.5 pl-4 text-slate-300">
              {AJUDAS.map(item => <li key={item}>{t(`celular.ajuda.${item}`)}</li>)}
            </ul>
          </details>
          <p className="px-1 text-[13px] text-slate-400">{t('celular.soNoPc')}</p>
        </div>
      </div>
    </section>
  );
}
