import subprocess
import tempfile
from pathlib import Path
from unittest import TestCase

import numpy as np
from pydantic import ValidationError

from core.composition import (TEMPLATES, compor_video, modo_template, opcoes_no_template, posicao_da_legenda,
                              video_no_template)
from core.estudio import StudioConfigRequest
from core.subtitles import escrever_ass, filtro_legenda, linha_titulo

QUADRO = {'w': 100, 'h': 100, 'x': 0, 'y': 0}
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
        modelo = TEMPLATES['moldura_branca']
        self.assertEqual(video_no_template(modelo, 1920, 1080), (992, 558))
        w, h = video_no_template(modelo, 1080, 1920)
        self.assertEqual(h, 1152)
        self.assertLess(w, 1080)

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
        # Fora do template, nada muda.
        self.assertIs(opcoes_no_template({'enquadramento_vertical': 'inteiro'}, OPCOES, 1920, 1080), OPCOES)

    def test_o_titulo_simples_no_template_sai_na_cor_do_fundo_sem_contorno(self):
        linha = linha_titulo('Oi', 3, opcoes_no_template(config('moldura_preta'), OPCOES, 1920, 1080))
        self.assertIn('\\bord0\\shad0\\1c&HFFFFFF&', linha)
        self.assertNotIn('\\bord0', linha_titulo('Oi', 3, OPCOES))


class RenderTemplateTests(TestCase):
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
