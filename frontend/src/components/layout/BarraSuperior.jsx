import React, { useState } from 'react';
import { version } from '../../../../version.json';
import { NavIcon } from '../icons/Icons';
import { useI18n } from '../../i18n/useI18n';
import { NO_CELULAR } from '../../noCelular';
import { AtualizacaoDialog } from './AtualizacaoDialog';
import { FiltroMetalLiquido, MetalLiquido } from './MetalLiquido';
import { Notificacao } from './Notificacao';
import { SeletorIdioma } from './SeletorIdioma';
import { SeletorTema } from './SeletorTema';
import { useNovaVersao } from './useCabecalho';

// Barra superior: identidade, versão e atualização à esquerda; estado da IA, idioma e notificações
// à direita. O estado do app fica num lugar só. No celular ficam o menu, a identidade e o
// estado da IA (só o ponto): o tema vai para o menu; versão, atualização, idioma e avisos são os do PC.
export function BarraSuperior({ estadoOllama = null, abrirHardware, abrirMenu }) {
  const { t } = useI18n();
  const [atualizacaoAberta, setAtualizacaoAberta] = useState(false);
  const novaVersao = useNovaVersao();
  const indisponivel = estadoOllama === 'fechado' || estadoOllama === 'modeloAusente';
  const modeloAusente = ['modeloAusente', 'semChave', 'semConta'].includes(estadoOllama);
  const ativo = ['ativo', 'nuvemAtiva', 'chaveAtiva', 'contaAtiva'].includes(estadoOllama);
  const texto = { ativo: 'motorAtivo', abrindo: 'motorAbrindo', nuvemAtiva: 'motorNuvem', chaveAtiva: 'motorPorChave', semChave: 'motorSemChave',
    contaAtiva: 'motorPorConta', semConta: 'motorSemConta' }[estadoOllama];
  return (
    <header className="flex h-14 shrink-0 items-center gap-3 max-lg:gap-2 border-b border-linha-fraca bg-barra px-4 max-md:px-2">
      <button type="button" data-abrir-menu onClick={abrirMenu} aria-label={t('compacto.abrirMenu')}
        className="flex h-11 w-11 shrink-0 items-center justify-center rounded-lg text-slate-200 hover:bg-card focus-visible:outline-2 focus-visible:outline-cyan-400 md:hidden">
        <NavIcon nome="menu" className="h-6 w-6" />
      </button>
      <div className="h-8 w-8 shrink-0 rounded-full bg-gradient-to-tr from-[#b3ff33] via-[#9333ea] to-[#00ffff] p-[2px]">
        <img src="https://static-cdn.jtvnw.net/jtv_user_pictures/96fca220-b708-41a9-aef9-79acd713e459-profile_image-70x70.png"
          alt="SerialHealer Logo" className="h-full w-full rounded-full bg-black object-cover" />
      </div>
      <span className="bg-gradient-to-r from-marca-lima via-[#9333ea] to-marca-ciano bg-clip-text whitespace-nowrap text-base font-black tracking-wide text-transparent">
        Serial ClipPRO
      </span>
      {/* Duas chapas de metal líquido: a versão (roxa) e a atualização (verde; toda verde e com o ponto
          pulsando quando há versão nova). */}
      <FiltroMetalLiquido />
      {!NO_CELULAR && <span title={t('cabecalho.versao', { versao: version })} className="chapa shrink-0 whitespace-nowrap px-3 pt-1 pb-[5px] text-xs font-extrabold leading-[17px]">
        <MetalLiquido />
        <span aria-hidden="true" className="chapa-letra">{version}</span>
        <span className="sr-only">{t('cabecalho.versao', { versao: version })}</span>
      </span>}
      {/* O ponto fica fora do fluxo, à esquerda, com a mesma folga dos dois lados: o texto fica no centro. */}
      {!NO_CELULAR && <button type="button" onClick={() => setAtualizacaoAberta(true)}
        className={`chapa chapa--atualizacao shrink-0 cursor-pointer whitespace-nowrap pt-1 pb-[5px] text-center text-xs font-extrabold uppercase leading-[17px] ${novaVersao ? 'chapa--nova px-6' : 'px-4'}`}>
        <MetalLiquido />
        {novaVersao && <span aria-hidden="true" className="absolute left-2.5 top-1/2 -mt-[3px] h-1.5 w-1.5 animate-pulse rounded-full bg-[var(--cor-a)]" />}
        <span className="chapa-letra">{novaVersao ? t('cabecalho.atualizacaoDisponivel', { versao: novaVersao }) : t('cabecalho.verificarAtualizacoes')}</span>
      </button>}

      <div className="flex-1" />

      {/* O estado da IA leva aos Primeiros Passos: modelo, hardware e dependências. */}
      <button type="button" onClick={abrirHardware} title={t('compacto.verHardware')}
        className={`max-md:h-11 max-md:w-11 max-md:justify-center max-md:border-transparent max-md:bg-transparent flex min-w-0 items-center gap-2 rounded-full border border-linha-forte bg-campo px-2.5 py-1 font-mono text-xs transition-colors hover:border-purple-500 focus-visible:outline-2 focus-visible:outline-cyan-400 ${modeloAusente ? 'text-amber-300' : indisponivel ? 'text-red-300' : 'text-slate-300'}`}>
        <span className={`h-2 w-2 max-md:h-3 max-md:w-3 shrink-0 rounded-full ${ativo ? 'animate-pulse bg-lima' : modeloAusente ? 'bg-amber-400' : indisponivel ? 'bg-red-500' : 'bg-slate-500'}`} />
        <span role="status" className="truncate max-md:sr-only">{t(texto ? `cabecalho.${texto}` : indisponivel ? 'cabecalho.motorIndisponivel' : 'cabecalho.motorVerificando')}</span>
      </button>
      <div className="max-md:hidden"><SeletorTema /></div>
      {!NO_CELULAR && <><SeletorIdioma /><Notificacao /></>}
      <AtualizacaoDialog aberto={atualizacaoAberta} onFechar={() => setAtualizacaoAberta(false)} />
    </header>
  );
}
