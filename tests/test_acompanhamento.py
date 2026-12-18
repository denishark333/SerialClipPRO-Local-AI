from itertools import pairwise
import subprocess
import tempfile
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

import numpy as np

from core import acompanhamento, planos
from core.acompanhamento import FOLGA, caminho
from core.composition import compor_video


def rosto(cx, w=.16):
    return {'x': cx - w / 2, 'y': .2, 'w': w, 'h': w * 1.6, 'cx': cx}


def medicoes(posicoes, passo=.25):
    """[(instante, rostos)] com um rosto em cada posição (None: sem rosto)."""
    return [(i * passo, [] if cx is None else [rosto(cx)]) for i, cx in enumerate(posicoes)]


def valor(percurso, instante):
    tempos, valores = zip(*percurso, strict=True)
    return float(np.interp(instante, tempos, valores))


class CaminhoTests(TestCase):
    def test_caixa_acompanha_quem_anda_sem_pular(self):
        posicoes = [.3] * 4 + [.3 + .4 * i / 8 for i in range(1, 9)] + [.7] * 4
        percurso = caminho(medicoes(posicoes), rosto(.5), 0, 4)
        self.assertAlmostEqual(valor(percurso, 0), .3, delta=FOLGA)
        self.assertAlmostEqual(valor(percurso, 3.9), .7, delta=FOLGA)
        amostras = [valor(percurso, t / 20) for t in range(80)]
        self.assertEqual(amostras, sorted(amostras))  # anda num sentido só, sem ir e voltar
        self.assertLess(max(b - a for a, b in pairwise(amostras)), .03)  # desliza, não pula

    def test_gesto_pequeno_nao_mexe_a_caixa(self):
        self.assertIsNone(caminho(medicoes([.5, .51, .49, .505, .5, .495] * 3), rosto(.5), 0, 4.5))

    def test_medicao_errada_solta_e_rosto_pequeno_nao_puxam_a_caixa(self):
        posicoes = medicoes([.5] * 6 + [.75] + [.5] * 6)
        posicoes[3] = (posicoes[3][0], [rosto(.5), rosto(.9, w=.04)])  # alguém pequeno no fundo
        self.assertIsNone(caminho(posicoes, rosto(.5), 0, 3.25))

    def test_na_troca_de_camera_a_caixa_pula_com_o_corte(self):
        percurso = caminho(medicoes([.3] * 8 + [.7] * 8), rosto(.3), 0, 4, trocas=[2.0])
        self.assertAlmostEqual(valor(percurso, 1.99), .3, delta=.01)
        self.assertAlmostEqual(valor(percurso, 2.0), .7, delta=FOLGA)

    def test_cada_metade_acompanha_so_o_rosto_do_seu_lado(self):
        pontos = [(i * .25, [rosto(.2 + .02 * i, .05), rosto(.8, .05)]) for i in range(12)]
        esquerda = caminho(pontos, rosto(.2, .05), 0, 3, lado='esquerda')
        self.assertGreater(valor(esquerda, 2.9), .35)
        self.assertIsNone(caminho(pontos, rosto(.8, .05), 0, 3, lado='direita'))

    def test_sem_medicao_nenhuma_a_caixa_fica_parada(self):
        self.assertIsNone(caminho(medicoes([None] * 8), rosto(.5), 0, 2))

    def test_pontos_limitados_mesmo_com_muito_movimento(self):
        posicoes = [.5 + .3 * np.sin(i / 3) for i in range(240)]
        percurso = caminho(medicoes(posicoes), rosto(.5), 0, 60)
        self.assertLessEqual(len(percurso), acompanhamento.PONTOS_MAXIMOS + 1)
        self.assertGreater(len(percurso), 10)  # ainda segue o vaivém, só com menos pontos


