import gzip
import threading
from core.textos import tr
from fastapi import APIRouter, HTTPException, BackgroundTasks, Query, Request, Response
from fastapi.concurrency import run_in_threadpool
from api.media import MediaResponse
from pydantic import BaseModel, Field
from typing import Annotated, Literal

from core import efeitos, pessoa, review, registro, texto_animado
from core.erros import ErroEsperado, ErroFFmpeg
from core.subtitles import CORES, FONTES, LIMITE_TITULO
from api.models import StudioConfigRequest
from core.execution import reservar_manutencao, liberar_manutencao

router = APIRouter(prefix='/revisao')
lock = threading.Lock()
estado = {'executando': False, 'erro': None}


class Grupo(BaseModel):
    start: float = Field(ge=0, allow_inf_nan=False)
    end: float = Field(gt=0, allow_inf_nan=False)
    text: str = Field(min_length=1, max_length=500, pattern=r'^[^\r\n<>\{\}]+$')
    #: Estilo Palavra forte: a palavra escolhida (índice no texto); ausente, a do app.
    forte: int | None = Field(default=None, ge=0, le=500)
    #: Estilo Fala na cena: a frase atrás da pessoa ou na frente, e com ou sem o zoom na palavra forte; ausentes, como o app escolheu.
    lugar: Literal['atras', 'frente'] | None = None
    zoom: bool | None = None


class Efeito(BaseModel):
    tipo: Literal['velocidade', 'remover', 'replay', 'congelar', 'zoom', 'tremor', 'flash', 'escurecer', 'desfoque',
                  'glitch', 'raiva', 'continua', 'seta', 'circulo', 'texto', 'animado']
    inicio: float = Field(ge=0, allow_inf_nan=False)
    #: No congelar (um instante só), igual ao início.
    fim: float = Field(ge=0, allow_inf_nan=False)
    fator: float | None = Field(default=None, allow_inf_nan=False)
    intensidade: Literal['leve', 'medio', 'forte'] | None = None
    #: Velocidade em rampa (acelera e volta aos poucos).
    rampa: bool | None = None
    #: Congelar: quanto tempo a imagem fica parada.
    segundos: float | None = Field(default=None, allow_inf_nan=False)
    #: Zoom: ponto da tela para onde aproxima, em % do corte vertical.
    x: float | None = Field(default=None, ge=0, le=100, allow_inf_nan=False)
    y: float | None = Field(default=None, ge=0, le=100, allow_inf_nan=False)
    #: Círculo e Texto animado: tamanho.
    tamanho: Literal['pequeno', 'medio', 'grande'] | None = None
    #: Título temporário: o texto (uma linha, sem comandos do ASS) e a entrada.
    texto: str | None = Field(default=None, max_length=LIMITE_TITULO, pattern=r'^[^\r\n<>\{\}\\]*$')
    entrada: Literal['instantanea', 'digitando', 'descendo', 'glitch'] | None = None
    #: Texto animado: como ele se mexe, o segundo texto do Espia, a fonte e a cor do destaque. ``x`` e ``y``: a cabeça da pessoa.
    texto_frente: str | None = Field(default=None, max_length=texto_animado.LIMITE, pattern=r'^[^\r\n<>\{\}\\]*$')
    movimento: Literal[*texto_animado.MOVIMENTOS] | None = None
    fonte: Literal[*FONTES] | None = None
    cor: Literal[*CORES] | None = None
    #: To Be Continued: o áudio guardado no app, o nome dele para mostrar e o ápice da música (s).
    audio: str | None = Field(default=None, pattern=efeitos.AUDIO_VALIDO)
    nome_audio: str | None = Field(default=None, max_length=120)
    apice: float | None = Field(default=None, ge=0, le=3600, allow_inf_nan=False)


class Edicao(BaseModel):
    revisao: int = Field(ge=0)
    legendas: list[Grupo] = Field(max_length=1000)
    #: Enquadramento individual deste corte; ausente mantém o da execução.
    enquadramento: StudioConfigRequest | None = None
    inicio: float | None = Field(default=None, ge=0, allow_inf_nan=False)
    fim: float | None = Field(default=None, gt=0, allow_inf_nan=False)
    #: Título deste corte (vazio = sem título); ausente mantém o salvo. Uma linha, sem comandos do ASS.
    titulo: str | None = Field(default=None, max_length=LIMITE_TITULO, pattern=r'^[^\r\n<>\{\}\\]*$')
    #: Altura (%) da legenda só neste corte; null volta ao padrão da Marca, ausente mantém a salva.
    altura_legenda: float | None = Field(default=None, ge=5, le=95, allow_inf_nan=False)
    #: Efeitos da aba ③, com os tempos do original da base; ausente mantém os salvos.
    efeitos: list[Efeito] | None = Field(default=None, max_length=60)
    #: Palavra do título em destaque na tarja preta (índice); null = a do app, ausente mantém a salva.
    destaque_titulo: int | None = Field(default=None, ge=0, le=LIMITE_TITULO)


@router.get('/status')
def status():
    with lock:
        return dict(estado)


