import math
import io
import shutil
import subprocess
import tempfile
from fractions import Fraction
from pathlib import Path
from unittest import TestCase, skipUnless
from unittest.mock import patch

import numpy as np
from PIL import Image
from core import branding, fala_na_cena
from core.composition import compor_video


class CompositionTests(TestCase):
    @skipUnless(shutil.which('ffmpeg'), 'FFmpeg ausente')
    def test_o_zoom_da_fala_aproxima_so_a_pessoa_a_partir_da_cabeca_dela(self):
        zoom = {'inicio': 1.25, 'ate': 2.0, 'acaba': 2.24, 'x': 400.0, 'y': 100.0, 'quanto': .3}
        # Um ponto branco na webcam e outro no conteúdo: (na origem 640 x 360, na tela do corte).
        webcam = {'modo_estudio_ativo': True, 'crop_webcam': {'w': 50, 'h': 50, 'x': 50, 'y': 0}, 'crop_jogo': {'x': 0, 'y': 0, 'w': 100, 'h': 100}}
        cheia = {'modo_estudio_ativo': False, 'foco_conteudo': 50}
        quadros = [0, 36, 40, 50, 59, 62, 66, 70, 80]
        with tempfile.TemporaryDirectory() as pasta:
            origem = Image.new('L', (640, 360))
            origem.paste(255, (478, 88, 482, 92))   # webcam: (540, 304) no corte
            origem.paste(255, (298, 148, 302, 152))
            caminho = Path(pasta) / 'origem.png'
            origem.save(caminho)
            casos = (('webcam', webcam, None), ('webcam', webcam, [(0, 1, 'webcam', None), (1, 3, 'webcam', None)]), ('cheia', cheia, None))
            for area, config, segmentos in casos:
                pontos = {}
                for com in (False, True):
                    extra = {'zoom_da_fala': {'taxa': Fraction(30), 'zooms': [{**zoom, 'area': area}]}} if com else {}
                    filtro, _ = compor_video({**config, **extra}, 640, 360, '', segmentos)
                    escolhe = '+'.join(f'eq(n,{n})' for n in quadros)
                    resultado = subprocess.run(['ffmpeg', '-v', 'error', '-loop', '1', '-framerate', '30', '-t', '3', '-i', str(caminho), '-filter_complex',
                                                f"{filtro};[v_final]select='{escolhe}',format=gray[saida]", '-map', '[saida]', '-fps_mode', 'passthrough',
                                                '-f', 'rawvideo', '-'], capture_output=True, timeout=60)
                    self.assertEqual(resultado.returncode, 0, resultado.stderr)
                    imagens = np.frombuffer(resultado.stdout, np.uint8).reshape(-1, 1920, 1080).astype(float)
                    self.assertEqual(len(imagens), len(quadros))
                    corte = 608 if area == 'webcam' else 1920
                    pontos[com] = [self.meio(imagem[:corte]) for imagem in imagens]
                    if area == 'webcam':
                        conteudo = imagens[:, 608:]
                        # O conteúdo não se mexe.
                        self.assertLess(np.abs(conteudo - conteudo[0]).max(), 2)
                for n, (x, y), (x1, y1) in zip(quadros, pontos[False], pontos[True], strict=True):
                    vezes = fala_na_cena.zoom_no_instante(zoom, n / 30)
                    with self.subTest(area=area, cenas=bool(segmentos), quadro=n):
                        self.assertAlmostEqual(x1, zoom['x'] + (x - zoom['x']) * vezes, delta=.8)
                        self.assertAlmostEqual(y1, zoom['y'] + (y - zoom['y']) * vezes, delta=.8)

    def test_cada_cena_leva_so_os_zooms_que_chegam_nela(self):
        zooms = [{'area': 'cheia', 'inicio': a, 'ate': a + .8, 'acaba': a + 1.0, 'x': 400.0, 'y': 100.0, 'quanto': .3} for a in (1.5, 9.5, 30.0)]
        config = {'modo_estudio_ativo': True, 'crop_webcam': {'w': 50, 'h': 50, 'x': 50, 'y': 0}, 'crop_jogo': {'x': 0, 'y': 0, 'w': 100, 'h': 100},
                  'zoom_da_fala': {'taxa': Fraction(30), 'zooms': zooms}}
        filtro, _ = compor_video(config, 640, 360, '', [(0, 5, 'close', None), (5, 10, 'close', None), (10, 20, 'close', None), (20, 25, 'close', None)])
        # Por cena: o primeiro; o segundo; o fim do segundo, que passa da troca; e o terceiro, na última, que vai até o fim do vídeo.
        self.assertEqual([cadeia.count('perspective=') for cadeia in filtro.split(';[s')[1:]], [1, 1, 1, 1])
        self.assertEqual(compor_video({**config, 'modo_estudio_ativo': False}, 640, 360)[0].count('perspective='), 3)

    @staticmethod
    def meio(imagem):
        """O centro do ponto branco."""
        claro = np.where(imagem > 60, imagem, 0)
        y, x = np.mgrid[:imagem.shape[0], :imagem.shape[1]]
        return (x * claro).sum() / claro.sum() + .5, (y * claro).sum() / claro.sum() + .5

    @skipUnless(shutil.which('ffmpeg'), 'FFmpeg ausente')
    def test_webcam_separada_com_recorte_central_sem_faixas_e_marca(self):
        with tempfile.TemporaryDirectory() as pasta, patch.object(branding, 'BRAND_DIR', Path(pasta)/'marca'):
            origem = Image.new('RGB', (320, 180), 'red')
            origem.paste('blue', (160, 0, 320, 180))
            origem.paste('white', (0, 0, 40, 180))
            origem.paste('white', (280, 0, 320, 180))
            caminho = Path(pasta)/'origem.png'
            origem.save(caminho)
            png = io.BytesIO()
            Image.new('RGBA', (100, 100), (0, 255, 0, 255)).save(png, format='PNG')
            branding.upload(png.getvalue())
            marca = branding.snapshot(pasta)
            filtro, altura = compor_video({'modo_estudio_ativo': True,
                'crop_webcam': {'w': 50, 'h': 50, 'x': 50, 'y': 0}}, 320, 180)
            resultado = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(caminho),
                '-i', marca['arquivo'], '-filter_complex', filtro+';'+branding.filtro_marca(marca, altura),
                '-map', '[v_marca]', '-frames:v', '1', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'],
                capture_output=True, timeout=30)
            self.assertEqual(resultado.returncode, 0, resultado.stderr)
            imagem = Image.frombytes('RGB', (1080, 1920), resultado.stdout)
            def cor(x, y, canal):
                pixel = imagem.getpixel((x, y))
                self.assertGreater(pixel[canal], 230, pixel)
                self.assertLess(sum(pixel)-pixel[canal], 35, pixel)
            cor(540, 100, 2)  # Webcam azul acima.
            for y in (altura+10, (altura+1920)//2, 1910):
                cor(10, y, 0)  # Recorte central vermelho: sem margem branca nem faixa preta.
                cor(1070, y, 2)  # Recorte central azul até a base do vídeo.
            cor(540, altura, 1)  # Marca ativada pelo upload na divisão.

    @skipUnless(shutil.which('ffmpeg'), 'FFmpeg ausente')
    def test_video_inteiro_mantem_as_laterais_com_fundo_desfocado_ou_preto(self):
        with tempfile.TemporaryDirectory() as pasta:
            # Vermelho com faixas brancas nas bordas: no "Preencher" elas saem; no inteiro, ficam.
            origem = Image.new('RGB', (320, 180), 'red')
            origem.paste('white', (0, 0, 40, 180))
            origem.paste('white', (280, 0, 320, 180))
            caminho = Path(pasta)/'origem.png'
            origem.save(caminho)

            def quadro(config):
                # A legenda entra depois da montagem: ",null" no lugar dela confere que a cadeia aceita.
                filtro, altura = compor_video(config, 320, 180, ',null')
                self.assertEqual(altura, 0)
                resultado = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(caminho), '-filter_complex', filtro,
                    '-map', '[v_final]', '-frames:v', '1', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'],
                    capture_output=True, timeout=30)
                self.assertEqual(resultado.returncode, 0, resultado.stderr)
                return Image.frombytes('RGB', (1080, 1920), resultado.stdout)

            # O vídeo ocupa 1080 x 608 no meio (y de 656 a 1264), com as faixas brancas inteiras.
            for fundo in ('desfocado', 'preto'):
                imagem = quadro({'enquadramento_vertical': 'inteiro', 'fundo_inteiro': fundo})
                self.assertGreater(min(imagem.getpixel((30, 960))), 230)  # Faixa branca da esquerda.
                self.assertGreater(min(imagem.getpixel((1050, 960))), 230)  # E a da direita.
                vermelho = imagem.getpixel((540, 960))
                self.assertGreater(vermelho[0], 230)
                self.assertLess(vermelho[1] + vermelho[2], 35)
            # Fundo desfocado: o próprio vídeo, borrado e mais escuro (vermelho, não preto).
            topo = quadro({'enquadramento_vertical': 'inteiro'}).getpixel((540, 200))
            self.assertGreater(topo[0], 120)
            self.assertLess(topo[0], 245)
            self.assertLess(topo[1] + topo[2], 60)
            # Fundo preto: faixas pretas em cima e embaixo.
            preto = quadro({'enquadramento_vertical': 'inteiro', 'fundo_inteiro': 'preto'})
            for y in (200, 1700):
                self.assertLess(sum(preto.getpixel((540, y))), 10)
            # Preencher (o padrão) continua cortando as laterais: nada de branco na borda.
            self.assertLess(quadro({}).getpixel((30, 960))[1], 35)

    def test_video_inteiro_so_vale_com_o_estudio_desligado(self):
        inteiro = {'enquadramento_vertical': 'inteiro'}
        self.assertIn('int_fundo', compor_video(inteiro, 1920, 1080)[0])
        filtro, altura = compor_video({**inteiro, 'modo_estudio_ativo': True,
            'crop_webcam': {'w': 30, 'h': 30, 'x': 0, 'y': 0}}, 1920, 1080)
        self.assertNotIn('int_fundo', filtro)
        self.assertEqual(altura, 608)

    @skipUnless(shutil.which('ffmpeg'), 'FFmpeg ausente')
    def test_foco_do_conteudo_desloca_o_recorte_vertical(self):
        with tempfile.TemporaryDirectory() as pasta:
            # Faixas verticais: vermelho | verde | azul. O recorte 9:16 pega cerca de 1/3 da largura.
            origem = Image.new('RGB', (320, 180), 'lime')
            origem.paste('red', (0, 0, 100, 180))
            origem.paste('blue', (220, 0, 320, 180))
            caminho = Path(pasta)/'origem.png'
            origem.save(caminho)

            def centro(config, altura_saida=1920):
                filtro, altura = compor_video(config, 320, 180)
                resultado = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(caminho), '-filter_complex', filtro,
                    '-map', '[v_final]', '-frames:v', '1', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'],
                    capture_output=True, timeout=30)
                self.assertEqual(resultado.returncode, 0, resultado.stderr)
                imagem = Image.frombytes('RGB', (1080, 1920), resultado.stdout)
                return imagem.getpixel((540, (altura + 1920) // 2))

            def dominante(pixel):
                return max(range(3), key=lambda canal: pixel[canal])

            self.assertEqual(dominante(centro({})), 1)  # Sem foco salvo: centro (verde).
            self.assertEqual(dominante(centro({'foco_conteudo': 0})), 0)
            self.assertEqual(dominante(centro({'foco_conteudo': 100})), 2)
            estudio = {'modo_estudio_ativo': True, 'crop_webcam': {'w': 30, 'h': 30, 'x': 0, 'y': 0}}
            self.assertEqual(dominante(centro({**estudio, 'foco_conteudo': 0})), 0)
            self.assertEqual(dominante(centro({**estudio, 'foco_conteudo': 100})), 2)

    def test_foco_invalido_volta_para_o_centro(self):
        from core.composition import posicao_x
        for valor in (None, 'abc', float('nan'), float('inf')):
            self.assertEqual(posicao_x({'foco_conteudo': valor}), '(iw-ow)*0.5000')
        self.assertEqual(posicao_x({'foco_conteudo': 150}), '(iw-ow)*1.0000')
        self.assertEqual(posicao_x({'foco_conteudo': -5}), '(iw-ow)*0.0000')

    @skipUnless(shutil.which('ffmpeg'), 'FFmpeg ausente')
    def test_podcast_empilha_as_duas_pessoas_sem_faixas(self):
        with tempfile.TemporaryDirectory() as pasta:
            # Pessoa vermelha à esquerda, pessoa azul à direita, fundo branco.
            origem = Image.new('RGB', (320, 180), 'white')
            origem.paste('red', (10, 30, 150, 150))
            origem.paste('blue', (170, 30, 310, 150))
            caminho = Path(pasta)/'origem.png'
            origem.save(caminho)
            # Áreas 9:8 dentro de cada pessoa (porcentagem de 320x180).
            esquerda = {'x': 20/320*100, 'y': 40/180*100, 'w': 90/320*100, 'h': 80/180*100}
            direita = {'x': 200/320*100, 'y': 40/180*100, 'w': 90/320*100, 'h': 80/180*100}

            def render(config):
                filtro, altura = compor_video(config, 320, 180)
                resultado = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(caminho), '-filter_complex', filtro,
                    '-map', '[v_final]', '-frames:v', '1', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'],
                    capture_output=True, timeout=30)
                self.assertEqual(resultado.returncode, 0, resultado.stderr)
                return Image.frombytes('RGB', (1080, 1920), resultado.stdout), altura

            def cor(imagem, x, y, canal):
                pixel = imagem.getpixel((x, y))
                self.assertGreater(pixel[canal], 230, (x, y, pixel))
                self.assertLess(sum(pixel)-pixel[canal], 35, (x, y, pixel))

            podcast = {'modo_estudio_ativo': True, 'layout_estudio': 'podcast'}
            lados = {'crop_esquerda': esquerda, 'crop_direita': direita}
            imagem, altura = render({**podcast, **lados})
            self.assertEqual(altura, 960)
            for x in (5, 540, 1074):
                for y in (5, 480, 954):
                    cor(imagem, x, y, 0)  # Pessoa 1 ocupa toda a metade de cima.
                for y in (966, 1440, 1914):
                    cor(imagem, x, y, 2)  # Pessoa 2 ocupa toda a metade de baixo.
            invertido, _ = render({**podcast, **lados, 'podcast_direita_em_cima': True})
            cor(invertido, 540, 480, 2)
            cor(invertido, 540, 1440, 0)

    def test_podcast_so_vale_com_o_estudio_ativo_e_tem_areas_padrao(self):
        from core.composition import modo_podcast
        self.assertFalse(modo_podcast({'layout_estudio': 'podcast'}))
        self.assertFalse(modo_podcast({'modo_estudio_ativo': True}))
        self.assertTrue(modo_podcast({'modo_estudio_ativo': True, 'layout_estudio': 'podcast'}))
        filtro, altura = compor_video({'modo_estudio_ativo': False, 'layout_estudio': 'podcast'}, 1920, 1080)
        self.assertNotIn('vstack', filtro)
        self.assertEqual(altura, 0)
        # Sem os lados marcados, com áreas inválidas ou fora da sua metade, usa as duas metades padrão.
        filtro, altura = compor_video({'modo_estudio_ativo': True, 'layout_estudio': 'podcast',
                                       'crop_esquerda': {'x': 30, 'y': 0, 'w': 40, 'h': 50},
                                       'crop_direita': None}, 1920, 1080)
        self.assertEqual(altura, 960)
        self.assertIn('crop=960:852:0:112', filtro)
        self.assertIn('crop=960:852:960:112', filtro)

    @skipUnless(shutil.which('ffmpeg'), 'FFmpeg ausente')
    def test_podcast_com_area_vertical_mostra_a_faixa_central(self):
        with tempfile.TemporaryDirectory() as pasta:
            # Coluna vertical na metade esquerda: vermelho em cima e embaixo, verde na faixa central 9:8.
            origem = Image.new('RGB', (320, 180), 'white')
            origem.paste('red', (40, 0, 130, 180))
            origem.paste('lime', (40, 50, 130, 130))
            caminho = Path(pasta)/'origem.png'
            origem.save(caminho)
            # Área 9:16 de 90x160 px; a faixa 9:8 do centro tem 90x80 px (y de 50 a 130).
            area = {'x': 40/320*100, 'y': 10/180*100, 'w': 90/320*100, 'h': 160/180*100}
            filtro, _ = compor_video({'modo_estudio_ativo': True, 'layout_estudio': 'podcast',
                                      'crop_esquerda': area}, 320, 180)
            resultado = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(caminho), '-filter_complex', filtro,
                '-map', '[v_final]', '-frames:v', '1', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'],
                capture_output=True, timeout=30)
            self.assertEqual(resultado.returncode, 0, resultado.stderr)
            imagem = Image.frombytes('RGB', (1080, 1920), resultado.stdout)
            for y in (10, 480, 950):  # Metade de cima: o lado esquerdo.
                pixel = imagem.getpixel((540, y))
                self.assertGreater(pixel[1], 230, (y, pixel))
                self.assertLess(pixel[0] + pixel[2], 35, (y, pixel))

    def test_podcast_perfil_centralizado_usa_um_corte_vertical_unico(self):
        from core.composition import modo_podcast
        config = {'modo_estudio_ativo': True, 'layout_estudio': 'podcast', 'perfil_podcast': 'centralizado',
                  'foco_conteudo': 30}
        filtro, altura = compor_video(config, 1920, 1080)
        self.assertEqual(altura, 0)
        self.assertNotIn('vstack', filtro)
        self.assertIn('crop=1080:1920:(iw-ow)*0.3000', filtro)
        self.assertTrue(modo_podcast(config))
        from core.composition import legenda_no_centro
        self.assertFalse(legenda_no_centro(config))  # No corte único a legenda volta para baixo.
        self.assertTrue(legenda_no_centro({**config, 'perfil_podcast': 'dividido'}))
        self.assertFalse(legenda_no_centro({'modo_estudio_ativo': True, 'layout_estudio': 'webcam'}))


