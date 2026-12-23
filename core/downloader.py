import re
from core.textos import tr

import yt_dlp

from core import kick
from core.config import DATA_DIR
from core.plataformas import plataforma
from core.erros import ErroEsperado, com_motivo
from core import registro

#: Cópia do Node só do app, baixada na instalação (scripts/bootstrap.ps1). Não entra no PATH nem mexe no Node da pessoa.
NODE_DO_APP = DATA_DIR / 'tools' / 'node' / 'node.exe'


def com_node(opcoes: dict, url: str) -> dict:
    """As opções do yt-dlp com o programa que roda o JavaScript do player do YouTube (com o yt-dlp-ejs).

    Sem ele, o yt-dlp usa um caminho em que o YouTube recusa parte dos downloads (HTTP 403). Vale a
    cópia do app; sem ela (código-fonte, download que falhou), o que houver no PC. Nada disso é
    obrigatório: sem nenhum, o yt-dlp segue como antes. Só o YouTube usa.
    """
    if plataforma(url) != 'youtube':
        return opcoes
    programas = {'node': {'path': str(NODE_DO_APP)}} if NODE_DO_APP.is_file() else {'deno': {}, 'node': {}}
    return {**opcoes, 'js_runtimes': programas}


#: Verificação de robô do YouTube: bloqueio pela reputação do IP, não pelo vídeo. O texto do yt-dlp
#: usa o apóstrofo reto ou o tipográfico ("you're" / "you’re").
_BLOQUEIO_YOUTUBE = re.compile(r"confirm you.?re not a bot", re.I)


class BloqueioYoutube(ErroEsperado, ValueError):
    """O YouTube recusou esta rede. Tentar de novo na hora não adianta e pode prolongar o bloqueio.

    Desfecho esperado (aviso de fonte no errors.log, sem traceback) em qualquer ponto do pipeline;
    continua um ValueError para quem já tratava os links que não abrem.
    """

    def __init__(self):
        super().__init__(tr('link.youtube_bloqueado'), categoria='fonte')


def eh_bloqueio_youtube(erro) -> bool:
    return isinstance(erro, BloqueioYoutube) or bool(_BLOQUEIO_YOUTUBE.search(str(erro)))


def recusar_live(info: dict) -> None:
    """Lives não têm começo fixo nem links duráveis: a varredura só ouviria os minutos
    seguintes e os trechos sumiriam da janela da transmissão antes do corte."""
    if info.get('is_live') or info.get('live_status') in ('is_live', 'is_upcoming'):
        raise com_motivo(ValueError(tr('link.live')), 'video')


def extrair_info(opcoes: dict, url: str) -> dict:
    """``extract_info`` com mensagem legível quando o link não abre."""
    try:
        with yt_dlp.YoutubeDL(com_node(opcoes, url)) as ydl:
            return ydl.extract_info(url, download=False)
    except yt_dlp.utils.DownloadError as erro:
        texto = re.sub(r"\x1b\[[0-9;]*m", "", str(erro)).replace("ERROR: ", "").strip()
        if re.search(r"is (currently )?offline|not (currently )?live", texto, re.I):
            raise com_motivo(ValueError(tr('link.offline')), 'video') from erro
        if plataforma(url) == 'kick' and re.search(r"HTTP Error (403|404)", texto):
            raise com_motivo(ValueError(tr('link.kick_api')), 'video') from erro
        # Os casos mais comuns numa frase clara, no idioma da interface; os outros seguem com o
        # texto técnico. "Sign in to confirm you're not a bot" (YouTube) não é vídeo privado: vem antes.
        if eh_bloqueio_youtube(texto):
            raise BloqueioYoutube() from erro
        if re.search(r"does not exist|has been removed|no longer available|video (is )?unavailable|"
                     r"HTTP Error 404|not found", texto, re.I):
            raise com_motivo(ValueError(tr('link.inexistente')), 'video') from erro
        if re.search(r"private video|video is private|subscriber|members[- ]only|requires authentication", texto, re.I):
            raise com_motivo(ValueError(tr('link.privado')), 'video') from erro
        raise ValueError(tr('link.nao_abre', erro=texto[:300])) from erro


def _extrair(url_vod: str) -> dict:
    ydl_opts = {
        'noplaylist': True,
        'skip_download': True,
    }

    # Define o formato compatível para YouTube vs Twitch/Kick
    if plataforma(url_vod) == 'youtube':
        ydl_opts['format'] = 'best[ext=mp4]/best'
    else:
        ydl_opts['format'] = 'best'

    info = extrair_info(ydl_opts, url_vod)
    recusar_live(info)
    return info


def _url_video(info: dict) -> str:
    if info.get('url'):
        return info['url']
    # Mantém a prioridade do formato selecionado e, depois, dos melhores formatos.
    for formato in [*(info.get('requested_formats') or []), *reversed(info.get('formats') or [])]:
        if formato.get('url') and formato.get('vcodec') != 'none':
            return formato['url']
    raise com_motivo(ValueError(tr('link.sem_formatos')), 'video')


def _fontes_kick(url_vod: str, erro: Exception) -> tuple[str, str]:
    """Caminho alternativo para VODs da Kick que a API do yt-dlp não encontra."""
    if not kick.eh_vod_kick(url_vod):
        raise erro
    registro.atividade('fonte', "[Kick] A API não encontrou o VOD; buscando o link do vídeo na página.")
    return kick.fontes_pela_pagina(url_vod)


def obter_url_direta_cdn(url_vod: str) -> str:
    try:
        return _url_video(_extrair(url_vod))
    except ValueError as erro:
        return _fontes_kick(url_vod, erro)[1]


def obter_fontes_cdn(url_vod: str) -> tuple[str, str]:
    """(áudio, vídeo) de uma VOD da Twitch/Kick, numa única consulta.

    A Twitch oferece uma variante só de áudio (audio_only). Usá-la na varredura
    e na transcrição evita baixar o vídeo em alta resolução da VOD inteira só
    para medir volume. Sem essa variante, o áudio vem do próprio vídeo.
    """
    try:
        info = _extrair(url_vod)
    except ValueError as erro:
        return _fontes_kick(url_vod, erro)
    video = _url_video(info)
    so_audio = [f for f in info.get('formats') or []
                if f.get('url') and f.get('vcodec') == 'none' and f.get('acodec') not in (None, 'none')]
    if not so_audio:
        return video, video
    melhor = max(so_audio, key=lambda f: f.get('abr') or f.get('tbr') or 0)
    return melhor['url'], video
