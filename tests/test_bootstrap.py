"""Testes isolados: nao instala software, nao baixa modelos, nao muda o Defender."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parent.parent


def ambiente(**extra):
    """Ambiente do Windows PowerShell 5.1 sem o PSModulePath herdado do PowerShell 7 (pwsh): com ele, cmdlets
    como Get-FileHash não carregam, o que acontece quando os testes partem de um terminal pwsh ou do GitHub Actions."""
    # No Windows, o Python guarda os nomes das variáveis em maiúsculas (PSMODULEPATH).
    env = {chave: valor for chave, valor in os.environ.items() if chave.upper() != 'PSMODULEPATH'}
    return {**env, **extra}


@unittest.skipUnless(os.name == 'nt', 'Windows apenas')
class BootstrapTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which('ffprobe') and shutil.which('ffmpeg'), 'Requer FFmpeg local')
    def test_verificacao_runtime_consume_saida_nativa_completa(self):
        env = ambiente(BOOTSTRAP_TEST_SCRIPT=str(ROOT / 'scripts/bootstrap.ps1'))
        result = subprocess.run(['powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-Command',
            "$ErrorActionPreference='Stop'; . $env:BOOTSTRAP_TEST_SCRIPT -LibraryOnly; Test-MediaRuntime ffmpeg; Test-MediaRuntime ffprobe"],
            env=env, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_fluxo_simulado_sucesso_falha_e_reinicio(self):
        for scenario in ('success', 'failed-runtime', 'restart', 'installer', 'models', 'repair', 'reinstall', 'outdated-ollama', 'cuda',
                         'node', 'node-falha', 'ollama'):
            with self.subTest(scenario=scenario), tempfile.TemporaryDirectory() as pasta:
                # O fluxo simulado não depende de builds reais presentes em dist/.
                root = Path(pasta)
                (root / 'scripts').mkdir()
                (root / 'tests').mkdir()
                package = root / 'dist' / 'Serial ClipPRO'
                package.mkdir(parents=True)
                (package / 'Serial ClipPRO.exe').write_bytes(b'test-placeholder')
                shutil.copyfile(ROOT / 'scripts/bootstrap.ps1', root / 'scripts/bootstrap.ps1')
                shutil.copyfile(ROOT / 'tests/bootstrap_flow.ps1', root / 'tests/bootstrap_flow.ps1')
                result = subprocess.run(['powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File',
                    str(root / 'tests/bootstrap_flow.ps1'), '-DataDir', str(root / 'dados'), '-Scenario', scenario],
                    env=ambiente(), capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertIn('FLOW_OK:' + scenario, result.stdout)

    def test_script_tem_sintaxe_valida(self):
        command = "$errorsFound=$null; [System.Management.Automation.Language.Parser]::ParseFile($args[0],[ref]$null,[ref]$errorsFound) | Out-Null; if($errorsFound.Count){$errorsFound; exit 1}"
        # Passa o caminho pelo ambiente, evitando interpretar nomes como codigo.
        command = command.replace('$args[0]', '$env:BOOTSTRAP_TEST_FILE')
        env = ambiente(BOOTSTRAP_TEST_FILE=str(ROOT / 'scripts/bootstrap.ps1'))
        result = subprocess.run(['powershell', '-NoProfile', '-Command', command], env=env, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_marca_de_download_dll_reproduz_erro_e_preparacao_corrige(self):
        dll = ROOT / 'venv/Lib/site-packages/pythonnet/runtime/Python.Runtime.dll'
        if not dll.exists():
            self.skipTest('DLL do pythonnet ausente')
        with tempfile.TemporaryDirectory(dir=ROOT / 'build') as pasta:
            root = Path(pasta)
            (root / 'Serial ClipPRO.exe').write_bytes(b'test-placeholder')
            internal = root / '_internal'
            internal.mkdir()
            target = internal / 'Python.Runtime.dll'
            shutil.copyfile(dll, target)
            zone = Path(str(target) + ':Zone.Identifier')
            zone.write_text('[ZoneTransfer]\nZoneId=3\n')
            # Apenas resolve o simbolo; nao executa instaladores ou o EXE ficticio.
            code = 'import clr_loader,sys; r=clr_loader.get_netfx(); r.get_assembly(sys.argv[1]).get_function("Python.Runtime.Loader.Initialize")'
            blocked = subprocess.run([sys.executable, '-c', code, str(target)], capture_output=True, text=True)
            self.assertNotEqual(blocked.returncode, 0)
            self.assertIn('Failed to resolve Python.Runtime.Loader.Initialize', blocked.stderr)
            env = ambiente(BOOTSTRAP_TEST_PACKAGE=str(root), BOOTSTRAP_TEST_SCRIPT=str(ROOT / 'scripts/bootstrap.ps1'))
            result = subprocess.run(['powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-Command',
                '. $env:BOOTSTRAP_TEST_SCRIPT -LibraryOnly; Unblock-Package $env:BOOTSTRAP_TEST_PACKAGE'],
                env=env, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            loaded = subprocess.run([sys.executable, '-c', code, str(target)], capture_output=True, text=True)
            self.assertEqual(loaded.returncode, 0, loaded.stderr)

    def test_caminho_portatil_disponivel_sem_path_global(self):
        with tempfile.TemporaryDirectory() as pasta:
            folder = Path(pasta) / 'tools/ffmpeg'
            folder.mkdir(parents=True)
            env = dict(os.environ, CLIPPRO_DATA_DIR=pasta)
            code = 'import os,json; import core.config; print(json.dumps(os.environ["PATH"].split(os.pathsep)[0]))'
            result = subprocess.run([sys.executable, '-c', code], cwd=ROOT, env=env, capture_output=True, text=True, check=True)
            self.assertEqual(Path(json.loads(result.stdout)).resolve(), folder.resolve())