class MarcaNoPodcastTests(TestCase):
    marca = {'largura_pct': 35, 'x_pct': 100, 'y_pct': 50, 'posicao': 'divisao', 'aspecto': 2}

    def test_podcast_sempre_no_topo_com_a_posicao_horizontal_escolhida(self):
        from core import branding
        # Sem o topo, "divisão" poria a marca na emenda da tela dividida, em cima da legenda.
        self.assertIn('overlay=702:866', branding.filtro_marca(self.marca, 960))
        self.assertIn(f'overlay=702:{branding.MARGEM_TOPO_PODCAST}', branding.filtro_marca(self.marca, 960, topo=True))
        self.assertIn(f'overlay=702:{branding.MARGEM_TOPO_PODCAST}', branding.filtro_marca(self.marca, 0, topo=True))

    def test_posicao_topo_escolhida_fora_do_podcast(self):
        from core import branding
        self.assertIn(f'overlay=702:{branding.MARGEM_TOPO_PODCAST}',
                      branding.filtro_marca({**self.marca, 'posicao': 'topo'}, 600))
        self.assertEqual(branding.MarcaConfig(posicao='topo').posicao, 'topo')


class MarcaNasCenasDaWebcamTests(TestCase):
    """Webcam + Conteúdo por cenas: com a marca em Divisão, ela sobe ao topo quando a cena não tem divisão."""
    marca = {'largura_pct': 20, 'x_pct': 50, 'y_pct': 50, 'posicao': 'divisao', 'aspecto': 1}
    config = dict(modo_estudio_ativo=True, layout_estudio='webcam', crop_webcam=dict(w=30))
    segmentos = [(0, 1, 'webcam', {}), (1, 2, 'conteudo', {}), (2, 3, 'webcam', {}), (3, 4, 'close', {})]

    def test_trechos_sem_divisao_seguem_as_cenas(self):
        from core.composition import trechos_sem_divisao
        self.assertEqual(trechos_sem_divisao(self.config, self.segmentos), [(1, 2), (3, math.inf)])
        self.assertEqual(trechos_sem_divisao(self.config, None), [])
        self.assertEqual(trechos_sem_divisao(self.config, [(0, 5, 'webcam', {})]), [])
        podcast = {**self.config, 'layout_estudio': 'podcast'}
        self.assertEqual(trechos_sem_divisao(podcast, [(0, 1, 'centralizado')]), [])

    def test_so_a_marca_em_divisao_muda_de_lugar(self):
        from core import branding
        trechos = [(1, 2), (3, math.inf)]
        filtro = branding.filtro_marca(self.marca, 960, sem_divisao=trechos)
        self.assertIn(f"overlay=432:'if(gte(t,0.998)*lt(t,1.998)+gte(t,2.998),{branding.MARGEM_TOPO_PODCAST},852)'", filtro)
        # Sem trechos, manual ou topo: posição fixa, como antes.
        self.assertIn('overlay=432:852:', branding.filtro_marca(self.marca, 960))
        self.assertIn('overlay=432:', branding.filtro_marca({**self.marca, 'posicao': 'manual'}, 960, sem_divisao=trechos))
        self.assertNotIn('if(', branding.filtro_marca({**self.marca, 'posicao': 'manual'}, 960, sem_divisao=trechos))

    def test_ffmpeg_move_a_marca_no_meio_do_corte(self):
        import shutil as _sh
        import subprocess
        import numpy as np
        from core import branding
        if not _sh.which('ffmpeg'):
            self.skipTest('ffmpeg ausente')
        filtro = '[0:v]null[v_final];' + branding.filtro_marca(self.marca, 960, sem_divisao=[(1, math.inf)])
        comando = ['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'color=black:s=1080x1920:r=10:d=2',
                   '-f', 'lavfi', '-i', 'color=white:s=64x64', '-filter_complex', filtro, '-map', '[v_marca]',
                   '-frames:v', '20', '-f', 'rawvideo', '-pix_fmt', 'gray', '-']
        bruto = subprocess.run(comando, capture_output=True)
        self.assertEqual(bruto.returncode, 0, bruto.stderr.decode(errors='ignore'))
        quadros = np.frombuffer(bruto.stdout, dtype=np.uint8).reshape(-1, 1920, 1080)
        meio_topo = branding.MARGEM_TOPO_PODCAST + 100
        self.assertGreater(quadros[2][960, 540], 200)   # t=0,2 s: na divisão
        self.assertLess(quadros[2][meio_topo, 540], 50)
        self.assertGreater(quadros[15][meio_topo, 540], 200)  # t=1,5 s: no topo
        self.assertLess(quadros[15][960, 540], 50)


