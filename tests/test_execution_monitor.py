import shutil
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase, skipUnless
from unittest.mock import patch

from core import execution
from core.execution import executar_comando, Execucao, PipelineCancelado


class ComandoCompridoTests(TestCase):
    @skipUnless(shutil.which('ffmpeg'), 'FFmpeg ausente')
    def test_filtro_maior_que_o_limite_do_windows_roda_igual(self):
        def quadro(filtro):
            resultado = executar_comando(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'testsrc2=s=64x64:d=1', '-filter_complex', filtro,
                                          '-map', '[v]', '-frames:v', '1', '-f', 'rawvideo', '-'], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            self.assertEqual(resultado.returncode, 0, resultado.stderr)
            return resultado.stdout
        curto = quadro('[0:v]hue=h=90[v]')
        self.assertGreater(len(curto), 64 * 64)
        # 56 mil letras: o tamanho do comando em que a Fala na cena parou com o WinError 206.
        self.assertEqual(quadro('[0:v]' + 'null,' * 11_000 + 'hue=h=90[v]'), curto)

    def cabe(self, filtro, versao='ffmpeg version 8.1.1-full_build Copyright'):
        execution._filtro_em_arquivo.cache_clear()
        self.addCleanup(execution._filtro_em_arquivo.cache_clear)
        with patch('core.execution.subprocess.run', return_value=SimpleNamespace(stdout=versao)) as run, \
                execution._que_cabe(['ffmpeg', '-i', 'a.mp4', '-filter_complex', filtro, '-map', '[v]', 'b.mp4']) as comando:
            texto = Path(comando[4]).read_bytes().decode('utf-8') if comando[3] != '-filter_complex' else None
        self.assertEqual(run.called, texto is not None)
        return comando, texto

    def test_so_o_filtro_comprido_vai_num_arquivo_que_some_depois(self):
        self.assertEqual(self.cabe('[0:v]null[v]')[0][3:5], ['-filter_complex', '[0:v]null[v]'])
        filtro = '[0:v]ass=legenda_ção.ass,' + 'null,' * 8000 + 'null[v]'
        comando, texto = self.cabe(filtro)
        self.assertEqual((texto, comando[:4], comando[5:]), (filtro, ['ffmpeg', '-i', 'a.mp4', '-/filter_complex'], ['-map', '[v]', 'b.mp4']))
        self.assertFalse(Path(comando[4]).exists())

    def test_ffmpeg_antigo_usa_a_opcao_que_ele_conhece(self):
        for versao, opcao in (('ffmpeg version 6.1.1-essentials', '-filter_complex_script'), ('ffmpeg version n5.0 Copyright', '-filter_complex_script'),
                              ('ffmpeg version n7.1 Copyright', '-/filter_complex'), ('ffmpeg version N-118000-gabc', '-/filter_complex')):
            with self.subTest(versao=versao):
                self.assertEqual(self.cabe('null,' * 8000, versao)[0][3], opcao)


class MonitorTests(TestCase):
    def test_progresso_sem_perder_saida(self):
        tempos = []
        resultado = executar_comando([sys.executable, '-c',
            'import time; print("inicio", flush=True); time.sleep(.7); print("fim")'],
            monitor=tempos.append, intervalo_monitor=.1,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        self.assertEqual(resultado.returncode, 0)
        self.assertTrue(tempos)
        self.assertIn('inicio', resultado.stdout)
        self.assertIn('fim', resultado.stdout)

    def test_monitor_preserva_cancelamento(self):
        execucao = Execucao()
        with self.assertRaises(PipelineCancelado):
            executar_comando([sys.executable, '-c', 'import time; time.sleep(30)'],
                execucao=execucao, monitor=lambda _: execucao.cancelamento.set(),
                intervalo_monitor=.1, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
