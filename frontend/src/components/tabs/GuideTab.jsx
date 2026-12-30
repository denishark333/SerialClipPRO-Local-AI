import React, { useEffect, useRef, useState } from 'react';
import { useI18n } from '../../i18n/useI18n';
import versoesDoGuia from 'virtual:guia-versoes';

// Como usar: uma seção por recurso, com texto, imagem de exemplo e dúvidas comuns.
// Novas seções entram em SECOES (no grupo certo) e ganham as chaves guia.<id>.* nos dicionários.
const SECOES = [
  {
    // A interface vem antes de tudo: barra lateral, topo e como as páginas cabem numa tela.
    id: 'interface',
    grupo: 'comecar',
    etapas: [
      { chave: 'barra', cor: 'text-cyan-300 border-cyan-400/40 bg-caixa-ciano' },
      { chave: 'topo', cor: 'text-lime-300 border-lime-400/40 bg-caixa-lima' },
      { chave: 'tela', cor: 'text-fuchsia-300 border-fuchsia-400/40 bg-caixa-fucsia' },
    ],
    duvidas: ['etapas', 'antiga', 'lembra', 'hardware', 'diagnostico', 'novidades', 'telaPequena'],
  },
  {
    // Opcional: a IA local já vem pronta. Antes da Curadoria, porque se escolhe antes de gerar.
    id: 'ia',
    grupo: 'comecar',
    etapas: [
      { chave: 'abrir', cor: 'text-cyan-300 border-cyan-400/40 bg-caixa-ciano' },
      { chave: 'configurar', cor: 'text-lime-300 border-lime-400/40 bg-caixa-lima' },
      { chave: 'conferir', cor: 'text-fuchsia-300 border-fuchsia-400/40 bg-caixa-fucsia' },
    ],
    duvidas: ['qual', 'enviado', 'oQueE', 'custo', 'parou', 'nemotron', 'chatgpt', 'nuvem'],
  },
  {
    // A outra escolha de Primeiros Passos, também opcional: quem transforma a fala em texto.
    id: 'transcricao',
    grupo: 'comecar',
    etapas: [
      { chave: 'abrir', cor: 'text-cyan-300 border-cyan-400/40 bg-caixa-ciano' },
      { chave: 'chave', cor: 'text-lime-300 border-lime-400/40 bg-caixa-lima' },
      { chave: 'conferir', cor: 'text-fuchsia-300 border-fuchsia-400/40 bg-caixa-fucsia' },
    ],
    duvidas: ['qual', 'modelo', 'enviado', 'custo', 'limite', 'cortes'],
  },
  {
    id: 'curadoria',
    grupo: 'comecar',
    etapas: [
      { chave: 'link', cor: 'text-cyan-300 border-cyan-400/40 bg-caixa-ciano' },
      { chave: 'curadoria', cor: 'text-lime-300 border-lime-400/40 bg-caixa-lima' },
      { chave: 'galeria', cor: 'text-fuchsia-300 border-fuchsia-400/40 bg-caixa-fucsia' },
    ],
    duvidas: ['modos', 'demora', 'avaliacao', 'menosCortes', 'link', 'publicar'],
  },
  {
    // Logo depois da Curadoria: o outro jeito de escolher os momentos, sem a IA.
    id: 'trechos',
    grupo: 'comecar',
    etapas: [
      { chave: 'marcar', cor: 'text-cyan-300 border-cyan-400/40 bg-caixa-ciano' },
      { chave: 'juntar', cor: 'text-lime-300 border-lime-400/40 bg-caixa-lima' },
      { chave: 'gerar', cor: 'text-fuchsia-300 border-fuchsia-400/40 bg-caixa-fucsia' },
    ],
    duvidas: ['quando', 'juntar', 'link', 'amarelo', 'player', 'legenda', 'v360'],
  },
  {
    // Configurada antes de gerar, por isso fica em Começar.
    id: 'marca',
    grupo: 'comecar',
    etapas: [
      { chave: 'logo', cor: 'text-cyan-300 border-cyan-400/40 bg-caixa-ciano' },
      { chave: 'posicao', cor: 'text-lime-300 border-lime-400/40 bg-caixa-lima' },
      { chave: 'estilo', cor: 'text-fuchsia-300 border-fuchsia-400/40 bg-caixa-fucsia' },
    ],
    duvidas: ['nomes', 'coberta', 'palavraForte', 'soNaFrente', 'zoomDaFala', 'estiloDepois', 'semLegenda', 'titulo', 'tituloDepois', 'jaGerados', 'fundo', 'podcast', 'semWebcam', 'desligar', 'tarja'],
  },
  {
    // O corte vertical sem o Modo Estúdio; por isso fica fora do grupo dele.
    id: 'templates',
    grupo: 'comecar',
    etapas: [
      { chave: 'template', cor: 'text-cyan-300 border-cyan-400/40 bg-caixa-ciano' },
      { chave: 'recorte', cor: 'text-pink-300 border-pink-400/40 bg-caixa-rosa' },
      { chave: 'titulo', cor: 'text-lime-300 border-lime-400/40 bg-caixa-lima' },
    ],
    duvidas: ['faixa', 'fps', 'apagado', 'diferenca', 'corTitulo', 'depois'],
  },
  {
    // Vários vídeos de uma vez: usa os modos, a marca e os templates das seções de cima.
    id: 'fila',
    grupo: 'comecar',
    etapas: [
      { chave: 'campos', cor: 'text-cyan-300 border-cyan-400/40 bg-caixa-ciano' },
      { chave: 'escolhas', cor: 'text-lime-300 border-lime-400/40 bg-caixa-lima' },
      { chave: 'iniciar', cor: 'text-fuchsia-300 border-fuchsia-400/40 bg-caixa-fucsia' },
    ],
    duvidas: ['suspender', 'problema', 'fechei', 'mudar', 'parar', 'marca', 'revisar'],
  },
  {
    // Opcional: o mesmo app, controlado pelo celular.
    id: 'celular',
    grupo: 'comecar',
    etapas: [
      { chave: 'ligar', cor: 'text-cyan-300 border-cyan-400/40 bg-caixa-ciano' },
      { chave: 'ler', cor: 'text-lime-300 border-lime-400/40 bg-caixa-lima' },
      { chave: 'usar', cor: 'text-fuchsia-300 border-fuchsia-400/40 bg-caixa-fucsia' },
    ],
    duvidas: ['naoAbriu', 'enviar', 'foraDeCasa', 'bloqueei', 'aberto', 'soNoPc', 'seguro', 'qual'],
  },
  {
    // Outro jeito de chegar a um vídeo pronto: sem VOD, com os takes gravados no celular.
    id: 'livre',
    grupo: 'comecar',
    etapas: [
      { chave: 'gravar', cor: 'text-cyan-300 border-cyan-400/40 bg-caixa-ciano' },
      { chave: 'montar', cor: 'text-lime-300 border-lime-400/40 bg-caixa-lima' },
      { chave: 'trocar', cor: 'text-fuchsia-300 border-fuchsia-400/40 bg-caixa-fucsia' },
    ],
    duvidas: ['quais', 'nenhuma', 'errada', 'redes', 'iphone', 'deitado', 'limites', 'depois', 'arquivos'],
  },
  {
    id: 'webcam',
    grupo: 'estudio',
    etapas: [
      { chave: 'quadro', cor: 'text-pink-300 border-pink-400/40 bg-caixa-rosa' },
      { chave: 'automatico', cor: 'text-lime-300 border-lime-400/40 bg-caixa-lima' },
      { chave: 'reencontro', cor: 'text-fuchsia-300 border-fuchsia-400/40 bg-caixa-fucsia' },
    ],
    duvidas: ['semWebcam', 'semRosto', 'formato', 'deLado', 'react', 'jogo', 'telaCheia', 'previa'],
  },
  {
    // Logo depois da Webcam + Conteúdo: o mesmo layout, com o conteúdo seguindo as pessoas do vídeo.
    id: 'react',
    grupo: 'estudio',
    etapas: [
      { chave: 'aba', cor: 'text-cyan-300 border-cyan-400/40 bg-caixa-ciano' },
      { chave: 'webcam', cor: 'text-pink-300 border-pink-400/40 bg-caixa-rosa' },
      { chave: 'rosto', cor: 'text-fuchsia-300 border-fuchsia-400/40 bg-caixa-fucsia' },
    ],
    duvidas: ['quando', 'jogo', 'varios', 'semRosto', 'streamer', 'previa'],
  },
  {
    id: 'podcast',
    grupo: 'estudio',
    etapas: [
      { chave: 'automatico', cor: 'text-lime-300 border-lime-400/40 bg-caixa-lima' },
      { chave: 'previa', cor: 'text-fuchsia-300 border-fuchsia-400/40 bg-caixa-fucsia' },
      { chave: 'dividida', cor: 'text-cyan-300 border-cyan-400/40 bg-caixa-ciano' },
    ],
    duvidas: ['previaFiel', 'soClose', 'semRosto', 'mesa', 'trechosCurtos', 'legenda'],
  },
  {
    // Primeiro do grupo: o corte sai, você avalia, revisa a legenda e publica.
    id: 'avaliacao',
    grupo: 'depois',
    etapas: [
      { chave: 'nota', cor: 'text-cyan-300 border-cyan-400/40 bg-caixa-ciano' },
      { chave: 'porque', cor: 'text-lime-300 border-lime-400/40 bg-caixa-lima' },
      { chave: 'ordenar', cor: 'text-fuchsia-300 border-fuchsia-400/40 bg-caixa-fucsia' },
    ],
    duvidas: ['calculo', 'semNota', 'notaBaixa', 'revisao', 'empate', 'confiar'],
  },
  {
    id: 'revisao',
    grupo: 'depois',
    etapas: [
      { chave: 'texto', cor: 'text-cyan-300 border-cyan-400/40 bg-caixa-ciano' },
      { chave: 'enquadramento', cor: 'text-lime-300 border-lime-400/40 bg-caixa-lima' },
      { chave: 'aplicar', cor: 'text-fuchsia-300 border-fuchsia-400/40 bg-caixa-fucsia' },
    ],
    duvidas: ['exportado', 'semBase', 'tempos', 'limites', 'titulo', 'tituloNaoSai', 'naoConcluida', 'espera'],
  },
  {
    // Edição de Cortes: os efeitos, sobre o corte como a Revisão deixou.
    id: 'edicao',
    grupo: 'depois',
    etapas: [
      { chave: 'abrir', cor: 'text-cyan-300 border-cyan-400/40 bg-caixa-ciano' },
      { chave: 'efeitos', cor: 'text-lime-300 border-lime-400/40 bg-caixa-lima' },
      { chave: 'aplicar', cor: 'text-fuchsia-300 border-fuchsia-400/40 bg-caixa-fucsia' },
    ],
    duvidas: ['ordem', 'ponto', 'porTras', 'soNaFrente', 'musica', 'intervalo', 'previa', 'emendas', 'exportado'],
  },
  {
    // Opcional, depois da Edição: terminar o corte em outro programa.
    id: 'capcut',
    grupo: 'depois',
    etapas: [
      { chave: 'abrir', cor: 'text-cyan-300 border-cyan-400/40 bg-caixa-ciano' },
      { chave: 'conferir', cor: 'text-lime-300 border-lime-400/40 bg-caixa-lima' },
      { chave: 'terminar', cor: 'text-fuchsia-300 border-fuchsia-400/40 bg-caixa-fucsia' },
    ],
    duvidas: ['preciso', 'naoAparece', 'fora', 'deNovo', 'pago', 'excluir', 'experimental'],
  },
  {
    id: 'publicar',
    grupo: 'depois',
    etapas: [
      { chave: 'exportar', cor: 'text-cyan-300 border-cyan-400/40 bg-caixa-ciano' },
      { chave: 'abrir', cor: 'text-lime-300 border-lime-400/40 bg-caixa-lima' },
      { chave: 'enviar', cor: 'text-fuchsia-300 border-fuchsia-400/40 bg-caixa-fucsia' },
    ],
    duvidas: ['texto', 'sessao', 'logado', 'janela', 'seletor', 'twitchKick', 'seguro'],
  },
];
// Ordem de uso: o caminho principal, os recursos opcionais e o que vem depois do corte.
const GRUPOS = ['comecar', 'estudio', 'depois'];

