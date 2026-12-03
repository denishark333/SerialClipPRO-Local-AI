"""Original notice bytes and package-index integrity, without building the app."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from scripts.coletar_licencas import ROOT, registrar


class LicencasTests(unittest.TestCase):
    def test_copia_preserva_bytes_e_hash(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / 'original.txt'
            original = b'Copyright\r\nLicense\n\xff'
            source.write_bytes(original)
            files = []
            registrar(source, root / 'notices', 'vendor/LICENSE', files)
            self.assertEqual((root / 'notices/vendor/LICENSE').read_bytes(), original)
            self.assertEqual(files[0]['sha256'], hashlib.sha256(original).hexdigest())

    def test_recusa_caminho_fora_da_pasta(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / 'original.txt'
            source.write_text('license', encoding='utf-8')
            with self.assertRaises(ValueError):
                registrar(source, root / 'notices', '../escaped.txt', [])
            self.assertFalse((root / 'escaped.txt').exists())

    def test_snapshots_originais_conferem_com_manifesto(self):
        sources = json.loads((ROOT / 'third_party/sources.json').read_text(encoding='utf-8'))
        self.assertTrue(sources['files'])
        for item in sources['files']:
            with self.subTest(path=item['path']):
                source = (ROOT / 'third_party' / item['path']).resolve()
                self.assertTrue(source.is_relative_to((ROOT / 'third_party').resolve()))
                self.assertEqual(hashlib.sha256(source.read_bytes()).hexdigest(), item['sha256'])
