"""O lock do build fixa cada pacote por versão e por SHA-256 (pip install --require-hashes)."""
import re
import sys
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / 'scripts'))
import travar_hashes  # noqa: E402

LOCK = RAIZ / 'requirements-build.lock.txt'


def requisitos(texto):
    """Cada requisito do lock como uma linha só (junta as continuações com barra invertida)."""
    juntas = re.sub(r'\\\n', ' ', texto)
    return [linha.strip() for linha in juntas.splitlines() if linha.strip() and not linha.lstrip().startswith('#')]


class LockComHashesTest(unittest.TestCase):
    def test_todo_pacote_tem_versao_fixa_e_hash(self):
        itens = requisitos(LOCK.read_text(encoding='utf-8'))
        self.assertGreater(len(itens), 10)
        for item in itens:
            with self.subTest(item=item.split()[0]):
                self.assertRegex(item, r'^[A-Za-z0-9][A-Za-z0-9._-]*==\S+ ')
                self.assertRegex(item, r'--hash=sha256:[0-9a-f]{64}')

    def test_workflows_instalam_conferindo_os_hashes(self):
        for nome in ('testes.yml', 'build-installer.yml'):
            texto = (RAIZ / '.github' / 'workflows' / nome).read_text(encoding='utf-8')
            with self.subTest(workflow=nome):
                self.assertIn('--require-hashes -r requirements-build.lock.txt', texto)


class TravarHashesTest(unittest.TestCase):
    def test_escolhe_codigo_fonte_e_wheels_do_windows_x64(self):
        serve = travar_hashes.serve_no_windows_x64
        self.assertTrue(serve('numpy-2.4.6.tar.gz'))
        self.assertTrue(serve('altgraph-0.17.5-py2.py3-none-any.whl'))
        self.assertTrue(serve('numpy-2.4.6-cp311-cp311-win_amd64.whl'))
        self.assertFalse(serve('numpy-2.4.6-cp311-cp311-win32.whl'))
        self.assertFalse(serve('numpy-2.4.6-cp311-cp311-manylinux_2_28_x86_64.whl'))
        self.assertFalse(serve('numpy-2.4.6-cp311-cp311-macosx_14_0_arm64.whl'))

    def test_refazer_mantem_as_versoes_e_troca_so_os_hashes(self):
        antigo = 'pacote-a==1.0 \\\n    --hash=sha256:' + '0' * 64 + '\npacote_b==2.3.4\n'
        lista = travar_hashes.pinos(antigo)
        self.assertEqual(lista, [('pacote-a', '1.0'), ('pacote_b', '2.3.4')])
        novo = travar_hashes.montar(lista, buscar=lambda p, v: ['a' * 64, 'b' * 64])
        self.assertEqual(travar_hashes.pinos(novo), lista)
        self.assertNotIn('0' * 64, novo)
        self.assertEqual(novo.count('--hash=sha256:'), 4)


if __name__ == '__main__':
    unittest.main()
