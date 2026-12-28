"""Os efeitos do vídeo final e os da prévia da tela saem das mesmas contas.

Os números já são um arquivo só (``efeitos.json``). As contas existem dos dois lados (Python e JavaScript), então este
teste e ``frontend/test/efeitosIguais.test.js`` conferem cada lado contra a mesma referência,
``tests/dados/efeitos_contas.json``. Uma mudança intencional regrava com ``CLIPPRO_GRAVAR_EFEITOS=1``.
"""
import json
import os
import unittest
from pathlib import Path

from core import efeitos, fala_na_cena, legenda_forte, sobreposicoes, texto_animado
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


#: Textos animados: (tamanho, altura na tela, larguras das peças, letras de cada palavra, duração, x da cabeça, letras do texto da frente).
FRASES = (('medio', 57, [1.5, 4.0, 2.6], [3, 8, 5], 3.0), ('grande', 90, [3.4], [7], 1.0),
          ('pequeno', 20, [1.1, 1.6, 4.0, 1.6, 1.4, 1.5, 1.9, 3.7, 3.3, 2.5], [2, 3, 8, 3, 3, 3, 4, 7, 6, 5], 6.0))


def _letras(quantas):
    return [round(.4 + .07 * (k * 5 % 7), 2) for k in range(quantas)]


#: Os que passam por trás da pessoa, com a cabeça no meio, num canto e na webcam, e com uma ou mais palavras.
DE_TRAS = {
    'volta': (('medio', 26, _letras(16), [3, 8, 5], 3.0), ('grande', 12, _letras(6), [6], 1.0, 82)),
    'anel': (('medio', 26, _letras(17), [3, 8, 5], 3.7), ('pequeno', 60, _letras(3), [2], 1.0, 10), ('grande', 26, _letras(47), [6] * 7 + [4], 5.0, 48)),
    'espia': (('medio', 24, [1.6, 2.1, *_letras(9)], [4, 7], 3.7, 49, [2, 4, 3]), ('grande', 30, [1.1, 3.3, .9], [3, 9, 2], 2.0, 90), ('pequeno', 12, [2.4], [6], 1.0)),
    'paredao': (('medio', 24, [5.2], [3, 8], 3.7), ('pequeno', 50, [27.0], [9] * 6, 6.0), ('grande', 5, [.9], [2], 1.0)),
    'leque': (('medio', 27, [3.4], [7], 3.7), ('pequeno', 60, [2.0], [4], 1.5)),
}


def _animado(movimento, frase, t):
    plano = texto_animado.montar(movimento, *frase)
    return {'movimento': movimento, 'frase': list(frase), 't': t, 'fortes': plano['fortes'], 'estados': [
        [round(v, 3) for v in (e['i'], e['x'], e['y'], e['altura'], e['escala'], e['giro'], e['alfa'], e['volta'], e['luz'], e['atras'], e['vazado'],
                               e['copia'], *(e['janela'] or ()))]
        for e in texto_animado.no_instante(plano, t)]}


def _pontos(pontos):
    return [[round(x, 3), round(y, 3)] for x, y in pontos]


#: Legenda Palavra forte: a frase, a palavra escolhida na Revisão (ou None) e o tamanho da letra.
LEGENDAS = (('mas o que eu usava era o Pirate Bay,', None, 1.0), ('assinaturas de streaming', 0, 1.0), ('eu sou da época', 1, .6),
            ('É DO TIPO', None, 1.3), ('Hoje O Jogo Mais Difícil Acabou', None, 1.0), ('coração', None, 1.0),
            ('a gente precisa conversar sobre aquele campeonato internacional gigantesco amanhã, viu', None, 1.0),
            ('com a', None, 1.0), ('Это очень важно', None, 1.0), ('Marcos, Pedro foram', 5, 1.0))


def _legenda(frase, escolhida, escala):
    textos = frase.split()
    lista = legenda_forte.pecas(textos, escolhida)
    papeis = [papel for _, _, papel in lista]
    # Larguras de mentira, uma por letra: o que se confere aqui são as contas.
    plano = legenda_forte.montar(papeis, [len(texto) * .8 for texto, _, _ in lista], 74.0, escala)
    estados = [[t, [legenda_forte.no_instante(plano, i, papel == 'forte', i * .3, 2.6, t) for i, papel in enumerate(papeis)]]
               for t in (0.0, .05, .31, 1.0, 2.55, 2.7)]
    return {'frase': frase, 'escolhida': escolhida, 'escala': escala, 'unidades': legenda_forte.unidades(textos),
            'pecas': [list(peca) for peca in lista], 'total': round(plano['total'], 3),
            'lugares': [[round(valor, 3) for valor in lugar] for lugar in plano['lugares']],
            # O desfoque só amacia o contorno no vídeo; a prévia fica sem ele.
            'estados': [[t, [e and {k: round(v, 4) for k, v in e.items() if k != 'desfoque'} for e in lista]] for t, lista in estados]}


#: Legenda Fala na cena: os segundos desde que a palavra entrou e os que faltam para ela sair.
FALA = ((-.01, 1), (0, 1), (.05, 1), (.16, 1), (.4, 1), (1, 0), (1, -.04), (.1, -.1), (1, -.13))
#: O zoom dela: a palavra forte começa em 2 s, e a frase sai em 6 s.
ZOOM = {'inicio': 2.0, 'ate': 6.0, 'acaba': 6.24, 'quanto': .28}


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
        'animado': [_animado(movimento, frase, round(frase[4] * parte, 3)) for movimento in texto_animado.MOVIMENTOS
                    for frase in DE_TRAS.get(movimento, FRASES) for parte in (0.02, 0.15, 0.4, 0.62, 0.8, 0.97)],
        'legenda_forte': [_legenda(*caso) for caso in LEGENDAS],
        'fala_na_cena': [[t, falta, (estado := fala_na_cena.no_instante(t, falta)) and [round(v, 4) for v in estado]]
                         for t, falta in FALA],
        'zoom_da_fala': {'zoom': ZOOM, 'estados': [[t, round(fala_na_cena.zoom_no_instante(ZOOM, t), 5)]
                                                   for t in (1.99, 2, 2.05, 2.1, 2.2, 4, 5.5, 6, 6.08, 6.2, 6.24, 7)]},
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
