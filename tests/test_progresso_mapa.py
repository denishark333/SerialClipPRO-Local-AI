import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from core import audio, execution, hybrid
from core.execution import Execucao, executar_comando


def saida_ffmpeg(segundos):
    """stderr no formato do ametadata=print: um par tempo/RMS por segundo."""
    linhas = []
    for t in range(segundos):
        linhas.append(f'frame:{t} pts:{t * 16000} pts_time:{t}')
        linhas.append(f'lavfi.astats.Overall.RMS_level={-20 - t % 7}')
    return '\n'.join(linhas)


class LerProgressoTests(unittest.TestCase):
    def test_usa_o_ultimo_out_time_gravado(self):
        with tempfile.TemporaryDirectory() as pasta:
            arquivo = Path(pasta) / 'p.txt'
            arquivo.write_text('out_time_us=1000000\nprogress=continue\nout_time_us=2500000\nprogress=continue\n')
            self.assertEqual(audio.ler_progresso(arquivo), 2.5)

    def test_arquivo_ausente_ou_sem_tempo(self):
        with tempfile.TemporaryDirectory() as pasta:
            arquivo = Path(pasta) / 'p.txt'
            self.assertIsNone(audio.ler_progresso(arquivo))
            arquivo.write_text('progress=continue\nout_time_us=N/A\n')
            self.assertIsNone(audio.ler_progresso(arquivo))


class VarreduraComProgressoTests(unittest.TestCase):
    def test_monitor_le_o_arquivo_de_progresso(self):
        comandos, avisos = [], []

        def falso(cmd, monitor=None, **kwargs):
            comandos.append(cmd)
            Path(cmd[cmd.index('-progress') + 1]).write_text('out_time_us=1800000000\nprogress=continue\n')
            monitor(3)
            return subprocess.CompletedProcess(cmd, 0, '', saida_ffmpeg(30))

        with patch.object(execution, 'executar_comando', side_effect=falso):
            mapa = audio.detectar_segmentos_narrativos('fonte', ignorar_inicio_segundos=0, retornar_detalhes=True,
                                                       duracao=3600, ao_progresso=lambda *a: avisos.append(a))
        self.assertEqual(avisos, [(1800.0, 3600)])
        # -progress entra antes da saída nula, que precisa continuar no fim.
        self.assertEqual(comandos[0][-3:], ['-f', 'null', '-'])
        self.assertEqual(mapa['duracao'], 30)

    def test_sem_duracao_a_barra_nao_anda_mas_o_vigia_continua(self):
        def falso(cmd, monitor=None, **kwargs):
            # O progresso existe para o vigia de travamento; sem duração, não vira barra.
            self.assertIn('-progress', cmd)
            monitor(3)
            return subprocess.CompletedProcess(cmd, 0, '', saida_ffmpeg(30))

        with patch.object(execution, 'executar_comando', side_effect=falso):
            audio.detectar_segmentos_narrativos('fonte', ignorar_inicio_segundos=0, retornar_detalhes=True,
                                                ao_progresso=lambda *a: self.fail('sem duração não há progresso'))

    def test_mapear_audio_leva_a_barra_de_15_a_25(self):
        estados = []

        def detectar(*args, ao_progresso=None, duracao=None, **kwargs):
            ao_progresso(0, duracao)
            ao_progresso(duracao / 2, duracao)
            ao_progresso(duracao, duracao)
            return {'picos': [100], 'duracao': duracao}

        with patch.object(hybrid, 'medir_duracao', return_value=41519), \
                patch.object(hybrid, 'detectar_segmentos_narrativos', side_effect=detectar), \
                patch.object(hybrid, 'atualizar_estado', side_effect=lambda msg, etapa, pct: estados.append((msg, pct))):
            hybrid.mapear_audio('cdn', None, 0, Execucao(), 'Híbrido')
        self.assertEqual([pct for _, pct in estados], [15, 20, 25])
        self.assertIn('05:45:59', estados[1][0])
        self.assertIn('11:31:59', estados[1][0])

    @unittest.skipUnless(shutil.which('ffmpeg'), 'FFmpeg ausente')
    def test_ffmpeg_real_grava_out_time(self):
        with tempfile.TemporaryDirectory() as pasta:
            fonte = Path(pasta) / 'audio.m4a'
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', 'sine=frequency=440:duration=20',
                            '-c:a', 'aac', str(fonte)], check=True, capture_output=True, timeout=30)
            avisos = []

            # O monitor real só dispara a cada 3 s; aqui ele roda uma vez ao fim, com o arquivo ainda lá.
            def executar_e_ler(cmd, monitor=None, **kwargs):
                resultado = executar_comando(cmd, **kwargs)
                monitor(0)
                return resultado

            with patch.object(execution, 'executar_comando', side_effect=executar_e_ler):
                audio.detectar_segmentos_narrativos(str(fonte), ignorar_inicio_segundos=0, retornar_detalhes=True,
                                                    duracao=20, ao_progresso=lambda *a: avisos.append(a))
        self.assertEqual(len(avisos), 1)
        self.assertAlmostEqual(avisos[0][0], 20, delta=1.5)


if __name__ == '__main__':
    unittest.main()
