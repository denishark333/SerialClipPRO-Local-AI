"""Legenda Fala na cena: a divisão da fala, a escolha do lugar de cada palavra, o arquivo do vídeo e o plano da prévia."""
import math
import re
import tempfile
import unittest
from fractions import Fraction
from functools import partial
from pathlib import Path
from unittest.mock import patch

import numpy as np

from core import fala_na_cena, pessoa
from core.execution import PipelineCancelado
from core.fala_na_cena import Cena, Silhueta
from core.subtitles import agrupar_palavras, grupos_para_revisao

CONFIG = {'modo_estudio_ativo': False, 'crop_jogo': {'x': 0, 'y': 0, 'w': 100, 'h': 100}, 'crop_webcam': {'x': 60, 'y': 50, 'w': 37, 'h': 45},
          'foco_conteudo': 50}
ESTUDIO = {**CONFIG, 'modo_estudio_ativo': True, 'layout_estudio': 'webcam'}
OPCOES = dict(estilo_legenda='cena', fonte_legenda='anton', cor_legenda='ciano', tamanho_legenda=100, posicao_legenda='automatica', altura_legenda=50)


def fala(texto, inicio=0.0, passo=.3):
    """Uma palavra a cada ``passo`` segundos."""
    return [dict(start=round(inicio + i * passo, 3), end=round(inicio + i * passo + passo - .05, 3), word=p) for i, p in enumerate(texto.split())]


def silhueta(topo=250.0, queixo=520.0, largura=240):
    """Alguém no meio da tela: a cabeça com ``largura`` pixels e os ombros da tela toda no queixo."""
    x = (np.arange(fala_na_cena.COLUNAS) + .5) * 1080 / fala_na_cena.COLUNAS
    return Silhueta(topo, queixo, np.where(abs(x - 540) < largura / 2, topo, queixo)[None], 540.0)


class OlhoDeMentira:
    """Um plano só (ou os ``planos`` dados), com a mesma pessoa o tempo todo."""

    def __init__(self, tipo='webcam', vista=None, planos=None):
        self.planos, self.vista = planos or [Cena(tipo, None, 0, math.inf)], vista

    def cena(self, t):
        return next(c for c in self.planos if t < c.fim)

    def silhueta(self, a, b):
        return self.vista


class OlhoComRecorte(OlhoDeMentira):
    """As olhadas espalhadas viram a ``vista``; o recorte pronto diz onde a cabeça está em cada instante (``topo``: função do tempo)."""

    def __init__(self, topo, vista=None, **resto):
        super().__init__(vista=vista or silhueta(), **resto)
        self.topo = topo

    def passos(self, a, b):
        vistas = [(t, silhueta(self.topo(t))) for t in np.arange(math.ceil(a * 6), math.ceil(b * 6)) / 6]
        return [(float(t), (s.topo, s.queixo, s.colunas[0], s.x)) for t, s in vistas]

    def conferida(self, a, b):
        return fala_na_cena._juntar([s for _, s in self.passos(a, b)])


def planejar(*textos, olho=None, opcoes=None, pausa=0.0, conferido=False, **resto):
    frases, t = [], 0.0
    for texto in textos:
        frases.append(fala(texto, t))
        t = frases[-1][-1]['end'] + .05 + pausa
    if conferido:
        return fala_na_cena.conferir(partial(fala_na_cena.planejar, frases, {**OPCOES, **(opcoes or {})}, olho, **resto))
    return fala_na_cena.planejar(frases, {**OPCOES, **(opcoes or {})}, olho or OlhoDeMentira(vista=silhueta()), **resto)


def lugares(plano):
    return [item['lugar'] for item in plano]


def caixa(peca, folga=0):
    largura = fala_na_cena._Letra(peca['fonte']).largura(peca['texto']) * peca['altura']
    return peca['x'] - largura / 2 - folga, peca['x'] + largura / 2 + folga, peca['y'] - peca['altura'] / 2, peca['y'] + peca['altura'] / 2


