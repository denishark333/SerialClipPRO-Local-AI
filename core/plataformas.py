"""De onde vem o vídeo: a regra fica aqui, num lugar só.

A plataforma sai do endereço do site (hostname), nunca de um pedaço do texto: um link da Twitch com
"youtube.com" num parâmetro continua sendo da Twitch, e "twitch.tv.example" não é da Twitch.
"""
import re
from typing import Literal
from urllib.parse import urlsplit

Plataforma = Literal['youtube', 'twitch', 'kick', 'outro', 'arquivo']

#: Domínios de cada plataforma; os subdomínios (www., m., music.) contam junto.
DOMINIOS = {
    'youtube': ('youtube.com', 'youtu.be'),
    'twitch': ('twitch.tv',),
    'kick': ('kick.com',),
}

_COM_ESQUEMA = re.compile(r'^[a-z][a-z0-9+.-]*://', re.I)


def _host(link: str) -> str:
    try:
        return (urlsplit(link).hostname or '').lower()
    except ValueError:
        return ''


def _plataforma_do_host(host: str):
    for nome, dominios in DOMINIOS.items():
        if any(host == dominio or host.endswith('.' + dominio) for dominio in dominios):
            return nome
    return None


def limpar_entrada(texto) -> str:
    """O vídeo como o usuário colou, pronto para usar: sem espaços e aspas nas pontas.

    Um link de plataforma conhecida colado sem o "https://" (como "youtube.com/watch?v=...") ganha o
    "https://": sem ele, o link seria procurado como arquivo no computador.
    """
    texto = str(texto or '').strip().strip('"').strip("'").strip()
    if texto and not _COM_ESQUEMA.match(texto) and _plataforma_do_host(_host('https://' + texto)):
        return 'https://' + texto
    return texto


def eh_link(entrada) -> bool:
    return limpar_entrada(entrada).lower().startswith(('http://', 'https://'))


def plataforma(entrada) -> Plataforma:
    """'youtube', 'twitch' ou 'kick'; 'outro' para links de outros sites; 'arquivo' para o que não é link."""
    entrada = limpar_entrada(entrada)
    if not eh_link(entrada):
        return 'arquivo'
    return _plataforma_do_host(_host(entrada)) or 'outro'
