import subprocess
import sys
from unittest import TestCase

from core.execution import executar_comando, Execucao, PipelineCancelado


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