class DivisaoTests(unittest.TestCase):
    def frases(self, texto, **resto):
        return [' '.join(p['word'] for p in g) for g in agrupar_palavras(fala(texto, **resto), 'cena')]

    def test_frases_curtas_que_terminam_na_palavra_grande(self):
        texto = 'só que junta aí todas as assinaturas de streaming pra você ver'
        frases = self.frases(texto)
        self.assertEqual(' '.join(frases), texto)
        self.assertTrue(all(len(f.split()) <= fala_na_cena.PALAVRAS for f in frases), frases)
        for palavra in ('junta', 'assinaturas', 'streaming'):
            self.assertTrue(any(f.endswith(palavra) for f in frases), (palavra, frases))

    def test_a_base_da_revisao_guarda_as_mesmas_frases(self):
        palavras = fala('eu vou ficar pagando assinatura de streaming de música todo mês')
        guardadas = grupos_para_revisao(palavras, 'cena')
        self.assertEqual([g['text'] for g in guardadas], self.frases('eu vou ficar pagando assinatura de streaming de música todo mês'))
        self.assertEqual([p for g in guardadas for p in g['palavras']], palavras)

    def test_pecas_na_ordem_da_fala_com_a_escolhida_e_sem_ponto_no_fim_da_linha(self):
        def textos(palavras):
            return [[p['texto'] for p in parte] for parte in fala_na_cena._pecas(palavras)]
        self.assertEqual(textos(fala('eu não acredito nisso, cara.')), [['eu', 'não'], ['ACREDITO'], ['nisso,', 'cara']])
        marcada = fala('eu não acredito.')
        marcada[1]['forte'] = True
        self.assertEqual(textos(marcada), [['eu'], ['NÃO'], ['acredito']])
        self.assertEqual(textos(fala('que eu usava o Pirate Bay,'))[1], ['PIRATE', 'BAY'])


class CenaTests(unittest.TestCase):
    def tipo(self, config, *resto):
        return fala_na_cena.cena_do_plano(config, 1920, 1080, *resto).tipo

    def test_o_enquadramento_de_cada_plano(self):
        self.assertEqual(self.tipo(CONFIG), 'cheia')
        self.assertEqual(self.tipo({**CONFIG, 'enquadramento_vertical': 'inteiro'}), 'fundo')
        self.assertEqual(self.tipo(ESTUDIO), 'webcam')
        self.assertEqual(self.tipo(ESTUDIO, 'conteudo'), 'fundo')
        self.assertEqual(self.tipo({**ESTUDIO, 'layout_estudio': 'podcast'}), 'divisao')

    def test_so_olha_as_frases_em_que_alguem_pode_aparecer(self):
        segmentos = [(0, 2, 'webcam'), (2, 4, 'conteudo'), (4, 6, 'webcam')]
        olho = fala_na_cena.Olho(ESTUDIO, 1920, 1080, segmentos, None, 10.0)
        frases = [fala('uma frase', 0), fala('outra frase', 2.5), fala('a última', 5)]
        self.assertEqual([a for a, _ in olho.trechos(frases)], [10.0, 15.0])
        self.assertEqual([olho.cena(t).plano for t in (0, 1.99, 2, 5, 99)], [0, 0, 1, 2, 2])

    def test_a_silhueta_vai_para_o_lugar_dela_na_tela(self):
        fonte = pessoa.Fonte(None, None, Fraction(30), 5.0, [])
        olho = fala_na_cena.Olho(CONFIG, 1920, 1080, None, fonte, 0.0)
        topos = [1.0] * 24 + [.25] * 16 + [1.0] * 24
        vista = pessoa.Vista((608, 1080, 656, 0), [.5, .35, .2], topos)
        olho.vistas = {k: [vista] for k in range(10)}
        achada = olho.silhueta(1.0, 2.0)
        self.assertAlmostEqual(achada.topo, 480, delta=2)
        self.assertAlmostEqual(achada.queixo, 1920 * .45, delta=2)
        self.assertEqual({achada.colunas[0][0], achada.colunas[0][-1]}, {1920})
        # Alguém que aparece em poucas olhadas não conta.
        olho.vistas = {**{k: [] for k in range(10)}, 2: [vista]}
        self.assertIsNone(olho.silhueta(0, 5))


