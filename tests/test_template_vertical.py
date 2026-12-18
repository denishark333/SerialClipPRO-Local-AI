import subprocess
import tempfile
from pathlib import Path
from unittest import TestCase

import numpy as np
from pydantic import ValidationError

from core.composition import compor_video, medidas_do_template, modo_template, opcoes_no_template, posicao_da_legenda
from core.estudio import StudioConfigRequest, normalizar
from core.subtitles import escrever_ass, filtro_legenda, linha_titulo

QUADRO = {'w': 100, 'h': 100, 'x': 0, 'y': 0}
PAINEL = {'x': 2, 'y': 2, 'w': 15, 'h': 40}
OPCOES = dict(estilo_legenda='classico', fonte_legenda='bangers', cor_legenda='amarelo', tamanho_legenda=100,
              posicao_legenda='automatica', altura_legenda=50, mostrar_legenda=True, mostrar_titulo=True,
              cor_titulo='branco', tamanho_titulo=100, altura_titulo=22, estilo_titulo='simples')


def config(template='moldura_branca', **extra):
    return {'modo_estudio_ativo': False, 'enquadramento_vertical': 'template', 'template_vertical': template, **extra}


class TemplateTests(TestCase):
    def test_o_formato_aceita_o_template_e_recusa_um_desconhecido(self):
        base = {'modo_estudio_ativo': False, 'crop_jogo': QUADRO, 'crop_webcam': QUADRO}
        salvo = StudioConfigRequest(**base, enquadramento_vertical='template', template_vertical='moldura_preta')
        self.assertEqual((salvo.enquadramento_vertical, salvo.template_vertical), ('template', 'moldura_preta'))
        self.assertEqual(StudioConfigRequest(**base).template_vertical, 'moldura_branca')
        with self.assertRaises(ValidationError):
            StudioConfigRequest(**base, enquadramento_vertical='template', template_vertical='neon')

    def test_so_vale_sem_o_estudio_e_um_nome_desconhecido_vira_a_moldura_branca(self):
        self.assertTrue(modo_template(config()))
        self.assertFalse(modo_template(config(modo_estudio_ativo=True, crop_webcam={'w': 30, 'h': 30, 'x': 0, 'y': 0})))
        self.assertFalse(modo_template({**config(), 'enquadramento_vertical': 'inteiro'}))
        filtro, altura_webcam = compor_video(config('sumiu'), 1920, 1080, '')
        self.assertIn('color=0xFFFFFF', filtro)
        self.assertEqual(altura_webcam, 0)

    def test_o_video_cabe_inteiro_e_um_video_alto_deixa_as_faixas(self):
        self.assertEqual(medidas_do_template(config(), 1920, 1080)['video'][:2], (992, 558))
        w, h = medidas_do_template(config(), 1080, 1920)['video'][:2]
        self.assertEqual(h, 1152)
        self.assertLess(w, 1080)

    def test_recorte_da_tela_so_vale_com_a_chave_ligada_e_cabe_no_video(self):
        base = {'modo_estudio_ativo': False, 'crop_jogo': QUADRO, 'crop_webcam': QUADRO}
        self.assertFalse(StudioConfigRequest(**base).recorte_ativo)
        with self.assertRaises(ValidationError):
            StudioConfigRequest(**base, recorte_ativo=True, crop_recorte={'x': 90, 'y': 0, 'w': 20, 'h': 10})
        salvo = normalizar({**base, 'recorte_ativo': True, 'crop_recorte': PAINEL})
        self.assertEqual((salvo['recorte_ativo'], salvo['crop_recorte']), (True, PAINEL))
        desligado = config(crop_recorte=PAINEL)
        self.assertIsNone(medidas_do_template(desligado, 1920, 1080)['recorte'])
        self.assertEqual(compor_video(desligado, 1920, 1080), compor_video(config(), 1920, 1080))

    def test_recorte_fica_acima_do_video_no_formato_dele_e_as_faixas_sobram(self):
        for largura, altura in ((1920, 1080), (1080, 1920), (2560, 1080)):
            for box in (PAINEL, {'x': 80, 'y': 0, 'w': 20, 'h': 5}, QUADRO, {'x': 0, 'y': 0, 'w': 3, 'h': 100}):
                with self.subTest(video=(largura, altura), box=box):
                    m = medidas_do_template(config(recorte_ativo=True, crop_recorte=box), largura, altura)
                    (vw, vh, vx, vy), (rw, rh, rx, ry), (ow, oh, _, _) = m['video'], m['recorte'], m['origem']
                    self.assertLess(ry + rh, vy)
                    self.assertGreaterEqual(min(vx, rx), 0)
                    self.assertLessEqual(max(vx + vw, rx + rw), 1080)
                    self.assertGreaterEqual(m['faixa'], 380)
                    self.assertGreaterEqual(1920 - vy - vh, 380)
                    self.assertAlmostEqual(rw / rh / (ow / oh), 1, delta=.06)

    def test_medidas_iguais_as_da_previa(self):
        # Os mesmos números de frontend/test/templatesVertical.test.js: a prévia e o vídeo não divergem.
        m = medidas_do_template(config(recorte_ativo=True, crop_recorte=PAINEL), 1920, 1080)
        esperado = {'video': (91.85, 29.06, 4.07, 48.44), 'recorte': (29.63, 25.0, 35.19, 22.19)}
        for parte, valores in esperado.items():
            obtido = [v / t * 100 for v, t in zip(m[parte], (1080, 1920, 1080, 1920), strict=True)]
            for a, b in zip(obtido, valores, strict=True):
                self.assertAlmostEqual(a, b, delta=.25)

    def test_titulo_e_legenda_automatica_vao_para_as_faixas(self):
        opcoes = opcoes_no_template(config('moldura_branca'), OPCOES, 1920, 1080)
        faixa = (1920 - 558) / 2 / 1920
        self.assertAlmostEqual(opcoes['altura_titulo'], faixa / 2 * 100, places=2)
        self.assertEqual(opcoes['posicao_legenda'], 'manual')
        self.assertAlmostEqual(opcoes['altura_legenda'], (1 - faixa / 2) * 100, places=2)
        self.assertEqual(opcoes['cor_titulo_rgb'], '111111')
        # A posição escolhida na Marca do Canal e os estilos com forma ficam como estão.
        escolhida = opcoes_no_template(config(), {**OPCOES, 'posicao_legenda': 'topo', 'estilo_titulo': 'caixa'}, 1920, 1080)
        self.assertEqual(escolhida['posicao_legenda'], 'topo')
        self.assertNotIn('cor_titulo_rgb', escolhida)
        # No fundo desfocado, o título vai para a faixa, com a cor e o contorno da Marca do Canal.
        desfocado = opcoes_no_template(config('fundo_desfocado'), OPCOES, 1920, 1080)
        self.assertNotIn('cor_titulo_rgb', desfocado)
        self.assertLess(desfocado['altura_titulo'], 18)
        # Fora do template, nada muda.
        self.assertIs(opcoes_no_template({'enquadramento_vertical': 'inteiro'}, OPCOES, 1920, 1080), OPCOES)

    def test_o_titulo_simples_no_template_sai_na_cor_do_fundo_sem_contorno(self):
        linha = linha_titulo('Oi', 3, opcoes_no_template(config('moldura_preta'), OPCOES, 1920, 1080))
        self.assertIn('\\bord0\\shad0\\1c&HFFFFFF&', linha)
        self.assertNotIn('\\bord0', linha_titulo('Oi', 3, OPCOES))


