"""Onde uma gravação tem voz (ou outro som que importa) e onde é só silêncio.

O Modo Livre (core/livre.py) usa isto para tirar as pausas dos takes. Quem decide é o som, sem transcrever nada:
o detector de fala do Whisper acha a voz, e o volume segura o que não é fala mas faz parte do vídeo (uma risada,
uma palma, um objeto batendo na mesa). Só sai a pausa quieta de verdade, e com folga: o começo e o fim de cada
palavra ficam inteiros.
"""
import numpy as np

#: Amostras por segundo do áudio analisado (mono, 16 bits).
TAXA = 16000
#: Pausa mais curta que esta (s) é o ritmo normal da fala: fica.
PAUSA_MINIMA = .55
#: O que sobra de silêncio antes e depois de cada fala (s). Juntas, são a pausa que resta no lugar de cada corte.
FOLGA_ANTES, FOLGA_DEPOIS = .12, .20
#: Um som sem fala conta quando chega perto do volume da voz (dB) e dura pelo menos isto (s): respiração, clique e
#: chiado ficam de fora.
ABAIXO_DA_VOZ, ACIMA_DO_CHIADO, SOM_MINIMO = 14., 8., .16
_QUADRO = TAXA // 50   # 20 ms


def _falas(amostras):
    """[(início, fim)] em segundos de cada fala, pelo detector que o faster-whisper já traz."""
    from faster_whisper.vad import VadOptions, get_speech_timestamps
    opcoes = VadOptions(min_silence_duration_ms=200, min_speech_duration_ms=100, speech_pad_ms=0)
    return [(fala['start'] / TAXA, fala['end'] / TAXA)
            for fala in get_speech_timestamps(amostras.astype(np.float32) / 32768., opcoes)]


def _volumes(amostras):
    """O volume (dB) de cada quadro de 20 ms."""
    quadros = amostras[:len(amostras) // _QUADRO * _QUADRO].astype(np.float32).reshape(-1, _QUADRO) / 32768.
    return 20 * np.log10(np.sqrt((quadros ** 2).mean(axis=1)) + 1e-6)


def _sons(volumes, falas):
    """[(início, fim)] dos sons quase tão altos quanto a voz, com ou sem fala."""
    tempos = (np.arange(len(volumes)) + .5) * _QUADRO / TAXA
    na_fala = np.zeros(len(volumes), bool)
    for inicio, fim in falas:
        na_fala |= (tempos >= inicio) & (tempos <= fim)
    if not na_fala.any():
        return []
    limiar = max(np.median(volumes[na_fala]) - ABAIXO_DA_VOZ, np.percentile(volumes, 10) + ACIMA_DO_CHIADO)
    altos = np.concatenate([[False], volumes >= limiar, [False]])
    bordas = np.flatnonzero(altos[1:] != altos[:-1]) * _QUADRO / TAXA
    juntos = _juntar(list(zip(bordas[::2].tolist(), bordas[1::2].tolist(), strict=True)), .06)
    return [(inicio, fim) for inicio, fim in juntos if fim - inicio >= SOM_MINIMO - 1e-6]


def _juntar(trechos, distancia):
    """Os trechos em ordem, unindo os que estão a menos de ``distancia`` segundos."""
    juntos = []
    for inicio, fim in sorted(trechos):
        if juntos and inicio - juntos[-1][1] < distancia:
            juntos[-1] = (juntos[-1][0], max(juntos[-1][1], fim))
        else:
            juntos.append((inicio, fim))
    return juntos


def com_som(amostras, falas=_falas):
    """[(início, fim)] em segundos do que fica da gravação (``amostras``: int16, mono, 16 kHz).

    Sem nenhuma fala, ela fica inteira: é um take de mostrar alguma coisa, não um erro. Antes da primeira fala e
    depois da última, som nenhum segura a imagem: ali é a mão indo e voltando do botão de gravar.
    """
    duracao = len(amostras) / TAXA
    vozes = falas(amostras)
    if not vozes:
        return [(0., duracao)]
    grupos = _juntar(vozes + _sons(_volumes(amostras), vozes), PAUSA_MINIMA)
    com_voz = [n for n, (inicio, fim) in enumerate(grupos) if any(a < fim and b > inicio for a, b in vozes)]
    return [(max(0., inicio - FOLGA_ANTES), min(duracao, fim + FOLGA_DEPOIS))
            for inicio, fim in grupos[com_voz[0]:com_voz[-1] + 1]]