class PlanoTests(unittest.TestCase):
    def test_uma_atras_da_cabeca_e_a_seguinte_na_frente(self):
        plano = planejar('só que junta', 'todas as assinaturas', 'de streaming', 'pra você pagar')
        self.assertEqual(lugares(plano), ['atras', 'frente', 'atras', 'frente'])
        de_tras, da_frente = plano[:2]
        # Só a palavra grande passa atrás; as pequenas ficam inteiras.
        self.assertEqual([(p['texto'], p['atras']) for p in de_tras['pecas']], [('só', False), ('que', False), ('JUNTA', True)])
        self.assertTrue(all(not p['atras'] for p in da_frente['pecas']))
        # A de cima espera a de baixo, e as duas saem juntas, antes da próxima.
        self.assertEqual(de_tras['ate'], da_frente['ate'])
        self.assertLessEqual(da_frente['ate'], plano[2]['inicio'])
        self.assertLess(max(caixa(p)[3] for p in de_tras['pecas']), min(caixa(p)[2] for p in da_frente['pecas']))

    def test_a_cabeca_cobre_um_pedaco_da_palavra_sem_esconder(self):
        for topo in (150, 200, 260, 330):
            grande = planejar('de streaming', olho=OlhoDeMentira(vista=silhueta(topo)))[0]['pecas'][-1]
            if grande['atras']:
                cobre = (grande['y'] + grande['altura'] / 2 - topo) / grande['altura']
                self.assertTrue(.3 <= round(cobre, 3) <= .57, (topo, cobre))
        self.assertTrue(grande['atras'])

    def test_na_frente_quando_atras_nao_daria_para_ler(self):
        casos = {'cabeça no topo': (['de streaming'], silhueta(30)), 'pessoa larga': (['de streaming'], silhueta(250, largura=900)),
                 'ninguém à vista': (['de streaming'], None), 'palavras depois da grande': (['na última bala de'], silhueta()),
                 'sem palavra forte': (['é o que'], silhueta())}
        for nome, (textos, vista) in casos.items():
            with self.subTest(caso=nome):
                self.assertEqual(lugares(planejar(*textos, olho=OlhoDeMentira(vista=vista))), ['frente'])
        for tipo in ('divisao', 'fundo'):
            self.assertEqual(lugares(planejar('de streaming', olho=OlhoDeMentira(tipo, silhueta()))), ['frente'])
        self.assertEqual(lugares(planejar('de streaming', atras=False)), ['frente'])

    def test_depois_de_uma_pausa_ou_de_outra_cena_a_da_frente_nao_espera(self):
        self.assertEqual(lugares(planejar('de streaming', 'outra assinatura', pausa=2)), ['atras', 'atras'])
        planos = [Cena('webcam', None, 0, .6), Cena('webcam', None, 1, math.inf)]
        plano = planejar('de streaming', 'outra assinatura', olho=OlhoDeMentira(vista=silhueta(), planos=planos))
        self.assertEqual(lugares(plano), ['atras', 'atras'])

    def test_nada_sai_da_tela_nem_bate_nos_acentos(self):
        for fonte in ('anton', 'bangers', 'orbitron', 'schoolbell'):
            for tamanho in (50, 100, 130):
                plano = planejar('pra ouvir música', 'é o época', 'isso é ação', 'inacreditavelmente', opcoes={'fonte_legenda': fonte, 'tamanho_legenda': tamanho})
                for item in plano:
                    grande = next(p for p in item['pecas'] if p['fonte'] == fonte)
                    x0, x1, _, _ = caixa(grande)
                    self.assertGreaterEqual(x0, 30, (fonte, tamanho))
                    self.assertLessEqual(x1, 1050, (fonte, tamanho))
                    medida = fala_na_cena._Letra(fonte)
                    for a, b in medida.acentos(grande['texto']):
                        acento = x0 + a * grande['altura'], x0 + b * grande['altura']
                        for p in item['pecas']:
                            c0, c1, cima, baixo = caixa(p)
                            self.assertGreaterEqual(cima, 0)
                            if p is not grande and baixo <= grande['y'] and baixo > grande['y'] - grande['altura'] * (.5 + .2):
                                self.assertTrue(c1 <= acento[0] or c0 >= acento[1], (fonte, tamanho, p['texto'], grande['texto']))

    def test_o_lugar_escolhido_na_marca_e_na_revisao(self):
        def meio(**opcoes):
            plano = planejar('todas as assinaturas', olho=OlhoDeMentira('fundo'), opcoes=opcoes)
            return plano[0]['meio']
        self.assertAlmostEqual(meio(posicao_legenda='manual', altura_legenda=60), 1152, delta=1)
        self.assertLess(meio(posicao_legenda='topo'), 400)
        self.assertGreater(meio(posicao_legenda='embaixo'), 1600)
        self.assertTrue(1300 < meio() < 1600)
        # No topo as palavras de trás não cabem; arrastado para cima da cabeça, o bloco da frente também não divide o lugar.
        self.assertEqual(lugares(planejar('de streaming', opcoes={'posicao_legenda': 'topo'})), ['frente'])
        self.assertEqual(lugares(planejar('de streaming', opcoes={'posicao_legenda': 'manual', 'altura_legenda': 12})), ['frente'])
        self.assertEqual(lugares(planejar('de streaming', opcoes={'posicao_legenda': 'manual', 'altura_legenda': 70})), ['atras'])

    def test_a_marca_do_canal_fica_livre(self):
        na_divisao = 380, 60, 350, 578
        plano = planejar('todas as assinaturas', olho=OlhoDeMentira(), marca=na_divisao)
        self.assertGreater(min(caixa(p)[2] for p in plano[0]['pecas']), 638)
        no_topo = 380, 60, 350, 48
        plano = planejar('de streaming', olho=OlhoDeMentira(vista=silhueta(330)), marca=lambda t: no_topo)
        for p in plano[0]['pecas']:
            x0, x1, cima, baixo = caixa(p)
            self.assertTrue(x1 < 350 or x0 > 730 or cima > 108 or baixo < 48, p['texto'])

    def test_a_frase_sai_antes_da_proxima_da_pausa_e_do_fim(self):
        plano = planejar('só que junta', 'todas as assinaturas', duracao=1.9)
        self.assertLessEqual(max(p['ate'] for item in plano for p in item['pecas']), 1.9)
        fim = fala('só que junta')[-1]['end']
        self.assertAlmostEqual(planejar('só que junta', pausas=[(fim, fim + 2)])[0]['ate'], fim)
        self.assertAlmostEqual(planejar('só que junta')[0]['ate'], fim + fala_na_cena.FICA)
        for item in plano:
            for p in item['pecas']:
                self.assertTrue(item['inicio'] <= p['inicio'] <= p['ate'] == item['ate'])

    def test_a_pessoa_manda_a_frase_para_tras_ou_para_a_frente(self):
        textos = ['só que junta', 'todas as assinaturas', 'de streaming', 'na última bala de']
        def com(**escolhas):
            frases, t = [], 0.0
            for n, texto in enumerate(textos):
                frases.append(fala_na_cena.marcar({'text': texto, 'palavras': fala(texto, t), **escolhas.get(f'f{n}', {})}))
                t = frases[-1][-1]['end'] + .05
            return fala_na_cena.planejar(frases, OPCOES, OlhoDeMentira(vista=silhueta()))
        do_app = com()
        self.assertEqual(lugares(do_app), ['atras', 'frente', 'atras', 'frente'])
        self.assertEqual([item['sem_atras'] for item in do_app], [None, None, None, 'fim'])
        # Só a frase mexida muda; o que o app escolheria continua à mão, para a tela oferecer a volta.
        mexido = com(f1={'lugar': 'atras'}, f2={'lugar': 'frente'}, f3={'lugar': 'atras'})
        self.assertEqual(lugares(mexido), ['atras', 'atras', 'frente', 'frente'])
        self.assertEqual([item['do_app']['lugar'] for item in mexido], lugares(do_app))
        self.assertEqual(mexido[0]['pecas'][0]['y'], do_app[0]['pecas'][0]['y'])
        # A mesma palavra forte de antes continua valendo junto.
        trocada = com(f0={'forte': 1, 'lugar': 'frente'})[0]
        self.assertEqual([p['texto'] for p in trocada['pecas']], ['só', 'QUE', 'junta'])

    def test_mandada_para_tras_ela_vai_mesmo_onde_o_app_nao_poria_se_couber(self):
        def lugar(vista, escolha='atras', texto='de streaming'):
            [item] = fala_na_cena.planejar([fala_na_cena.marcar({'lugar': escolha, 'palavras': fala(texto)})], OPCOES, OlhoDeMentira(vista=vista))
            return item['lugar'], item['sem_atras'], item['do_app']['lugar']
        self.assertEqual((lugar(silhueta(100), None), lugar(silhueta(100))), (('frente', None, 'frente'), ('atras', None, 'frente')))
        self.assertEqual(lugar(silhueta(), texto='é o que'), ('atras', None, 'frente'))
        self.assertEqual(lugar(silhueta(10)), ('frente', 'espaco', 'frente'))
        self.assertEqual(lugar(None), ('frente', 'pessoa', 'frente'))

    def test_numa_cena_do_modo_livre_a_fala_fica_na_frente_no_lugar_da_cena(self):
        frases = ('de streaming', 'as assinaturas', 'o cinema')
        fora = planejar(*frases)
        self.assertEqual(lugares(fora)[0], 'atras')
        com = planejar(*frases, cenas=[(0., fora[1]['inicio'] + .2, .59)])
        self.assertEqual(lugares(com)[0], 'frente')
        self.assertAlmostEqual(com[0]['meio'], .59 * 1920, delta=2)
        self.assertEqual((com[0]['sem_atras'], com[0]['zoom']), ('espaco', None))
        # Sem lugar próprio na cena, a altura é a de sempre, mas nada passa por trás da pessoa.
        self.assertEqual(lugares(planejar(*frases, cenas=[(0., 99., None)])), ['frente'] * 3)

    def test_o_que_foi_dito_antes_sai_quando_a_cena_comeca(self):
        inicio = planejar('de streaming', 'as assinaturas', pausa=2.)[0]['ate'] - .1
        self.assertAlmostEqual(planejar('de streaming', 'as assinaturas', pausa=2., cenas=[(inicio, 9., .5)])[0]['ate'], inicio)

    def test_janelas_do_recorte(self):
        def item(lugar, a, b):
            return {'lugar': lugar, 'inicio': a, 'ate': b}
        plano = [item('atras', 1, 2), item('frente', 1.5, 2), item('atras', 2.5, 3), item('atras', 9, 10)]
        sai = fala_na_cena.V['sai']
        self.assertEqual(fala_na_cena.janelas(plano), [(1, 3 + sai), (9, 10 + sai)])
        self.assertEqual(fala_na_cena.janelas(plano[1:2]), [])


