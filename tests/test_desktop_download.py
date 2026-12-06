import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch
from core.social import DesktopSocial


class DesktopDownloadTests(unittest.TestCase):
    def test_save_and_cancel(self):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder, 'clips')
            source.mkdir()
            (source / 'a.mp4').write_bytes(b'video')
            target = Path(folder, 'saved.mp4')
            window = Mock()
            window.create_file_dialog.return_value = (str(target),)
            webview = SimpleNamespace(windows=[window], FileDialog=SimpleNamespace(SAVE=30))
            with patch.dict('sys.modules', {'webview': webview}), patch('core.config.PASTA_DESTINO', str(source)):
                bridge = DesktopSocial()
                self.assertFalse(bridge.salvar_corte('a.mp4')['cancelado'])
                self.assertEqual(target.read_bytes(), b'video')
                self.assertTrue((source / 'a.mp4').exists())
                window.create_file_dialog.return_value = None
                self.assertTrue(bridge.salvar_corte('a.mp4')['cancelado'])
                for name in ('../a.mp4', 'C:\\a.mp4', 'bad.txt', 'missing.mp4'):
                    with self.assertRaises(ValueError):
                        bridge.salvar_corte(name)

    def test_donation_only_known_links(self):
        with patch('webbrowser.open', return_value=True) as open_url:
            bridge = DesktopSocial()
            self.assertTrue(bridge.abrir_doacao('pix'))
            open_url.assert_called_with('https://livepix.gg/serialhealer')
            with self.assertRaises(ValueError):
                bridge.abrir_doacao('https://example.com')

    def test_github_abre_o_repositorio_no_navegador(self):
        with patch('webbrowser.open', return_value=True) as open_url:
            self.assertTrue(DesktopSocial().abrir_github())
            open_url.assert_called_once_with('https://github.com/denishark333/SerialClipPRO-Local-AI')