export function GuideTab({ secao }) {
  const { t, idioma } = useI18n();
  // Nome do recurso (títulos, dúvidas e "Próximo"); no Modo Estúdio leva o grupo junto ("Modo Estúdio · Podcast").
  const nomeRecurso = ({ id, grupo }) => (grupo === 'estudio' ? `${t('guia.grupos.estudio')} · ${t(`guia.${id}.menu`)}` : t(`guia.${id}.menu`));
  // Sem seção pedida, abre na Curadoria: o caminho principal (o Modo Compacto vem antes no menu, mas é opcional).
  const [ativa, setAtiva] = useState(() => SECOES.find(s => s.id === secao?.id)?.id || 'curadoria');
  const [ampliada, setAmpliada] = useState(false);
  const topo = useRef(null);
  const indice = SECOES.findIndex(s => s.id === ativa);
  const { id, etapas, duvidas } = SECOES[indice];
  const recurso = nomeRecurso(SECOES[indice]);
  const proxima = SECOES[indice + 1];

  const escolher = (novo) => {
    setAtiva(novo);
    topo.current?.scrollIntoView({ behavior: 'smooth', block: 'start' });
  };

  // Aberta por um botão "?" de um recurso: leva até a seção dele.
  useEffect(() => {
    topo.current?.scrollIntoView({ behavior: 'smooth', block: 'start' });
  }, []);

  useEffect(() => {
    if (!ampliada) return undefined;
    const fechar = (e) => { if (e.key === 'Escape') setAmpliada(false); };
    window.addEventListener('keydown', fechar);
    return () => window.removeEventListener('keydown', fechar);
  }, [ampliada]);

  // A impressão do conteúdo no endereço: imagem trocada, endereço novo, nunca a antiga guardada no navegador.
  const arquivo = `${id}.${idioma}.png`;
  const imagem = `/guia/${arquivo}?v=${versoesDoGuia[arquivo]}`;
  // Seção nova cuja imagem ainda não foi gerada: um aviso no lugar, sem ícone de imagem quebrada.
  // Guarda qual imagem falhou: ao trocar de seção ou de idioma, a nova imagem é tentada sozinha.
  const [imagemQuebrada, setImagemQuebrada] = useState(null);
  const semImagem = !versoesDoGuia[arquivo] || imagemQuebrada === imagem;

  return (
    // Sem card externo: o conteúdo fica direto na página (o título continua centralizado).
    <div ref={topo} className={`scroll-mt-4 flex flex-col gap-6 text-slate-300`}>
      <div className="text-center border-b border-linha-fraca pb-5">
        <h2 className="text-2xl font-bold text-slate-100">{t('guia.titulo')}</h2>
        <p className="text-sm text-slate-400 mt-1">{t('guia.subtitulo')}</p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-[220px_minmax(0,1fr)] gap-6 items-start">
        <nav aria-label={t('guia.indice')} className="flex flex-col gap-4 lg:sticky lg:top-4">
          {GRUPOS.map(grupo => {
            const itens = SECOES.filter(s => s.grupo === grupo);
            if (!itens.length) return null;
            return (
              <div key={grupo} className="flex flex-col gap-1.5">
                <p className="text-center text-xs font-bold text-slate-300">{t(`guia.grupos.${grupo}`)}</p>
                <div className="flex flex-wrap justify-center lg:flex-col gap-1.5">
                  {itens.map(item => (
                    <button key={item.id} type="button" onClick={() => escolher(item.id)} aria-current={item.id === ativa ? 'page' : undefined}
                      className={`text-center rounded-xl border px-3 py-2 text-sm font-semibold transition-colors ${item.id === ativa
                        ? 'border-cyan-400/60 bg-cyan-950/40 text-cyan-100'
                        : 'border-linha bg-card text-slate-400 hover:text-forte'}`}>
                      {t(`guia.${item.id}.menu`)}
                    </button>
                  ))}
                </div>
              </div>
            );
          })}
        </nav>

        <section key={id} className="flex flex-col gap-5 min-w-0">
          <div className="text-center">
            <h3 className="text-lg font-bold text-cyan-200">{t(`guia.${id}.menu`)}</h3>
            <div aria-hidden="true" className="mx-auto mt-2 h-0.5 w-16 rounded-full bg-gradient-to-r from-cyan-400 to-fuchsia-400" />
            <p className="mx-auto mt-3 max-w-4xl text-sm text-slate-400 leading-relaxed">{t(`guia.${id}.resumo`)}</p>
          </div>

          <div className="grid grid-cols-1 xl:grid-cols-[minmax(0,1.75fr)_minmax(0,1fr)] gap-4 items-start">
          {/* Imagem de exemplo, uma por idioma (public/guia/<id>.<idioma>.png): o recurso como está hoje. */}
          <button type="button" onClick={() => setAmpliada(true)} title={t('guia.ampliar')} disabled={semImagem}
            className="group relative rounded-xl border border-linha-forte bg-card overflow-hidden cursor-zoom-in">
            {semImagem
              ? <span className="flex aspect-video w-full items-center justify-center text-sm text-slate-500">{t('guia.imagemEmBreve')}</span>
              : <img key={idioma} src={imagem} alt={t(`guia.${id}.imagem`)} onError={() => setImagemQuebrada(imagem)} className="aspect-video w-full object-contain" />}
            {!semImagem && <span className="sempre-escuro absolute bottom-2 right-2 rounded-md bg-black/70 px-2 py-1 text-[11px] font-semibold text-slate-200 opacity-80 group-hover:opacity-100">
              {t('guia.ampliar')}
            </span>}
          </button>

          {/* Etapas ao lado da imagem em telas largas; em três colunas abaixo dela nas médias. */}
          <ol className="grid grid-cols-1 md:grid-cols-3 xl:grid-cols-1 gap-3">
            {etapas.map(({ chave, cor }) => (
              <li key={chave} className={`rounded-xl border p-3 ${cor}`}>
                <p className="text-sm font-bold">{t(`guia.${id}.etapas.${chave}.titulo`)}</p>
                <p className="text-[13px] text-slate-300 mt-1 leading-snug">{t(`guia.${id}.etapas.${chave}.texto`)}</p>
              </li>
            ))}
          </ol>
          </div>

          <div className="flex flex-col gap-2">
            <h4 className="text-center text-sm font-bold text-slate-200">{t('guia.duvidasSobre', { recurso })}</h4>
            {duvidas.map(chave => (
              <details key={chave} className="rounded-lg border border-linha bg-card/70 p-3 text-sm">
                <summary className="cursor-pointer font-medium text-slate-200">{t(`guia.${id}.duvidas.${chave}.pergunta`)}</summary>
                <p className="mt-2 text-slate-400 leading-relaxed">{t(`guia.${id}.duvidas.${chave}.resposta`)}</p>
              </details>
            ))}
          </div>

          {proxima && (
            <button type="button" onClick={() => escolher(proxima.id)}
              className="self-end rounded-xl border border-cyan-400/50 px-4 py-2 text-sm font-bold text-cyan-300 hover:bg-cyan-950/40">
              {t('guia.proxima', { titulo: t(`guia.${proxima.id}.menu`) })} →
            </button>
          )}
        </section>
      </div>

      {ampliada && (
        <div role="dialog" aria-modal="true" aria-label={t(`guia.${id}.imagem`)} onClick={() => setAmpliada(false)}
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/85 p-4 cursor-zoom-out">
          <img src={imagem} alt={t(`guia.${id}.imagem`)} className="max-h-full max-w-full rounded-xl border border-linha-forte" />
          <button type="button" onClick={() => setAmpliada(false)} aria-label={t('guia.fechar')}
            className="sempre-escuro absolute top-4 right-4 rounded-full border border-slate-500 bg-black/70 px-3 py-1 text-sm font-bold text-slate-200 hover:text-forte">
            ✕
          </button>
        </div>
      )}
    </div>
  );
}