class ZoomTests(unittest.TestCase):
    TEXTOS = ['só que junta', 'todas as assinaturas', 'de streaming', 'pra você ver', 'e eu usava', 'um aplicativo', 'pra ouvir música', 'sem pagar assinatura']

    def com_zoom(self, plano):
        return [n for n, item in enumerate(plano) if item['zoom']]

    def planejar(self, textos=None, escolhas=None, passo=.45, **resto):
        frases, t = [], 0.0
        for n, texto in enumerate(textos or self.TEXTOS):
            frases.append(fala_na_cena.marcar({'palavras': fala(texto, t, passo), **(escolhas or {}).get(n, {})}))
            t = frases[-1][-1]['end'] + .05
        opcoes = {**OPCOES, **resto.pop('opcoes', {})}
        return fala_na_cena.planejar(frases, opcoes, resto.pop('olho', None) or OlhoDeMentira(vista=silhueta(200, 420)), **resto)

    def test_poucas_palavras_fortes_e_longe_umas_das_outras(self):
        plano = self.planejar(self.TEXTOS * 3)
        zooms = [item['zoom'] for item in plano if item['zoom']]
        self.assertGreater(len(zooms), 2)
        self.assertLessEqual(len(zooms), round(plano[-1]['ate'] / fala_na_cena.ZOOM_CADA))
        self.assertGreaterEqual(zooms[0]['inicio'], fala_na_cena.ZOOM_DEPOIS)
        for a, b in zip(zooms, zooms[1:], strict=False):
            self.assertGreaterEqual(b['inicio'] - a['inicio'], fala_na_cena.ZOOM_LONGE)
        for item in plano:
            if item['zoom']:
                # Começa na palavra grande e acaba logo depois da frase.
                grande = next(p for p in item['pecas'] if p['fonte'] == 'anton')
                self.assertAlmostEqual(item['zoom']['inicio'], grande['inicio'])
                self.assertTrue(item['zoom']['ate'] <= item['ate'] < item['zoom']['acaba'])

    def test_so_se_aproxima_de_alguem_com_o_queixo_dentro_da_imagem(self):
        for olho in (OlhoDeMentira('divisao', silhueta()), OlhoDeMentira('fundo', silhueta()), OlhoDeMentira(vista=None)):
            plano = self.planejar(olho=olho, escolhas={2: {'zoom': True}})
            self.assertEqual(self.com_zoom(plano), [])
            self.assertEqual({item['sem_zoom'] for item in plano}, {'pessoa'})
        perto = self.planejar(olho=OlhoDeMentira(vista=silhueta(40, 590)), escolhas={2: {'zoom': True}})
        self.assertEqual((self.com_zoom(perto), {item['sem_zoom'] for item in perto}), ([], {'espaco'}))
        for tipo, vista, chao in (('webcam', silhueta(200, 480), 628), ('cheia', silhueta(300, 900), 1920)):
            zoom = self.planejar(olho=OlhoDeMentira(tipo, vista), escolhas={2: {'zoom': True}})[2]['zoom']
            self.assertEqual((zoom['area'], zoom['x'], zoom['y']), (tipo, vista.x, vista.topo))
            self.assertLessEqual(vista.topo + (vista.queixo - vista.topo) * (1 + zoom['quanto']), chao)

    def test_nao_disputa_com_o_zoom_que_a_pessoa_ja_pos_na_edicao(self):
        plano = self.planejar()
        [n, *_] = self.com_zoom(plano)
        dela = plano[n]['zoom']
        self.assertNotIn(n, self.com_zoom(self.planejar(camera=[(dela['inicio'] - 1, dela['inicio'] + .2)])))
        self.assertIn(n, self.com_zoom(self.planejar(camera=[(dela['acaba'] + .1, dela['acaba'] + 1)])))

    def test_a_chave_da_marca_e_a_escolha_de_cada_frase(self):
        do_app = self.com_zoom(self.planejar())
        self.assertTrue(do_app)
        self.assertEqual(self.com_zoom(self.planejar(opcoes={'zoom_legenda': False})), [])
        n, outra = do_app[0], next(k for k in range(1, 8) if k not in do_app)
        # Desligado na Marca, ainda dá para pôr numa frase; ligado, dá para tirar.
        desligado = self.planejar(opcoes={'zoom_legenda': False}, escolhas={outra: {'zoom': True}})
        self.assertEqual((self.com_zoom(desligado), desligado[outra]['do_app']['zoom']), ([outra], False))
        mexido = self.planejar(escolhas={n: {'zoom': False, 'lugar': 'frente'}, outra: {'zoom': True}})
        self.assertEqual(self.com_zoom(mexido), sorted({*do_app, outra} - {n}))
        self.assertEqual([k for k, item in enumerate(mexido) if item['do_app']['zoom']], do_app)

    def test_dois_seguidos_a_imagem_volta_antes_do_segundo(self):
        plano = self.planejar(escolhas={k: {'zoom': True} for k in range(1, 4)})
        zooms = [item['zoom'] for item in plano if item['zoom']]
        self.assertGreaterEqual(len(zooms), 3)
        for a, b in zip(zooms, zooms[1:], strict=False):
            self.assertLessEqual(a['acaba'], b['inicio'])
            self.assertLess(a['ate'], a['acaba'])
            self.assertEqual(fala_na_cena.zoom_no_instante(a, a['acaba']), 1)

    def test_de_perto_a_palavra_de_tras_continua_legivel(self):
        """Com a pessoa larga, a imagem ampliada cobriria a palavra: o app não se aproxima, mas a pessoa pode mandar."""
        larga = OlhoDeMentira(vista=silhueta(215, 430, largura=420))
        plano = self.planejar(['de assinaturas', 'e depois streaming'], olho=larga, passo=1)
        for item in plano:
            if item['zoom'] and item['lugar'] == 'atras':
                x0, x1, cima, baixo = caixa(next(p for p in item['pecas'] if p['atras']))
                vista = fala_na_cena._ampliada(larga.vista.colunas, item['zoom'], 1 + item['zoom']['quanto'])
                self.assertTrue(fala_na_cena._da_para_ler(fala_na_cena.SOME['webcam'], vista, x0, x1 - x0, cima, baixo - cima))
        self.assertTrue(self.planejar(['de assinaturas'], olho=larga, escolhas={0: {'zoom': True}})[0]['zoom'])

    def test_a_config_do_corte_leva_os_zooms(self):
        plano = self.planejar()
        com = fala_na_cena.com_zoom(CONFIG, plano, Fraction(30))
        self.assertEqual(com, {**CONFIG, 'zoom_da_fala': {'taxa': Fraction(30), 'zooms': [item['zoom'] for item in plano if item['zoom']]}})
        self.assertIs(fala_na_cena.com_zoom(CONFIG, self.planejar(opcoes={'zoom_legenda': False}), Fraction(30)), CONFIG)


