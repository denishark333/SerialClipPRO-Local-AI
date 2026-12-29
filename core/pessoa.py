"""O recorte da pessoa, para o Texto animado passar por trás dela: MODNet (Apache 2.0) no onnxruntime, tudo neste PC.

O modelo olha só a parte do vídeo que aparece no corte (a webcam, o recorte vertical...) e dá, quadro a quadro, quanto
de cada ponto é da pessoa. O trabalho é dividido em blocos de um segundo, guardados na base da Revisão do corte
(``cache_revisao/<id>/pessoa``): mudar o efeito de lugar só recorta os segundos que faltam. A prévia da tela e o vídeo
final usam o mesmo recorte. Em volta de cada rosto, um segundo modelo tira a cadeira (core/recorte_cabeca.py).

Sem efeito que mexa no tempo, os blocos são do vídeo original da base; com velocidade, replay ou cenas que trocam
sozinhas, o Aplicar recorta o próprio vídeo que vai ser montado.
"""
from collections import namedtuple
from concurrent.futures import ThreadPoolExecutor
from fractions import Fraction
from functools import lru_cache, partial
import hashlib
from itertools import pairwise
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import threading
import time
import zipfile

import numpy as np
from PIL import Image, ImageFilter

from core import recorte_cabeca, registro
from core.composition import compor_video, modo_podcast
from core.config import BASE_DIR
from core.efeitos import duracao_final, no_corte, taxa_de_quadros, tem_tempo
from core.execution import PipelineCancelado, executar_comando
from core.linha_do_tempo import ALTURA, LARGURA, camadas
from core.texto_animado import por_tras

