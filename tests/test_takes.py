"""Juntar os takes: os cortes caem em quadros inteiros e o som continua junto da imagem."""
import shutil
import subprocess
import tempfile
from pathlib import Path
from unittest import TestCase, skipUnless
from unittest.mock import patch

import numpy as np

from core import takes
from core.execution import Execucao


def rosto(cx, w=.12):
    return {'x': cx - w / 2, 'y': .2, 'w': w, 'h': .3, 'cx': cx, 'nota': .9}


class ContasTests(TestCase):
    def test_o_fps_e_o_do_take_mais_rapido(self):
        self.assertEqual(takes.fps_do_video([29.97, 30]), 30)
        self.assertEqual(takes.fps_do_video([23.976]), 24)
        self.assertEqual(takes.fps_do_video([30, 59.94]), 60)
        self.assertEqual(takes.fps_do_video([240]), 60)
        self.assertEqual(takes.fps_do_video([]), 30)

    def test_trechos_viram_quadros_sem_sobrepor_nem_passar_do_fim(self):
        self.assertEqual(takes.em_quadros([(.5, 1.01), (1.012, 2), (3, 9)], 30, 4), [(15, 30), (30, 60), (90, 120)])
        self.assertEqual(takes.em_quadros([(1, 1.001)], 30, 4), [(0, 120)])

    def test_o_som_tem_exatamente_o_tamanho_dos_quadros(self):
        som = np.full((48000 * 2, 2), 1000, np.int16)
        for fps in takes.FPS:
            quadros = [(3, 10), (20, 21), (fps, 2 * fps + 5)]   # o último passa do fim: completa com silêncio
            cortado = takes.cortar_som(som, quadros, fps)
            self.assertEqual(len(cortado) * fps, sum(b - a for a, b in quadros) * takes.TAXA_AUDIO)
            self.assertEqual(cortado[0, 0], 0)                    # a ponta sobe do zero: sem estalo
            self.assertEqual(cortado[takes.RAMPA + 5, 0], 1000)

    def test_take_deitado_segue_a_pessoa(self):
        # 1920 x 1080 vira 3413 x 1920; o quadro em pé tem 1080 de largura e o rosto fica no meio dele.
        x = takes.recorte_da_pessoa(1920, 1080, [[rosto(.7)], [], [rosto(.71)], [rosto(.7)]])
        self.assertAlmostEqual(x, .7 * 3413.3 - 540, delta=3)
        # Perto da borda, o quadro encosta nela em vez de sair do vídeo.
        self.assertEqual(takes.recorte_da_pessoa(1920, 1080, [[rosto(.07)]]), 0)

    def test_take_deitado_entra_inteiro_quando_a_pessoa_nao_cabe(self):
        self.assertIsNone(takes.recorte_da_pessoa(1920, 1080, [[rosto(.25), rosto(.75)]] * 4))   # duas pessoas
        self.assertIsNone(takes.recorte_da_pessoa(1920, 1080, [[rosto(.5)], [], [], [], []]))    # quase não aparece
        self.assertIsNone(takes.recorte_da_pessoa(1920, 1080, [[rosto(.15)], [rosto(.85)]] * 3))  # anda pela cena
        self.assertIsNone(takes.recorte_da_pessoa(1920, 1080, [[]] * 6))
        # Alguém pequeno lá no fundo não conta.
        self.assertIsNotNone(takes.recorte_da_pessoa(1920, 1080, [[rosto(.3, .15), rosto(.9, .03)]] * 4))

    def test_o_filtro_escolhe_os_quadros_antes_de_tratar_a_imagem(self):
        filtro = takes.filtro_do_take([(3, 10), (20, 40)], 30, 'format=yuv420p', {'recorte': 420})
        self.assertIn("fps=30:start_time=0,tpad=stop_mode=clone:stop_duration=2,"
                      "select='between(n,3,9)+between(n,20,39)',setpts=N/30/TB,"
                      'scale=1080:1920:force_original_aspect_ratio=increase:force_divisible_by=2,format=yuv420p,', filtro)
        self.assertIn('crop=1080:1920:420:0', filtro)
        self.assertIn('boxblur', takes.filtro_do_take([(0, 5)], 30, 'format=yuv420p', {'inteiro': True}))

    def test_sem_o_detector_de_rostos_o_take_deitado_entra_inteiro(self):
        with patch('core.takes.planos.quadro', return_value=np.zeros((360, 640, 3), np.uint8)), \
                patch('core.takes.rostos.detectar', side_effect=RuntimeError('onnx')), patch('core.takes.registro.aviso'):
            self.assertEqual(takes._enquadrar('a.mp4', 1920, 1080, 5, Execucao()), {'inteiro': True})
        self.assertEqual(takes._enquadrar('a.mp4', 1080, 1920, 5, Execucao()), {})


