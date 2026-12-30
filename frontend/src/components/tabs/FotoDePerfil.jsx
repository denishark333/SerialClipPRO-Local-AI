import { useEffect, useId, useRef, useState } from 'react';
import { API_BASE_URL } from '../../api';
import { useI18n } from '../../i18n/useI18n';
import { REDES } from '../../redes';
import { NavIcon } from '../icons/Icons';
import { acompanharPonteiro } from '../studio/gestos';
import { BrandRange } from './BrandRange';

/** O maior arquivo aceito (MAXIMO em core/perfil.py). */
const MAXIMO = 15 * 1024 * 1024;
const ESCOLHER = 'rounded-lg border border-cyan-400/50 bg-purple-700 px-4 py-2 text-sm font-bold text-white hover:bg-purple-600 disabled:opacity-50 max-md:min-h-11';
/** Sem digitar por este tempo (ms), os nomes são salvos. */
const PARADO = 700;
/** O maior nome numa rede (LETRAS_DA_REDE em core/branding.py). */
const LETRAS_DA_REDE = 40;
const CAMPO = 'w-full min-w-0 rounded-lg border border-purple-500/60 bg-campo px-2 py-2 text-sm text-forte outline-none focus:border-cyan-400 focus:ring-2 focus:ring-cyan-400/30 max-md:min-h-11';
const preso = valor => Math.round(Math.max(0, Math.min(100, valor)));

