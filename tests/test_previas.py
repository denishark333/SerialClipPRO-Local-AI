import hashlib
import json
import re
from pathlib import Path
from unittest import TestCase

from core import titulo
from core.subtitles import FONTES


class PreviaTests(TestCase):
    """As prévias (navegador) usam as mesmas medidas do vídeo."""
    FRONTEND = Path(__file__).resolve().parent.parent / 'frontend' / 'src'

    def test_fontes_da_previa_tem_a_medida_do_video(self):
        css = (self.FRONTEND / 'index.css').read_text(encoding='utf-8')
        catalogo = (self.FRONTEND / 'legendas.js').read_text(encoding='utf-8')
        for fonte, (_, arquivo) in FONTES.items():
            with self.subTest(fonte=fonte):
                familia, ajuste = re.search(rf"id: '{fonte}'.*corte: '([^']+)', ajuste: ([\d.]+)", catalogo).groups()
                regra = re.search(rf"@font-face {{\s*font-family: '{familia}';[^}}]+}}", css)[0]
                self.assertIn(arquivo.replace('\\', '/'), regra)
                medidas = titulo.medidas_da_fonte(titulo.arquivo_da_fonte(arquivo))
                sobe, desce = medidas['win']
                esperado = {'size-adjust': medidas['upm'] / (sobe + desce), 'ascent-override': sobe / medidas['upm'],
                            'descent-override': desce / medidas['upm']}
                for regra_css, valor in esperado.items():
                    self.assertAlmostEqual(float(re.search(rf'{regra_css}: ([\d.]+)%', regra)[1]), valor * 100, delta=.01)
                self.assertAlmostEqual(float(ajuste), esperado['size-adjust'], delta=.0001)

    def test_entrelinha_e_largura_da_previa_sao_as_do_video(self):
        regras = (self.FRONTEND / 'tituloEstilos.js').read_text(encoding='utf-8')
        entrelinha = re.search(r'ENTRELINHA_TITULO = \{([^}]+)\}', regras)[1]
        self.assertEqual({nome: float(valor) for nome, valor in re.findall(r'(\w+): ([\d.]+)', entrelinha)},
                         titulo.ENTRELINHA_ESTILO)
        self.assertEqual(float(re.search(r'LARGURA_TITULO = ([\d.]+)', regras)[1]), titulo.LARGURA_MAXIMA * 100)

    def test_faixa_rasgada_da_previa_tem_o_rasgo_do_video(self):
        # O mesmo arquivo confere o desenho do navegador (frontend/test/faixaRasgada.test.js).
        exemplos = json.loads((self.FRONTEND.parent / 'test' / 'faixaRasgada.json').read_text(encoding='utf-8'))
        for exemplo in exemplos:
            with self.subTest(texto=exemplo['texto']):
                semente = int(hashlib.sha1(f"{exemplo['texto']}|{exemplo['indice']}".encode()).hexdigest()[:8], 16)
                forma = titulo._faixa_rasgada(exemplo['largura'] * 100 * titulo.ASPECTO, 134, semente)
                numeros = [float(n) for n in re.findall(r'[\d.]+', forma)]
                pontos = [(x / titulo.ASPECTO / 100, y / 100) for x, y in zip(numeros[::2], numeros[1::2], strict=True)]
                self.assertEqual(len(pontos), len(exemplo['pontos']))
                for ponto, esperado in zip(pontos, exemplo['pontos'], strict=True):
                    self.assertAlmostEqual(ponto[0], esperado[0], delta=.002)
                    self.assertAlmostEqual(ponto[1], esperado[1], delta=.002)
