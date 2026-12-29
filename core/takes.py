"""Junta os takes do Modo Livre num vídeo vertical só, sem os silêncios (core/livre.py).

Cada take passa sozinho: o som diz o que fica (core/silencio.py), a imagem sai já cortada, em pé (1080 x 1920) e em
SDR de 8 bits, e no fim os pedaços são emendados sem recomprimir a imagem. Os cortes caem sempre num quadro
inteiro do vídeo final, e o som é cortado exatamente nos mesmos pontos: por mais pausas que saiam, a boca e a voz
continuam juntas.
"""
import os
import statistics
import subprocess
import wave
from pathlib import Path

import numpy as np

from core import cores, montagem, planos, registro, rostos, silencio
from core.audio import ler_progresso
from core.erros import ErroFFmpeg
from core.execution import executar_comando, tem_trilha
from core.textos import tr

LARGURA, ALTURA = 1080, 1920
#: O vídeo final usa um destes: o do take mais rápido. Todos dividem o áudio (48 kHz) em quadros exatos.
FPS = (24, 25, 30, 50, 60)
TAXA_AUDIO = 48000
#: Volume que sobe e desce em cada ponta de pedaço (amostras, 5 ms): sem isto, a emenda estala.
RAMPA = TAXA_AUDIO // 200
#: Largura dividida pela altura a partir da qual o take conta como deitado: enchendo a tela, ele perderia as laterais.
DEITADO = .8
#: Quantos quadros do take deitado são olhados para achar a pessoa.
OLHADAS = 6


def fps_do_video(taxas):
    """O fps do vídeo final: o do take mais rápido, num dos valores de ``FPS`` (29,97 vira 30; câmera lenta, 60)."""
    maior = max(taxas, default=30.)
    return min(FPS, key=lambda fps: abs(fps - maior))


def em_quadros(trechos, fps, duracao):
    """Os trechos (s) em quadros do vídeo final: [(primeiro, último + 1)], sem sobra nem sobreposição."""
    total = max(1, round(duracao * fps))
    quadros = []
    for inicio, fim in trechos:
        a = max(round(inicio * fps), quadros[-1][1] if quadros else 0)
        b = min(round(fim * fps), total)
        if b > a:
            quadros.append((a, b))
    return quadros or [(0, total)]


def recorte_da_pessoa(largura, altura, quadros):
    """Num take deitado, o x do quadro em pé que acompanha a pessoa, ou None se ela não cabe nele.

    ``quadros``: os rostos (core/rostos.py) de cada quadro olhado. A pessoa precisa aparecer em pelo menos metade
    deles, e todos os rostos de tamanho parecido precisam caber: duas pessoas lado a lado ficam com o vídeo inteiro.
    """
    vistos = [[r for r in rosto if r['w'] >= .4 * max(x['w'] for x in rosto)] for rosto in quadros if rosto]
    if not vistos or len(vistos) * 2 < len(quadros):
        return None
    parte = (LARGURA / ALTURA) / (largura / altura)   # quanto da largura cabe no quadro em pé
    centro = statistics.median(max(rosto, key=lambda r: r['w'])['cx'] for rosto in vistos)
    esquerda = min(max(centro - parte / 2, 0.), 1. - parte)
    dentro = [all(r['x'] >= esquerda and r['x'] + r['w'] <= esquerda + parte for r in rosto) for rosto in vistos]
    if sum(dentro) < .8 * len(dentro):
        return None
    return round(esquerda * ALTURA * largura / altura / 2) * 2


def _enquadrar(caminho, largura, altura, duracao, execucao):
    """Como o take entra no quadro em pé: {} enche a tela; deitado, segue a pessoa ou entra inteiro."""
    if not largura or not altura or largura / altura <= DEITADO:
        return {}
    rodar = lambda comando, binario=False: executar_comando(  # noqa: E731
        comando, execucao=execucao, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=not binario, timeout=60)
    try:
        lidos = [planos.quadro(caminho, duracao * (n + .5) / OLHADAS, rodar, largura, altura) for n in range(OLHADAS)]
        recorte = recorte_da_pessoa(largura, altura, [rostos.detectar(q) if q is not None else [] for q in lidos])
    except (OSError, subprocess.SubprocessError, RuntimeError, ImportError) as erro:
        execucao.verificar()
        registro.aviso('rostos', f'[Modo Livre] Take deitado sem análise de rosto; entra inteiro: {erro}')
        recorte = None
    return {'inteiro': True} if recorte is None else {'recorte': recorte}


def _rodar(comando, execucao, **opcoes):
    resultado = executar_comando(['ffmpeg', '-y', '-nostats', *comando], execucao=execucao, stdout=subprocess.PIPE,
                                 stderr=subprocess.PIPE, text=True, **opcoes)
    if resultado.returncode:
        raise ErroFFmpeg(tr('livre.falhou'), resultado.stderr)


def _ler_wav(arquivo, canais):
    with wave.open(str(arquivo), 'rb') as wav:
        return np.frombuffer(wav.readframes(wav.getnframes()), np.int16).reshape(-1, canais)