class ArquivoTests(unittest.TestCase):
    def gravar(self, plano, **opcoes):
        with tempfile.TemporaryDirectory() as pasta:
            filtros = fala_na_cena.escrever(pasta, plano, {**OPCOES, **opcoes})
            textos = {camada: (Path(pasta) / f'fala_{camada}.ass').read_text(encoding='utf-8') for camada in filtros}
        eventos = {}
        for camada, texto in textos.items():
            for linha in texto.splitlines():
                if linha.startswith('Dialogue: '):
                    n, de, ate, *_, resto = linha[10:].split(',', 9)
                    segundos = [sum(float(v) * f for v, f in zip(t.split(':'), (3600, 60, 1), strict=True)) for t in (de, ate)]
                    comandos, palavra = re.fullmatch(r'\{(.*)\}([^}]*)', resto).groups()
                    eventos.setdefault(camada, []).append((int(n), *segundos, comandos, palavra))
        return filtros, eventos

    def test_uma_camada_para_cada_lado_da_pessoa(self):
        filtros, eventos = self.gravar(planejar('só que junta', 'todas as assinaturas'))
        self.assertEqual(set(filtros), {'atras', 'frente'})
        self.assertEqual({e[4] for e in eventos['atras']}, {'JUNTA'})
        self.assertEqual({e[4] for e in eventos['frente']}, {'só', 'que', 'todas', 'as', 'ASSINATURAS'})
        self.assertIn('fala_atras.ass', filtros['atras'])
        self.assertTrue(any('\\1c&HFFFF00&' in e[3] for e in eventos['atras']))
        self.assertEqual(set(self.gravar(planejar('de streaming', atras=False))[0]), {'frente'})
        self.assertEqual(self.gravar([])[0], {})

    def test_sem_buraco_do_comeco_da_palavra_ate_ela_sair(self):
        _, eventos = self.gravar(planejar('só que junta', atras=False))
        for palavra, inicio in (('só', 0), ('JUNTA', .6)):
            dela = sorted({(e[1], e[2]) for e in eventos['frente'] if e[4] == palavra and e[0] == 1})
            self.assertAlmostEqual(dela[0][0], inicio, delta=.03)
            self.assertAlmostEqual(dela[-1][1], .85 + fala_na_cena.FICA + fala_na_cena.V['sai'], delta=.04)
            for (_, antes), (depois, _) in zip(dela, dela[1:], strict=False):
                self.assertAlmostEqual(antes, depois, places=2)


