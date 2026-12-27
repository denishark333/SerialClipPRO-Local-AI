import { ENTRADAS, FATORES, INTENSIDADES, LIMITE_TITULO, PONTOS_ZOOM, SEGUNDOS_CONGELAR, SEGUNDOS_CONTINUA, TAMANHOS_CIRCULO } from '../../../efeitosCorte';
import { useTelaPequena } from '../../../telaPequena';
import { porTras } from '../../../textoAnimado';
import { NavIcon } from '../../icons/Icons';
import { Opcoes } from '../../studio/VideoInteiro';
import { AudioContinua, TextosContinua } from '../PreviaSobreposicoes';
import { botaoEfeito } from './estilos';
import { chaveDaDica, temExplicacao } from './explicacao';
import { CartaoDaPessoa } from './CartaoDaPessoa';
import { AjustesDoAnimado, CamposDoAnimado } from './TextoAnimado';
import { useTextosEfeitos } from './useTextosEfeitos';

/** As opções do efeito escolhido, ao lado das prévias (no celular, no card dele), e a explicação curta dele numa coluna própria. */
export function OpcoesDoEfeito({ efeito, onChange, onVer, onExcluir, pessoa = null }) {
  const { t, numero } = useTextosEfeitos(0);
  const pequena = useTelaPequena();
  /** Grupo de opções do efeito escolhido, no padrão do Modo Estúdio: o nome pequeno em cima e uma escolha só. */
  const grupo = (rotulo, itens, atual, escolher, empilhado = false) => <div className="flex flex-col gap-1">
    <span className="text-[11px] text-slate-400">{rotulo}</span>
    <Opcoes rotulo={rotulo} opcoes={itens} valor={atual} onEscolher={escolher} empilhado={empilhado} pequeno={!empilhado && itens.length > 3} />
  </div>;
  return <div className="flex w-full flex-col gap-3 lg:w-auto lg:shrink-0 lg:flex-row">
  <div data-testid="controles-efeito" className="flex w-full flex-col gap-3 text-xs lg:w-64 max-md:[&_[role=radiogroup]>button]:min-h-10">
    <div className="flex flex-wrap gap-2">
      <button type="button" onClick={onVer}
        className={`${botaoEfeito} flex items-center gap-1.5 border-lime-400/60 bg-lime-950/60 text-lime-100 hover:bg-lime-900/60`}><NavIcon nome="tocar" className="h-3.5 w-3.5" />{t('revisao.efeitos.verEfeito')}</button>
      <button type="button" onClick={onExcluir} className={`${botaoEfeito} border-rose-400/60 bg-rose-950/50 text-rose-100 hover:bg-rose-900/60`}>{t('revisao.efeitos.excluir')}</button>
    </div>
    {efeito.tipo === 'velocidade' && grupo(t('revisao.efeitos.fator'), FATORES.map(fator => [fator, `${numero(fator)}x`]), efeito.fator, fator => onChange({ fator }))}
    {efeito.tipo === 'congelar' && grupo(t('revisao.efeitos.pausa'), SEGUNDOS_CONGELAR.map(segundos => [segundos, `${numero(segundos)} s`]), efeito.segundos, segundos => onChange({ segundos }))}
    {efeito.tipo === 'continua' && <>
      {grupo(t('revisao.efeitos.pausa'), SEGUNDOS_CONTINUA.map(segundos => [segundos, `${numero(segundos)} s`]), efeito.segundos, segundos => onChange({ segundos }))}
      <AudioContinua efeito={efeito} onChange={onChange} />
    </>}
    {INTENSIDADES[efeito.tipo] && grupo(t('revisao.efeitos.intensidade'), INTENSIDADES[efeito.tipo].map(nivel => [nivel, t(`revisao.efeitos.intensidades.${nivel}`)]),
      efeito.intensidade, nivel => onChange({ intensidade: nivel }))}
    {efeito.tipo === 'zoom' && <div className="flex flex-col gap-1" title={t('revisao.efeitos.dicaPonto')}>
      <span className="text-[11px] text-slate-400">{t('revisao.efeitos.ponto')}</span>
      {/* Grade 3x3 da tela vertical: o zoom aproxima para o ponto escolhido. */}
      <span role="radiogroup" aria-label={t('revisao.efeitos.ponto')} className="grid w-max grid-cols-3 gap-0.5 rounded-lg border border-linha-fraca bg-trilho/80 p-1">
        {PONTOS_ZOOM.flatMap(y => PONTOS_ZOOM.map(x => {
          const marcado = (efeito.x ?? 50) === x && (efeito.y ?? 50) === y;
          return <button key={`${x}-${y}`} type="button" role="radio" aria-checked={marcado} aria-label={t(`revisao.efeitos.pontos.${x}-${y}`)}
            title={t(`revisao.efeitos.pontos.${x}-${y}`)} onClick={() => onChange({ x, y })}
            className={`h-4 w-4 max-md:w-12 rounded-sm border transition focus-visible:outline-2 focus-visible:outline-cyan-400 ${marcado ? 'border-cyan-300 bg-gradient-to-r from-[#9333ea] to-[#00ffff]/80' : 'border-contorno-roxo/50 bg-painel hover:border-cyan-400'}`} />;
        }))}
      </span>
    </div>}
    {efeito.tipo === 'circulo' && grupo(t('revisao.efeitos.tamanho'), TAMANHOS_CIRCULO.map(tamanho => [tamanho, t(`revisao.efeitos.tamanhos.${tamanho}`)]),
      efeito.tamanho ?? 'medio', tamanho => onChange({ tamanho }))}
    {efeito.tipo === 'texto' && <>
      <label className="flex flex-col gap-1">
        <span className="text-[11px] text-slate-400">{t('revisao.efeitos.textoTitulo')}</span>
        <input type="text" value={efeito.texto ?? ''} maxLength={LIMITE_TITULO} placeholder={t('revisao.efeitos.textoExemplo')}
          onChange={e => onChange({ texto: e.target.value.replace(/[\r\n<>{}\\]/g, '') })}
          className="rounded-xl border border-linha-fraca bg-trilho/80 px-3 py-2 text-sm font-semibold text-forte focus:border-cyan-400 focus:outline-none" />
      </label>
      {grupo(t('revisao.efeitos.entrada'), ENTRADAS.map(entrada => [entrada, t(`revisao.efeitos.entradas.${entrada}`)]),
        efeito.entrada ?? 'instantanea', entrada => onChange({ entrada }), true)}
    </>}
    {efeito.tipo === 'animado' && <CamposDoAnimado efeito={efeito} onChange={onChange} />}
  </div>
  {/* As explicações numa coluna própria, ao lado dos controles (embaixo deles a coluna ficava comprida). */}
  {temExplicacao(efeito) && <div data-testid="textos-efeito" className="flex w-full flex-col gap-2 text-[11px] leading-snug text-slate-400 lg:w-56">
    {efeito.tipo === 'animado' && <AjustesDoAnimado efeito={efeito} onChange={onChange} />}
    {efeito.tipo === 'continua' ? <TextosContinua efeito={efeito} />
      : efeito.tipo === 'animado' && porTras(efeito.movimento) ? <CartaoDaPessoa efeito={efeito} pessoa={pessoa} onChange={onChange} />
        : <p>{t(chaveDaDica(efeito, pequena))}</p>}
  </div>}
  </div>;
}
