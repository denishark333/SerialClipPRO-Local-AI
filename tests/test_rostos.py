import unittest
from unittest.mock import patch

import numpy as np

from core import rostos


class SessaoFalsa:
    """Saídas do YuNet montadas à mão: um rosto na célula (linha 2, coluna 3) do passo 8."""

    def __init__(self, altura, largura, nota=0.9, extras=()):
        self.formas = {p: (-(-altura // 32) * 32 // p, -(-largura // 32) * 32 // p) for p in rostos.PASSOS}
        self.nota, self.extras = nota, extras

    def get_outputs(self):
        return [type('Saida', (), {'name': f'{t}_{p}'})() for t in ('cls', 'obj', 'bbox', 'kps') for p in rostos.PASSOS]

    def run(self, _, entradas):
        saidas = []
        for tipo in ('cls', 'obj', 'bbox', 'kps'):
            for passo in rostos.PASSOS:
                linhas, colunas = self.formas[passo]
                n = linhas * colunas
                largura = {'cls': 1, 'obj': 1, 'bbox': 4, 'kps': 10}[tipo]
                dados = np.zeros((1, n, largura), np.float32)
                if passo == 8:
                    for linha, coluna, nota in ((2, 3, self.nota), *self.extras):
                        i = linha * colunas + coluna
                        if tipo in ('cls', 'obj'):
                            dados[0, i, 0] = nota
                        elif tipo == 'bbox':
                            dados[0, i] = [0.5, 0.5, np.log(4), np.log(5)]  # 32 x 40 px
                saidas.append(dados)
        return saidas


class DetectarTests(unittest.TestCase):
    def test_modelo_existe(self):
        self.assertTrue(rostos.MODELO.is_file())

    def test_imagem_vazia_nao_tem_rosto(self):
        self.assertEqual(rostos.detectar(np.zeros((360, 640, 3), np.uint8)), [])

    def test_tamanho_que_nao_e_multiplo_de_32(self):
        self.assertEqual(rostos.detectar(np.zeros((101, 203, 3), np.uint8)), [])

    def test_decodifica_caixa_em_fracao_da_imagem(self):
        with patch.object(rostos, '_sessao_onnx', return_value=SessaoFalsa(100, 200)):
            rosto, = rostos.detectar(np.zeros((100, 200, 3), np.uint8))
        # Centro: ((3 + 0,5) * 8, (2 + 0,5) * 8) = (28, 20); caixa 32 x 40.
        self.assertAlmostEqual(rosto['x'], 12 / 200)
        self.assertAlmostEqual(rosto['y'], 0 / 100)
        self.assertAlmostEqual(rosto['w'], 32 / 200)
        self.assertAlmostEqual(rosto['h'], 40 / 100)
        self.assertAlmostEqual(rosto['cx'], 28 / 200)
        self.assertAlmostEqual(rosto['nota'], 0.9, places=5)

    def test_nota_baixa_e_descartada(self):
        with patch.object(rostos, '_sessao_onnx', return_value=SessaoFalsa(100, 200, nota=0.6)):
            self.assertEqual(rostos.detectar(np.zeros((100, 200, 3), np.uint8)), [])

    def test_caixas_sobrepostas_viram_um_rosto_e_separadas_ficam(self):
        # (2, 4) se sobrepõe à (2, 3); (2, 20) fica longe.
        sessao = SessaoFalsa(100, 200, extras=((2, 4, 0.8), (2, 20, 0.85)))
        with patch.object(rostos, '_sessao_onnx', return_value=sessao):
            achados = rostos.detectar(np.zeros((100, 200, 3), np.uint8))
        self.assertEqual(len(achados), 2)
        self.assertAlmostEqual(achados[0]['nota'], 0.9, places=5)
        self.assertLess(achados[0]['cx'], achados[1]['cx'])


if __name__ == '__main__':
    unittest.main()
