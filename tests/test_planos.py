from itertools import pairwise
import shutil
import subprocess
import tempfile
from pathlib import Path
from unittest import TestCase, skipUnless
from unittest.mock import patch

import numpy as np

from PIL import Image

from core import planos
from core.composition import area_no_rosto, compor_video, posicao_da_legenda
from core.subtitles import escrever_ass


def rodar(comando, binario=False):
    return subprocess.run(comando, capture_output=True, text=not binario, timeout=60)


def rosto(cx, w=.05, y=.3):
    return {'x': cx - w / 2, 'y': y, 'w': w, 'h': w * 1.6, 'cx': cx}


GRANDE = rosto(.6, .16, .2)
ESQ, DIR = rosto(.22), rosto(.78)


class DecidirTests(TestCase):
    def test_um_rosto_grande_e_close_no_rosto(self):
        perfil, enquadramento = planos.decidir([[GRANDE]] * 3)
        self.assertEqual(perfil, 'centralizado')
        self.assertAlmostEqual(enquadramento['rosto']['cx'], .6)

    def test_dois_rostos_sao_plano_aberto_um_de_cada_lado(self):
        perfil, enquadramento = planos.decidir([[ESQ, DIR]] * 3)
        self.assertEqual(perfil, 'dividido')
        self.assertEqual([round(enquadramento[lado]['cx'], 6) for lado in ('esquerda', 'direita')], [.22, .78])

    def test_empate_fica_com_a_maior_contagem_e_mesa_usa_os_dois_maiores(self):
        terceiro = rosto(.5, .02)
        perfil, enquadramento = planos.decidir([[ESQ], [ESQ, DIR], [ESQ, terceiro, DIR]])
        self.assertEqual(perfil, 'dividido')
        self.assertEqual([round(enquadramento[lado]['cx'], 6) for lado in ('esquerda', 'direita')], [.22, .78])

    def test_rosto_pequeno_sozinho_e_plano_aberto_no_seu_lado(self):
        perfil, enquadramento = planos.decidir([[DIR]] * 3)
        self.assertEqual(perfil, 'dividido')
        self.assertIsNone(enquadramento['esquerda'])
        self.assertAlmostEqual(enquadramento['direita']['cx'], .78)

    def test_sem_rosto_nao_decide(self):
        self.assertIsNone(planos.decidir([[], [], []]))