@router.get('/clips')
def clips():
    return review.listar()


#: Os outros vídeos do Juntar os trechos num vídeo só: as cópias deles para o player também estão em uso.
OutrosVideos = Annotated[list[str] | None, Query(max_length=100)]


def _preservar(entrada, videos):
    """Preview do vídeo aberto no estúdio, os que ainda estão sendo gerados e as cópias do player em uso."""
    from api.routes import preview_lock, previews_ativos
    from api.video_local import copias_em_uso
    from core.pipeline import obter_chave_unica
    with preview_lock:
        ativos = set(previews_ativos)
    aberto = entrada if entrada and entrada.strip() else None
    return (f'preview_{obter_chave_unica(aberto)}.mp4' if aberto else None, ativos,
            copias_em_uso(caminho for caminho in (aberto, *(videos or ())) if caminho))


@router.get('/cache')
def cache(entrada: str | None = Query(None, max_length=4096), video: OutrosVideos = None):
    from core import social
    # Cache dos sites da aba Social (só no app desktop): sai junto, e os logins ficam.
    from core.config import DATA_DIR
    from core.disco import espaco
    # O espaço livre vai junto: o indicador da barra lateral é medido nas mesmas horas que o Limpar cache.
    return {**review.estatisticas(*_preservar(entrada, video)), 'bytes_navegador': social.tamanho_cache_navegador(),
            'disco': espaco(DATA_DIR)}


@router.delete('/cache')
def limpar(entrada: str | None = Query(None, max_length=4096), video: OutrosVideos = None):
    from core import social
    if not reservar_manutencao():
        raise HTTPException(409, tr('revisao.aguarde'))
    try:
        liberados = review.limpar(*_preservar(entrada, video)) + social.limpar_cache_navegador()
        return {'mensagem': tr('revisao.cache_limpo', mb=f'{liberados / 1024 / 1024:.1f}'),
                'bytes': liberados}
    finally:
        liberar_manutencao()


def dados(identificador):
    try:
        return review.carregar(identificador)
    except (OSError, ValueError) as erro:
        raise HTTPException(404, tr('revisao.sem_base')) from erro


@router.get('/clips/{identificador}')
def detalhe(identificador: str, leve: bool = False):
    """``leve``: quem abre é o celular; a resposta só sai com o vídeo leve dele pronto."""
    resposta = dados(identificador)
    if leve:
        review.leve(identificador)
    return resposta


@router.get('/clips/{identificador}/onda')
def onda(identificador: str):
    """Onda do áudio do original, para a linha do tempo da aba ③ Efeitos."""
    dados(identificador)
    resultado = review.onda(identificador)
    return {'por_segundo': resultado['por_segundo'], 'picos': resultado['picos']}


@router.get('/clips/{identificador}/original')
def original(identificador: str, leve: bool = False):
    dados(identificador)
    arquivo = review.leve(identificador) if leve else review.pasta(identificador)/'original.mp4'
    return MediaResponse(arquivo, media_type='video/mp4', headers={'Cache-Control': 'no-store'})


class Recorte(BaseModel):
    #: Trechos do original (início e fim, em s) em que um texto passa por trás da pessoa; o primeiro é o mais urgente.
    trechos: list[tuple[Annotated[float, Field(ge=0, allow_inf_nan=False)], Annotated[float, Field(gt=0, allow_inf_nan=False)]]] = Field(max_length=200)
    #: Tenta de novo depois de uma falha.
    de_novo: bool = False
    #: O enquadramento mudado na Revisão, ainda sem aplicar; ausente, o da execução.
    enquadramento: StudioConfigRequest | None = None


class Fala(BaseModel):
    """O que está na tela da Revisão, para o app escolher o lugar de cada palavra (estilo Fala na cena)."""
    legendas: list[Grupo] = Field(max_length=1000)
    inicio: float | None = Field(default=None, ge=0, allow_inf_nan=False)
    fim: float | None = Field(default=None, gt=0, allow_inf_nan=False)
    altura_legenda: float | None = Field(default=None, ge=5, le=95, allow_inf_nan=False)
    enquadramento: StudioConfigRequest | None = None


@router.post('/clips/{identificador}/fala')
def fala(identificador: str, pedido: Fala):
    """Onde cada palavra da legenda Fala na cena fica, como no vídeo final. Enquanto o app olha onde a pessoa está (uns segundos,
    na primeira vez), ``pronto`` vem falso e a tela pergunta de novo."""
    dados(identificador)
    try:
        return review.plano_da_fala(identificador, [g.model_dump(exclude_none=True) for g in pedido.legendas], pedido.inicio, pedido.fim,
                                    pedido.altura_legenda, pedido.enquadramento.model_dump() if pedido.enquadramento else None)
    except ValueError as erro:
        raise HTTPException(422, str(erro)) from erro