@skipUnless(shutil.which('ffmpeg'), 'precisa do FFmpeg')
class ClaqueteTests(TestCase):
    """Um quadro branco e um bipe no mesmo instante: depois de cortar e juntar, continuam no mesmo instante."""

    def setUp(self):
        pasta = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(pasta.cleanup)
        self.pasta = Path(pasta.name)

    def rodar(self, *comando, **opcoes):
        return subprocess.run(['ffmpeg', '-v', 'error', '-y', *comando], check=True, capture_output=True, **opcoes).stdout

    def take(self, nome, fps, tamanho, duracao, claquetes, som=True):
        quando = '+'.join(f'between(t,{c},{c + .1})' for c in claquetes)
        entradas = ['-f', 'lavfi', '-i', f"color=c=black:s={tamanho}:r={fps}:d={duracao},drawbox=c=white:t=fill:enable='{quando}'"]
        if som:
            entradas += ['-f', 'lavfi', '-i', f"aevalsrc='0.8*sin(2*PI*1000*t)*({quando})':s=44100:d={duracao}", '-c:a', 'aac']
        caminho = self.pasta / nome
        self.rodar(*entradas, '-c:v', 'libx264', '-preset', 'ultrafast', '-pix_fmt', 'yuv420p', str(caminho))
        largura, altura = map(int, tamanho.split('x'))
        return {'caminho': str(caminho), 'largura': largura, 'altura': altura, 'duracao': duracao}

    def test_som_e_imagem_continuam_juntos_em_takes_diferentes(self):
        execucao, fps = Execucao(), 60
        lista = [(self.take('a.mp4', '30000/1001', '180x320', 6, [1, 4]), [(.8, 1.6), (3.7, 4.9)]),
                 (self.take('b.mov', '60', '270x480', 4, [.5, 3]), [(.1, 1.03), (2.71, 3.3)]),
                 (self.take('mudo.mp4', '25', '320x180', 2, [1], som=False), [(0, 2)])]
        ouvidos = []
        for n, (take, trechos) in enumerate(lista):
            _, som = takes.ouvir(take['caminho'], take['duracao'], self.pasta, n, execucao)
            ouvidos.append((take, takes.em_quadros(trechos, fps, take['duracao']), som))
        self.assertIsNone(ouvidos[2][2])   # sem trilha de áudio: entra inteiro e mudo
        andou, saida = [], self.pasta / 'saida.mp4'
        with patch('core.takes._enquadrar', return_value={}):
            feito = takes.juntar(ouvidos, fps, self.pasta, saida, execucao, lambda n, parte: andou.append((n, parte)))
        self.assertEqual(feito, {'duracao': 5.517, 'emendas': [2., 3.517]})
        self.assertEqual([n for n, parte in andou if parte == 1.], [0, 1, 2])
        imagem = np.frombuffer(self.rodar('-i', str(saida), '-vf', 'scale=2:2', '-pix_fmt', 'gray', '-f', 'rawvideo', '-'), np.uint8)
        claro = imagem.reshape(-1, 4).mean(axis=1) > 128
        self.assertEqual(len(claro), 331)
        flashes = [(n + 1) / fps for n in np.flatnonzero(claro[1:] & ~claro[:-1])]
        som = np.frombuffer(self.rodar('-i', str(saida), '-ac', '1', '-ar', '48000', '-f', 's16le', '-'), np.int16)
        altos = np.flatnonzero(np.abs(som.astype(int)) > 6000)
        bipes = altos[np.concatenate([[True], np.diff(altos) > 9600])] / 48000
        self.assertEqual((len(flashes), len(bipes)), (5, 4))   # o quinto é o do take mudo
        for flash, bipe in zip(flashes, bipes, strict=False):
            self.assertAlmostEqual(flash, bipe, delta=.035)      # um quadro do take de 30 fps
        self.assertEqual({p.name for p in self.pasta.iterdir()}, {'a.mp4', 'b.mov', 'mudo.mp4', 'saida.mp4'})
