"""Modo Livre: o que a fala pede (like e inscrição, links, valores e medidas), quando cada parte aparece e a legenda durante a cena."""
from unittest import TestCase

from core import cenas_fala

PASSO = .35


def fala(texto, inicio=1., passo=PASSO):
    """Uma palavra a cada ``passo`` segundos."""
    return [{'word': p, 'start': inicio + n * passo, 'end': inicio + (n + .9) * passo} for n, p in enumerate(texto.split())]


def achar(texto, idioma='pt', sobra=3.):
    palavras = fala(texto)
    # Os objetos do assunto (um jogo, uma viagem) têm os testes deles em test_cenas_frases.py.
    return [cena for cena in cenas_fala.achar(palavras, idioma, palavras[-1]['end'] + sobra) if cena['tipo'] != 'assunto']


def em(texto, palavra):
    return next(p['start'] for p in fala(texto) if p['word'].strip(',.!?') == palavra)


def escritos(cena, idioma='pt'):
    return [' '.join(filter(None, (p['quase'], cenas_fala.escrever(p, idioma=idioma), p['rotulo'], p['mais']))) for p in cena['passos']]


class LikeTests(TestCase):
    def test_cada_botao_espera_a_palavra_dele(self):
        texto = 'Então já deixa o like no vídeo, se inscreva no canal e ativa o sininho'
        cena, = achar(texto)
        self.assertEqual(cena['tipo'], 'like')
        for parte, palavra in (('gostei', 'like'), ('inscrever', 'inscreva'), ('sino', 'sininho')):
            self.assertAlmostEqual(cena[parte], em(texto, palavra), delta=.35, msg=parte)
        self.assertLess(cena['inicio'], cena['gostei'])
        self.assertGreater(cena['fim'], cena['falou'])

    def test_so_o_que_foi_pedido(self):
        self.assertEqual([achar('deixa um gostei')[0][c] for c in ('inscrever', 'sino')], [None, None])
        self.assertTrue(achar('Curte o vídeo e me segue')[0]['seguir'])
        self.assertTrue(achar('follow me for more', 'en')[0]['seguir'])
        self.assertEqual([c['tipo'] for c in achar('smash the like button and subscribe', 'en')], ['like'])

    def test_a_lista_de_pedidos_com_ou_sem_o_e(self):
        texto = 'Curte, comenta, compartilha com os amigos. Lembra de se inscrever'
        cena, = achar(texto)
        self.assertAlmostEqual(cena['gostei'], em(texto, 'Curte'), delta=.35)
        self.assertAlmostEqual(cena['inscrever'], em(texto, 'inscrever'), delta=.35)
        for idioma, texto in (('pt', 'não esquece de curtir, comentar e compartilhar'), ('pt', 'curta e compartilhe'), ('pt', 'curte, se inscreve no canal'),
                              ('en', 'like, comment, share with your friends'), ('en', 'so like, subscribe')):
            with self.subTest(texto=texto):
                self.assertEqual([(c['tipo'], c['gostei'] is not None) for c in achar(texto, idioma)], [('like', True)])

    def test_comentar_e_compartilhar_entram_junto_de_outro_pedido(self):
        texto = 'Curte, comenta, compartilha com os amigos. Lembra de se inscrever'
        cena, = achar(texto)
        for parte, palavra in (('comentar', 'comenta'), ('compartilhar', 'compartilha')):
            self.assertAlmostEqual(cena[parte], em(texto, palavra), delta=.05, msg=parte)
        for idioma, texto, partes in (('pt', 'comenta aí, deixa o like', ['gostei', 'comentar']), ('pt', 'deixa um comentário e se inscreve', ['comentar', 'inscrever']),
                                      ('pt', 'se inscreve e manda pra um amigo', ['compartilhar', 'inscrever']), ('pt', 'deixa o like', ['gostei']),
                                      ('en', 'like, comment, share and subscribe', ['gostei', 'comentar', 'compartilhar', 'inscrever'])):
            with self.subTest(texto=texto):
                cena, = achar(texto, idioma)
                self.assertEqual([p for p in ('gostei', 'comentar', 'compartilhar', 'inscrever') if cena[p] is not None], partes)
        # Sozinhos, ou longe do pedido, são só conversa.
        for idioma, texto in (('pt', 'ele comenta que o jogo compartilha itens'), ('en', 'they share the same comment'), ('pt', 'comenta aí, ativa as notificações')):
            self.assertEqual(achar(texto, idioma), [], texto)
        longe = 'ela comenta isso a live inteira e a gente fica só olhando sem entender nada . deixa o like'
        cena, = achar(longe)
        self.assertEqual((cena['comentar'], round(cena['gostei'], 2)), (None, round(em(longe, 'like'), 2)))

    def test_like_que_nao_e_pedido(self):
        for idioma, texto in (('pt', 'quem curte jogos assim vai gostar'), ('pt', 'notificações do celular'), ('en', 'it hit me like a truck'),
                              ('pt', 'quem curte comenta sempre'), ('pt', 'a gente curte comentar os jogos'), ('en', 'I like comment sections'),
                              ('en', 'it was like a dream'), ('en', 'people like this video game'), ('en', 'I like this')):
            self.assertEqual(achar(texto, idioma), [], texto)


class LinksTests(TestCase):
    def test_uma_ficha_para_cada_link_e_o_lugar_dito(self):
        for idioma, texto, itens, lugar in (
                ('pt', 'os links da parte 1 e da parte 2 estão aqui na descrição', ['Parte 1', 'Parte 2'], 'descricao'),
                ('pt', 'na descrição tem o link do meu Discord, corre lá', ['Discord'], 'descricao'),
                ('pt', 'link na bio', ['Link'], 'bio'),
                ('en', 'the links to part 1 and part 2 are in the description', ['Part 1', 'Part 2'], 'descricao'),
                ('en', 'link in bio', ['Link'], 'bio')):
            with self.subTest(texto=texto):
                cena, = achar(texto, idioma)
                self.assertEqual((cena['tipo'], [i['texto'] for i in cena['itens']], cena['lugar']), ('links', itens, lugar))
                self.assertTrue(all(cena['inicio'] < i['em'] <= cena['falou'] for i in cena['itens']))


