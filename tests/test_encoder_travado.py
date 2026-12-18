"""Um encoder que para de responder não prende o render: o seguinte assume."""
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from core import encoders
from core.execution import executar_comando

# Faz o papel do FFmpeg: grava o progresso e, se for o "travado", para de avançar sem sair.
FFMPEG = '''
import sys, time
progresso, modo = sys.argv[sys.argv.index('-progress') + 1], sys.argv[-1]
for quadro in range(8):
    with open(progresso, 'a') as arquivo:
        arquivo.write(f'frame={0 if modo == "travado" else quadro}\\nout_time_us={quadro if modo != "travado" else 0}\\n')
    time.sleep(.25)
time.sleep(60 if modo == 'travado' else 0)
'''


class EncoderTravadoTests(TestCase):
    def setUp(self):
        encoders.redefinir()
        self.addCleanup(encoders.redefinir)
        pasta = tempfile.TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        self.falso = Path(pasta.name) / 'ffmpeg_falso.py'
        self.falso.write_text(FFMPEG, encoding='utf-8')

    def renderizar(self, *lista):
        def executar(comando, **vigia):
            return executar_comando([sys.executable, str(self.falso), *comando[1:]], stdout=subprocess.PIPE,
                                    stderr=subprocess.PIPE, text=True, **vigia)
        with patch.object(encoders, 'ENCODERS', lista), patch.object(encoders, 'LIMITE_SEM_AVANCO', 1), \
                patch.object(encoders, 'INTERVALO_MONITOR', .2):
            return encoders.renderizar(lambda codec: ['ffmpeg', *codec], executar, '[teste]')

    def test_encoder_travado_e_encerrado_e_pulado_nos_proximos(self):
        inicio = time.monotonic()
        nome, resultado = self.renderizar(('AMD AMF', ['travado']), ('CPU', ['normal']))
        self.assertEqual((nome, resultado.returncode), ('CPU', 0))
        self.assertLess(time.monotonic() - inicio, 20)
        self.assertEqual(encoders._indisponiveis, {'AMD AMF'})

    def test_render_lento_que_avanca_nao_e_interrompido(self):
        # Leva o dobro do limite, mas com quadro novo o tempo todo.
        self.assertEqual(self.renderizar(('CPU', ['normal']))[0], 'CPU')

    def test_todos_travados_devolve_a_falha_com_o_motivo(self):
        nome, resultado = self.renderizar(('CPU', ['travado']))
        self.assertIsNone(nome)
        self.assertIn('Sem avanço', resultado.stderr)