class ConferirTests(unittest.TestCase):
    """Com o recorte pronto, o app vê a pessoa o tempo todo, e não só nas olhadas espalhadas."""

    def escondido(self, item, topo):
        x0, x1, cima, baixo = caixa(next(p for p in item['pecas'] if p['atras']))
        x = np.arange(x0, x1)
        return np.where(abs(x - 540) < 120, np.clip((baixo - topo) / (baixo - cima), 0, 1), 0).mean()

    def test_a_cabeca_mais_alta_do_que_nas_olhadas(self):
        self.assertEqual(lugares(planejar('de streaming')), ['atras'])
        # Um pouco mais alta: a palavra sobe junto e continua legível. Encostada no topo da tela: ela vem para a frente.
        subiu, = planejar('de streaming', olho=OlhoComRecorte(lambda t: 190.), conferido=True)
        self.assertEqual(subiu['lugar'], 'atras')
        self.assertLessEqual(self.escondido(subiu, 190), .33)
        self.assertEqual(lugares(planejar('de streaming', olho=OlhoComRecorte(lambda t: 40.), conferido=True)), ['frente'])

    def test_a_palavra_continua_na_tela_depois_da_fala(self):
        """A cabeça só sobe quando a frase já foi dita, com a palavra ainda na tela."""
        frase = planejar('de streaming')[0]
        dita = frase['pecas'][-1]['inicio'] + .3
        self.assertGreater(frase['ate'], dita + .3)
        plano = planejar('de streaming', olho=OlhoComRecorte(lambda t: 250. if t < dita else 20.), conferido=True)
        self.assertEqual(lugares(plano), ['frente'])

    def test_a_de_tras_sai_antes_da_outra_se_a_cabeca_subir(self):
        textos = ('só que junta', 'todas as assinaturas')
        de_tras, da_frente = planejar(*textos)
        sobe = da_frente['inicio'] + .4
        self.assertGreater(de_tras['ate'], sobe + .2)
        novo, outra = planejar(*textos, olho=OlhoComRecorte(lambda t: 250. if t < sobe else 20.), conferido=True)
        self.assertEqual((novo['lugar'], outra['lugar'], outra['ate']), ('atras', 'frente', da_frente['ate']))
        self.assertLess(novo['ate'], sobe)
        self.assertGreaterEqual(novo['ate'], da_frente['inicio'] - .01)
        # Parada, as duas saem juntas, como antes.
        self.assertEqual(planejar(*textos, olho=OlhoComRecorte(lambda t: 250.), conferido=True)[0]['ate'], de_tras['ate'])

    def test_uma_letra_apagada_basta_para_a_palavra_nao_se_ler(self):
        colunas = np.full((1, fala_na_cena.COLUNAS), 1920.)
        x = (np.arange(fala_na_cena.COLUNAS) + .5) * 1080 / fala_na_cena.COLUNAS
        colunas[0, abs(x - 540) < 60] = 100.
        limites = fala_na_cena.SOME['cheia']
        some = np.clip((200 - colunas[0, (x >= 200) & (x < 880)]) / 100, 0, 1).mean()
        self.assertLess(some, limites[0])
        self.assertFalse(fala_na_cena._da_para_ler(limites, colunas, 200, 680, 100, 100))
        self.assertTrue(fala_na_cena._da_para_ler((*limites[:2], 1, 1), colunas, 200, 680, 100, 100))

    def test_so_recorta_onde_ha_palavras_atras(self):
        frases, trechos = [fala('só que junta'), fala('todas as assinaturas', .9)], []
        olho = OlhoComRecorte(lambda t: 250.)
        plano = fala_na_cena.conferir(partial(fala_na_cena.planejar, frases, OPCOES, olho), trechos.extend)
        self.assertEqual(trechos, fala_na_cena.janelas(plano))
        nada = fala_na_cena.conferir(partial(fala_na_cena.planejar, frases, OPCOES, OlhoDeMentira(vista=None)), self.fail)
        self.assertEqual(lugares(nada), ['frente', 'frente'])


