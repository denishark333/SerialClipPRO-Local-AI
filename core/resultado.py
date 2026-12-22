"""Como uma execução terminou, para quem precisa decidir o que fazer depois (a fila de vídeos).

A tela continua lendo o status em texto; aqui o desfecho vem separado da frase, que muda com o idioma.
"""
import re
from dataclasses import dataclass, field

from core.disco import eh_disco_cheio
from core.downloader import eh_bloqueio_youtube
from core.erros import ErroFFmpeg, causa_ffmpeg
from core.execution import ConexaoTravada, SemAvanco
from core.provedores import ErroProvedor

CONCLUIDO, FALHOU, CANCELADO = 'concluido', 'falhou', 'cancelado'

#: Por que não saiu (ou não terminou). ``sem_cortes`` acompanha uma execução concluída: a análise foi até o
#: fim e não havia o que cortar.
SEM_CORTES = 'sem_cortes'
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