/** As redes da pessoa: o logo liga e desliga, e o campo é o nome dela lá. Vazio, vale o ``canal``. */
function Redes({ redes, canal, ocupado, mudar, sair }) {
  const { t } = useI18n();
  const base = useId();
  const alternar = id => {
    const { [id]: tinha, ...outras } = redes;
    mudar(tinha === undefined ? { ...redes, [id]: '' } : outras, true);
  };
  return <div role="group" aria-labelledby={`${base}-redes`} className="flex flex-col gap-2">
    <span id={`${base}-redes`} className="text-xs font-semibold text-cyan-200">{t('marca.perfil.redes')}</span>
    {Object.entries(REDES).map(([id, { nome, Icone, cor }]) => {
      const ligada = redes[id] !== undefined;
      return <div key={id} className="flex items-center gap-2">
        <button type="button" role="switch" aria-checked={ligada} aria-label={nome} title={nome} disabled={ocupado} onClick={() => alternar(id)}
          className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-lg border focus-visible:outline-2 focus-visible:outline-cyan-300 max-md:h-11 max-md:w-11 ${ligada
            ? `border-cyan-300 bg-realce ${cor}` : 'border-contorno-roxo/60 bg-campo text-slate-500 hover:border-cyan-400/60 hover:text-slate-300'}`}><Icone className="h-5 w-5" /></button>
        <input type="text" value={redes[id] ?? ''} maxLength={LETRAS_DA_REDE} disabled={ocupado} autoComplete="off" spellCheck={false}
          aria-label={t('marca.perfil.nomeNaRede', { rede: nome })} placeholder={ligada ? canal || t('marca.perfil.exemplo_canal_perfil') : t('marca.perfil.redeDesligada')}
          onChange={evento => mudar({ ...redes, [id]: evento.target.value })} onBlur={sair} className={CAMPO} />
      </div>;
    })}
    <p className="text-xs leading-relaxed text-slate-400">{t('marca.perfil.redesTexto')}</p>
  </div>;
}

/** O nome da pessoa, o do canal e as redes dela. São salvos quando a pessoa para de escrever ou sai do campo. */
export function NomesDoCanal({ config, ocupado, mudar, salvar }) {
  const { t } = useI18n();
  const [escrevendo, setEscrevendo] = useState(null);
  const falta = useRef(null);
  const relogio = useRef(0);
  const guardar = useRef(null);
  useEffect(() => {
    guardar.current = () => {
      clearTimeout(relogio.current);
      if (falta.current) salvar(falta.current, true);
      falta.current = null;
    };
  });
  // Trocar de aba com o campo ainda aberto também salva.
  useEffect(() => () => guardar.current(), []);
  const nomes = { nome_perfil: config.nome_perfil ?? '', canal_perfil: config.canal_perfil ?? '', redes: config.redes ?? {}, ...escrevendo };
  const escrever = (campo, valor, agora = false) => {
    const novos = { ...nomes, [campo]: valor };
    falta.current = novos;
    setEscrevendo(novos);
    mudar(novos);
    clearTimeout(relogio.current);
    relogio.current = setTimeout(() => guardar.current(), agora ? 0 : PARADO);
  };
  const sair = () => { guardar.current(); setEscrevendo(null); };
  return <div className="flex flex-col gap-3">
    {['nome_perfil', 'canal_perfil'].map(campo => <label key={campo} className="block text-xs font-semibold text-cyan-200">{t(`marca.perfil.${campo}`)}
      <input type="text" value={nomes[campo]} maxLength={60} disabled={ocupado} autoComplete="off" spellCheck={false} placeholder={t(`marca.perfil.exemplo_${campo}`)}
        onChange={evento => escrever(campo, evento.target.value)} onBlur={sair} className={`mt-1 ${CAMPO}`} />
    </label>)}
    <p className="text-xs leading-relaxed text-slate-400">{t('marca.perfil.nomes')}</p>
    <Redes redes={nomes.redes} canal={nomes.canal_perfil || nomes.nome_perfil} ocupado={ocupado} mudar={(redes, agora) => escrever('redes', redes, agora)} sair={sair} />
  </div>;
}

/**
 * O perfil do canal: os nomes e a foto, que as cenas do Modo Livre mostram numa bolinha. ``mudar`` só mexe na tela, ``salvar`` guarda o ajuste, e
 * ``enviar`` e ``remover`` trocam a foto. ``versao``: muda quando a imagem é outra.
 */
export function FotoDePerfil({ config, versao, ocupado, mudar, salvar, enviar, remover, avisar }) {
  const { t } = useI18n();
  const arquivo = useRef(null);
  const circulo = useRef(null);
  const [formato, setFormato] = useState([1, 1]);
  const [arrastando, setArrastando] = useState(false);
  const tem = config.tem_perfil === true;
  const zoom = config.zoom_perfil ?? 100;
  const lugar = { x: config.x_perfil ?? 50, y: config.y_perfil ?? 50 };
  // Em % do círculo, como core/perfil.py desenha: 100% é o lado menor da imagem enchendo o círculo.
  const [largura, altura] = formato.map(lado => zoom * lado / Math.min(...formato));
  const receber = evento => {
    const [foto] = evento.target.files;
    evento.target.value = '';
    if (!foto) return;
    if (foto.size > MAXIMO) avisar(t('marca.perfil.limite'));
    else enviar(foto);
  };
  const arrastar = evento => {
    const lado = circulo.current?.getBoundingClientRect().width;
    if (!lado || ocupado || evento.isPrimary === false) return;
    evento.preventDefault();
    setArrastando(true);
    let novo = {};
    // Com a imagem do tamanho exato do círculo, não há para onde arrastar.
    const eixo = (nome, andou, tamanho) => (Math.abs(100 - tamanho) < .5 ? {} : { [`${nome}_perfil`]: preso(lugar[nome] + andou / lado * 100 / (100 - tamanho) * 100) });
    const inicio = { x: evento.clientX, y: evento.clientY };
    acompanharPonteiro(evento, e => {
      novo = { ...eixo('x', e.clientX - inicio.x, largura), ...eixo('y', e.clientY - inicio.y, altura) };
      mudar(novo);
    }, () => {
      setArrastando(false);
      if (Object.keys(novo).length) salvar(novo);
    });
  };
  const teclado = evento => {
    const [nome, passo] = { ArrowLeft: ['x', -1], ArrowRight: ['x', 1], ArrowUp: ['y', -1], ArrowDown: ['y', 1] }[evento.key] ?? [];
    if (!nome || ocupado) return;
    evento.preventDefault();
    // A seta empurra a imagem: maior que o círculo, o lado que aparece é o contrário.
    const lado = (nome === 'x' ? largura : altura) > 100 ? -1 : 1;
    salvar({ [`${nome}_perfil`]: preso(lugar[nome] + passo * lado * 5) });
  };
  return <div className="flex flex-col gap-3">
    <div className="flex flex-col items-center gap-4 max-md:flex-row">
      {tem ? <div ref={circulo} role="group" tabIndex={0} aria-label={t('marca.perfil.arrastar')} title={t('marca.perfil.arrastar')} onPointerDown={arrastar} onKeyDown={teclado}
        style={{ backgroundColor: config.fundo_perfil }}
        className={`relative h-32 w-32 max-md:h-24 max-md:w-24 shrink-0 touch-none select-none overflow-hidden rounded-full ring-2 focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-cyan-300 ${arrastando
          ? 'cursor-grabbing ring-cyan-300' : 'cursor-grab ring-purple-400/60 hover:ring-cyan-300/80'}`}>
        <img src={`${API_BASE_URL}/marca/perfil?t=${versao}`} alt={t('marca.perfil.alt')} draggable={false}
          onLoad={({ currentTarget: { naturalWidth, naturalHeight } }) => setFormato([naturalWidth || 1, naturalHeight || 1])}
          className="pointer-events-none absolute max-w-none"
          style={{ width: `${largura}%`, height: `${altura}%`, left: `${(100 - largura) * lugar.x / 100}%`, top: `${(100 - altura) * lugar.y / 100}%` }} />
      </div> : <span aria-hidden="true" className="flex h-32 w-32 max-md:h-24 max-md:w-24 shrink-0 items-center justify-center rounded-full border-2 border-dashed border-purple-500/60 bg-realce">
        <NavIcon nome="imagem" metallic={false} className="h-8 w-8 text-purple-300/80" /></span>}
      <div className="flex w-full min-w-0 flex-col items-stretch gap-2 max-md:flex-1">
        <button type="button" disabled={ocupado} onClick={() => arquivo.current.click()} className={ESCOLHER}>{t(tem ? 'marca.perfil.trocar' : 'marca.perfil.escolher')}</button>
        {tem && <button type="button" disabled={ocupado} onClick={remover} className="text-xs text-slate-300 hover:text-rose-200 max-md:min-h-11">{t('marca.perfil.remover')}</button>}
      </div>
    </div>
    <input ref={arquivo} type="file" accept="image/jpeg,image/png,image/webp" onChange={receber} aria-label={t('marca.perfil.escolher')} className="hidden" />
    {tem && <BrandRange label={t('marca.perfil.tamanho')} min={40} max={300} value={Math.round(zoom)} disabled={ocupado}
      onChange={valor => mudar({ zoom_perfil: valor })} onCommit={valor => salvar({ zoom_perfil: valor })} />}
    <p className="text-xs leading-relaxed text-slate-400">{t('marca.perfil.texto')}</p>
  </div>;
}
