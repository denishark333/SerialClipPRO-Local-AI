"""Modo Livre: os desenhos das cenas do assunto. Nenhum conta alguma coisa antes da palavra, e o rosto nunca é coberto."""
import copy
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

import numpy as np
from PIL import Image

from core import cenas, cenas_temas
from tests.test_cenas import ElaDeMentira, visto
from tests.test_cenas_frases import achar

LISO = (70, 80, 90)


def mudar(cena, **resto):
    nova = copy.deepcopy(cena)
    for campo, valor in resto.items():
        if campo in ('valor', 'rotulo'):
            nova['passos'][0][campo] = valor
        else:
            nova[campo] = valor
    return nova


class DesenhosTests(TestCase):
    def desenhar(self, cena, t, sai=0.):
        """A cena sozinha numa imagem lisa; o vídeo é listrado para a cor dele aparecer."""
        qual, imagem = cenas.forma(cena), Image.new('RGB', (1080, 1920), LISO)
        if qual == 'placa':
            cenas_temas.placa(imagem, cena, t, 1370, None, sai)
        elif qual == 'itens':
            cenas_temas.itens(imagem, cena, t, 1300, sai)
        elif qual in cenas_temas.DE_TELA:
            cena = {**cena, 'y': 1370, 'disco': {'x': 181, 'y': 330}}
            camera = Image.new('RGB', (1080, 1920), (190, 90, 60))
            imagem = getattr(cenas_temas, qual)(camera.copy(), camera, Image.new('L', (1080, 1920), 0), cena, t, sai)
        elif qual == 'grafico':
            cenas_temas.grafico(imagem, cena, t, 880, sai)
            cenas_temas.etiqueta_do_grafico(imagem, cena, t, sai)
        else:
            getattr(cenas_temas, qual)(imagem, cena, t, 720, sai)
            if qual == 'relogio':
                cenas_temas.etiqueta_do_tempo(imagem, cena, t, sai)
        return np.asarray(imagem).astype(int)

    def casos(self):
        """(cena, a mesma com outra informação, quando ela é dita)."""
        quem, = achar('Eu sou o Denis, do canal Cozinha Fácil.')
        yield quem, mudar(quem, nome='Maximiliano'), quem['nome_em']
        yield quem, mudar(quem, canal='Fácil Cozinha'), quem['canal_em']
        minutos, = achar('Em 5 minutos eu explico.')
        yield minutos, mudar(minutos, valor=40.), minutos['passos'][0]['de']
        yield minutos, mudar(minutos, rotulo='segundos'), minutos['passos'][0]['rotulo_em']
        dia, = achar('É dia 15 de janeiro.')
        yield dia, mudar(dia, valor=28.), dia['passos'][0]['de']
        yield dia, mudar(dia, rotulo='abril'), dia['passos'][0]['rotulo_em']
        item = achar('Primeiro, luz de frente. Segundo, celular em pé.')[-1]
        outros = copy.deepcopy(item['itens'])
        outros[-1]['texto'] = 'Tapete no chão'
        yield item, mudar(item, itens=outros), item['itens'][-1]['quando'][0]
        mito, = achar('Isso é mito.')
        yield mito, mudar(mito, texto='VERDADE', certo=True), mito['em']
        caiu, = achar('O preço caiu 30% hoje.')
        yield caiu, mudar(caiu, viradas=[(caiu['em'], True)]), caiu['em']
        duas, = achar('O preço caiu 30% e depois subiu 20%.')
        yield duas, mudar(duas, viradas=[duas['viradas'][0], (duas['viradas'][1][0], False)]), duas['viradas'][1][0]
        yield caiu, mudar(caiu, valor=80.), caiu['passos'][0]['de']
        for frase in ('Olha o antes e depois da reforma.', 'De um lado o PC, do outro o console.'):
            lados, = achar(frase)
            nomes = [dict(i) for i in lados['itens']]
            nomes[0]['texto'] = 'OUTRO'
            yield lados, mudar(lados, itens=nomes), lados['em']
            nomes = [dict(i) for i in lados['itens']]
            nomes[1]['texto'] = 'OUTRO'
            yield lados, mudar(lados, itens=nomes), lados['outro_em']

    def test_nada_e_contado_antes_da_palavra(self):
        """Um pouco antes da palavra, a tela é igual à de quem vai dizer outra coisa; logo depois, não é mais."""
        for cena, outra, em in self.casos():
            with self.subTest(forma=cenas.forma(cena), em=round(em, 2)):
                for t in np.linspace(cena['inicio'], em - .13, 4) if em - .13 > cena['inicio'] else ():
                    self.assertEqual(np.abs(self.desenhar(cena, t) - self.desenhar(outra, t)).max(), 0, round(t, 2))
                self.assertGreater(np.abs(self.desenhar(cena, cena['falou'] + .4) - self.desenhar(outra, cena['falou'] + .4)).max(), 60)

    def test_tudo_se_desenha_do_comeco_ao_fim_e_some(self):
        for cena, _, _ in self.casos():
            for t in np.linspace(cena['inicio'], cena['fim'], 14):
                self.desenhar(cena, t)
            fim = self.desenhar(cena, cena['fim'], sai=1.)
            self.assertEqual(np.abs(fim - fim[0, 0]).max(), 0, cenas.forma(cena))   # no fim não sobra nada

    def test_o_item_sem_texto_e_a_lista_de_cinco(self):
        fala = ' '.join(f'Passo número {n}, {texto}.' for n, texto in (('um', 'abrir'), ('dois', 'ligar o som'), ('três', 'testar'), ('quatro', 'gravar'), ('cinco', 'publicar')))
        lista = achar(fala)
        self.assertEqual([len(c['itens']) for c in lista], [1, 2, 3, 4, 5])
        self.assertEqual({cenas_temas.altura_do_bloco(c, 'itens') for c in lista}, {492})   # o bloco não muda de lugar
        # O item chega na palavra dele, ou com a cena que esperou outra sair.
        self.assertEqual([cenas_temas.momentos(c, 'itens')[0][0] for c in lista], [c['em'] - .05 for c in lista])
        esperou = mudar(lista[2], inicio=lista[2]['em'] + .5)
        self.assertGreater(cenas_temas.momentos(esperou, 'itens')[0][0], esperou['inicio'])
        ultima = mudar(lista[-1], itens=[{**i, 'texto': ''} for i in lista[-1]['itens']])
        for cena in (lista[-1], ultima):
            tela = self.desenhar(cena, cena['falou'] + .5)
            self.assertGreater(tela[1100:1500].std(), 10)
            # Só três ficam na tela.
            self.assertLess(np.abs(tela[:980] - LISO).max(), 60)

    def test_a_foto_de_perfil_entra_na_placa(self):
        cena, imagem = achar('Eu sou o Denis e hoje tem vídeo.')[0], Image.new('RGB', (1080, 1920), LISO)
        cenas_temas.placa(imagem, cena, cena['falou'] + .8, 1370, Image.new('RGBA', (320, 320), (0, 200, 0, 255)), 0.)
        self.assertTrue((np.asarray(imagem).reshape(-1, 3) == (0, 200, 0)).all(1).any())


