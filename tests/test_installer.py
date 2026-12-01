"""Compila/instala um pacote fictício isolado; não baixa dependências/modelos."""
import os
from pathlib import Path
import subprocess
import json
import tempfile
import unittest
import uuid

ROOT = Path(__file__).resolve().parent.parent
COMPILER = ROOT / 'build-tools/InnoSetup/ISCC.exe'


def app_instalado_aberto():
    """True se o Serial ClipPRO estiver aberto nesta sessão do Windows.

    O instalador tem ``AppMutex=SerialClipPRO.Desktop`` e não instala com o app aberto, nem a
    instalação isolada deste teste: o resultado seria uma falha que não diz nada sobre o código.
    """
    import ctypes
    kernel32 = ctypes.windll.kernel32
    kernel32.OpenMutexW.restype = ctypes.c_void_p
    sincronizar = 0x00100000
    handle = kernel32.OpenMutexW(sincronizar, False, 'SerialClipPRO.Desktop')
    if not handle:
        return False
    kernel32.CloseHandle(ctypes.c_void_p(handle))
    return True


@unittest.skipUnless(os.name == 'nt' and COMPILER.exists(), 'Requer compilador Inno Setup local')
class InstallerTests(unittest.TestCase):
    def setUp(self):
        if app_instalado_aberto():
            self.skipTest('Serial ClipPRO aberto: feche o app para testar o instalador')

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
                # (bootstrap sem -Modelos) e o app é reaberto ao final.
                (package / '_internal').mkdir()
                (package / '_internal' / 'nova.dll').write_bytes(b'nova')
                (installed / '_internal').mkdir(exist_ok=True)
                (installed / '_internal' / 'antiga.dll').write_bytes(b'antiga')
                argumentos = compile_and_install(0, 'v3', extras=['/ATUALIZACAO=1'])
                self.assertEqual(argumentos['modelos'], '')
                self.assertFalse((installed / '_internal' / 'antiga.dll').exists())
                self.assertTrue((installed / '_internal' / 'nova.dll').is_file())
                log = (root / 'install.log').read_text(encoding='utf-8-sig', errors='replace')
                self.assertIn('-- Run entry --', log)
                compile_and_install(1, 'falha-pendente')
                compile_and_install(3010, 'reinicio-pendente')
            finally:
                uninstaller = installed / 'unins000.exe'
                if uninstaller.exists():
                    result = subprocess.run([str(uninstaller), '/VERYSILENT',
                        '/SUPPRESSMSGBOXES', '/NORESTART'], creationflags=subprocess.CREATE_NO_WINDOW)
                    self.assertEqual(result.returncode, 0)
            self.assertTrue(sentinel.exists())
            self.assertFalse((installed / 'Serial ClipPRO.exe').exists())
