"""Compila/instala um pacote fictício isolado; não baixa dependências/modelos."""
import ctypes
import os
from pathlib import Path
import subprocess
import json
import tempfile
import unittest
import uuid

from core.atualizacao import comando_instalador

ROOT = Path(__file__).resolve().parent.parent
COMPILER = ROOT / 'build-tools/InnoSetup/ISCC.exe'


@unittest.skipUnless(os.name == 'nt' and COMPILER.exists(), 'Requer compilador Inno Setup local')
class InstallerTests(unittest.TestCase):
    def test_instalacao_atualizacao_preservacao_e_falha(self):
        with tempfile.TemporaryDirectory(dir=ROOT / 'build') as folder:
            root = Path(folder)
            package = root / 'package'
            package.mkdir()
            installed = root / 'app'
            output = root / 'output'
            data = root / 'dados'
            data.mkdir()
            sentinel = data / 'video-modelo-config.txt'
            sentinel.write_text('preservar', encoding='utf-8')
            (package / 'Serial ClipPRO.exe').write_bytes(b'fixture-nao-executavel')
            app_id = 'ClipPRO-test-' + uuid.uuid4().hex
            version = json.loads((ROOT / 'version.json').read_text(encoding='utf-8'))['version']
            setup = output / f'Serial-ClipPRO-{version}-Setup-x64.exe'

            def compile_and_install(code, content, componentes=None, extras=()):
                # O bootstrap falso grava o que o instalador repassou e devolve o código pedido.
                (package / 'bootstrap.ps1').write_text(
                    'param([switch]$SkipLaunch, [string]$Modelos, [switch]$Gpu, [string]$Idioma)\n'
                    'if (-not $SkipLaunch) { exit 99 }\n'
                    '@{ modelos = $Modelos; gpu = [bool]$Gpu; idioma = $Idioma } | ConvertTo-Json | '
                    'Set-Content -LiteralPath (Join-Path $PSScriptRoot "argumentos.json") -Encoding ascii\n'
                    f'exit {code}\n', encoding='utf-8')
                (package / 'version.txt').write_text(content, encoding='utf-8')
                result = subprocess.run([str(COMPILER), f'/DPackageDir={package}',
                    f'/DInstallerOutput={output}', f'/DInstallerAppId={app_id}', f'/DInstallerGroup={app_id}',
                    f'/DInstallerMutex={app_id}',  # o app do usuário pode estar aberto
                    f'/DAppVersion={version}', str(ROOT / 'scripts/ClipPro.iss')], capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                result = subprocess.run([str(setup), '/VERYSILENT', '/SUPPRESSMSGBOXES',
                    '/NORESTART', '/RESTARTEXITCODE=3010', '/TASKS=', '/GROUP=' + app_id,
                    '/DIR=' + str(installed), '/LOG=' + str(root / 'install.log')]
                    + ([f'/COMPONENTS={componentes}'] if componentes is not None else []) + list(extras),
                    # O instalador grava o idioma do app na pasta de dados: nunca na pasta real do usuário.
                    env={**os.environ, 'CLIPPRO_DATA_DIR': str(data)},
                    creationflags=subprocess.CREATE_NO_WINDOW)
                self.assertEqual(result.returncode, code, (root / 'install.log').read_text(encoding='utf-8-sig', errors='replace'))
                self.assertEqual(sentinel.read_text(encoding='utf-8'), 'preservar')
                self.assertEqual((installed / 'version.txt').read_text(encoding='utf-8'), content)
                return json.loads((installed / 'argumentos.json').read_text(encoding='utf-8'))

            try:
                # Escolha explícita: modelos e aceleração NVIDIA chegam à preparação.
                config_interface = data / 'config_interface.json'
                argumentos = compile_and_install(0, 'v1', 'modelos\\gemma,modelos\\qwen35,gpu', ['/LANG=english'])
                self.assertEqual(argumentos, {'modelos': 'gemma4:12b,qwen3.5:9b', 'gpu': True, 'idioma': 'en'})
                # O idioma do instalador vira o do app na primeira instalação...
                self.assertEqual(json.loads(config_interface.read_text(encoding='utf-8')), {'idioma': 'en'})
                # ...mas não sobrescreve uma escolha que já existe; a preparação segue o idioma do instalador.
                argumentos = compile_and_install(0, 'v1b', 'modelos\\llama', ['/LANG=brazilianportuguese'])
                self.assertEqual(argumentos['idioma'], 'pt')
                self.assertEqual(json.loads(config_interface.read_text(encoding='utf-8')), {'idioma': 'en'})
                config_interface.unlink()
                compile_and_install(0, 'v1c', 'modelos\\llama', ['/LANG=brazilianportuguese'])
                self.assertEqual(json.loads(config_interface.read_text(encoding='utf-8')), {'idioma': 'pt-BR'})
                # Sem modelo marcado: o mais leve.
                argumentos = compile_and_install(0, 'v2', '')
                self.assertEqual(argumentos['modelos'], 'llama3.1')
                self.assertTrue((installed / 'THIRD_PARTY_LICENSES.md').is_file())
                self.assertTrue((installed / 'LICENSE.txt').is_file())
                # Instalação manual silenciosa: nenhuma entrada [Run] (a de abrir é postinstall/skipifsilent).
                self.assertNotIn('-- Run entry --', (root / 'install.log').read_text(encoding='utf-8-sig', errors='replace'))
                # Atualização pelo app: bibliotecas antigas somem, o modelo do app é preservado
                # (bootstrap sem -Modelos) e o app é reaberto ao final, mesmo se a preparação falhar.
                (package / '_internal').mkdir()
                (package / '_internal' / 'nova.dll').write_bytes(b'nova')
                (installed / '_internal').mkdir(exist_ok=True)
                (installed / '_internal' / 'antiga.dll').write_bytes(b'antiga')
                argumentos = compile_and_install(0, 'v3', extras=['/ATUALIZACAO=1'])
                self.assertEqual(argumentos['modelos'], '')
                self.assertFalse((installed / '_internal' / 'antiga.dll').exists())
                self.assertTrue((installed / '_internal' / 'nova.dll').is_file())
                self.assertIn('Reabrindo o app.', (root / 'install.log').read_text(encoding='utf-8-sig', errors='replace'))
                compile_and_install(1, 'falha-na-atualizacao', extras=['/ATUALIZACAO=1'])
                self.assertIn('Reabrindo o app.', (root / 'install.log').read_text(encoding='utf-8-sig', errors='replace'))
                compile_and_install(1, 'falha-pendente')
                self.assertNotIn('Reabrindo o app.', (root / 'install.log').read_text(encoding='utf-8-sig', errors='replace'))
                compile_and_install(3010, 'reinicio-pendente')
            finally:
                uninstaller = installed / 'unins000.exe'
                if uninstaller.exists():
                    result = subprocess.run([str(uninstaller), '/VERYSILENT',
                        '/SUPPRESSMSGBOXES', '/NORESTART'], creationflags=subprocess.CREATE_NO_WINDOW)
                    self.assertEqual(result.returncode, 0)
            self.assertTrue(sentinel.exists())
            self.assertFalse((installed / 'Serial ClipPRO.exe').exists())

    def test_atualizacao_espera_o_app_fechar(self):
        """Nada é trocado enquanto o app está aberto (o mutex dele existe), e ele só reabre depois da preparação."""
        with tempfile.TemporaryDirectory(dir=ROOT / 'build') as folder:
            root = Path(folder) / 'pasta com espaço'
            package, installed, output, data = (root / nome for nome in ('package', 'app', 'output', 'dados'))
            for pasta in (package, installed, data):
                pasta.mkdir(parents=True)
            (package / 'Serial ClipPRO.exe').write_bytes(b'fixture-nao-executavel')
            (package / 'version.txt').write_text('nova', encoding='utf-8')
            (package / 'bootstrap.ps1').write_text(
                'Start-Sleep -Seconds 1\n'
                'Get-Date -Format "yyyy-MM-dd HH:mm:ss.fff" | Set-Content -LiteralPath (Join-Path $PSScriptRoot "fim.txt") -Encoding ascii\n'
                'exit 0\n', encoding='utf-8')
            (installed / 'version.txt').write_text('antiga', encoding='utf-8')
            app_id = 'ClipPRO-test-' + uuid.uuid4().hex
            compilado = subprocess.run([str(COMPILER), f'/DPackageDir={package}', f'/DInstallerOutput={output}',
                f'/DInstallerAppId={app_id}', f'/DInstallerGroup={app_id}', f'/DInstallerMutex={app_id}', '/DAppVersion=9.9.9',
                str(ROOT / 'scripts/ClipPro.iss')], capture_output=True, text=True)
            self.assertEqual(compilado.returncode, 0, compilado.stdout + compilado.stderr)
            kernel32 = ctypes.WinDLL('kernel32')
            kernel32.CreateMutexW.restype = ctypes.c_void_p
            app_aberto = kernel32.CreateMutexW(None, False, app_id)
            log = data / 'atualizacao.log'
            comando = comando_instalador(output / 'Serial-ClipPRO-9.9.9-Setup-x64.exe', log)
            instalador = subprocess.Popen(comando + ['/VERYSILENT', '/SUPPRESSMSGBOXES', '/TASKS=', '/GROUP=' + app_id, f'/DIR={installed}'],
                                          env={**os.environ, 'CLIPPRO_DATA_DIR': str(data)})
            try:
                with self.assertRaises(subprocess.TimeoutExpired):
                    instalador.wait(4)
                self.assertEqual((installed / 'version.txt').read_text(encoding='utf-8'), 'antiga')
                kernel32.CloseHandle(ctypes.c_void_p(app_aberto))
                app_aberto = None
                self.assertEqual(instalador.wait(60), 0, log.read_text(encoding='utf-8-sig', errors='replace'))
                self.assertEqual((installed / 'version.txt').read_text(encoding='utf-8'), 'nova')
                reaberto = [linha for linha in log.read_text(encoding='utf-8-sig', errors='replace').splitlines() if 'Reabrindo o app.' in linha]
                self.assertEqual(len(reaberto), 1)
                # O Ollama aberto pelo app seria fechado pelo fim da preparação.
                self.assertGreater(reaberto[0][:23], (installed / 'fim.txt').read_text(encoding='ascii').strip())
            finally:
                if app_aberto:
                    kernel32.CloseHandle(ctypes.c_void_p(app_aberto))
                    instalador.wait(60)
                subprocess.run([str(installed / 'unins000.exe'), '/VERYSILENT', '/SUPPRESSMSGBOXES', '/NORESTART'])