class CorteLongoTests(TestCase):
    def test_corte_longo_com_muito_movimento_cabe_na_linha_de_comando(self):
        # 40 trechos de 15 s com o rosto indo e voltando: o filtro inteiro precisa caber no limite do Windows.
        segmentos = [(i * 15.0, (i + 1) * 15.0, 'centralizado', {'rosto': rosto(.5)}) for i in range(40)]

        def rostos_no_trecho(video, inicio, fim, executar, largura, altura):
            return [(inicio + k / 4, [rosto(.5 + .3 * np.sin(k / 3))]) for k in range(int((fim - inicio) * 4))]
        with patch.object(acompanhamento, 'rostos_no_trecho', side_effect=rostos_no_trecho):
            resultado = acompanhamento.acompanhar(segmentos, [], 'video.mp4', None, 1920, 1080)
        self.assertLessEqual(acompanhamento.pontos_do_corte(resultado), acompanhamento.PONTOS_NO_CORTE)
        filtro, _ = compor_video({'modo_estudio_ativo': True, 'layout_estudio': 'podcast', 'perfil_podcast': 'automatico'},
                                 1920, 1080, '', resultado)
        self.assertLess(len(filtro), 25000)


class RenderAcompanhaTests(TestCase):
    """Render de verdade: um quadrado vermelho atravessa a tela e o close o mantém no centro."""

    @classmethod
    def setUpClass(cls):
        cls.pasta = tempfile.TemporaryDirectory()
        cls.video = Path(cls.pasta.name) / 'anda.mp4'
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', 'color=c=0x202020:size=640x360:rate=25:duration=4',
                        '-f', 'lavfi', '-i', 'color=c=red:size=40x40:rate=25:duration=4',
                        '-filter_complex', '[0:v][1:v]overlay=x=60+120*t:y=160', '-pix_fmt', 'yuv420p', str(cls.video)],
                       check=True, timeout=60)
        cls.config = {'modo_estudio_ativo': True, 'layout_estudio': 'podcast', 'perfil_podcast': 'automatico'}

    @classmethod
    def tearDownClass(cls):
        cls.pasta.cleanup()

    @staticmethod
    def detectar(imagem):
        vermelho = (imagem[..., 2] > 200) & (imagem[..., 1] < 60) & (imagem[..., 0] < 60)
        colunas = np.nonzero(vermelho.any(axis=0))[0]
        return [rosto(float(colunas.mean() / imagem.shape[1]))] if colunas.size else []

    def test_close_segue_o_rosto_ate_o_fim_do_plano(self):
        def rodar(comando, binario=False):
            return subprocess.run(comando, capture_output=True, text=not binario, timeout=60)
        with patch.object(planos.detector, 'detectar', side_effect=self.detectar), \
                patch.object(acompanhamento.detector, 'detectar', side_effect=self.detectar):
            segmentos = planos.segmentos(self.config, self.video, 4.0, rodar, 640, 360)
        self.assertEqual([s[2] for s in segmentos], ['centralizado'])
        self.assertIn('caminho', segmentos[0][3])
        filtro, _ = compor_video(self.config, 640, 360, '', segmentos)
        saida = Path(self.pasta.name) / 'saida.mp4'
        resultado = subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(self.video), '-filter_complex', filtro,
                                    '-map', '[v_final]', '-c:v', 'libx264', '-preset', 'ultrafast', str(saida)],
                                   capture_output=True, text=True, timeout=60)
        self.assertEqual(resultado.returncode, 0, resultado.stderr)
        for instante in (.6, 2.0, 3.4):
            dados = subprocess.run(['ffmpeg', '-v', 'error', '-ss', str(instante), '-i', str(saida), '-frames:v', '1',
                                    '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-'], capture_output=True, timeout=60).stdout
            quadro = np.frombuffer(dados, np.uint8).reshape(1920, 1080, 3)
            centro = self.detectar(quadro)
            self.assertTrue(centro, f'o quadrado saiu do vídeo em {instante}s')
            self.assertAlmostEqual(centro[0]['cx'], .5, delta=.12, msg=f'fora do centro em {instante}s')
