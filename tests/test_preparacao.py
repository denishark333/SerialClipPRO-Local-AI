"""--prepare-models, a etapa "Preparando o Whisper" do instalador."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import desktop
from core import config, whisper


class PrepararModelosTests(unittest.TestCase):
    def preparar(self, escolha, com_cuda):
        with tempfile.TemporaryDirectory() as pasta:
            dados = Path(pasta)
            cuda = dados / 'tools' / 'cuda'
            if com_cuda:
                cuda.mkdir(parents=True)
                (cuda / 'cublas64_12.dll').write_bytes(b'')
            with patch.object(config, 'DATA_DIR', dados), \
                    patch.object(whisper, 'carregar_modelo') as carregar, \
                    patch.object(whisper, 'escolha', return_value=escolha), \
                    patch.object(whisper, 'pasta_cuda_instalada', return_value=cuda):
                codigo = desktop.prepare_models()
            carregar.assert_called_once()
            return codigo, json.loads((dados / 'models-setup.json').read_text(encoding='utf-8'))

    def test_registra_a_gpu_quando_a_aceleracao_funciona(self):
        # Antes, a preparação carregava sempre na CPU e não dizia nada sobre a aceleração.
        codigo, resultado = self.preparar(('cuda', 'float16'), com_cuda=True)
        self.assertEqual(codigo, 0)
        self.assertEqual((resultado['device'], resultado['precisao']), ('cuda', 'float16'))
        self.assertTrue(resultado['cuda_instalada'])

    def test_sem_aceleracao_registra_a_cpu(self):
        codigo, resultado = self.preparar(('cpu', 'int8'), com_cuda=False)
        self.assertEqual(codigo, 0)
        self.assertEqual(resultado['device'], 'cpu')
        self.assertFalse(resultado['cuda_instalada'])


if __name__ == '__main__':
    unittest.main()