MODELO = BASE_DIR / 'assets' / 'modelos' / 'modnet' / 'modnet.onnx'
#: Muda quando o recorte muda de jeito: os blocos guardados antes deixam de valer.
VERSAO = 2
#: Lado menor do quadro lido do vídeo e da imagem que o modelo recebe, ampliada dele (em pontos; os lados em múltiplos de 32).
#: Medido em vídeos reais: com mais detalhe, ele perde pedaços do corpo, pisca mais e demora mais; com menos, ou sem ampliar, perde a
#: pessoa inteira quando ela se mexe depressa.
LADO, LADO_MODELO = 288, 352
#: Até quantos quadros por segundo o modelo olha; num vídeo de 60, um sim e um não (``_completar`` cuida dos outros).
QUADROS = 31
#: O modelo olha um quadro sim e um não, e ``_completar`` cuida dos outros enquanto pouca coisa muda (alguém falando para a câmera).
#: Um ponto muda com mais que ``MUDOU`` de diferença; com mudança em mais que ``QUIETO`` do tamanho da pessoa, o quadro do meio também é
#: olhado. Medido em vídeos reais: na fala o recorte sai igual; pular no meio de um movimento rápido estraga a borda.
MUDOU, QUIETO = 16, .2
#: Um braço que passa depressa às vezes faz o modelo perder a pessoa inteira por alguns quadros. Quando a parte dela na imagem cai
#: a menos disto do normal do trecho, o app tenta aquele quadro de novo nestes outros tamanhos.
QUEDA, OUTROS_LADOS = .85, (288, 416, 224)
#: Quadros vistos, de cada lado, que ajudam a decidir um ponto da imagem que não mudou.
VIZINHOS = 2
#: Quadros vistos a mais, de cada lado, só para achar o caminho do rosto: na emenda dos blocos ele é o mesmo.
ANTES_DO_ROSTO = recorte_cabeca.CADA + recorte_cabeca.SUAVE
#: O recorte dá a borda um pouco macia; esta faixa de opacidade vira de 0 a 1.
BORDA = (.2, .8)
#: Parte da área que precisa ser da pessoa, e em quantos quadros, para o trecho contar como "com pessoa".
PRESENCA, PRESENTE = .015, .25
#: Blocos recortados ao mesmo tempo: num processador com folga, dois terminam 25% antes (medido em 24 threads).
JUNTOS = 2 if (os.cpu_count() or 2) >= 12 else 1
#: Olhadas e arquivos do recorte feitos ao mesmo tempo: contas curtas, que não se atrapalham como os blocos.
LADO_A_LADO = max(1, min(4, (os.cpu_count() or 2) // 4))
#: Lado maior do recorte mandado para a prévia da tela, em pontos.
LADO_PREVIA = 320
#: Sem a tela perguntar há mais que isto (s), o recorte adiantado para: ela fechou ou o efeito saiu.
SEM_PEDIDO = 6
#: Recortes diferentes (enquadramentos, montagens) guardados em cada base.
GUARDADOS = 4

#: O estilo Fala na cena escolhe o lugar das palavras antes do recorte, com olhadas espalhadas: a grade delas (por segundo) e em
#: quantas colunas fica guardado onde a pessoa começa, de cima para baixo.
OLHADAS, COLUNAS = 2, 64
#: Com o recorte pronto, ele confere se as palavras de trás dão para ler: tantas vezes por segundo.
DE_PERTO = 6

#: O vídeo recortado: ``areas`` é [(início, fim, [(w, h, x, y) em px])] no tempo dele; ``taxa``: quadros por segundo.
Fonte = namedtuple('Fonte', 'video pasta taxa duracao areas')
#: Uma área num bloco: o primeiro quadro do vídeo e as máscaras, uma por quadro dele (0 a 255).
Faixa = namedtuple('Faixa', 'area primeiro quantos mascaras rostos presentes')
#: O que uma olhada viu numa área: o rosto maior (meio x, meio y e altura) e onde a pessoa começa em cada coluna (1: não está nela),
#: tudo em frações da área.
Vista = namedtuple('Vista', 'area rosto topos')

_calculando, _olhando, _trava = threading.Lock(), threading.Lock(), threading.Lock()


# ----------------------------------------------------------------------------------------------- o modelo

class Modelo:
    """A sessão do modelo, aberta no primeiro quadro e solta no fim do trabalho: parada, ela não ocupa memória."""

    def __init__(self):
        self.sessao, self.cabeca, self.trava = None, recorte_cabeca.Modelo(), threading.Lock()

    def __call__(self, imagem):
        """Quanto de cada ponto é da pessoa (0 a 1), para uma imagem RGB (altura x largura x 3, uint8)."""
        sessao = self.abrir()
        entrada = (imagem.astype(np.float32) / 127.5 - 1).transpose(2, 0, 1)[None]
        return sessao.run(None, {sessao.get_inputs()[0].name: entrada})[0][0, 0]

    def abrir(self):
        with self.trava:   # dois blocos ao mesmo tempo usam a mesma sessão
            if self.sessao is None:
                import onnxruntime
                opcoes = onnxruntime.SessionOptions()
                opcoes.log_severity_level = 3
                opcoes.intra_op_num_threads = max(1, min(8, (os.cpu_count() or 2) // 2))
                self.sessao = onnxruntime.InferenceSession(str(MODELO), opcoes, providers=['CPUExecutionProvider'])
        return self.sessao


def diagnostico():
    """Para o self-test do instalador, como ``rostos.diagnostico``: os dois modelos vieram no pacote e abrem nesta máquina?"""
    resultado = {'modelo': MODELO.is_file() and recorte_cabeca.MODELO.is_file(), 'carrega': False, 'erro': None}
    if resultado['modelo']:
        try:
            modelo = Modelo()
            modelo(np.zeros((64, 64, 3), np.uint8))
            modelo.cabeca(np.zeros((recorte_cabeca.LADO, recorte_cabeca.LADO, 3), np.uint8))
            resultado['carrega'] = True
        except Exception as erro:  # noqa: BLE001 - qualquer falha do onnxruntime vira diagnóstico
            resultado['erro'] = f'{type(erro).__name__}: {erro}'
    return resultado


# ------------------------------------------------------------------------------------------ o que recortar

def _area(recorte, largura, altura):
    """O recorte de uma camada em pixels inteiros e pares, dentro do vídeo."""
    w, h, x, y = recorte
    x, y = max(0, int(x)) & ~1, max(0, int(y)) & ~1
    return min(math.ceil(w) + 1 & ~1, largura - x & ~1), min(math.ceil(h) + 1 & ~1, altura - y & ~1), x, y


def areas_do_plano(config, largura, altura, perfil=None, dados=None):
    """Onde a pessoa pode estar, em px do vídeo: a webcam, quando há uma, ou tudo o que aparece no corte."""
    if modo_podcast(config) and perfil is None:
        return [(largura & ~1, altura & ~1, 0, 0)]
    do_video = [c for c in camadas(config, largura, altura, perfil, dados) if c['fonte'] == 'video']
    webcam = [c for c in do_video if c['nome'] == 'webcam']
    return list(dict.fromkeys(_area(c['recorte'], largura, altura) for c in webcam or do_video))


def _fonte(base, video, dados, areas, duracao, marca):
    executar = lambda comando: executar_comando(comando, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)  # noqa: E731
    taxa = Fraction(taxa_de_quadros(video, executar)).limit_denominator(1001)
    chave = hashlib.sha1(json.dumps([VERSAO, dados['largura'], dados['altura'], str(taxa), areas, marca], default=str).encode()).hexdigest()[:16]
    return Fonte(Path(video), Path(base) / 'pessoa' / chave, taxa, duracao, areas)


def fonte_do_original(base, dados, config=None, original=None):
    """O recorte feito no original da base, que vale para a prévia e para o Aplicar sem efeitos de tempo. ``original``: o vídeo que vai
    tomar o lugar dele, numa troca de cena do Modo Livre."""
    original = Path(original or Path(base) / 'original.mp4')
    areas = [(0, 1e9, areas_do_plano(config or dados['config'], dados['largura'], dados['altura']))]
    return _fonte(base, original, dados, areas, dados['duracao'], ['original', original.stat().st_size])


def fonte_do_corte(base, video, dados, config, segmentos, partes, do_original=None):
    """O recorte feito no vídeo já com os efeitos de tempo, ou com cenas que trocam de enquadramento sozinhas. ``do_original``: o tamanho
    do original da base, que muda quando uma cena do Modo Livre é trocada."""
    tamanho = dados['largura'], dados['altura']
    areas = ([(inicio, 1e9 if n == len(segmentos) - 1 else fim, areas_do_plano(config, *tamanho, perfil, (resto or [None])[0]))
              for n, (inicio, fim, perfil, *resto) in enumerate(segmentos)] if segmentos
             else [(0, 1e9, areas_do_plano(config, *tamanho))])
    return _fonte(base, video, dados, areas, duracao_final(partes),
                  [[list(parte) for parte in partes], segmentos, *([do_original] if do_original else [])])


def _passo(fonte):
    """De quantos em quantos quadros do vídeo o modelo olha."""
    return math.ceil(fonte.taxa / QUADROS)


def _total(fonte):
    return max(1, math.ceil(fonte.duracao * fonte.taxa))


def blocos_do_trecho(fonte, inicio, fim):
    """Os segundos do vídeo que cobrem de ``inicio`` a ``fim``."""
    ultimo = max(0, math.ceil(fonte.duracao) - 1)
    return range(min(ultimo, int(inicio)), min(ultimo, max(int(inicio), math.ceil(fim) - 1)) + 1)


# ------------------------------------------------------------------------------------------------ recortar

def _entrada(area):
    """(largura, altura) do quadro lido do vídeo para uma área."""
    escala = min(LADO / min(area[:2]), 1024 / max(area[:2]))
    return tuple(max(32, round(lado * escala / 32) * 32) for lado in area[:2])


def _olhar(quadro, modelo, lado=LADO_MODELO):
    """A máscara do quadro, no tamanho dele, com o modelo olhando uma imagem de ``lado`` pontos."""
    altura, largura = quadro.shape[:2]
    if lado == min(altura, largura):
        return modelo(quadro)
    tamanho = tuple(max(32, round(v * lado / min(altura, largura) / 32) * 32) for v in (largura, altura))
    mascara = modelo(np.asarray(Image.fromarray(quadro).resize(tamanho, Image.BICUBIC)))
    return np.asarray(Image.fromarray(mascara).resize((largura, altura), Image.BILINEAR))


def _ler(fonte, area, primeiro, ultimo):
    """Os quadros de ``primeiro`` até antes de ``ultimo``, só a área, no tamanho do modelo: (n, altura, largura, 3)."""
    w, h, x, y = area
    largura, altura = _entrada(area)
    # Um quarto de quadro antes: o arredondamento do tempo nunca pula o primeiro.
    inicio = max(0.0, float((primeiro - Fraction(1, 4)) / fonte.taxa))
    resultado = executar_comando(
        ['ffmpeg', '-v', 'error', '-ss', f'{inicio:.5f}', '-i', str(fonte.video), '-map', '0:v:0', '-vf',
         f'fps={fonte.taxa}:start_time=0,crop={w}:{h}:{x}:{y},scale={largura}:{altura}:flags=area', '-frames:v', str(ultimo - primeiro),
         '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=120)
    quadros = np.frombuffer(resultado.stdout, np.uint8)
    quadros = quadros[:len(quadros) // (largura * altura * 3) * largura * altura * 3].reshape(-1, altura, largura, 3)
    if not len(quadros):
        raise OSError((resultado.stderr or b'').decode('utf-8', 'replace').strip()[-300:] or 'sem quadros')
    faltam = ultimo - primeiro - len(quadros)
    return np.concatenate([quadros, np.repeat(quadros[-1:], faltam, 0)]) if faltam > 0 else quadros


def _so_os_que_mudam(olhar, brilho, base, primeiro, passo):
    """{quadro: a máscara dele} dos quadros da ``base`` (de ``passo`` em ``passo``) que o modelo precisou olhar. ``olhar``: faz a máscara
    de um. Um sim e um não, contando do começo do vídeo (``primeiro``: o número do primeiro quadro nele): blocos vizinhos pulam os
    mesmos."""
    prontas = {k: olhar(k) for n, k in enumerate(base) if n in (0, len(base) - 1) or (primeiro + k) // passo % 2 == 0}
    for antes, k, depois in zip(base, base[1:], base[2:], strict=False):
        if k not in prontas:
            pessoa = min((prontas[v] > .5).mean() for v in (antes, depois))
            if max((_diferenca(brilho[k], brilho[v]) > MUDOU).mean() for v in (antes, depois)) > QUIETO * pessoa:
                prontas[k] = olhar(k)
    return dict(sorted(prontas.items()))


def _insistir(quadros, mascaras, modelo):
    """As máscaras, com os quadros em que a pessoa sumiu de repente olhados de novo: fica a tentativa que mais combina com o
    normal do trecho."""
    parte = np.array([(m > .5).mean() for m in mascaras])
    normal = np.array([np.median(parte[max(0, k - 8):k + 9]) for k in range(len(parte))])
    for k in np.nonzero(parte < QUEDA * normal)[0]:
        falta = normal[k] - parte[k]
        for lado in OUTROS_LADOS:
            outra = _olhar(quadros[k], modelo, lado)
            if abs(normal[k] - (outra > .5).mean()) < falta:
                mascaras[k], falta = outra, abs(normal[k] - (outra > .5).mean())
            if falta < (1 - QUEDA) * normal[k]:
                break
    return mascaras


def _diferenca(a, b):
    """Quanto a imagem mudou entre dois quadros, em volta de cada ponto (0 a 255)."""
    return np.asarray(Image.fromarray(np.abs(a.astype(np.int16) - b).astype(np.uint8)).filter(ImageFilter.BoxBlur(2)), np.float32)


def _sem_piscar(mascaras, brilho):
    """Cada ponto vale a média dos quadros vizinhos em que a imagem ali é a mesma. Onde ela mudou (a pessoa se mexeu), vale só o
    próprio quadro."""
    soma, pesos = mascaras.copy(), np.ones_like(mascaras)
    for longe in range(1, VIZINHOS + 1):
        for k in range(len(mascaras) - longe):
            peso = np.exp(-(_diferenca(brilho[k], brilho[k + longe]) / 6) ** 2)
            for um, outro in ((k, k + longe), (k + longe, k)):
                soma[um] += peso * mascaras[outro]
                pesos[um] += peso
    return soma / pesos


def _firmar(mascaras, brilho):
    """Tira as piscadas e firma a borda."""
    return np.clip((_sem_piscar(mascaras, brilho) - BORDA[0]) / (BORDA[1] - BORDA[0]), 0, 1)


def _completar(vistos, mascaras, brilho):
    """As máscaras de todos os quadros, a partir das dos ``vistos`` pelo modelo. Num quadro do meio, cada ponto segue o
    vizinho em que a imagem dali é mais parecida: a borda de quem se mexe não fica dobrada."""
    todas = np.empty(brilho.shape, np.float32)
    todas[vistos] = mascaras
    for n, (a, b) in enumerate(pairwise(vistos)):
        for k in range(a + 1, b):
            de_antes, de_depois = (_diferenca(brilho[k], brilho[v]) for v in (a, b))
            depois = np.clip(.5 + 2 * (de_antes - de_depois) / (de_antes + de_depois + 6), 0, 1)
            todas[k] = mascaras[n] * (1 - depois) + mascaras[n + 1] * depois
    return todas


def _sem_a_cadeira(lidos, todos, vistos, mascaras, modelo):
    """As máscaras dos ``vistos`` com cada cabeça refeita de perto. ``todos``: os quadros que dizem para onde o rosto vai, com os que o
    bloco não usa e os que o modelo pulou. ``lidos``: {número do quadro no vídeo: imagem}."""
    cabeca = getattr(modelo, 'cabeca', None)
    if cabeca is None:
        return mascaras
    try:
        return recorte_cabeca.recortar(np.stack([lidos(k) for k in todos]), mascaras, cabeca, _sem_piscar, todos,
                                       [todos.index(k) for k in vistos])
    except Exception as erro:  # noqa: BLE001 - sem este olhar, vale o recorte do corpo
        registro.erro('rostos', f'Não deu para refazer a cabeça no recorte: {erro}', erro)
        return mascaras


def _rostos(quadros, mascaras):
    """[(quadro, meio x, meio y, altura)] do maior rosto, em fração da área, em três instantes do bloco. Sem rosto à vista
    (de lado, mãos na frente), vale o alto do recorte."""
    from core import rostos
    achados = []
    for k in sorted({0, len(quadros) // 2, len(quadros) - 1}):
        try:
            vistos = rostos.detectar(quadros[k][:, :, ::-1])
        except Exception:  # noqa: BLE001 - o detector não abre nesta máquina: o recorte sozinho basta
            vistos = []
        if vistos:
            maior = max(vistos, key=lambda r: r['h'])
            achados.append((k, maior['cx'], maior['y'] + maior['h'] / 2, maior['h']))
            continue
        cheia = mascaras[k] > .5
        linhas = np.nonzero(cheia.mean(1) > .05)[0]
        if len(linhas):
            alto = max(4, round(cheia.shape[0] * .12))
            faixa = cheia[linhas[0]:linhas[0] + 2 * alto]
            achados.append((k, float((np.nonzero(faixa)[1].mean() + .5) / cheia.shape[1]), float(min(1, (linhas[0] + alto) / cheia.shape[0])), .2))
    return achados


def _recortar_bloco(fonte, n, modelo, avisar):
    """Recorta um segundo do vídeo e guarda na pasta do recorte."""
    passo, faixas = _passo(fonte), []
    for inicio, fim, areas in fonte.areas:
        # Cada cena recorta só os quadros dela.
        cena = math.ceil(Fraction(inicio) * fonte.taxa), min(_total(fonte), math.ceil(Fraction(fim) * fonte.taxa))
        a, b = max(cena[0], math.ceil(n * fonte.taxa)), min(cena[1], math.ceil((n + 1) * fonte.taxa))
        # Uns quadros a mais de cada lado, dentro da cena: na emenda dos blocos vale a mesma conta do meio.
        sobra = VIZINHOS * passo
        faixas += [(area, a, b, max(cena[0], a - sobra), min(cena[1], b + sobra), cena) for area in areas if a < b]
    guardar, resumo, feitos, total = {}, [], 0, sum(math.ceil((ate - de) / passo) for *_, de, ate, _ in faixas) or 1
    for i, (area, a, b, de, ate, cena) in enumerate(faixas):
        antes = [k for k in range(de - ANTES_DO_ROSTO * passo, de, passo) if k >= cena[0]]
        depois = [k for k in range(ate - 1 + passo, ate + ANTES_DO_ROSTO * passo, passo) if k < cena[1]]
        comeco = min([de, *antes])
        lidos = _ler(fonte, area, comeco, max([ate - 1, *depois]) + 1)
        quadros = lidos[de - comeco:ate - comeco]
        brilho = quadros[:, :, :, 1]
        base = sorted({*range(0, ate - de, passo), ate - de - 1})

        def olhar(k, quadros=quadros):
            nonlocal feitos
            feitos += 1
            avisar(min(1.0, feitos / total))
            return _olhar(quadros[k], modelo)
        do_modelo = _so_os_que_mudam(olhar, brilho, base, de, passo)
        vistos = list(do_modelo)
        mascaras = _insistir(quadros[vistos], list(do_modelo.values()), modelo)
        firmes = _firmar(np.stack(mascaras).astype(np.float32), brilho[vistos])
        firmes = _sem_a_cadeira(lambda k: lidos[k - comeco], [*antes, *(de + k for k in base), *depois], [de + v for v in vistos],  # noqa: B023
                                firmes, modelo)
        firmes = _completar(vistos, firmes, brilho)[a - de:b - de]
        presentes = int(((firmes > .5).mean((1, 2)) >= PRESENCA).sum())
        guardar[f'm{i}'] = np.round(firmes * 255).astype(np.uint8)
        resumo.append({'area': area, 'primeiro': a, 'quantos': b - a, 'presentes': presentes, 'rostos': _rostos(quadros[a - de:b - de], firmes)})
    if not fonte.video.is_file():
        raise FileNotFoundError(fonte.video)   # a base foi apagada durante o recorte: a pasta dela não volta
    fonte.pasta.mkdir(parents=True, exist_ok=True)
    parcial = fonte.pasta / f'{n}.parcial.npz'
    np.savez_compressed(parcial, resumo=np.frombuffer(json.dumps(resumo).encode(), np.uint8), **guardar)
    os.replace(parcial, fonte.pasta / f'{n}.npz')


def pronto(fonte, n):
    """O bloco está guardado e inteiro? Um que ficou pela metade numa queda de energia é recortado de novo."""
    return zipfile.is_zipfile(fonte.pasta / f'{n}.npz')


def ler_bloco(pasta, n, com_mascaras=True):
    with np.load(Path(pasta) / f'{n}.npz', allow_pickle=False) as dados:
        return [Faixa(tuple(f['area']), f['primeiro'], f['quantos'], dados[f'm{i}'] if com_mascaras else None, f['rostos'], f['presentes'])
                for i, f in enumerate(json.loads(dados['resumo'].tobytes()))]


def preparar(fonte, blocos, modelo=None, avisar=lambda bloco, parte: None):
    """Recorta os blocos que faltam, ``JUNTOS`` de cada vez, e só um pedido destes no app inteiro: a prévia e o Aplicar nunca
    disputam o processador. ``avisar``: chamada com o bloco e quanto dele já foi (0 a 1)."""
    modelo, blocos = modelo or Modelo(), list(blocos)
    with ThreadPoolExecutor(JUNTOS) as fila:
        for k in range(0, len(blocos), JUNTOS):
            with _calculando:
                faltam = [n for n in blocos[k:k + JUNTOS] if not pronto(fonte, n)]
                list(fila.map(lambda n: _recortar_bloco(fonte, n, modelo, partial(avisar, n)), faltam))


#: Quanto (s) em volta de um segundo também entra na conta dele.
EM_VOLTA = .35


def aproveitar(fonte, origens):
    """Traz para o recorte da ``fonte`` o que já foi visto em outros vídeos iguais a ela, fora dos trechos em que eles são diferentes.
    ``origens``: [(a ``Fonte`` do outro, [(início, fim)] diferentes)]."""
    for outra, diferentes in origens:
        if outra.pasta == fonte.pasta or not outra.pasta.is_dir() or (outra.areas, outra.taxa) != (fonte.areas, fonte.taxa):
            continue
        igual = lambda a, b, dele=diferentes: all(b + EM_VOLTA <= de or a - EM_VOLTA >= ate for de, ate in dele)  # noqa: E731
        fonte.pasta.mkdir(parents=True, exist_ok=True)
        for arquivo in outra.pasta.glob('*.npz'):
            destino = fonte.pasta / arquivo.name
            if arquivo.stem.isdigit() and igual(int(arquivo.stem), int(arquivo.stem) + 1) and not destino.exists() and zipfile.is_zipfile(arquivo):
                shutil.copyfile(arquivo, destino.with_suffix('.parcial'))
                os.replace(destino.with_suffix('.parcial'), destino)
        delas = {k: v for k, v in _vistas_guardadas(outra).items() if igual(k / OLHADAS, k / OLHADAS)}
        if delas:
            (fonte.pasta / 'vistas.json').write_text(json.dumps({**delas, **_vistas_guardadas(fonte)}), encoding='utf-8')


def _sem_os_antigos(raiz, manter):
    """Guarda só os últimos recortes usados de uma base."""
    try:
        pastas = sorted((p for p in raiz.iterdir() if p.is_dir()), key=lambda p: p.stat().st_mtime, reverse=True)
    except OSError:
        return
    for pasta in pastas[GUARDADOS:]:
        if pasta != manter:
            shutil.rmtree(pasta, ignore_errors=True)


# ------------------------------------------------------------------------------ onde ela está, sem recortar

def _ver(quadro, area, modelo, detectar):
    """A ``Vista`` de um quadro; None sem o rosto de alguém. Só com um rosto à vista o corpo é olhado: num jogo sem webcam, a
    conta fica barata."""
    altura, largura = quadro.shape[:2]
    rostos = [r for r in detectar(quadro[:, :, ::-1]) if r['h'] * altura >= recorte_cabeca.MENOR_ROSTO * min(altura, largura)]
    if not rostos:
        return None
    maior = max(rostos, key=lambda r: r['h'])
    corpo = np.clip((_olhar(quadro, modelo) - BORDA[0]) / (BORDA[1] - BORDA[0]), 0, 1)
    cy = maior['y'] + maior['h'] / 2
    em_volta = corpo[int(max(0, cy - .15 * maior['h']) * altura):, :][:max(1, int(.3 * maior['h'] * altura)),
                     int(max(0, maior['cx'] - .15 * maior['h'] * altura / largura) * largura):][:, :max(1, int(.3 * maior['h'] * altura))]
    if not em_volta.size or em_volta.mean() < .5:
        return None   # um pôster ou um personagem: o recorte do corpo não vê ninguém ali
    if getattr(modelo, 'cabeca', None) is not None:
        corpo = recorte_cabeca.recortar(quadro[None], corpo[None], modelo.cabeca, lambda mascaras, _: mascaras, detectar=lambda _: rostos)[0]
    return Vista(area, [round(float(v), 4) for v in (maior['cx'], cy, maior['h'])], _topos(corpo > .5))


def _topos(corpo):
    """Onde a pessoa começa em cada coluna, de cima para baixo (fração da altura; 1: não está nela)."""
    altura = len(corpo)
    # Uma coluna começa onde a pessoa continua por alguns pontos: uma migalha solta não conta.
    cheio = np.asarray(Image.fromarray(np.uint8(corpo) * 255).resize((COLUNAS, altura), Image.BOX)) > 127
    seguido = max(2, altura // 40)
    firme = np.stack([np.pad(cheio, ((0, seguido), (0, 0)))[k:k + altura] for k in range(seguido)]).all(0)
    return [round(float(v), 4) for v in np.where(firme.any(0), firme.argmax(0) / altura, 1.0)]


def de_perto(fonte, inicio, fim):
    """[(instante, [``Vista``])] entre ``inicio`` e ``fim`` (s), tiradas do recorte já pronto, ``DE_PERTO`` por segundo; None se falta
    algum bloco dele."""
    achadas = []
    for n in blocos_do_trecho(fonte, inicio, fim):
        arquivo = fonte.pasta / f'{n}.npz'
        try:
            do_bloco = _do_bloco(arquivo, arquivo.stat().st_mtime_ns, fonte.taxa)
        except (OSError, ValueError, KeyError, zipfile.BadZipFile):
            return None
        achadas += [(t, vistas) for t, vistas in do_bloco if inicio <= t < fim]
    return achadas


@lru_cache(maxsize=1200)
def _do_bloco(arquivo, _, taxa):
    quadros = {}
    for f in ler_bloco(arquivo.parent, arquivo.stem):
        passo = max(1, round(taxa / DE_PERTO))
        for k in range(min(passo // 2, f.quantos - 1), f.quantos, passo):
            vistas, corpo = quadros.setdefault(f.primeiro + k, []), f.mascaras[k] > 127
            if f.rostos and corpo.mean() >= PRESENCA:
                quando = [r[0] for r in f.rostos]
                vistas.append(Vista(f.area, [float(np.interp(k, quando, [r[j] for r in f.rostos])) for j in (1, 2, 3)], _topos(corpo)))
    return [(float(q / taxa), vistas) for q, vistas in sorted(quadros.items())]


def _vistas_guardadas(fonte):
    try:
        salvas = json.loads((fonte.pasta / 'vistas.json').read_text(encoding='utf-8'))
        return {int(k): [Vista(tuple(area), rosto, topos) for area, rosto, topos in dela] for k, dela in salvas.items()}
    except (OSError, ValueError):
        return {}


def olhadas(fonte, trechos):
    """Os instantes olhados em cada trecho [(início, fim)], em ``OLHADAS`` por segundo do vídeo: um por segundo, no meio dele."""
    ultimo, instantes = max(0, math.ceil(fonte.duracao * OLHADAS) - 1), set()
    for a, b in trechos:
        partes = max(1, round(b - a))
        instantes |= {min(ultimo, int((a + (b - a) * (k + .5) / partes) * OLHADAS)) for k in range(partes)}
    return sorted(instantes)


def vistas(fonte, trechos, avisar=lambda parte: None, modelo=None):
    """{instante (em ``OLHADAS`` por segundo): [``Vista``]} de cada olhada dos trechos; as que faltam são feitas agora e guardadas
    com o recorte."""
    from core.rostos import detectar
    with _olhando:
        prontas = _vistas_guardadas(fonte)
        faltam = [k for k in olhadas(fonte, trechos) if k not in prontas]
        if faltam:
            modelo, espacada, feitas = modelo or Modelo(), fonte._replace(taxa=Fraction(OLHADAS)), 0
            for inicio, fim, areas in fonte.areas:
                da_cena = [k for k in faltam if inicio <= k / OLHADAS < fim]
                # Vizinhos numa leitura só: abrir o vídeo a cada olhada sairia mais caro.
                grupos = [[]]
                for k in da_cena:
                    if grupos[-1] and k - grupos[-1][-1] > 4:
                        grupos.append([])
                    grupos[-1].append(k)
                for area in areas:
                    for grupo in filter(None, grupos):
                        quadros = _ler(espacada, area, grupo[0], grupo[-1] + 1)
                        with ThreadPoolExecutor(LADO_A_LADO) as fila:
                            vistos = fila.map(lambda k: _ver(quadros[k - grupo[0]], area, modelo, detectar), grupo)  # noqa: B023
                            for k, vista in zip(grupo, vistos, strict=True):
                                prontas.setdefault(k, []).extend([vista] if vista else [])
                                feitas += 1 / len(areas)
                                avisar(min(1.0, feitas / len(faltam)))
            for k in faltam:
                prontas.setdefault(k, [])
            if not fonte.video.is_file():
                raise FileNotFoundError(fonte.video)
            fonte.pasta.mkdir(parents=True, exist_ok=True)
            parcial = fonte.pasta / 'vistas.parcial.json'
            parcial.write_text(json.dumps(prontas), encoding='utf-8')
            os.replace(parcial, fonte.pasta / 'vistas.json')
        return prontas


_olhares = {}


def vistas_adiantadas(fonte, trechos):
    """As ``vistas`` para a prévia da tela, sem fazê-la esperar: ({instante: [``Vista``]}, quanto já foi, falhou). As que faltam são
    feitas em segundo plano, e a tela pergunta de novo."""
    prontas = _vistas_guardadas(fonte)
    if all(k in prontas for k in olhadas(fonte, trechos)):
        _olhares.pop(fonte.pasta, None)
        return prontas, 1.0, False
    with _trava:
        atual = _olhares.get(fonte.pasta)
        if atual is None:
            atual = _olhares[fonte.pasta] = {'parte': 0.0, 'falhou': False}

            def olhar():
                try:
                    vistas(fonte, trechos, lambda parte: atual.update(parte=parte))
                    _olhares.pop(fonte.pasta, None)
                except Exception as erro:  # noqa: BLE001 - sem saber onde a pessoa está, a legenda fica na frente
                    atual['falhou'] = True
                    registro.erro('rostos', f'Não deu para ver onde a pessoa está: {erro}', erro)
            threading.Thread(target=olhar, name='onde-a-pessoa-esta', daemon=True).start()
    return prontas, min(.99, atual['parte']), atual['falhou']


# ---------------------------------------------------------------------------------- quem é e onde está

def tem_pessoa(faixas):
    """A pessoa aparece no trecho (as ``Faixa`` dos blocos dele)?"""
    total = sum(f.quantos for f in faixas)
    return total > 0 and sum(f.presentes for f in faixas) >= PRESENTE * total


def _na_tela(config, largura, altura, ponto, perfil=None, dados=None):
    """Um ponto do vídeo (px) em % da tela do corte; None se ele não aparece nela."""
    for camada in reversed(camadas(config, largura, altura, perfil, dados)):
        if camada['fonte'] != 'video':
            continue
        (w, h, x, y), (cw, ch, cx, cy) = camada['recorte'], camada['caixa']
        if x <= ponto[0] <= x + w and y <= ponto[1] <= y + h:
            # Uma imagem que acompanha o rosto deixa ele sempre no meio.
            na_largura = LARGURA / 2 if camada.get('movimento') else cx + (ponto[0] - x) / w * cw
            return na_largura / LARGURA * 100, (cy + (ponto[1] - y) / h * ch) / ALTURA * 100
    return None


def cabeca(fonte, faixas, config, largura, altura, inicio, fim, segmentos=None):
    """O meio da cabeça na tela do corte, {'x', 'y'} em %, no trecho; None se não achar. No Podcast a tela troca de pessoa
    sozinha: fica a altura padrão."""
    if modo_podcast(config):
        return None
    pontos = []
    for faixa in faixas:
        w, h, x, y = faixa.area
        for quadro, cx, cy, tamanho in faixa.rostos:
            t = float((faixa.primeiro + quadro) / fonte.taxa)
            perfil, dados = next(((p, (r or [None])[0]) for a, b, p, *r in segmentos or () if a <= t < b), (None, None))
            na_tela = _na_tela(config, largura, altura, (x + cx * w, y + cy * h), perfil, dados)
            if na_tela:
                pontos.append((inicio - .1 <= t <= fim + .1, tamanho * h, na_tela))
    pontos = [p for p in pontos if p[0]] or pontos
    if not pontos:
        return None
    x, y = (float(np.median([ponto[eixo] for _, _, ponto in pontos])) for eixo in (0, 1))
    return {'x': round(min(100, max(0, x)), 1), 'y': round(min(100, max(0, y)), 1)}


# --------------------------------------------------------------------------------------- adiantado, na tela

_pedidos = {}
_parcial = {}
_falhas = {}
_fio = None


def _trabalhar():
    """Recorta, em segundo plano, o que a tela pediu por último, enquanto ela continuar perguntando."""
    global _fio
    modelo = Modelo()
    while True:
        with _trava:
            agora = time.monotonic()
            for pasta in [p for p, (_, _, quando) in _pedidos.items() if agora - quando > SEM_PEDIDO]:
                del _pedidos[pasta]
            proximo = next(((fonte, faltam) for fonte, blocos, _ in reversed(_pedidos.values()) if fonte.pasta not in _falhas
                            for faltam in [[n for n in blocos if not pronto(fonte, n)][:JUNTOS]] if faltam), None)
            if proximo is None:
                _fio = None
                return
        fonte, faltam = proximo
        try:
            preparar(fonte, faltam, modelo, lambda n, parte, pasta=fonte.pasta: _parcial.update({(pasta, n): parte}))
        except Exception as erro:  # noqa: BLE001 - sem o recorte, o texto passa só na frente
            _falhas[fonte.pasta] = str(erro)
            registro.erro('rostos', f'Não deu para recortar a pessoa: {erro}', erro)
        finally:
            for n in faltam:
                _parcial.pop((fonte.pasta, n), None)


def pedir(base, dados, trechos, de_novo=False):
    """O andamento do recorte de cada trecho [(início, fim)] (s do original); começa, em segundo plano, o que falta."""
    global _fio
    fonte = fonte_do_original(base, dados)
    if de_novo:
        _falhas.pop(fonte.pasta, None)
    blocos = list(dict.fromkeys(n for trecho in trechos for n in blocos_do_trecho(fonte, *trecho)))
    faltam = [n for n in blocos if not pronto(fonte, n)]
    falhou = fonte.pasta in _falhas
    if faltam and not falhou:
        with _trava:
            _pedidos.pop(fonte.pasta, None)   # volta como o último: é o que a pessoa está vendo agora
            _pedidos[fonte.pasta] = (fonte, blocos, time.monotonic())
            if _fio is None:
                _sem_os_antigos(fonte.pasta.parent, fonte.pasta)
                _fio = threading.Thread(target=_trabalhar, name='recorte-da-pessoa', daemon=True)
                _fio.start()
    andamento = []
    for inicio, fim in trechos:
        dele = blocos_do_trecho(fonte, inicio, fim)
        completo = all(pronto(fonte, n) for n in dele)
        faixas = [f for n in dele for f in ler_bloco(fonte.pasta, n, com_mascaras=False)] if completo else []
        andamento.append({
            'pronto': completo, 'blocos': list(dele),
            'progresso': round(sum(1.0 if pronto(fonte, n) else _parcial.get((fonte.pasta, n), 0.0) for n in dele) / len(dele), 3),
            'pessoa': tem_pessoa(faixas) if completo else None,
            'cabeca': cabeca(fonte, faixas, dados['config'], dados['largura'], dados['altura'], inicio, fim) if completo else None})
    return {'recorte': fonte.pasta.name, 'prontos': [n for n in blocos if pronto(fonte, n)], 'falhou': falhou, 'trechos': andamento,
            'taxa': float(fonte.taxa), 'passo': _passo(fonte)}


def bloco_da_previa(base, recorte, n, largura, altura, passo=1):
    """Um bloco pequeno, para a prévia: 4 bytes com o tamanho do cabeçalho, ele (JSON) e as máscaras, um byte por ponto,
    de ``passo`` em ``passo`` quadros."""
    if not re.fullmatch(r'[0-9a-f]{16}', recorte):
        raise ValueError(recorte)
    cabecalho, corpo = [], []
    for faixa in ler_bloco(Path(base) / 'pessoa' / recorte, n):
        alto, largo = faixa.mascaras.shape[1:]
        escala = min(1, LADO_PREVIA / max(alto, largo))
        tamanho = round(largo * escala), round(alto * escala)
        escolhidas = faixa.mascaras[::passo]
        corpo += [np.asarray(Image.fromarray(m).resize(tamanho, Image.BILINEAR)).tobytes() for m in escolhidas]
        w, h, x, y = faixa.area
        cabecalho.append({'primeiro': faixa.primeiro, 'quadros': len(escolhidas), 'largura': tamanho[0], 'altura': tamanho[1],
                          'area': {'x': x / largura * 100, 'y': y / altura * 100, 'width': w / largura * 100, 'height': h / altura * 100}})
    texto = json.dumps(cabecalho).encode()
    return len(texto).to_bytes(4, 'little') + texto + b''.join(corpo)


# ------------------------------------------------------------------------------------------ no vídeo final

def _gravar_trilha(destino, fonte, inicio, fim, largura, altura):
    """Grava em ``destino`` as máscaras de ``inicio`` a ``fim`` na taxa do vídeo, só o pedaço dele que tem recorte.
    Devolve (instante do primeiro quadro, (w, h, x, y) do pedaço); None se não há o que gravar."""
    primeiro = math.floor(Fraction(inicio) * fonte.taxa)
    faixas = [f for n in blocos_do_trecho(fonte, inicio, fim) for f in ler_bloco(fonte.pasta, n)]
    if not faixas:
        return None
    x, y = min(f.area[2] for f in faixas), min(f.area[3] for f in faixas)
    w, h = max(f.area[0] + f.area[2] for f in faixas) - x, max(f.area[1] + f.area[3] for f in faixas) - y
    ultimo = max(f.primeiro + f.quantos for f in faixas)
    comando = ['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'gray', '-s', f'{w}x{h}', '-r', str(fonte.taxa), '-i', '-',
               '-c:v', 'ffv1', '-g', '1', str(destino)]
    janela = {'creationflags': subprocess.CREATE_NO_WINDOW} if os.name == 'nt' else {}
    with subprocess.Popen(comando, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, **janela) as processo:
        try:
            for quadro in range(primeiro, min(ultimo, math.ceil(Fraction(fim) * fonte.taxa) + 1)):
                # Todas as áreas do quadro, no lugar de cada uma.
                tela = np.zeros((h, w), np.uint8)
                for f in faixas:
                    if f.primeiro <= quadro < f.primeiro + f.quantos:
                        fw, fh, fx, fy = f.area
                        parte = tela[fy - y:fy - y + fh, fx - x:fx - x + fw]
                        np.maximum(parte, np.asarray(Image.fromarray(f.mascaras[quadro - f.primeiro]).resize((fw, fh), Image.BICUBIC)), out=parte)
                processo.stdin.write(tela.tobytes())
        except OSError:
            pass   # o FFmpeg fechou antes: o motivo vem no fim
        erro = processo.communicate()[1]
    if processo.returncode:
        raise OSError(erro.decode('utf-8', 'replace').strip()[-300:])
    return float(primeiro / fonte.taxa), (w, h, x, y)


def _so_na_janela(segmentos, inicio, fim):
    """As cenas entre ``inicio`` e ``fim``, com o tempo contado de ``inicio``."""
    if not segmentos:
        return None
    dentro = []
    for n, (a, b, perfil, *resto) in enumerate(segmentos):
        b = math.inf if n == len(segmentos) - 1 else b
        if b <= inicio or a >= fim:
            continue
        dados, corta = (resto or [None])[0], max(0.0, inicio - a)
        if corta and (dados or {}).get('caminho'):
            recuar = lambda pontos: [(t - corta, valor) for t, valor in pontos]  # noqa: B023, E731
            caminho = dados['caminho']
            dados = {**dados, 'caminho': {lado: recuar(pontos) for lado, pontos in caminho.items()} if isinstance(caminho, dict) else recuar(caminho)}
        dentro.append((max(0.0, a - inicio), min(b, fim) - inicio, perfil, dados))
    return dentro


def no_video(pasta, janelas, fonte, config, dados, segmentos, camera, deslocamento, primeira_entrada):
    """O recorte pronto para entrar no filtro do corte: (arquivos para o ``-i``, filtros, quando ele vale) ou None.

    ``janelas``: [(início, fim)] no tempo da ``fonte``; ``deslocamento``: quanto somar para virar o tempo do corte. As
    máscaras passam pela mesma montagem e pela mesma câmera (zoom e tremor) da imagem, então encaixam nela."""
    largura, altura = dados['largura'], dados['altura']
    entradas, filtros, quando, rotulos = [], [], [], []
    arquivos = [Path(pasta) / f'pessoa_{n}.mkv' for n in range(len(janelas))]
    with ThreadPoolExecutor(LADO_A_LADO) as fila:
        trilhas = list(fila.map(lambda arquivo, janela: _gravar_trilha(arquivo, fonte, *janela, largura, altura), arquivos, janelas))
    for n, ((_, fim), arquivo, trilha) in enumerate(zip(janelas, arquivos, trilhas, strict=True)):
        if not trilha:
            continue
        primeiro, (w, h, x, y) = trilha
        # O corte recomeça a contar os quadros do zero: o instante vai para a mesma grade.
        entra = round(float(Fraction(primeiro + deslocamento) * fonte.taxa)) / float(fonte.taxa)
        da_pessoa = {**config, 'so_a_pessoa': True}
        if config.get('zoom_da_fala'):
            # Só os zooms que chegam nesta janela: com todos em todas, o filtro crescia com o quadrado do tamanho do vídeo.
            zooms = [z for z in config['zoom_da_fala']['zooms'] if z['inicio'] < fim + deslocamento + 1]
            da_pessoa['zoom_da_fala'] = {**config['zoom_da_fala'], 'zooms': zooms, 'desde': entra}
        montagem, _ = compor_video(da_pessoa, largura, altura, '', _so_na_janela(segmentos, entra, fim + deslocamento + 1))
        # Os nomes dos passos da montagem já existem no filtro da imagem: aqui eles ganham outro começo.
        montagem = re.sub(r'\[([^\[\]]+)\]', lambda nome: f'[pes{n}_{"entra" if nome[1] == "0:v" else nome[1]}]', montagem)  # noqa: B023
        # No fim, um terço de quadro antes: cada quadro da imagem encontra a máscara dele, e não a anterior.
        filtros.append(f'[{primeira_entrada + len(entradas)}:v]format=gray,pad={largura}:{altura}:{x}:{y}:black,setsar=1[pes{n}_entra];{montagem};'
                       f'[pes{n}_v_final]format=gray,setpts=PTS+{entra:.5f}/TB{camera},setpts=PTS-{float(1 / fonte.taxa) / 3:.5f}/TB,'
                       f"format=gray,lut=c0='clip((val-20)*1.2,0,255)'[pes{n}]")
        entradas.append(arquivo)
        rotulos.append(f'[pes{n}]')
        quando.append(f'between(t,{entra:.3f},{fim + deslocamento:.3f})')
    if not entradas:
        return None
    filtros.append(''.join(rotulos) + (f'interleave=nb_inputs={len(rotulos)}' if len(rotulos) > 1 else 'null') + '[pessoa]')
    return entradas, ';'.join(filtros), '+'.join(quando)


def filtro_por_tras(texto, quando):
    """Sufixo do filtro da imagem: o ``texto`` (filtro do que fica atrás) entre ela e a pessoa recortada."""
    return (f',split=2[pes_fundo][pes_imagem];[pes_fundo]null{texto}[pes_texto];[pes_imagem][pessoa]alphamerge[pes_frente];'
            f"[pes_texto][pes_frente]overlay=format=yuv420:enable='{quando}',format=yuv420p")


def fonte_do_aplicar(base, video, dados, config, segmentos, partes, inicio, lista=(), original=None):
    """A ``Fonte`` que serve ao corte e quanto somar ao tempo dele para virar o dela: o original da base, que já pode estar
    recortado pela prévia, ou o próprio vídeo que vai ser montado, com velocidade, replay ou cenas que trocam sozinhas."""
    if not segmentos and not tem_tempo(lista):
        return fonte_do_original(base, dados, config, original), inicio
    tamanho = Path(original or Path(base) / 'original.mp4').stat().st_size
    return fonte_do_corte(base, video, dados, config, segmentos, partes, tamanho), 0.0


def _juntas(janelas):
    """As janelas em ordem, com as que se cruzam ou quase se encostam numa só: cada instante tem um recorte."""
    saida = []
    for a, b in sorted(janelas):
        if saida and a - saida[-1][1] < .5:
            saida[-1] = (saida[-1][0], max(b, saida[-1][1]))
        else:
            saida.append((a, b))
    return saida


def recortar_trechos(fonte, trechos, avisar=lambda parte: None):
    """Recorta os segundos que cobrem os ``trechos`` [(início, fim)] da fonte. ``avisar``: chamada com quanto do total já foi (0 a 1)."""
    blocos = list(dict.fromkeys(n for trecho in trechos for n in blocos_do_trecho(fonte, *trecho)))
    feito = dict.fromkeys(blocos, 0.0)

    def andou(bloco, parte):
        feito[bloco] = parte
        avisar(sum(feito.values()) / len(blocos))
    preparar(fonte, blocos, avisar=andou)


def usar_no_corte(base, pasta, lista, video, dados, config, segmentos, partes, inicio, camera, primeira_entrada, da_fala=(),
                  avisar=lambda parte: None, fonte=None, original=None):
    """O recorte para os textos que passam por trás da pessoa, no Aplicar e na geração: os da ``lista`` de efeitos e os da
    legenda Fala na cena (``da_fala``: [(início, fim)] no tempo do corte). ``fonte``: a do próprio ``video``, na geração, em que
    ainda não há base.

    Devolve (a lista com o lugar da cabeça preenchido, o que ``no_video`` devolve ou None). Se o recorte não der certo nesta
    máquina, o texto passa só na frente."""
    efeitos = por_tras(lista)
    if not efeitos and not da_fala:
        return lista, None
    try:
        fonte, desvio = (fonte, 0.0) if fonte else fonte_do_aplicar(base, video, dados, config, segmentos, partes, inicio, lista, original)
        janelas = {id(e): (a + desvio, b + desvio) for e, a, b in no_corte(efeitos, partes, ('animado',))}
        falas = [(a + desvio, min(b + desvio, fonte.duracao)) for a, b in da_fala]
        recortar_trechos(fonte, (*janelas.values(), *falas), avisar)
        os.utime(fonte.pasta)
        _sem_os_antigos(fonte.pasta.parent, fonte.pasta)
        com_pessoa, lugares = falas, {}
        for efeito in efeitos:
            if id(efeito) not in janelas:
                continue
            janela = janelas[id(efeito)]
            faixas = [f for n in blocos_do_trecho(fonte, *janela) for f in ler_bloco(fonte.pasta, n, com_mascaras=False)]
            if tem_pessoa(faixas):
                com_pessoa.append(janela)
                if 'x' not in efeito or 'y' not in efeito:
                    lugares[id(efeito)] = cabeca(fonte, faixas, config, dados['largura'], dados['altura'], *janela, segmentos)
        com_lugar = [{**(lugares.get(id(e)) or {}), **e} for e in lista]
        return com_lugar, no_video(pasta, _juntas(com_pessoa), fonte, config, dados, segmentos, camera, -desvio, primeira_entrada)
    except PipelineCancelado:
        raise
    except Exception as erro:  # noqa: BLE001 - sem o recorte, o corte sai com o texto na frente
        registro.erro('rostos', f'Não deu para recortar a pessoa em {dados["nome"]}; o texto passa só na frente.', erro)
        return lista, None
