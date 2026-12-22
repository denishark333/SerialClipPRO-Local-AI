"""Os efeitos do vídeo final e os da prévia da tela saem das mesmas contas.

Os números já são um arquivo só (``efeitos.json``). As contas existem dos dois lados (Python e JavaScript), então este
teste e ``frontend/test/efeitosIguais.test.js`` conferem cada lado contra a mesma referência,
``tests/dados/efeitos_contas.json``. Uma mudança intencional regrava com ``CLIPPRO_GRAVAR_EFEITOS=1``.
"""
import json
import os
import unittest
from pathlib import Path

from core import efeitos, sobreposicoes
from core.config import BASE_DIR

REFERENCIA = Path(__file__).parent / 'dados' / 'efeitos_contas.json'
ALVOS = ((540, 960), (108, 192), (972, 1700), (300, 1500))
INICIO, FIM = 10.0, 40.0
LISTAS = {
    'velocidade': [{'tipo': 'velocidade', 'inicio': 11, 'fim': 15, 'fator': 2.0}],
    'camera_lenta': [{'tipo': 'velocidade', 'inicio': 11, 'fim': 15, 'fator': 0.5}],
    'rampa': [{'tipo': 'velocidade', 'inicio': 11, 'fim': 15, 'fator': 3.0, 'rampa': True}],
    'remover_e_replay': [{'tipo': 'remover', 'inicio': 12, 'fim': 14}, {'tipo': 'replay', 'inicio': 20, 'fim': 23, 'fator': 0.5}],
    'congelar': [{'tipo': 'congelar', 'inicio': 20, 'fim': 20, 'segundos': 2.0}],
    'continua': [{'tipo': 'velocidade', 'inicio': 11, 'fim': 15, 'fator': 2.0},
                 {'tipo': 'continua', 'inicio': 30, 'fim': 30, 'segundos': 4.0}],
}


def _pontos(pontos):
    return [[round(x, 3), round(y, 3)] for x, y in pontos]


def contas():
    return {
        'intervalo': [INICIO, FIM],
        'seta': [{'alvo': list(alvo), 't': t, 'pontos': _pontos(sobreposicoes.pontos_da_seta(alvo, t))}
                 for alvo in ALVOS for t in (0.0, 0.15, 0.5, 1.3)],
        'circulo': [{'centro': list(alvo), 'tamanho': tamanho,
                     'pontos': _pontos(sobreposicoes._caminho_do_circulo(alvo, raio * sobreposicoes.LARGURA))}
                    for alvo in ALVOS[:2] for tamanho, raio in sobreposicoes.TAMANHOS_CIRCULO.items()],
        'rampa': [{'de': a, 'ate': b, 'fator': f, 'degraus': [list(d) for d in efeitos.degraus_da_rampa(a, b, f)]}
                  for a, b, f in ((11, 15, 3.0), (11, 12.2, 0.5))],
        'duracao': [{'nome': nome, 'efeitos': lista, 'segundos': round(efeitos.duracao_final(
            efeitos.pedacos(efeitos.validar(lista, INICIO, FIM), INICIO, FIM)), 3)} for nome, lista in LISTAS.items()],
    }


class EfeitosValoresTest(unittest.TestCase):
    maxDiff = 2000

    def test_contas_iguais_a_referencia_que_a_tela_tambem_confere(self):
        atual = json.loads(json.dumps(contas()))
        if os.environ.get('CLIPPRO_GRAVAR_EFEITOS') == '1':
            REFERENCIA.write_text(json.dumps(atual, ensure_ascii=False) + '\n', encoding='utf-8')
            self.skipTest(f'referência regravada em {REFERENCIA.name}')
        self.assertEqual(atual, json.loads(REFERENCIA.read_text(encoding='utf-8')))

    def test_instalador_leva_o_arquivo_dos_valores(self):
        spec = (BASE_DIR / 'ClipPro.spec').read_text(encoding='utf-8')
        self.assertIn("(str(root / 'efeitos.json'), '.')", spec)


if __name__ == '__main__':
    unittest.main()
