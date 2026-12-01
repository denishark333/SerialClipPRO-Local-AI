"""Extração com vídeo e áudio em fontes separadas (listas HLS da Twitch) sai sincronizada.

Com -ss na entrada de cada fonte, a lista de vídeo da Twitch caía no segmento seguinte e o vídeo
do trecho começava quase 2 s depois do áudio (medido na VOD real: vídeo em 1,816 s, áudio em 0).
A extração entra antes do corte nas duas fontes, no mesmo ponto, e corta exato na saída.
"""
import contextlib
import io
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from core import context_pipeline
from core.execution import Execucao


class ExtracaoSincroniaTests(unittest.TestCase):
    def extrair(self, inicio, fonte_audio='audio.m3u8', fonte_video='video.m3u8'):
        comandos = []

        def executar(cmd, **kwargs):
            comandos.append(list(cmd))
            Path(cmd[-1]).write_bytes(b'trecho')
            return subprocess.CompletedProcess(cmd, 0, '', '')

        selecionado = {'inicio': inicio, 'fim': inicio + 20.0, 'avaliacao': 'recomendado', 'nota': 12}
        resultado = {'selecionados': [selecionado], 'resumo_curadoria': {'situacao': 'completa'}}
        transcricao = {'duracao': 9000, 'segmentos': [], 'palavras': []}
        with tempfile.TemporaryDirectory() as pasta, contextlib.ExitStack() as pilha:
            for nome, valor in [('REPORT_DIR', Path(pasta)), ('executar_comando', executar),
                                ('transcrever_completo', lambda *a, **k: (transcricao, 'cache.json')),
                                ('analisar_contexto', lambda *a, **k: resultado),
                                ('tem_trilha', lambda *a, **k: True)]:
                pilha.enter_context(patch.object(context_pipeline, nome, valor))
            pilha.enter_context(patch.object(context_pipeline, 'atualizar_estado'))
            pilha.enter_context(contextlib.redirect_stdout(io.StringIO()))
            context_pipeline.preparar_cortes_contextuais('https://www.twitch.tv/videos/1', fonte_audio, fonte_video,
                                                         pasta, 1, Execucao(), 0, '', modo='contexto')
        comando, = comandos
        return comando

    @staticmethod
    def entradas(comando):
        """[(-ss, fonte)] de cada -i, e o -ss de saída (depois da última entrada), se houver."""
        pares = [(comando[i - 1] if comando[i - 2] == '-ss' else None, comando[i + 1])
                 for i, valor in enumerate(comando) if valor == '-i']
        ultima = max(i for i, valor in enumerate(comando) if valor == '-i')
        saida = [comando[i + 1] for i in range(ultima, len(comando) - 1) if comando[i] == '-ss']
        return pares, saida

    def test_fontes_separadas_entram_no_mesmo_ponto_e_cortam_na_saida(self):
        pares, saida = self.entradas(self.extrair(800.22))
        self.assertEqual(pares, [('790.220', 'video.m3u8'), ('790.220', 'audio.m3u8')])
        self.assertEqual(saida, ['10.000'])
        comando = self.extrair(800.22)
        self.assertEqual(comando[comando.index('-t') + 1], '20.0')

    def test_corte_no_comeco_do_video_nao_pede_tempo_negativo(self):
        pares, saida = self.entradas(self.extrair(3.5))
        self.assertEqual(pares, [('0.000', 'video.m3u8'), ('0.000', 'audio.m3u8')])
        self.assertEqual(saida, ['3.500'])

    def test_fonte_unica_usa_a_mesma_regra(self):
        pares, saida = self.entradas(self.extrair(120.0, fonte_audio='video.mp4', fonte_video='video.mp4'))
        self.assertEqual(pares, [('110.000', 'video.mp4')])
        self.assertEqual(saida, ['10.000'])
