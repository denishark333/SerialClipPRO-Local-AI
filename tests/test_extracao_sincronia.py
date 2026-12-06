"""Extração com vídeo e áudio em fontes separadas (listas HLS da Twitch) sai sincronizada.

Com -ss na entrada de cada fonte, a lista de vídeo da Twitch caía no segmento seguinte e o vídeo
do trecho começava quase 2 s depois do áudio (medido na VOD real: vídeo em 1,816 s, áudio em 0).
A extração entra antes do corte nas duas fontes, no mesmo ponto, e corta exato na saída.
"""
import contextlib
import io
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from core import context_pipeline
from core.execution import Execucao


@unittest.skipUnless(shutil.which('ffmpeg'), 'FFmpeg ausente')
class CorteLocalRealTests(unittest.TestCase):
    """O trecho exato tirado do arquivo com a margem sai com áudio e vídeo alinhados e na duração certa."""

    def test_audio_e_video_comecam_juntos_e_duram_o_corte(self):
        with tempfile.TemporaryDirectory() as pasta:
            ampliado, trecho = str(Path(pasta) / 'ampliado.mp4'), str(Path(pasta) / 'trecho.mp4')
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', 'testsrc2=size=320x180:rate=30:d=50',
                            '-f', 'lavfi', '-i', 'sine=frequency=440:duration=50', '-c:v', 'libx264', '-preset',
                            'ultrafast', '-c:a', 'aac', '-shortest', ampliado], check=True, capture_output=True, timeout=60)
            context_pipeline.cortar_trecho_local(ampliado, trecho, 15.0, 20.0, Execucao())
            probe = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'stream=codec_type,start_time,duration',
                                    '-of', 'json', trecho], check=True, capture_output=True, text=True, timeout=20)
            fluxos = {s['codec_type']: s for s in json.loads(probe.stdout)['streams']}
            self.assertEqual(set(fluxos), {'video', 'audio'})
            self.assertAlmostEqual(float(fluxos['video']['start_time']), float(fluxos['audio']['start_time']), delta=.05)
            for fluxo in fluxos.values():
                self.assertAlmostEqual(float(fluxo['duration']), 20.0, delta=.1)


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
        download, local = comandos
        return download, local

    @staticmethod
    def entradas(comando):
        """[(-ss, fonte)] de cada -i, e o -ss de saída (depois da última entrada), se houver."""
        pares = [(comando[i - 1] if i >= 2 and comando[i - 2] == '-ss' else None, comando[i + 1])
                 for i, valor in enumerate(comando) if valor == '-i']
        ultima = max(i for i, valor in enumerate(comando) if valor == '-i')
        saida = [comando[i + 1] for i in range(ultima, len(comando) - 1) if comando[i] == '-ss']
        return pares, saida

    def test_fontes_separadas_entram_no_mesmo_ponto_e_cortam_na_saida(self):
        # Baixa o corte (800,22 s a 820,22 s) com os 15 s da Revisão de cada lado: 785,22 s a 835,22 s.
        download, _ = self.extrair(800.22)
        pares, saida = self.entradas(download)
        self.assertEqual(pares, [('775.220', 'video.m3u8'), ('775.220', 'audio.m3u8')])
        self.assertEqual(saida, ['10.000'])
        self.assertAlmostEqual(float(download[download.index('-t') + 1]), 50.0)

    def test_trecho_exato_sai_do_arquivo_local_decodificando(self):
        download, local = self.extrair(800.22)
        # Uma entrada só, o arquivo baixado; o -ss vem depois dela (decodifica e corta na saída).
        pares, saida = self.entradas(local)
        self.assertEqual(pares, [(None, download[-1])])
        self.assertEqual(saida, ['15.000'])
        self.assertAlmostEqual(float(local[local.index('-t') + 1]), 20.0)
        self.assertNotIn('copy', local)
        self.assertIn('trecho_contexto_1.mp4', local[-1])

    def test_corte_no_comeco_do_video_nao_pede_tempo_negativo(self):
        download, local = self.extrair(3.5)
        pares, saida = self.entradas(download)
        self.assertEqual(pares, [('0.000', 'video.m3u8'), ('0.000', 'audio.m3u8')])
        self.assertEqual(saida, ['0.000'])
        self.assertEqual(self.entradas(local)[1], ['3.500'])

    def test_fonte_unica_usa_a_mesma_regra(self):
        download, local = self.extrair(120.0, fonte_audio='video.mp4', fonte_video='video.mp4')
        pares, saida = self.entradas(download)
        self.assertEqual(pares, [('95.000', 'video.mp4')])
        self.assertEqual(saida, ['10.000'])
        self.assertEqual(self.entradas(local)[1], ['15.000'])