def ouvir(caminho, duracao, pasta, numero, execucao):
    """O som do take: ([(início, fim)] do que fica, o arquivo com o áudio inteiro). Mudo, ele fica inteiro."""
    if not tem_trilha(caminho, 'a', execucao):
        return [(0., duracao)], None
    completo, mono = Path(pasta) / f'som_{numero}.wav', Path(pasta) / f'mono_{numero}.wav'
    # O áudio de um celular pode começar um instante depois da imagem: o silêncio do começo mantém os dois juntos.
    junto = 'aresample={}:async=1:first_pts=0'
    _rodar(['-i', str(caminho),
            '-map', '0:a:0', '-af', junto.format(TAXA_AUDIO), '-ac', '2', '-c:a', 'pcm_s16le', str(completo),
            '-map', '0:a:0', '-af', junto.format(silencio.TAXA), '-ac', '1', '-c:a', 'pcm_s16le', str(mono)], execucao)
    amostras = _ler_wav(mono, 1)[:, 0]
    mono.unlink(missing_ok=True)
    if not len(amostras):
        return [(0., duracao)], None
    return silencio.com_som(amostras), completo


def cortar_som(amostras, quadros, fps):
    """Só os ``quadros`` do áudio (n x 2, 48 kHz), com a ponta de cada pedaço suavizada."""
    por_quadro = TAXA_AUDIO // fps
    falta = quadros[-1][1] * por_quadro - len(amostras)
    if falta > 0:
        amostras = np.concatenate([amostras, np.zeros((falta, 2), np.int16)])
    rampa = np.linspace(0, 1, RAMPA, dtype=np.float32)[:, None]
    pedacos = []
    for a, b in quadros:
        pedaco = amostras[a * por_quadro:b * por_quadro].astype(np.float32)
        pedaco[:RAMPA] *= rampa
        pedaco[-RAMPA:] *= rampa[::-1]
        pedacos.append(pedaco.astype(np.int16))
    return np.concatenate(pedacos)


def filtro_do_take(quadros, fps, cor, enquadrado):
    """O filtro do FFmpeg que tira os silêncios do take e o deixa no tamanho do vídeo final."""
    ficam = '+'.join(f'between(n,{a},{b - 1})' for a, b in quadros)
    # Primeiro o fps constante (celular grava com fps variável), depois a escolha: cada quadro tem o seu instante.
    # A redução vem antes da cor: a conversão do HDR num vídeo 4K levava o dobro do tempo, com o mesmo resultado.
    escolha = (f"fps={fps}:start_time=0,tpad=stop_mode=clone:stop_duration=2,select='{ficam}',setpts=N/{fps}/TB,"
               f'scale={LARGURA}:{ALTURA}:force_original_aspect_ratio=increase:force_divisible_by=2,{cor}')
    return ';'.join(montagem.imagem(0, {'video': 0, 'cor': escolha, **enquadrado}, LARGURA, ALTURA, fps))


def _gravar_take(take, quadros, fps, destino, pasta, execucao, ao_progresso):
    total = sum(b - a for a, b in quadros) / fps
    progresso = Path(pasta) / 'progresso_take.txt'
    progresso.unlink(missing_ok=True)

    def acompanhar(_decorrido):
        lido = ler_progresso(progresso)
        if lido is not None:
            ao_progresso(min(1., lido / total))
    enquadrado = _enquadrar(take['caminho'], take['largura'], take['altura'], take['duracao'], execucao)
    filtro = filtro_do_take(quadros, fps, cores.filtro_do_arquivo(take['caminho']), enquadrado)
    _rodar(['-progress', str(progresso), '-i', str(take['caminho']), '-filter_complex', filtro, '-map', '[v0]', '-an',
            '-frames:v', str(sum(b - a for a, b in quadros)), '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '18',
            '-bf', '0', '-video_track_timescale', '90000', str(destino)], execucao, monitor=acompanhar, intervalo_monitor=1)


def juntar(ouvidos, fps, pasta, destino, execucao, ao_progresso=lambda numero, parte: None):
    """Grava em ``destino`` os takes emendados e devolve {'duracao', 'emendas'}.

    ``ouvidos``: por take, (take, quadros que ficam, áudio inteiro). ``emendas`` são os segundos em que um take
    encontra o próximo; as pausas tiradas dentro de um take não contam.
    """
    pasta, videos, emendas, quadros_ate_aqui = Path(pasta), [], [], 0
    som = pasta / 'som.wav'
    with wave.open(str(som), 'wb') as wav:
        wav.setnchannels(2)
        wav.setsampwidth(2)
        wav.setframerate(TAXA_AUDIO)
        for numero, (take, quadros, audio) in enumerate(ouvidos):
            execucao.verificar()
            video = pasta / f'take_{numero}.mp4'
            _gravar_take(take, quadros, fps, video, pasta, execucao, lambda parte, n=numero: ao_progresso(n, parte))
            videos.append(video)
            quantos = sum(b - a for a, b in quadros)
            amostras = cortar_som(_ler_wav(audio, 2), quadros, fps) if audio else np.zeros((quantos * TAXA_AUDIO // fps, 2), np.int16)
            wav.writeframes(amostras.tobytes())
            if audio:
                audio.unlink(missing_ok=True)
            quadros_ate_aqui += quantos
            emendas.append(round(quadros_ate_aqui / fps, 3))
            ao_progresso(numero, 1.)
    lista = pasta / 'takes.txt'
    lista.write_text(''.join(f"file '{video.name}'\n" for video in videos), encoding='utf-8')
    _rodar(['-f', 'concat', '-safe', '0', '-i', str(lista), '-i', str(som), '-map', '0:v:0', '-map', '1:a:0', '-c:v', 'copy',
            '-c:a', 'aac', '-b:a', '192k', '-movflags', '+faststart', os.fspath(destino)], execucao)
    for sobra in (*videos, som, lista, pasta / 'progresso_take.txt'):
        sobra.unlink(missing_ok=True)
    return {'duracao': emendas[-1], 'emendas': emendas[:-1]}
