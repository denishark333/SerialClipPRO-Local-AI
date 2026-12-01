import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from core import execution
from core.execution import vigiar_avanco, SemAvanco


class VigiarAvancoTests(unittest.TestCase):
    def setUp(self):
        self.pasta = tempfile.TemporaryDirectory()
        self.addCleanup(self.pasta.cleanup)
        self.progresso = Path(self.pasta.name) / 'progresso.txt'
        self.relogio = [1000.0]
        patcher = patch.object(execution.time, 'monotonic', side_effect=lambda: self.relogio[0])
        patcher.start()
        self.addCleanup(patcher.stop)

    def gravar(self, quadro):
        with self.progresso.open('a', encoding='utf-8') as arquivo:
            arquivo.write(f'frame={quadro}\nout_time_us={quadro * 40000}\nout_time=00:00:01\nspeed=1x\nprogress=continue\n')

    def test_avanco_renova_o_prazo(self):
        monitorar = vigiar_avanco(self.progresso, 60, '[teste]')
        for quadro in range(1, 6):
            self.relogio[0] += 50
            self.gravar(quadro)
            monitorar(0)  # avançou: não para, mesmo passando de 60 s no total

    def test_sem_avanco_alem_do_limite_para(self):
        monitorar = vigiar_avanco(self.progresso, 60, '[teste]')
        self.gravar(1)
        monitorar(0)
        self.relogio[0] += 59
        monitorar(59)
        self.relogio[0] += 1
        with self.assertRaises(SemAvanco):
            monitorar(60)

    def test_sem_nenhum_progresso_tambem_para(self):
        monitorar = vigiar_avanco(self.progresso, 90, '[teste]')
        self.relogio[0] += 90
        with self.assertRaises(SemAvanco):
            monitorar(90)