@router.post('/clips/{identificador}/pessoa')
def recortar_pessoa(identificador: str, pedido: Recorte):
    """Começa (ou continua) o recorte da pessoa nos trechos e conta como ele está. A tela pergunta de novo até acabar;
    se ela parar de perguntar, o recorte para."""
    base = dados(identificador)
    trechos = [(inicio, min(fim, base['duracao'])) for inicio, fim in pedido.trechos if inicio < min(fim, base['duracao'])]
    if not trechos:
        raise HTTPException(422, tr('efeitos.fora_do_corte'))
    base['config'] = review.config_da_edicao(base, pedido.enquadramento.model_dump() if pedido.enquadramento else None)
    return pessoa.pedir(review.pasta(identificador), base, trechos, pedido.de_novo)


@router.get('/clips/{identificador}/pessoa/{recorte}/{bloco}')
def bloco_da_pessoa(identificador: str, recorte: str, bloco: int, passo: Annotated[int, Query(ge=1, le=10)] = 1):
    """Um segundo do recorte, pequeno, para a prévia da tela (core/pessoa.bloco_da_previa)."""
    base = dados(identificador)
    try:
        conteudo = pessoa.bloco_da_previa(review.pasta(identificador), recorte, bloco, base['largura'], base['altura'], passo)
    except (OSError, ValueError, KeyError) as erro:
        raise HTTPException(404, tr('revisao.sem_base')) from erro
    return Response(gzip.compress(conteudo, 3), media_type='application/octet-stream',
                    headers={'Content-Encoding': 'gzip', 'Cache-Control': 'no-store'})


@router.post('/audios')
async def guardar_audio(request: Request, nome: str = Query(min_length=1, max_length=200)):
    """Guarda o áudio que a pessoa escolheu para o To Be Continued (o arquivo vem cru no corpo do pedido).

    A análise (FFmpeg e a busca da virada) leva segundos e roda à parte: aqui, ela parava o app inteiro.
    """
    import subprocess
    from core.execution import executar_comando
    conteudo = bytearray()
    async for pedaco in request.stream():
        if len(conteudo) <= efeitos.TAMANHO_MAXIMO_AUDIO:   # passou disso: lê o resto sem guardar, e a frase chega à tela
            conteudo += pedaco
    try:
        return await run_in_threadpool(efeitos.guardar_audio, nome, bytes(conteudo), lambda comando: executar_comando(
            comando, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=60))
    except ValueError as erro:
        raise HTTPException(422, str(erro)) from erro


@router.get('/audios/{identificador}')
def audio(identificador: str):
    """O áudio guardado, para a prévia do Editor tocar junto."""
    import re
    caminho = efeitos.pasta_audios() / identificador
    if not re.match(efeitos.AUDIO_VALIDO, identificador) or not caminho.is_file():
        raise HTTPException(404, tr('efeitos.audio_invalido'))
    efeitos.renovar_uso(caminho)
    return MediaResponse(caminho, media_type='audio/mpeg', headers={'Cache-Control': 'no-store'})


def executar(identificador, payload):
    try:
        review.aplicar(identificador, [g.model_dump(exclude_none=True) for g in payload.legendas], payload.revisao,
                       payload.enquadramento.model_dump() if payload.enquadramento else None,
                       inicio=payload.inicio, fim=payload.fim, titulo=payload.titulo,
                       altura_legenda=(payload.altura_legenda if 'altura_legenda' in payload.model_fields_set
                                       else ...),
                       efeitos=([e.model_dump(exclude_none=True) for e in payload.efeitos]
                                if payload.efeitos is not None else ...),
                       destaque_titulo=(payload.destaque_titulo if 'destaque_titulo' in payload.model_fields_set
                                        else ...))
    except Exception as erro:
        if isinstance(erro, ErroFFmpeg):
            registro.erro('ffmpeg', f'Revisão: {erro}\n{erro.detalhe}')
        elif isinstance(erro, (ErroEsperado, ValueError)):
            # Desfecho com frase clara para a tela: só o aviso, sem traceback.
            registro.aviso(registro.categoria_de(erro, 'app'), f'Revisão não aplicada: {erro}')
        else:
            registro.erro(registro.categoria_de(erro, 'app'), f'Revisão não aplicada: {erro}', erro)
        with lock:
            estado['erro'] = str(erro)
    finally:
        with lock:
            estado['executando'] = False
        liberar_manutencao()


@router.post('/clips/{identificador}')
def aplicar(identificador: str, payload: Edicao, tasks: BackgroundTasks):
    base = dados(identificador)
    try:
        inicio, fim = review.limites(base, payload.inicio, payload.fim)
        # Efeitos conferidos antes de começar: a frase do problema volta na hora, sem render.
        lista = base.get('efeitos', []) if payload.efeitos is None else [e.model_dump(exclude_none=True) for e in payload.efeitos]
        efeitos.validar(efeitos.ajustar(efeitos.normalizar(lista, base['duracao']), inicio, fim), inicio, fim)
    except ValueError as erro:
        raise HTTPException(422, str(erro)) from erro
    if not reservar_manutencao():
        raise HTTPException(409, tr('revisao.aguarde'))
    with lock:
        estado.update(executando=True, erro=None, id=identificador)
    tasks.add_task(executar, identificador, payload)
    return {'mensagem': tr('revisao.iniciada')}