class WebcamLivreTests(TestCase):
    def test_webcam_vertical_entra_inteira_com_sobras_desfocadas(self):
        import shutil as _sh
        if not _sh.which('ffmpeg'):
            self.skipTest('FFmpeg ausente')
        from core.composition import ALTURA_WEBCAM
        with tempfile.TemporaryDirectory() as pasta:
            origem = Image.new('RGB', (320, 180), 'black')
            origem.paste((255, 0, 0), (240, 30, 300, 150))  # webcam vertical vermelha (60 x 120)
            caminho = Path(pasta) / 'origem.png'
            origem.save(caminho)
            filtro, altura = compor_video({'modo_estudio_ativo': True,
                'crop_webcam': {'x': 75, 'y': 100 / 6, 'w': 18.75, 'h': 200 / 3}}, 320, 180)
            self.assertEqual(altura, ALTURA_WEBCAM)
            self.assertIn('boxblur', filtro)
            resultado = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(caminho), '-filter_complex', filtro,
                '-map', '[v_final]', '-frames:v', '1', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], capture_output=True, timeout=30)
            self.assertEqual(resultado.returncode, 0, resultado.stderr)
            imagem = Image.frombytes('RGB', (1080, 1920), resultado.stdout)
            self.assertGreater(imagem.getpixel((540, 300))[0], 200)  # webcam inteira no centro
            lateral = imagem.getpixel((40, 300))
            self.assertGreater(lateral[0], 120)  # sobra: a própria webcam desfocada, não barra preta
        filtro, _ = compor_video({'modo_estudio_ativo': True, 'crop_webcam': {'x': 60, 'y': 55, 'w': 35, 'h': 35}}, 1920, 1080)
        self.assertNotIn('boxblur', filtro)  # 16:9 preenche, como antes
