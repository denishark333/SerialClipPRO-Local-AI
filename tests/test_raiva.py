"""Raiva (grupo Clima do Editor): vermelho, tremor contínuo, borrão e rabiscos das bordas, num trecho do corte."""
import subprocess
import tempfile
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from core import efeitos, review
from core.execution import Execucao
from core.subtitles import _tempo


def raiva(inicio, fim):
    return {'tipo': 'raiva', 'inicio': inicio, 'fim': fim}


class RaivaTests(TestCase):
    def test_vale_como_bloco_e_sai_sem_parametros(self):
        self.assertEqual(efeitos.validar([{**raiva(11, 13), 'x': 5}], 10, 20), [raiva(11.0, 13.0)])
        with self.assertRaises(ValueError):
            efeitos.validar([raiva(11, 11.1)], 10, 20)

    def test_filtros_no_tempo_do_corte_final_e_o_tremor_com_a_camera(self):
        lista = efeitos.validar([raiva(12, 14)], 10, 20)
        partes = efeitos.pedacos(lista, 10, 20)
        clima = efeitos.filtro_clima(lista, partes)
        for parte in ('avgblur', 'colorchannelmixer', 'format=yuv420p', 'vignette', "between(t,2.000,4.000)"):
            self.assertIn(parte, clima)
        # O eq antes do misturador (depois dele a imagem é RGB) e sem o tmix, que corrompe num trecho.
        self.assertLess(clima.index(',eq='), clima.index('colorchannelmixer'))
        self.assertNotIn('tmix', clima)
        self.assertIn(f'{efeitos.TREMOR_RAIVA}*between(t,2.000,4.000)*sin(t*97', efeitos.filtro_camera(lista, partes))
        self.assertEqual(efeitos.filtro_clima([], partes), '')

    def test_rabiscos_cobrem_o_trecho_em_levas_e_se_repetem_iguais(self):
        lista = efeitos.validar([raiva(12, 13)], 10, 20)
        partes = efeitos.pedacos(lista, 10, 20)
        linhas = efeitos.rabiscos_ass(lista, partes, _tempo)
        self.assertEqual(linhas, efeitos.rabiscos_ass(lista, partes, _tempo))
        eventos = linhas.splitlines()
        # Levas de 0,09 s de 2,00 a 2,99 s (a sobra final, menor que 0,02 s, fica sem leva nova).
        self.assertEqual(len(eventos), 11 * efeitos.RABISCOS_POR_LEVA)
        self.assertTrue(eventos[0].startswith('Dialogue: 3,0:00:02.00,0:00:02.09,'))
        self.assertTrue(all('\\p1}m ' in linha for linha in eventos))
        self.assertEqual(eventos[-1].split(',')[2], '0:00:02.99')
        self.assertEqual(efeitos.rabiscos_ass([], partes, _tempo), '')


class RaivaRenderTests(TestCase):
    def test_o_trecho_da_raiva_sai_vermelho_e_o_resto_como_era(self):
        with tempfile.TemporaryDirectory() as pasta:
            raiz = Path(pasta)
            fonte = raiz/'fonte.mp4'
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', 'testsrc2=s=640x360:r=30:d=20',
                            '-f', 'lavfi', '-i', 'sine=frequency=440:duration=20', '-c:v', 'libx264', '-preset', 'ultrafast',
                            '-c:a', 'aac', '-shortest', str(fonte)], check=True, capture_output=True, timeout=60)
            origem = dict(inicio=10., fim=16., a=0., b=20., ampliado=str(fonte), duracao=20.,
                          transcricao={'palavras': []}, termos='', idioma='pt')
            corte = dict(trecho_path=str(fonte), duracao=6., palavras=[], reserva_origem=origem)
            finais = raiz/'finais'
            finais.mkdir()
            with patch.object(review, 'ROOT', raiz/'bases'), patch.object(review, 'PASTA_DESTINO', str(finais)), \
                    patch.object(review, 'config_legenda', return_value=dict(estilo_legenda='classico', posicao_legenda='embaixo')):
                identificador = review.guardar(corte, 'corte.mp4', {}, None, 640, 360, 'sessao', execucao=Execucao())
                review.aplicar(identificador, [], 0, efeitos=[raiva(12, 14)])
                saida = finais/'corte.mp4'

                def cor_media(t):
                    bruto = subprocess.run(['ffmpeg', '-v', 'error', '-ss', str(t), '-i', str(saida), '-frames:v', '1',
                                            '-vf', 'scale=27:48', '-pix_fmt', 'rgb24', '-f', 'rawvideo', '-'],
                                           capture_output=True, check=True, timeout=20).stdout
                    return [sum(bruto[c::3]) / (len(bruto) / 3) for c in range(3)]
                fora, dentro = cor_media(1.0), cor_media(3.0)
            # Dentro: o vermelho domina com folga (sem as cores estouradas de um filtro fora de ordem).
            self.assertGreater(dentro[0], dentro[1] + 40)
            self.assertGreater(dentro[0], dentro[2] + 40)
            self.assertLess(abs(fora[0] - fora[1]), 40)
