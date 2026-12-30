import { useRef, useState } from 'react';
import { API_BASE_URL } from '../../api';
import { useI18n } from '../../i18n/useI18n';
import { NavIcon } from '../icons/Icons';
import { acompanharPonteiro } from '../studio/gestos';
import { BrandRange } from './BrandRange';

/** O maior arquivo aceito (MAXIMO em core/perfil.py). */
const MAXIMO = 15 * 1024 * 1024;
const ESCOLHER = 'rounded-lg border border-cyan-400/50 bg-purple-700 px-4 py-2 text-sm font-bold text-white hover:bg-purple-600 disabled:opacity-50 max-md:min-h-11';
const preso = valor => Math.round(Math.max(0, Math.min(100, valor)));

/**
 * A foto de perfil do canal, que as cenas do Modo Livre mostram numa bolinha. ``mudar`` só mexe na tela, ``salvar`` guarda o ajuste, e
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
  return <section aria-labelledby="foto-de-perfil" className="flex flex-col gap-3 border-t border-purple-800/60 pt-4">
    <h3 id="foto-de-perfil" className="text-base font-bold">{t('marca.perfil.titulo')}</h3>
    <p className="text-xs leading-relaxed text-slate-400">{t('marca.perfil.texto')}</p>
    <div className="flex items-center gap-4">
      {tem ? <div ref={circulo} role="group" tabIndex={0} aria-label={t('marca.perfil.arrastar')} title={t('marca.perfil.arrastar')} onPointerDown={arrastar} onKeyDown={teclado}
        style={{ backgroundColor: config.fundo_perfil }}
        className={`relative h-24 w-24 shrink-0 touch-none select-none overflow-hidden rounded-full ring-2 focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-cyan-300 ${arrastando
          ? 'cursor-grabbing ring-cyan-300' : 'cursor-grab ring-purple-400/60 hover:ring-cyan-300/80'}`}>
        <img src={`${API_BASE_URL}/marca/perfil?t=${versao}`} alt={t('marca.perfil.alt')} draggable={false}
          onLoad={({ currentTarget: { naturalWidth, naturalHeight } }) => setFormato([naturalWidth || 1, naturalHeight || 1])}
          className="pointer-events-none absolute max-w-none"
          style={{ width: `${largura}%`, height: `${altura}%`, left: `${(100 - largura) * lugar.x / 100}%`, top: `${(100 - altura) * lugar.y / 100}%` }} />
      </div> : <span aria-hidden="true" className="flex h-24 w-24 shrink-0 items-center justify-center rounded-full border-2 border-dashed border-purple-500/60 bg-realce">
        <NavIcon nome="imagem" metallic={false} className="h-8 w-8 text-purple-300/80" /></span>}
      <div className="flex min-w-0 flex-1 flex-col items-stretch gap-2">
        <button type="button" disabled={ocupado} onClick={() => arquivo.current.click()} className={ESCOLHER}>{t(tem ? 'marca.perfil.trocar' : 'marca.perfil.escolher')}</button>
        {tem && <button type="button" disabled={ocupado} onClick={remover} className="text-xs text-slate-300 hover:text-rose-200 max-md:min-h-11">{t('marca.perfil.remover')}</button>}
      </div>
    </div>
    <input ref={arquivo} type="file" accept="image/jpeg,image/png,image/webp" onChange={receber} aria-label={t('marca.perfil.escolher')} className="hidden" />
    {tem && <BrandRange label={t('marca.perfil.tamanho')} min={40} max={300} value={Math.round(zoom)} disabled={ocupado}
      onChange={valor => mudar({ zoom_perfil: valor })} onCommit={valor => salvar({ zoom_perfil: valor })} />}
  </section>;
}
