"""Idioma falado na live, usado pelo Whisper e informado à curadoria."""
import re
from collections import Counter

#: Código do Whisper -> nome em português (para a curadoria e a interface).
IDIOMAS = {
    "pt": "português",
    "en": "inglês",
    "es": "espanhol",
    "fr": "francês",
    "de": "alemão",
    "it": "italiano",
    "ja": "japonês",
    "ko": "coreano",
    "auto": "detectado automaticamente",
}
PADRAO = "pt"

#: Palavras muito comuns na fala de cada idioma, para reconhecê-lo pela transcrição. Uma palavra que existe em
#: dois deles conta para os dois, e as outras desempatam.
COMUNS = {
    "pt": "não você uma eu isso tá mas pra muito com ele aqui então é o os que de",
    "en": "the and you is that it to of i this what in we was have",
    "es": "el los y una pero muy está eso yo con qué lo es aquí entonces la que de no",
    "fr": "le les est et je pas vous une dans des ça c on mais il la que de",
    "de": "und der die das ist ich nicht ein wir du es ja aber mit so",
    "it": "il che è non di sono una per questo gli ma la io mi ho",
}
_COMUNS = {codigo: frozenset(palavras.split()) for codigo, palavras in COMUNS.items()}
#: Escritas que só um dos idiomas usa: kana (japonês) e hangul (coreano).
_ESCRITAS = {"ja": re.compile("[\u3040-\u30ff]"), "ko": re.compile("[\uac00-\ud7af]")}
#: O mais provável precisa aparecer pelo menos tantas vezes, e com esta folga sobre o segundo.
MINIMO_RECONHECER, FOLGA_RECONHECER = 10, 1.3


def para_whisper(codigo):
    """Código para o Whisper; None deixa o modelo detectar o idioma de cada trecho."""
    return None if codigo == "auto" else codigo


def reconhecer(texto):
    """O código do idioma de ``texto``, ou None quando a fala é pouca, misturada ou de um idioma fora da lista."""
    letras = sum(1 for c in texto if c.isalpha())
    for codigo, escrita in _ESCRITAS.items():
        if len(escrita.findall(texto)) > max(MINIMO_RECONHECER, letras * .3):
            return codigo
    palavras = Counter(re.findall(r"[^\W\d_]+", texto.lower()))
    pontos = sorted(((sum(palavras[p] for p in comuns), codigo) for codigo, comuns in _COMUNS.items()), reverse=True)
    (primeiro, codigo), (segundo, _) = pontos[:2]
    return codigo if primeiro >= MINIMO_RECONHECER and primeiro >= segundo * FOLGA_RECONHECER else None


def nome(codigo):
    return IDIOMAS.get(codigo, codigo)