class EscolherTests(TestCase):
    def jeito(self, texto, onde, x=540.):
        return cenas.escolher(achar(texto)[0], ElaDeMentira(x), onde, 10)

    def test_ninguem_cobre_o_rosto(self):
        for texto in ('Eu sou o Denis e hoje tem vídeo.', 'Primeiro, luz de frente. Segundo, celular em pé.'):
            self.assertEqual(self.jeito(texto, visto(300, 800))['jeito'], 'peito')
            self.assertEqual(self.jeito(texto, visto(200, 1400))['jeito'], 'palco')
        for texto in ('Isso é mito.', 'Olha o antes e depois da reforma.'):
            escolha = self.jeito(texto, visto(300, 800))
            self.assertEqual((escolha['jeito'], escolha['legenda']), ('tela', cenas.LEGENDA_DO_LIKE))
            self.assertGreater(escolha['y'], 830)
            self.assertLess(self.jeito(texto, visto(900, 1500))['y'], 900)   # com o rosto embaixo, o texto vai para cima dele
        for texto, qual in (('Em 5 minutos eu explico.', 'relogio'), ('É dia 15 de janeiro.', 'calendario'), ('O preço caiu 30% hoje.', 'grafico')):
            self.assertEqual(self.jeito(texto, visto(300, 800)), {'forma': qual, 'jeito': 'palco', 'legenda': cenas.PALCOS[qual]['legenda']})

    def test_o_sinal_do_carimbo_vai_para_o_lado_livre(self):
        self.assertLess(self.jeito('Isso é mito.', visto(300, 800, 640.))['disco']['x'], 540)
        self.assertGreater(self.jeito('Isso é mito.', visto(300, 800, 400.))['disco']['x'], 540)
        self.assertIsNone(self.jeito('Isso é mito.', visto(100, 1500))['disco'])   # o rosto toma a tela
        self.assertIsNone(self.jeito('Isso é mito.', None)['disco'])

    def test_um_objeto_sozinho_so_precisa_de_um_lado(self):
        self.assertEqual(self.jeito('Ganhei um troféu hoje.', visto(300, 900, 640.))['jeito'], 'em_volta')
        self.assertEqual(self.jeito('Um vídeo sobre jogo, música e viagem.', visto(300, 900, 640.))['jeito'], 'palco')

    def test_a_mesma_lista_fica_sempre_do_mesmo_jeito(self):
        def montar(*queixos):
            lista = achar('Primeiro, luz de frente. Segundo, celular em pé. E terceiro, frases curtas.')
            for cena, queixo in zip(lista, queixos, strict=True):
                cena.update(cenas.escolher(cena, ElaDeMentira(), visto(300, queixo), 10))
            cenas._continuar_listas(lista)
            return lista
        juntas = montar(800, 800, 800)
        self.assertEqual([c['jeito'] for c in juntas], ['peito'] * 3)
        self.assertEqual([(c.get('continua'), c.get('segue')) for c in juntas], [(None, True), (True, True), (True, None)])
        self.assertEqual(len({c['y'] for c in juntas}), 1)
        self.assertEqual([c['jeito'] for c in montar(800, 800, 1400)], ['palco'] * 3)