class DoCorteTests(unittest.TestCase):
    DADOS = {'largura': 1920, 'altura': 1080, 'marca': None}

    def setUp(self):
        self.fonte = pessoa.Fonte(Path('nao-existe.mp4'), Path('nao-existe'), Fraction(30), 30.0, [])

    def vistas(self, fonte, trechos, avisar=None):
        topos = [1.0] * 22 + [.4] * 20 + [1.0] * 22
        return {k: [pessoa.Vista((710, 486, 1152, 540), [.5, .55, .3], topos)] for k in pessoa.olhadas(fonte, trechos)}

    def test_sem_conseguir_olhar_fica_na_frente_e_cancelar_para(self):
        frases = [fala('de streaming')]
        with patch.object(pessoa, 'vistas', self.vistas):
            plano = fala_na_cena.do_corte(self.fonte, 5.0, frases, OPCOES, ESTUDIO, self.DADOS)
        self.assertEqual(lugares(plano()), ['atras'])
        self.assertEqual(lugares(plano(atras=False)), ['frente'])
        with patch.object(pessoa, 'vistas', side_effect=OSError('sem o modelo')), patch.object(fala_na_cena.registro, 'erro') as erro:
            self.assertEqual(lugares(fala_na_cena.do_corte(self.fonte, 0.0, frases, OPCOES, ESTUDIO, self.DADOS)()), ['frente'])
        erro.assert_called_once()
        with patch.object(pessoa, 'vistas', side_effect=PipelineCancelado('cancelado')), self.assertRaises(PipelineCancelado):
            fala_na_cena.do_corte(self.fonte, 0.0, frases, OPCOES, ESTUDIO, self.DADOS)
        # Sem o recorte, o plano das olhadas continua valendo; cancelar no meio dele também para.
        with patch.object(pessoa, 'vistas', self.vistas):
            plano = fala_na_cena.do_corte(self.fonte, 5.0, frases, OPCOES, ESTUDIO, self.DADOS)
        with patch.object(pessoa, 'preparar', side_effect=OSError('sem o modelo')):
            self.assertEqual(lugares(plano()), ['atras'])
        with patch.object(pessoa, 'preparar', side_effect=PipelineCancelado('cancelado')), self.assertRaises(PipelineCancelado):
            plano()

    def test_a_previa_recebe_o_plano_do_video_no_tempo_do_original(self):
        frases = [fala('só que junta'), [], fala('todas as assinaturas', .9)]
        with patch.object(pessoa, 'vistas', self.vistas):
            do_video = fala_na_cena.do_corte(self.fonte, 5.0, frases, OPCOES, ESTUDIO, self.DADOS, duracao=9)()
        with patch.object(pessoa, 'vistas_adiantadas', lambda fonte, trechos: ({}, .4, False)):
            cedo = fala_na_cena.na_previa(self.fonte, 5.0, frases, OPCOES, ESTUDIO, self.DADOS, 9)
        self.assertEqual((cedo['pronto'], cedo['progresso'], lugares(cedo['frases']), cedo['janelas']), (False, .4, ['frente', 'frente'], []))
        with patch.object(pessoa, 'vistas_adiantadas', lambda fonte, trechos: (self.vistas(fonte, trechos), 1.0, False)):
            tela = fala_na_cena.na_previa(self.fonte, 5.0, frases, OPCOES, ESTUDIO, self.DADOS, 9)
        self.assertTrue(tela['pronto'])
        self.assertEqual([item['indice'] for item in tela['frases']], [0, 2])
        self.assertEqual(lugares(tela['frases']), lugares(do_video))
        for a, b in zip(do_video, tela['frases'], strict=True):
            for p, q in zip(a['pecas'], b['pecas'], strict=True):
                self.assertEqual({k: p[k] for k in ('texto', 'fonte', 'x', 'y', 'altura', 'giro', 'atras')}, {k: q[k] for k in ('texto', 'fonte', 'x', 'y', 'altura', 'giro', 'atras')})
                self.assertAlmostEqual(q['inicio'] - p['inicio'], 5)
                self.assertGreater(q['corpo'], q['altura'])
        self.assertAlmostEqual(tela['janelas'][0][0], 5)

    def test_na_previa_o_zoom_tambem_vem_no_tempo_do_original(self):
        frases = [fala_na_cena.marcar({'palavras': fala('só que junta'), 'zoom': True})]
        with patch.object(pessoa, 'vistas_adiantadas', lambda fonte, trechos: (self.vistas(fonte, trechos), 1.0, False)):
            aqui, la = (fala_na_cena.na_previa(self.fonte, desvio, frases, OPCOES, ESTUDIO, self.DADOS, 9)['frases'][0]['zoom'] for desvio in (0.0, 5.0))
        for chave in aqui:
            self.assertEqual(la[chave], aqui[chave] + 5 if chave in ('inicio', 'ate', 'acaba') else aqui[chave])

    def test_sem_ninguem_para_olhar_a_previa_ja_vem_pronta(self):
        with patch.object(pessoa, 'vistas_adiantadas', side_effect=AssertionError('não precisa olhar')):
            tela = fala_na_cena.na_previa(self.fonte, 0, [fala('olha isso')], OPCOES, {**CONFIG, 'enquadramento_vertical': 'inteiro'}, self.DADOS)
        self.assertEqual((tela['pronto'], tela['falhou'], lugares(tela['frases'])), (True, False, ['frente']))


if __name__ == '__main__':
    unittest.main()
