import os
import subprocess
import threading
from unittest import TestCase, skipUnless
from unittest.mock import patch

from core import file_picker


class ProcessoFalso:
    """Seletor simulado: fica "aberto" até o teste fechá-lo com um caminho (ou um erro)."""

    pid = 4321

    def __init__(self):
        self.fechar = threading.Event()
        self.saida, self.returncode = '""', 0

    def communicate(self):
        self.fechar.wait(10)
        return self.saida, ''


@skipUnless(os.name == 'nt', 'o seletor nativo é só do Windows')
class SeletorTests(TestCase):
    def abrir(self, processo, chamadas=2):
        """Faz ``chamadas`` pedidos ao seletor ao mesmo tempo; devolve os resultados e as ativações."""
        resultados, ativados = [None] * chamadas, []

        def pedir(indice):
            try:
                resultados[indice] = file_picker.selecionar_video()
            except Exception as erro:  # noqa: BLE001 - o teste confere o erro devolvido
                resultados[indice] = erro
        with patch.object(file_picker.subprocess, 'Popen', return_value=processo) as popen, \
                patch.object(file_picker, 'trazer_para_frente', side_effect=ativados.append):
            primeiro = threading.Thread(target=pedir, args=(0,))
            primeiro.start()
            while file_picker._aberto is None:
                threading.Event().wait(.01)
            outros = [threading.Thread(target=pedir, args=(i,)) for i in range(1, chamadas)]
            for linha in outros:
                linha.start()
            while len(ativados) < chamadas - 1:
                threading.Event().wait(.01)
            processo.fechar.set()
            for linha in (primeiro, *outros):
                linha.join(10)
        return resultados, ativados, popen

    def test_segundo_pedido_traz_o_seletor_para_a_frente_e_recebe_o_mesmo_video(self):
        processo = ProcessoFalso()
        processo.saida = '"C:\\\\Videos\\\\live.mp4"\r\n'
        resultados, ativados, popen = self.abrir(processo, chamadas=3)
        self.assertEqual(resultados, ['C:\\Videos\\live.mp4'] * 3)
        self.assertEqual(ativados, [4321, 4321])
        self.assertEqual(popen.call_count, 1)  # um seletor só
        self.assertIsNone(file_picker._aberto)

    def test_desistir_devolve_vazio_para_todos(self):
        resultados, _, _ = self.abrir(ProcessoFalso())
        self.assertEqual(resultados, ['', ''])

    def test_falha_do_seletor_chega_a_todos_e_libera_o_proximo(self):
        processo = ProcessoFalso()
        processo.returncode, processo.saida = 1, ''
        resultados, _, _ = self.abrir(processo)
        self.assertTrue(all(isinstance(r, subprocess.CalledProcessError) for r in resultados), resultados)
        self.assertIsNone(file_picker._aberto)

    def test_seletor_abre_preso_a_um_dono_sempre_por_cima(self):
        with patch.object(file_picker, 'tr', side_effect=lambda chave: {"seletor.titulo": "Vídeo d'água"}.get(chave, chave)):
            script = file_picker._script()
        self.assertIn('$dono.TopMost = $true', script)
        self.assertIn('ShowDialog($dono)', script)
        self.assertIn("'Vídeo d''água'", script)
        # O script é PowerShell válido (só analisa, não abre janela nenhuma).
        analise = subprocess.run(['powershell.exe', '-NoProfile', '-Command',
                                  '$e = $null; $null = [System.Management.Automation.Language.Parser]::ParseInput('
                                  '[Console]::In.ReadToEnd(), [ref]$null, [ref]$e); $e.Count'],
                                 input=script, capture_output=True, text=True, encoding='utf-8', timeout=60)
        self.assertEqual(analise.stdout.strip(), '0', analise.stderr)
