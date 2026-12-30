"""As palavras que a legenda não põe em frases separadas: o número com o que ele conta ("1 metro e 80", "30 por cento", "2 milhões de
inscritos"), a data ("15 de março") e o nome próprio ("Neymar Jr", "GTA VI", "Angra dos Reis").

A legenda não sabe o idioma da fala, então as regras valem em português e em inglês ao mesmo tempo. Elas só dizem onde é ruim cortar:
quem divide as frases (``core/subtitles.py`` e ``core/legenda_forte.py``) ainda separa numa pausa ou no fim da frase.
"""
from functools import lru_cache
import re

_ALGARISMOS = re.compile(r'(?:us\$|r\$|\$|€|£)?\d[\d.,]*(?:%|[a-z]{1,3})?')
_MOEDAS = {'r$', 'us$', '$', '€', '£'}
_MEIO = {'meio', 'meia', 'pouco', 'poucos', 'tanto', 'tantos'}
#: O que liga as partes de um nome ("Rio de Janeiro", "Call of Duty") e o que vem no fim dele.
_LIGA_NOME = {'de', 'da', 'do', 'das', 'dos', 'of'}
_FIM_DO_NOME = {'jr', 'sr', 'ii', 'iii', 'iv', 'v', 'vi', 'vii', 'viii', 'ix', 'x', 'xi', 'xii', 'xiii', 'xiv', 'xv', 'xvi'}


@lru_cache(maxsize=1)
def _listas():
    """(números por extenso, milhares, unidades, meses): as mesmas palavras que as cenas reconhecem, nos dois idiomas."""
    from core import cenas_fala as f, cenas_frases as g   # aqui dentro: as cenas usam a legenda
    def todas(*listas):
        return {palavra for lista in listas for por_idioma in lista.values() for palavra in por_idioma}
    extenso = {palavra: valor for por_idioma in f._UNIDADES.values() for palavra, valor in por_idioma.items()}
    vezes = {palavra: valor for por_idioma in f._VEZES.values() for palavra, valor in por_idioma.items()}
    unidades = todas(f._DINHEIRO, f._MEDIDA, f._OUTRAS, f._CONTADOS, g._TEMPO) | {'centavos', 'centavo', 'cents', 'percent', '%', 'vezes', 'times', 'day', 'week', 'month', 'year', 'second'}
    return extenso, vezes, unidades, todas(g._MESES)


def _numero(simples, i, colada):
    """A última palavra do número que começa em ``i`` ("dois mil e quinhentos", "R$ 50"), ou None."""
    extenso, vezes, *_ = _listas()
    total = len(simples)

    def algarismo(k):
        return k < total and bool(_ALGARISMOS.fullmatch(simples[k]))

    def numero(k):
        return k < total and (algarismo(k) or simples[k] in extenso or simples[k] in vezes)
    if simples[i] in _MOEDAS and algarismo(i + 1):
        i += 1
    elif not numero(i) and not (simples[i] == 'a' and i + 1 < total and simples[i + 1] in vezes):
        return None
    while i + 1 < total and colada(i):
        seguinte = simples[i + 1]
        dezena = 20 <= extenso.get(simples[i], 0) < 100 and 0 < extenso.get(seguinte, 0) < 10   # "twenty five"
        if seguinte in vezes or dezena or simples[i] in vezes and numero(i + 1):
            i += 1
        elif seguinte in ('e', 'and') and simples[i] in extenso.keys() | vezes.keys() and numero(i + 2) and colada(i + 1):
            i += 2
        else:
            break
    return i


def _com_o_que_conta(simples, i, colada):
    """A última palavra do que o número terminado em ``i`` conta ("reais", "metro e 80", "por cento", "de março"), ou None."""
    extenso, vezes, unidades, meses = _listas()

    def palavra(k):
        return simples[k] if k < len(simples) and all(colada(n) for n in range(i, k)) else ''
    if palavra(i + 1) == 'por' and palavra(i + 2) == 'cento':
        return i + 2
    if palavra(i + 1) == 'de' and (palavra(i + 2) in meses or vezes.get(simples[i], 0) >= 1e6 and palavra(i + 2)):
        return i + 2
    if palavra(i + 1) in ('e', 'and'):
        # "50 e poucos reais", "two and a half hours"
        meio = i + 2 if palavra(i + 2) in _MEIO else i + 3 if (palavra(i + 2), palavra(i + 3)) == ('a', 'half') else None
        return meio and (meio + 1 if palavra(meio + 1) in unidades else meio)
    if palavra(i + 1) not in unidades:
        return None
    fim = i + 1
    if palavra(fim) in ('foot', 'feet') and _ALGARISMOS.fullmatch(palavra(fim + 1)):
        return fim + 1
    if palavra(fim + 1) in ('e', 'and'):
        resto = palavra(fim + 2)
        if resto in _MEIO:
            return fim + 2
        if _ALGARISMOS.fullmatch(resto) or resto in extenso:
            fim = _numero(simples, fim + 2, colada)
            return fim + 1 if palavra(fim + 1) in unidades else fim
    return fim


def presas(textos):
    """Para cada palavra, menos a última: a seguinte tem que ficar na mesma frase?"""
    from core.cenas_fala import _simples
    from core.legenda_forte import forca, unidades as nomes
    simples = [_simples(texto) for texto in textos]
    saida = [False] * max(0, len(textos) - 1)

    def colada(i):
        """Sem pontuação entre a palavra ``i`` e a seguinte."""
        return i + 1 < len(textos) and textos[i][-1:] not in '.!?,;:'

    def prender(de, ate):
        saida[de:ate] = [True] * (ate - de)
    com_unidade, i = set(), 0
    while i < len(textos):
        fim = _numero(simples, i, colada)
        if fim is None:
            i += 1
            continue
        conta = _com_o_que_conta(simples, fim, colada)
        if conta:
            com_unidade.add(i)
        prender(i, conta or fim)
        i = (conta or fim) + 1
    for i, texto in enumerate(textos[:-1]):
        # O mês em inglês vem antes: "March 15".
        if colada(i) and texto[:1].isupper() and simples[i] in _listas()[3] and simples[i + 1].isdigit():
            prender(i, i + 1)

    def nome(i):
        return i < len(textos) and textos[i][:1].isupper() and forca(textos[i]) > 0
    for grupo in nomes(textos):
        prender(grupo[0], grupo[-1])
        ultima = grupo[-1]
        if not nome(ultima) or not colada(ultima):
            continue
        seguinte = simples[ultima + 1]
        if (textos[ultima + 1][:1].isupper() and seguinte in _FIM_DO_NOME) or (seguinte.isdigit() and ultima + 1 not in com_unidade):
            prender(ultima, ultima + 1)
        elif seguinte in _LIGA_NOME and textos[ultima + 1].islower() and colada(ultima + 1) and nome(ultima + 2):
            prender(ultima, ultima + 2)
    return saida
