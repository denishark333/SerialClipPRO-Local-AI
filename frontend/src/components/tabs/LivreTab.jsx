import { useRef, useState } from 'react';
import { useI18n } from '../../i18n/useI18n';
import { IDIOMAS_LIVE } from '../../opcoesPipeline';
import { useTelaPequena } from '../../telaPequena';
import { useDialog } from '../layout/useDialog';
import { TituloCompacto } from '../layout/TituloCompacto';
import { AvisoForaDoPc } from '../pipeline/AvisoForaDoPc';
import { CenasDoVideo, ComoNasce, Montando, PRINCIPAL, Salvar, VideoPronto } from '../livre/Montagem';
import { Takes } from '../livre/Takes';
import { TrocarCena } from '../livre/TrocarCena';

/**
 * Modo Livre: subir os takes, montar e pronto. No PC, os takes ficam à esquerda e o vídeo à direita; no celular,
 * um passo de cada vez. ``ocupado``: o Pipeline ou a Fila estão usando o app.
 */
export function LivreTab({ livre, idioma, setIdioma, ocupado = false, estadoOllama = null }) {
  const { estado, envios, enviar, enviarDeNovo, tirarEnvio, ordenar, pedir, amostra, enviarFoto } = livre;
  const { situacao, takes, andamento, pronto, erro } = estado;
  const { t } = useI18n();
  const { notify, ask } = useDialog();
  const pequena = useTelaPequena();
  const montando = situacao === 'montando' && andamento;
  const video = useRef(null);
  const [agora, setAgora] = useState(0);
  // A cena com as opções abertas, e a última mudada: o vídeo novo abre nela.
  const [trocando, setTrocando] = useState(null);
  const [mudada, setMudada] = useState(null);
  const pedirCena = (numero, escolha) => {
    setMudada(numero);
    return pedir(`/cenas/${numero}`, 'POST', escolha);
  };
  const mostrarCena = inicio => {
    const player = video.current;
    if (!player) return;
    player.currentTime = inicio;
    player.play()?.catch(() => {});   // sem conseguir tocar, ele fica parado no começo da cena
    if (pequena) player.scrollIntoView({ block: 'center', behavior: 'smooth' });
  };
  const fazer = acao => async (...dados) => { try { await acao(...dados); } catch (falha) { notify(falha.message); } };
  const tirarTodos = fazer(async () => {
    if (await ask(t('livre.tirarTodosPergunta', { total: takes.length }), t('livre.tirarTodos'))) await pedir('/takes', 'DELETE');
  });
  const chegando = envios.some(envio => !envio.erro);
  const esperar = !montando && (ocupado || Boolean(pronto?.mudando));
  const cartaoTakes = <Takes takes={takes} envios={envios} enviar={enviar} enviarDeNovo={enviarDeNovo} tirarEnvio={tirarEnvio} ordenar={fazer(ordenar)}
    tirarTake={fazer(take => pedir(`/takes/${take.id}`, 'DELETE'))} tirarTodos={tirarTodos} travado={Boolean(montando)}>
    {erro && !montando && <p role="alert" className="rounded-lg border border-rose-400/50 bg-rose-950/40 px-3 py-2.5 text-xs leading-relaxed text-rose-100">{erro}</p>}
    <label className="flex items-center justify-between gap-3 text-xs text-slate-400">{t('livre.idioma')}
      <select value={idioma} onChange={evento => setIdioma(evento.target.value)} disabled={Boolean(montando)}
        className="rounded-lg border border-linha bg-campo px-2 py-1.5 text-xs text-slate-200 max-md:min-h-11">
        {IDIOMAS_LIVE.map(codigo => <option key={codigo} value={codigo}>{t(`pipeline.idiomasLive.${codigo}`)}</option>)}
      </select></label>
    <button type="button" disabled={!takes.length || chegando || esperar || Boolean(montando)} onClick={fazer(() => pedir('/montar', 'POST', { idioma }))} className={PRINCIPAL}>
      {t(montando ? 'livre.montandoTitulo' : pronto ? 'livre.montarDeNovo' : 'livre.montar')}</button>
    <p className="text-center text-xs text-slate-400">{t(esperar ? pronto?.mudando ? 'livre.cenas.espere' : 'livre.ocupado' : chegando ? 'livre.esperandoEnvio' : 'livre.seguemMarca')}</p>
    <AvisoForaDoPc estadoOllama={estadoOllama} usaIa={false} />
  </Takes>;
  const subtitulo = t(montando ? 'livre.subtituloMontando' : pequena && pronto ? 'livre.subtituloPronto' : 'livre.subtitulo');
  const titulo = <TituloCompacto titulo={t('compacto.itens.livre')} subtitulo={subtitulo} secao="livre" />;
  // Com a palavra já dita: a cena trocada está inteira no quadro em que o vídeo novo abre.
  const nova = pronto?.cenas?.[mudada];
  const doVideo = pronto && <VideoPronto pronto={pronto} video={video} aoAndar={setAgora}
    comecar={nova && !nova.fora ? Math.max(nova.inicio, Math.min(nova.falou + .4, nova.fim - .55)).toFixed(2) : .1} />;
  const cenaAberta = pronto?.trocavel ? pronto.cenas[trocando] : null;
  const asCenas = pronto && <>
    <CenasDoVideo pronto={pronto} agora={agora} mostrar={mostrarCena} trocar={setTrocando} mudar={fazer((numero, forma) => pedirCena(numero, { forma }))} />
    {cenaAberta && <TrocarCena key={trocando} cena={cenaAberta} numero={trocando} amostra={amostra} enviarFoto={enviarFoto}
      usar={escolha => pedirCena(trocando, escolha)} fechar={() => setTrocando(null)} />}</>;
  const emMontagem = montando && <Montando andamento={andamento} primeiro={takes[0]} cancelar={fazer(() => pedir('/cancelar'))} />;

  if (pequena) {
    return <div>{titulo}{emMontagem || (pronto
      ? <div className="flex flex-col gap-3">{doVideo}{asCenas}<Salvar pronto={pronto} voltar={fazer(() => pedir('/voltar'))} /></div>
      : <div className="flex flex-col gap-3">{cartaoTakes}<ComoNasce /></div>)}</div>;
  }
  // Janela estreita: o que fazer com o vídeo vai para baixo dele, em vez de espremer três colunas.
  return <div>{titulo}<div className={`grid items-start gap-4 ${pronto && !montando
    ? 'grid-cols-2 min-[1240px]:grid-cols-[minmax(0,1fr)_auto_minmax(0,1fr)]' : 'grid-cols-[minmax(0,1.15fr)_minmax(0,1fr)]'}`}>
    {cartaoTakes}
    {emMontagem || (pronto ? <div className="flex min-w-0 flex-col gap-4 min-[1240px]:contents">{doVideo}
      <div className="flex min-w-0 flex-col gap-4">{asCenas}<Salvar pronto={pronto} /></div></div>
      : <ComoNasce />)}
  </div></div>;
}
