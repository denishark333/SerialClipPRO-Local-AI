"""O que fica e o que sai de um take: a pausa quieta sai, a fala e o que faz parte do vídeo ficam."""
from unittest import TestCase

import numpy as np

from core import silencio

TAXA = silencio.TAXA


def gravacao(duracao, sons, chiado=.0015):
    """Um chiado baixo com ``sons``: (início, fim, volume de 0 a 1) em segundos."""
    acaso = np.random.default_rng(7)
    audio = acaso.normal(0, chiado, round(duracao * TAXA))
    for inicio, fim, volume in sons:
        a, b = round(inicio * TAXA), round(fim * TAXA)
        audio[a:b] += acaso.normal(0, volume, b - a)
    return (np.clip(audio, -1, 1) * 32767).astype(np.int16)


class SilencioTests(TestCase):
    def ficam(self, duracao, falas, outros=(), **opcoes):
        audio = gravacao(duracao, [(a, b, .12) for a, b in falas] + list(outros), **opcoes)
        return [(round(a, 2), round(b, 2)) for a, b in silencio.com_som(audio, lambda _amostras: falas)]

    def test_tira_a_pausa_longa_o_comeco_e_o_fim_com_folga(self):
        self.assertEqual(self.ficam(10, [(2, 4), (6, 8)]), [(1.88, 4.2), (5.88, 8.2)])

    def test_a_pausa_curta_da_fala_fica(self):
        self.assertEqual(self.ficam(6, [(1, 2), (2.4, 4)]), [(.88, 4.2)])

    def test_risada_no_meio_fica_mesmo_sem_ser_fala(self):
        self.assertEqual(self.ficam(12, [(1, 3), (9, 10)], [(5, 6.5, .1)]), [(.88, 3.2), (4.88, 6.7), (8.88, 10.2)])

    def test_respiracao_e_clique_curto_nao_seguram_a_pausa(self):
        self.assertEqual(self.ficam(10, [(1, 3), (7, 9)], [(4, 4.6, .008), (5.5, 5.58, .3)]), [(.88, 3.2), (6.88, 9.2)])

    def test_barulho_antes_da_primeira_fala_e_depois_da_ultima_sai(self):
        self.assertEqual(self.ficam(12, [(4, 6)], [(1, 2, .2), (9, 10, .2)]), [(3.88, 6.2)])

    def test_risada_colada_no_fim_da_fala_fica(self):
        self.assertEqual(self.ficam(8, [(1, 3)], [(3.3, 4.5, .1)]), [(.88, 4.7)])

    def test_rua_barulhenta_corta_igual(self):
        self.assertEqual(self.ficam(10, [(2, 4), (6, 8)], chiado=.03), [(1.88, 4.2), (5.88, 8.2)])

    def test_sem_fala_o_take_fica_inteiro(self):
        self.assertEqual(self.ficam(5, []), [(0., 5.)])

    def test_nao_passa_das_pontas_do_arquivo(self):
        self.assertEqual(self.ficam(3, [(.05, 2.95)]), [(0., 3.)])

    def test_o_detector_de_verdade_acha_que_silencio_nao_e_fala(self):
        # O modelo vem com o faster-whisper: aqui, só que ele abre e que chiado sozinho não vira fala.
        self.assertEqual(silencio.com_som(gravacao(3, [])), [(0., 3.)])