class NumeroTests(TestCase):
    def test_valores_e_medidas(self):
        for idioma, tipo, casos in (
                ('pt', 'medida', {'Uma espada de 2 metros e pouquinho': ['2 m e pouquinho'], 'ele tem um metro e oitenta': ['1,80 m'],
                                  'dois metros e meio': ['2,5 m'], '50 cm de largura': ['50 cm']}),
                ('pt', 'valor', {'paguei cinquenta reais nisso': ['R$ 50'], 'custa R$ 1.500 hoje': ['R$ 1.500'], 'R$ 49,90 por mês': ['R$ 49,90'],
                                 'cinco reais e cinquenta centavos': ['R$ 5,50'], '90% das pessoas erram': ['90%'], 'quase 2 mil fãs': ['quase 2 mil fãs'],
                                 '1,5 milhão de reais': ['R$ 1,5 milhão'], 'cento e vinte e cinco reais': ['R$ 125'],
                                 'de 100 reais por 50 reais': ['R$ 100', 'R$ 50'], '300 quilos': ['300 quilos']}),
                ('en', 'valor', {'I paid $1,500 for it': ['$1,500'], 'a hundred bucks': ['$100'], '2.5 million views': ['2.5M views'], 'a million dollars': ['$1M']}),
                ('en', 'medida', {'he is 6 feet tall': ['6 ft'], 'almost 2 meters': ['almost 2 m']})):
            for texto, esperado in casos.items():
                with self.subTest(texto=texto):
                    cena, = achar(texto, idioma)
                    self.assertEqual((cena['tipo'], escritos(cena, idioma)), (tipo, esperado))

    def test_numero_que_nao_e_valor(self):
        for texto in ('em 2024 eu comecei', 'dois mil e vinte e quatro foi bom', 'mil vezes melhor', 'tenho 30 anos e 3 filhos', 'o vídeo tem 10 minutos',
                      'é um jogo real'):
            self.assertEqual(achar(texto), [], texto)

    def test_contando_o_numero_nao_chega_antes_da_palavra(self):
        for texto in ('Uma espada de 2 metros', 'paguei cinquenta reais', 'são 2 mil reais', 'quase 15 mil fãs'):
            passo = achar(texto)[0]['passos'][0]
            for parte in (.5, .9, .99, .9999):
                self.assertNotEqual(cenas_fala.escrever(passo, passo['valor'] * parte), cenas_fala.escrever(passo), (texto, parte))


class VariasTests(TestCase):
    def test_uma_por_vez_na_ordem_e_dentro_do_video(self):
        texto = 'deixa o like e se inscreve no canal . O link do Discord tá na bio e a espada tem 2 metros de altura'
        duracao = fala(texto)[-1]['end'] + .2
        cenas = cenas_fala.achar(fala(texto), 'pt', duracao)
        self.assertEqual([c['tipo'] for c in cenas], ['like', 'links', 'medida'])
        for antes, depois in zip(cenas, cenas[1:], strict=False):
            self.assertLessEqual(antes['fim'], depois['inicio'] + 1e-6)
        self.assertLessEqual(cenas[-1]['fim'], duracao + 1e-6)

    def test_a_frase_e_a_que_foi_dita(self):
        self.assertEqual(achar('Isso é bom. Paguei cinquenta reais nisso.')[0]['frase'], 'Paguei cinquenta reais')

    def test_idioma_que_o_app_nao_conhece_e_fala_vazia(self):
        self.assertEqual((achar('deja tu like y suscríbete al canal', 'es'), achar('deixa o like', None), cenas_fala.achar([], 'pt', 5.)), ([], [], []))


class LegendaTests(TestCase):
    CENAS = [{'inicio': 2., 'fim': 5., 'legenda': .59}, {'inicio': 8., 'fim': 10., 'legenda': None}]

    def test_as_cenas_no_tempo_do_corte(self):
        # Um corte de 1 s a 9 s, com 3 s a 4 s tirados e o resto no dobro da velocidade depois.
        partes = [(1., 3., 1.), (4., 9., 2.)]
        self.assertEqual(cenas_fala.janelas(self.CENAS, partes), [(1., 2.5, .59), (4., 4.5, None)])
        self.assertEqual(cenas_fala.janelas(self.CENAS, [(5.5, 7., 1.)]), [])
        self.assertEqual([meio for *_, meio in cenas_fala.janelas(self.CENAS, [(0., 12., 1.)], com_lugar=False)], [None, None])
        self.assertEqual(cenas_fala.janelas(None, [(0., 12., 1.)]), [])

    def test_a_legenda_vai_para_o_lugar_da_cena_e_volta(self):
        trechos = cenas_fala.janelas(self.CENAS, [(0., 12., 1.)])
        lugar = cenas_fala.lugar_da_legenda(.9, trechos)
        self.assertEqual([lugar(t) for t in (0., 1.4, 1.6, 4.8, 4.95, 9.)], [.9, .9, .59, .59, .9, .9])
        self.assertEqual(cenas_fala.lugar_da_legenda(lambda t: t / 10, trechos)(7.), .7)
        # Nenhuma cena mexe na legenda: o lugar segue como veio.
        self.assertEqual(cenas_fala.lugar_da_legenda('embaixo', trechos[1:]), 'embaixo')