class EtiquetaTests(TestCase):
    """A etiqueta do relógio e a do gráfico ficam no peito; com o rosto perto da câmera, vão para cima em vez de cobrir a boca."""

    def lugar(self, texto, onde):
        cena, a, b = achar(texto)[-1], 0, 100
        medida = None if onde is None else {**{c: np.ones(b - a) * v for c, v in onde.items()}, 'trechos': [(a, b)]}
        cena.update(cenas.escolher(cena, ElaDeMentira(), medida, 10))
        return cenas.Desenho([cena], medida, None, 10, a, Image.new('RGB', (1080, 1920), LISO), None, 60.).cenas[0]

    def test_o_lugar_depende_do_rosto(self):
        for texto in ('Em 5 minutos eu explico.', 'O preço caiu 30% hoje.'):
            self.assertEqual(self.lugar(texto, {'topo': 300., 'queixo': 800., 'x': 540.})['etiqueta'], 'no_peito')
            self.assertEqual(self.lugar(texto, {'topo': 555., 'queixo': 1410., 'x': 540.})['etiqueta'], 'em_cima')
            self.assertEqual(self.lugar(texto, None)['etiqueta'], 'no_peito')
        self.assertNotIn('etiqueta', self.lugar('É dia 15 de janeiro.', {'topo': 300., 'queixo': 800., 'x': 540.}))

    def test_em_cima_nada_passa_na_frente_do_rosto(self):
        for texto, qual in (('Em 5 minutos eu explico.', cenas_temas.etiqueta_do_tempo), ('O preço caiu 30% hoje.', cenas_temas.etiqueta_do_grafico),
                            ('O preço subiu 1.000% e depois caiu 12,5%.', cenas_temas.etiqueta_do_grafico)):
            cena = {**achar(texto)[-1], 'etiqueta': 'em_cima'}
            for t in np.arange(cena['inicio'], cena['fim'], .1):
                imagem = Image.new('RGB', (1080, 1920), LISO)
                qual(imagem, cena, float(t), 0.)
                # A cabeça nunca começa acima de 670 no palco; até 500, com folga, ainda há a sombra da etiqueta.
                self.assertEqual(np.abs(np.asarray(imagem).astype(int)[500:] - LISO).max(), 0, texto)

    def test_um_video_montado_antes_ainda_pode_ser_trocado(self):
        cena, = achar('O preço caiu 30% hoje.')
        antiga = {c: v for c, v in cena.items() if c != 'viradas'}
        imagens = [Image.new('RGB', (1080, 1920), LISO) for _ in range(2)]
        for imagem, qual in zip(imagens, (cena, antiga), strict=True):
            cenas_temas.grafico(imagem, qual, cena['falou'], 880, 0.)
            cenas_temas.etiqueta_do_grafico(imagem, qual, cena['falou'], 0.)
        self.assertEqual(imagens[0].tobytes(), imagens[1].tobytes())


class MotorTests(TestCase):
    """O Desenho inteiro, com alguém na imagem: cada cena sai do lugar que ``escolher`` deu."""

    def quadros(self, texto, onde):
        cena, taxa = achar(texto)[-1], 10
        mascara = Image.new('L', (512, 288), 0)
        mascara.paste(255, (200, 60, 320, 288))
        dela = SimpleNamespace(mascara=lambda q: mascara, ocupa=lambda *a: 0.)
        a, b = int(cena['inicio'] * taxa), int(cena['fim'] * taxa)
        onde = {**{c: np.ones(b - a + 1) * v for c, v in onde.items()}, 'trechos': [(0, b - a + 1)]}
        cena.update(cenas.escolher(cena, dela, onde, a))
        camera = Image.new('RGB', (1080, 1920), LISO)
        with patch('core.rostos.detectar', return_value=[]):
            desenho = cenas.Desenho([cena], onde, dela, taxa, a, camera, Image.new('RGB', (904, 508), 'red'), 60.)
        return cena, [np.frombuffer(desenho.quadro(q, camera), np.uint8).reshape(1920, 1080, 3).astype(int) for q in (a, min(b - 1, round(cena['falou'] * taxa) + 3))]

    def test_cada_uma_aparece_na_fala_e_volta_ao_video(self):
        for texto in ('Eu sou o Denis e hoje tem vídeo.', 'Em 5 minutos eu explico.', 'É dia 15 de janeiro.', 'Primeiro, luz de frente. Segundo, celular em pé.', 'Isso é mito.',
                      'Olha o antes e depois da reforma.', 'O preço caiu 30% hoje.', 'Ganhei um troféu hoje.', 'Um vídeo sobre jogo, música e viagem.'):
            for onde in ({'topo': 300., 'queixo': 800., 'x': 560.}, {'topo': 150., 'queixo': 1400., 'x': 540.}):
                cena, (comeco, meio) = self.quadros(texto, onde)
                with self.subTest(texto=texto, jeito=cena['jeito']):
                    self.assertLess(np.abs(comeco - LISO).mean(), 3)
                    self.assertGreater(np.abs(meio - LISO).mean(), 1.5)