@skipUnless(shutil.which('ffmpeg'), 'FFmpeg ausente')
class PlanosTests(TestCase):
    """Vídeo de 6 s: plano "aberto" (testsrc) 0-2 s, "close" vermelho 2-4 s, aberto de novo 4-6 s.

    O detector é simulado: quadro vermelho tem um rosto grande; os demais, dois pequenos.
    """

    @classmethod
    def setUpClass(cls):
        cls.pasta = tempfile.TemporaryDirectory()
        cls.video = Path(cls.pasta.name) / 'planos.mp4'
        fonte = 'testsrc=size=320x180:rate=10:duration=2'
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', fonte,
                        '-f', 'lavfi', '-i', 'color=c=red:size=320x180:rate=10:duration=2',
                        '-f', 'lavfi', '-i', fonte, '-filter_complex', '[0:v][1:v][2:v]concat=n=3:v=1:a=0',
                        '-pix_fmt', 'yuv420p', str(cls.video)], check=True, timeout=60)
        cls.config = {'modo_estudio_ativo': True, 'layout_estudio': 'podcast', 'perfil_podcast': 'automatico'}

    @classmethod
    def tearDownClass(cls):
        cls.pasta.cleanup()

    @staticmethod
    def detectar(imagem):
        b, g, r = (float(imagem[..., c].mean()) for c in range(3))
        return [rosto(.5, .16, .2)] if r > 200 and g + b < 60 else [ESQ, DIR]

    def segmentos(self, config=None):
        with patch.object(planos.detector, 'detectar', side_effect=self.detectar):
            return planos.segmentos(config or self.config, self.video, 6.0, rodar, 320, 180)

    def test_cada_plano_recebe_o_perfil_pelos_rostos(self):
        segmentos = self.segmentos()
        self.assertEqual([s[2] for s in segmentos], ['dividido', 'centralizado', 'dividido'])
        for anterior, seguinte in pairwise(segmentos):
            self.assertEqual(anterior[1], seguinte[0])
        self.assertAlmostEqual(segmentos[1][0], 2.0, delta=.15)
        self.assertAlmostEqual(segmentos[1][1], 4.0, delta=.15)
        self.assertAlmostEqual(segmentos[1][3]['rosto']['cx'], .5)
        self.assertAlmostEqual(segmentos[0][3]['esquerda']['cx'], .22)

    def test_sem_modo_automatico_ou_sem_rosto_nao_divide(self):
        for config in ({**self.config, 'perfil_podcast': 'dividido'}, {**self.config, 'modo_estudio_ativo': False}):
            self.assertIsNone(self.segmentos(config))
        with patch.object(planos.detector, 'detectar', return_value=[]):
            self.assertIsNone(planos.segmentos(self.config, self.video, 6.0, rodar, 320, 180))

    def test_render_troca_de_perfil_e_mantem_a_duracao(self):
        segmentos = self.segmentos()
        filtro, _ = compor_video(self.config, 320, 180, '', segmentos)
        saida = Path(self.pasta.name) / 'saida.mp4'
        resultado = subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(self.video), '-filter_complex', filtro,
                                    '-map', '[v_final]', '-c:v', 'libx264', '-preset', 'ultrafast', str(saida)],
                                   capture_output=True, text=True, timeout=60)
        self.assertEqual(resultado.returncode, 0, resultado.stderr)
        duracao = float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0',
                                        str(saida)], capture_output=True, text=True).stdout)
        self.assertAlmostEqual(duracao, 6.0, delta=.2)

        def quadro(instante):
            dados = subprocess.run(['ffmpeg', '-v', 'error', '-ss', str(instante), '-i', str(saida), '-frames:v', '1',
                                    '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], capture_output=True).stdout
            return Image.frombytes('RGB', (1080, 1920), dados)

        vermelho = quadro(3.0)  # Close: corte vertical único do quadro vermelho.
        for y in (20, 960, 1900):
            pixel = vermelho.getpixel((540, y))
            self.assertGreater(pixel[0], 200, pixel)
            self.assertLess(pixel[1] + pixel[2], 60, pixel)
        for instante in (1.0, 5.0):  # Plano aberto: tela dividida do testsrc, nada vermelho puro no centro.
            pixel = quadro(instante).getpixel((540, 480))
            self.assertFalse(pixel[0] > 200 and pixel[1] + pixel[2] < 60, pixel)

    def test_legenda_acompanha_o_perfil_de_cada_frase(self):
        segmentos = [(0, 2, 'dividido', {}), (2, 4, 'centralizado', {}), (4, 6, 'dividido', {})]
        centro = posicao_da_legenda(self.config, segmentos)
        frases = [[dict(start=s, end=s + .5, word=w)] for s, w in ((.5, 'um'), (2.5, 'dois'), (4.5, 'tres'))]
        caminho = Path(self.pasta.name) / 'legenda.ass'
        escrever_ass(caminho, frases, 'classico', centro=centro)
        linhas = [linha for linha in caminho.read_text(encoding='utf-8').splitlines() if linha.startswith('Dialogue')]
        self.assertTrue(linhas[0].endswith('{\\an5}um'))
        self.assertTrue(linhas[1].endswith(',dois'))
        self.assertTrue(linhas[2].endswith('{\\an5}tres'))
        self.assertIn(',2,10,10,10,0', caminho.read_text(encoding='utf-8'))  # Estilo continua embaixo.


@skipUnless(shutil.which('ffmpeg'), 'FFmpeg ausente')
class TrocaSemPiscarTests(TestCase):
    """A câmera nova nunca aparece com o enquadramento da anterior, nem por um quadro."""

    def test_nenhum_quadro_da_camera_nova_no_plano_velho(self):
        # Câmera 1 vermelha; câmera 2 azul na esquerda e verde na direita. O plano velho olha para a esquerda e o
        # novo para a direita: um quadro azul seria a câmera nova no enquadramento velho.
        antes, depois = np.zeros((180, 320, 3), np.uint8), np.zeros((180, 320, 3), np.uint8)
        antes[..., 0] = depois[:, :160, 2] = depois[:, 160:, 1] = 255
        podcast = {'modo_estudio_ativo': True, 'layout_estudio': 'podcast', 'perfil_podcast': 'automatico'}
        webcam = {'modo_estudio_ativo': True, 'crop_webcam': {'x': 0, 'y': 0, 'w': 30, 'h': 30}}
        for config, perfil in ((podcast, 'centralizado'), (webcam, 'close')):
            for taxa, troca in ((24, 31), (30, 41), (60, 82)):   # Instantes que o milésimo arredonda para cima.
                planos_do_corte = [(0, troca / taxa, perfil, {'rosto': rosto(.2)}),
                                   (troca / taxa, (troca + 8) / taxa, perfil, {'rosto': rosto(.8)})]
                filtro, _ = compor_video(config, 320, 180, '', planos_do_corte)
                # O tempo contado como num MP4: em quadros inteiros, o arredondamento não apareceria.
                filtro = filtro.replace('[0:v]', '[0:v]settb=1/15360,', 1)
                saida = subprocess.run(['ffmpeg', '-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', '320x180',
                                        '-r', str(taxa), '-i', '-', '-filter_complex', f'{filtro};[v_final]scale=4:4[p]',
                                        '-map', '[p]', '-fps_mode', 'passthrough', '-pix_fmt', 'rgb24', '-f', 'rawvideo', '-'],
                                       input=antes.tobytes() * troca + depois.tobytes() * 8, capture_output=True, timeout=60)
                self.assertEqual(saida.returncode, 0, saida.stderr.decode(errors='ignore'))
                cores = np.frombuffer(saida.stdout, np.uint8).reshape(-1, 16, 3).mean(axis=1).argmax(axis=1).tolist()
                self.assertEqual(cores, [0] * troca + [1] * 8, (perfil, taxa))


class HerancaTests(TestCase):
    """Planos sem rosto ou curtos seguem o anterior (no começo, o primeiro decidido)."""

    def segmentos(self, trocas, rostos_por_plano, duvida=None):
        duracao = 30.0
        limites = [0.0, *trocas, duracao]

        def detectar(imagem):
            rostos = rostos_por_plano[int(imagem[0, 0, 0])]
            return next(duvida) if rostos is None else rostos

        def quadro(video, instante, executar, largura, altura):
            indice = next(i for i in range(len(limites) - 1) if instante < limites[i + 1])
            return np.full((2, 2, 3), indice, np.uint8)

        config = {'modo_estudio_ativo': True, 'layout_estudio': 'podcast', 'perfil_podcast': 'automatico'}
        with patch.object(planos, 'trocas', return_value=list(trocas)), patch.object(planos, 'quadro', side_effect=quadro), \
                patch.object(planos.detector, 'detectar', side_effect=detectar):
            return planos.segmentos(config, 'video.mp4', duracao, rodar)

    def test_sem_rosto_segue_o_anterior_e_curto_nao_pisca(self):
        # close | aberto 1 s (curto, amostras em dúvida) | close | sem rosto | aberto
        duvida = iter([[ESQ, DIR], [GRANDE], [ESQ, DIR]])
        segmentos = self.segmentos([10, 11, 20, 24], [[GRANDE], None, [GRANDE], [], [ESQ, DIR]], duvida)
        self.assertEqual([(s[0], s[1], s[2]) for s in segmentos],
                         [(0, 11, 'centralizado'), (11, 24, 'centralizado'), (24, 30, 'dividido')])

    def test_camera_que_muda_na_ponta_do_corte_tem_o_seu_enquadramento(self):
        # A 0,4 s do fim (ou do começo) o que sobra é uma cena cortada pela seleção; a 0,1 s já é só um resto.
        outro = rosto(.3, .16, .2)
        segmentos = self.segmentos([.4, 29.6], [[outro], [GRANDE], [outro]])
        self.assertEqual([(s[0], s[1]) for s in segmentos], [(0, .4), (.4, 29.6), (29.6, 30)])
        self.assertEqual([round(s[3]['rosto']['cx'], 2) for s in segmentos], [.3, .6, .3])
        self.assertEqual(len(self.segmentos([.1, 29.9], [[GRANDE]] * 3)), 1)
        # No meio do corte, a troca rápida continua sem virar um pisca-pisca.
        self.assertEqual(len(self.segmentos([10, 10.4], [[GRANDE], [outro], [GRANDE]])), 2)

    def test_plano_curto_com_as_amostras_de_acordo_fica_com_o_seu_perfil(self):
        # O close curto que volta depois da mesa não herda a tela dividida (dois closes cortados ao meio).
        segmentos = self.segmentos([10, 11.2, 12.4], [[ESQ, DIR], [GRANDE], [GRANDE], [ESQ, DIR]])
        self.assertEqual([(s[0], s[1], s[2]) for s in segmentos],
                         [(0, 10, 'dividido'), (10, 11.2, 'centralizado'), (11.2, 12.4, 'centralizado'),
                          (12.4, 30, 'dividido')])

    def test_comeco_sem_rosto_usa_o_primeiro_decidido(self):
        segmentos = self.segmentos([5], [[], [ESQ, DIR]])
        self.assertEqual([(s[0], s[1], s[2]) for s in segmentos], [(0, 30, 'dividido')])


class AreaNoRostoTests(TestCase):
    def test_area_padrao_ganha_zoom_no_rosto_dentro_da_metade(self):
        w, h, x, y = area_no_rosto({}, 'esquerda', rosto(.16, .06, .3), 1920, 1080)
        self.assertEqual(w, int(.36 * 1920) & ~1)  # 6 x 6% = 36%
        self.assertAlmostEqual(w / h, 9 / 8, delta=.01)
        self.assertEqual(x, 0)  # o rosto pede x < 0: fica na borda
        w, h, x, y = area_no_rosto({}, 'direita', rosto(.78, .06, .3), 1920, 1080)
        self.assertAlmostEqual(x + w / 2, .78 * 1920, delta=4)
        self.assertGreaterEqual(x, 960)
        self.assertAlmostEqual(y, .3 * 1080 - .15 * h, delta=2)

    def test_area_ajustada_so_desliza_ate_o_rosto(self):
        config = {'crop_direita': {'x': 60, 'y': 20, 'w': 30, 'h': 50}}
        w, h, x, y = area_no_rosto(config, 'direita', rosto(.70, .06, .3), 1920, 1080)
        self.assertEqual((w, h, y), (576, 540, 216))
        self.assertAlmostEqual(x + w / 2, .70 * 1920, delta=4)
        # Rosto perto da emenda: a área não invade a outra metade.
        _, _, x, _ = area_no_rosto(config, 'direita', rosto(.51, .06, .3), 1920, 1080)
        self.assertEqual(x, 960)


class ChaveDoVideoTests(TestCase):
    def test_chave_do_pipeline_bate_com_a_do_preview(self):
        from core.pipeline import obter_chave_unica
        url = 'https://www.twitch.tv/videos/2940759508'
        self.assertEqual(obter_chave_unica(url), 'twitch_2940759508_6trechos_v2')
        self.assertEqual(obter_chave_unica(f' "{url}" '), obter_chave_unica(url))
        self.assertEqual(obter_chave_unica('"C:/videos/a.mp4"'), obter_chave_unica('C:/videos/a.mp4'))


class QuadrosDoPlanoTests(TestCase):
    def test_close_e_9_por_16_da_altura_inteira_no_rosto(self):
        from core.composition import quadros_do_plano
        quadros = quadros_do_plano({}, 'centralizado', {'rosto': rosto(.6, .16)}, 1920, 1080)
        w, h, x, y = quadros['centro']
        self.assertEqual((w, h, y), (606, 1080, 0))
        self.assertAlmostEqual(x + w / 2, .6 * 1920, delta=4)
        self.assertEqual(quadros_do_plano({}, 'centralizado', {'rosto': rosto(.98, .16)}, 1920, 1080)['centro'][2], 1312)

    def test_dividido_sem_rosto_num_lado_usa_a_area(self):
        from core.composition import quadros_do_plano
        quadros = quadros_do_plano({}, 'dividido', {'esquerda': None, 'direita': DIR}, 1920, 1080)
        self.assertEqual(quadros['esquerda'], (960, 852, 0, 112))
        self.assertGreaterEqual(quadros['direita'][2], 960)


@skipUnless(shutil.which('ffmpeg'), 'FFmpeg ausente')
class PlanosPreviewApiTests(TestCase):
    def test_devolve_os_quadros_em_porcentagem_e_so_de_midias_do_editor(self):
        from fastapi.testclient import TestClient
        from main import app
        import api.routes as rotas
        cliente = TestClient(app, base_url='http://127.0.0.1')
        with tempfile.TemporaryDirectory() as pasta:
            video = Path(pasta) / 'preview_teste.mp4'
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', 'color=c=red:size=320x180:rate=10:duration=2',
                            '-pix_fmt', 'yuv420p', str(video)], check=True, timeout=60)
            with patch('api.routes.PASTA_TEMP', pasta), patch.object(planos.detector, 'detectar', return_value=[GRANDE]) as detectar:
                rotas._analises.clear()
                corpo = {'midia': 'http://127.0.0.1:8765/temp_clip_cache/preview_teste.mp4?t=1'}
                resposta = cliente.post('/api/studio/planos-preview', json=corpo)
                self.assertEqual(resposta.status_code, 200, resposta.text)
                plano, = resposta.json()['planos']
                self.assertEqual(plano['perfil'], 'centralizado')
                centro = plano['quadros']['centro']
                self.assertAlmostEqual(centro['height'], 100)
                self.assertAlmostEqual(centro['x'] + centro['width'] / 2, 60, delta=1)
                chamadas = detectar.call_count
                cliente.post('/api/studio/planos-preview', json=corpo)
                self.assertEqual(detectar.call_count, chamadas)  # cache: não analisa de novo
                for midia in ('/temp_clip_cache/../segredo.mp4', '/videos/corte.mp4', 'C:/Windows/win.ini',
                              '/temp_clip_cache/inexistente.mp4'):
                    self.assertEqual(cliente.post('/api/studio/planos-preview', json={'midia': midia}).status_code, 400, midia)

    def test_webcam_devolve_o_quadro_de_cada_cena(self):
        from fastapi.testclient import TestClient
        from main import app
        import api.routes as rotas
        cliente = TestClient(app, base_url='http://127.0.0.1')
        with tempfile.TemporaryDirectory() as pasta:
            video = Path(pasta) / 'preview_webcam.mp4'
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', 'color=c=red:size=320x180:rate=10:duration=2',
                            '-pix_fmt', 'yuv420p', str(video)], check=True, timeout=60)
            # Rosto parado no canto esquerdo; o quadro desenhado está à direita.
            fora = {'x': .04, 'y': .4, 'w': .05, 'h': .07, 'cx': .065}
            with patch('api.routes.PASTA_TEMP', pasta), patch.object(planos.detector, 'detectar', return_value=[fora]):
                rotas._analises.clear()
                resposta = cliente.post('/api/studio/planos-preview', json={
                    'midia': '/temp_clip_cache/preview_webcam.mp4', 'layout_estudio': 'webcam',
                    'crop_webcam': {'x': 85, 'y': 30, 'w': 14, 'h': 36}})
            self.assertEqual(resposta.status_code, 200, resposta.text)
            plano, = resposta.json()['planos']
            self.assertEqual((plano['layout'], plano['perfil']), ('webcam', 'webcam'))
            self.assertTrue(plano['movida'])
            self.assertLess(plano['quadros']['webcam']['x'], 10)
            self.assertAlmostEqual(plano['quadros']['webcam']['width'], 14)

    def _video(self, pasta, nome):
        video = Path(pasta) / nome
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', 'color=c=red:size=320x180:rate=10:duration=2',
                        '-pix_fmt', 'yuv420p', str(video)], check=True, timeout=60)
        return video

    def test_analise_de_um_video_nao_segura_a_de_outro(self):
        import threading
        from fastapi.testclient import TestClient
        from main import app
        import api.routes as rotas
        cliente = TestClient(app, base_url='http://127.0.0.1')
        with tempfile.TemporaryDirectory() as pasta:
            lento = self._video(pasta, 'preview_lento.mp4')
            self._video(pasta, 'preview_outro.mp4')
            with patch('api.routes.PASTA_TEMP', pasta), patch.object(planos.detector, 'detectar', return_value=[GRANDE]):
                rotas._analises.clear()
                registro, _ = rotas._registro_da_midia(lento)
                # Uma análise longa em andamento no outro vídeo (o lock dele está ocupado).
                with registro['lock']:
                    respostas = []
                    pedido = threading.Thread(target=lambda: respostas.append(cliente.post(
                        '/api/studio/planos-preview', json={'midia': '/temp_clip_cache/preview_outro.mp4'})))
                    pedido.start()
                    pedido.join(timeout=60)
                    self.assertFalse(pedido.is_alive(), 'o segundo vídeo ficou esperando o primeiro')
            self.assertEqual(respostas[0].status_code, 200, respostas[0].text)

    def test_pedido_superado_sai_sem_rodar_o_ffmpeg(self):
        from fastapi.testclient import TestClient
        from main import app
        import api.routes as rotas
        cliente = TestClient(app, base_url='http://127.0.0.1')
        corpo = {'midia': '/temp_clip_cache/preview_arrasto.mp4', 'layout_estudio': 'webcam',
                 'crop_webcam': {'x': 85, 'y': 30, 'w': 14, 'h': 36}}
        with tempfile.TemporaryDirectory() as pasta:
            video = self._video(pasta, 'preview_arrasto.mp4')
            original = rotas._analise_da_midia

            def chega_um_mais_novo(registro, arquivo):
                resultado = original(registro, arquivo)
                rotas._registro_da_midia(arquivo)  # outro ajuste do quadro enquanto este esperava
                return resultado
            with patch('api.routes.PASTA_TEMP', pasta), patch.object(planos.detector, 'detectar', return_value=[GRANDE]):
                rotas._analises.clear()
                trocas = planos.trocas
                with patch.object(rotas, '_analise_da_midia', side_effect=chega_um_mais_novo), \
                        patch.object(planos, 'trocas', side_effect=trocas) as medir:
                    resposta = cliente.post('/api/studio/planos-preview', json=corpo)
                    self.assertEqual(resposta.status_code, 409, resposta.text)
                    self.assertFalse(any(len(c.args) > 2 for c in medir.call_args_list),
                                     'mediu as trocas do quadro da webcam num pedido já superado')
                # O pedido mais novo segue normalmente.
                self.assertEqual(cliente.post('/api/studio/planos-preview', json=corpo).status_code, 200)
            self.assertTrue(video.exists())
