"""Como uma execução terminou, para quem precisa decidir o que fazer depois (a fila de vídeos).

A tela continua lendo o status em texto; aqui o desfecho vem separado da frase, que muda com o idioma.
"""
import re
from dataclasses import dataclass, field

from core import registro
from core.config import estado_lock, estado_pipeline, formatar_tempo
from core.disco import eh_disco_cheio
from core.downloader import eh_bloqueio_youtube
from core.erros import ErroEsperado, ErroFFmpeg, causa_ffmpeg
from core.execution import ConexaoTravada, SemAvanco
from core.provedores import ErroProvedor
from core.textos import tr

CONCLUIDO, FALHOU, CANCELADO = 'concluido', 'falhou', 'cancelado'

#: Por que não saiu (ou não terminou). ``sem_cortes`` acompanha uma execução concluída: a análise foi até o
#: fim e não havia o que cortar. ``parcial`` acompanha uma que falhou só em parte: saíram cortes, mas faltaram
#: um ou mais, e a fila mostra o vídeo "Com problema" com a frase que diz quais.
SEM_CORTES = 'sem_cortes'
PARCIAL = 'parcial'
VIDEO = 'video'        # privado, apagado, ao vivo, arquivo movido, sem áudio: só este vídeo
REDE = 'rede'          # conexão que caiu ou link recusado: vale tentar de novo mais tarde
BLOQUEIO = 'bloqueio'  # o YouTube recusou esta rede: vale para todos os vídeos de lá
IA = 'ia'              # Ollama fechado, modelo ausente, chave, limite: vale para todos os que usam a IA
TRANSCRICAO = 'transcricao'  # chave, saldo ou limite da transcrição na nuvem: vale para todos os que têm fala
DISCO = 'disco'        # falta espaço: vale para todos
OUTRO = 'outro'

_REDE = re.compile(r"getaddrinfo|name resolution|failed to resolve|timed? ?out|connection (was )?(refused|reset|aborted)|"
                   r"unable to connect|network is unreachable|remote end closed|WinError 100\d\d|"
                   r"HTTP Error (403|429|5\d\d)", re.I)


@dataclass(frozen=True)
class Resultado:
    situacao: str
    #: Nomes dos cortes publicados na Galeria; numa falha no meio, os que ficaram prontos antes dela.
    cortes: list = field(default_factory=list)
    motivo: str | None = None
    #: A mesma frase mostrada na tela, no idioma da interface.
    mensagem: str = ''


def _causas(erro):
    vistos = set()
    while erro is not None and id(erro) not in vistos:
        vistos.add(id(erro))
        yield erro
        erro = erro.__cause__ or (None if erro.__suppress_context__ else erro.__context__)


def motivo_da_falha(erro):
    """O motivo pelo tipo do erro e pelas causas dele, da mais próxima da tela até a origem."""
    if eh_disco_cheio(erro):
        return DISCO
    for causa in _causas(erro):
        modulo = type(causa).__module__ or ''
        if getattr(causa, 'motivo', None):
            return causa.motivo
        if eh_bloqueio_youtube(causa):
            return BLOQUEIO
        if isinstance(causa, ErroProvedor) or modulo.startswith(('ollama', 'httpx')):
            return IA
        if isinstance(causa, (ConexaoTravada, SemAvanco, ConnectionError, TimeoutError)):
            return REDE
        if isinstance(causa, ErroFFmpeg) and causa_ffmpeg(causa.detalhe):
            return REDE
        if modulo.startswith('yt_dlp'):
            return REDE if _REDE.search(str(causa)) else VIDEO
    return OUTRO


def previsto(erro):
    """Se a falha já tem frase clara (link privado, arquivo movido, FFmpeg): no log, o traceback não ajuda."""
    return (isinstance(erro, (ErroEsperado, ErroFFmpeg, ConexaoTravada, FileNotFoundError, ValueError))
            or type(erro).__module__.startswith('yt_dlp'))


def detalhe_tecnico(erro):
    """O fim da saída do FFmpeg, que é o que explica a falha dele no log."""
    return f"\n{erro.detalhe[-1500:]}" if isinstance(erro, ErroFFmpeg) and erro.detalhe else ''


def pular_corte(rotulo, inicio, erro):
    """Anota um corte que falhou, para os outros seguirem. Com o disco cheio nenhum sairia: o erro sobe."""
    if eh_disco_cheio(erro):
        raise erro
    frase = f"{rotulo} não saiu: {erro}{detalhe_tecnico(erro)}"
    if isinstance(erro, ErroEsperado):
        registro.aviso(registro.categoria_de(erro), frase)
    else:
        registro.erro(registro.categoria_de(erro), frase, None if previsto(erro) else erro)
    with estado_lock:
        estado_pipeline['cortes_com_falha'] = [*estado_pipeline['cortes_com_falha'], {
            'inicio': inicio, 'momento': formatar_tempo(inicio), 'erro': str(erro)}]


#: Quantos momentos a frase cita; os outros viram um "+N" (todos aparecem em Detalhes da execução).
MOMENTOS_NA_FRASE = 5


def frase_parcial(prontos, falhas):
    """Quantos cortes saíram e em que ponto do vídeo estavam os que não saíram."""
    momentos = [falha['momento'] for falha in sorted(falhas, key=lambda falha: falha['inicio'])]
    a_mais = len(momentos) - MOMENTOS_NA_FRASE
    citados = ', '.join(momentos[:MOMENTOS_NA_FRASE]) + (f' (+{a_mais})' if a_mais > 0 else '')
    return tr('pipeline.parcial_um' if len(falhas) == 1 else 'pipeline.parcial_varios',
              prontos=prontos, total=prontos + len(falhas), momentos=citados)