class RenderTemplateTests(TestCase):
    def test_fundo_desfocado_e_o_proprio_video_com_e_sem_recorte(self):
        from PIL import Image
        for extra in ({}, {'recorte_ativo': True, 'crop_recorte': PAINEL}):
            with self.subTest(recorte=bool(extra)), tempfile.TemporaryDirectory() as pasta:
                cfg = config('fundo_desfocado', **extra)
                saida = Path(pasta) / 'q.png'
                subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', 'color=c=0x2040a0:size=1920x1080:d=0.5',
                                '-filter_complex', compor_video(cfg, 1920, 1080)[0], '-map', '[v_final]',
                                '-frames:v', '1', str(saida)], check=True)
                img = np.asarray(Image.open(saida).convert('RGB')).astype(int)
                w, h, x, y = medidas_do_template(cfg, 1920, 1080)['video']
                self.assertEqual((w, x), (1080, 0))
                self.assertLess(abs(img[y + h // 2, 540] - [0x20, 0x40, 0xa0]).max(), 12)
                # No topo, o azul do vídeo mais escuro: nem liso branco, nem preto.
                self.assertGreater(img[40, 540, 2], 100)
                self.assertLess(img[40, 540, 2], img[y + h // 2, 540, 2])

    def test_o_recorte_sai_no_lugar_das_medidas(self):
        cfg = config('moldura_branca', recorte_ativo=True, crop_recorte=PAINEL)
        with tempfile.TemporaryDirectory() as pasta:
            saida = Path(pasta) / 'q.png'
            # Um painel vermelho exatamente na área do recorte, sobre um vídeo azul.
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i',
                            'color=c=0x2040a0:size=1920x1080:d=0.5,drawbox=x=38:y=20:w=290:h=434:color=red:t=fill',
                            '-filter_complex', compor_video(cfg, 1920, 1080)[0], '-map', '[v_final]', '-frames:v', '1',
                            str(saida)], check=True)
            from PIL import Image
            img = np.asarray(Image.open(saida).convert('RGB')).astype(int)
        medidas = medidas_do_template(cfg, 1920, 1080)
        w, h, x, y = medidas['recorte']
        for px, py in ((x + 8, y + 8), (x + w - 8, y + h - 8), (x + w // 2, y + h // 2)):
            self.assertGreater(img[py, px, 0], 200)
            self.assertLess(img[py, px, 2], 60)
        self.assertTrue((img[y + h // 2, x - 20] > 245).all(), 'fundo liso ao lado do recorte')
        vw, vh, vx, vy = medidas['video']
        self.assertLess(abs(img[vy + vh - 20, vx + vw - 20] - [0x20, 0x40, 0xa0]).max(), 12)

    def test_moldura_branca_com_titulo_escuro_em_cima_e_legenda_embaixo(self):
        with tempfile.TemporaryDirectory() as pasta:
            cfg = config('moldura_branca')
            opcoes = opcoes_no_template(cfg, OPCOES, 1920, 1080)
            ass = Path(pasta) / 'l.ass'
            escrever_ass(ass, [[{'start': 0, 'end': 1, 'word': 'LEGENDA'}]],
                         centro=posicao_da_legenda(cfg, None, opcoes['posicao_legenda'], opcoes['altura_legenda']),
                         titulo=linha_titulo('TITULO', 1, opcoes))
            filtro, _ = compor_video(cfg, 1920, 1080, filtro_legenda(ass, opcoes))
            saida = Path(pasta) / 'q.png'
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', 'color=c=0x2040a0:size=1920x1080:d=0.5',
                            '-filter_complex', filtro, '-map', '[v_final]', '-frames:v', '1', str(saida)], check=True)
            from PIL import Image
            img = np.asarray(Image.open(saida).convert('RGB')).astype(int)
        self.assertEqual(img.shape[:2], (1920, 1080))
        # Fundo branco nos cantos; o vídeo azul inteiro no meio, com margem dos lados.
        self.assertTrue((img[10, 10] > 245).all())
        self.assertTrue((img[960, 20] > 245).all())
        self.assertLess(abs(img[960, 540] - [0x20, 0x40, 0xa0]).max(), 12)
        topo, base = img[:681], img[1239:]
        escuros = (topo.max(axis=2) < 80).sum()
        self.assertGreater(escuros, 500, 'o título escuro aparece na faixa de cima')
        amarelos = ((base[..., 0] > 200) & (base[..., 1] > 180) & (base[..., 2] < 90)).sum()
        self.assertGreater(amarelos, 500, 'a legenda amarela aparece na faixa de baixo')
