"""O gabarito dos nomes: o canal da pessoa sai escrito certo, e o de outra pessoa nunca vira o dela."""
from pathlib import Path
import tempfile
from unittest import TestCase
from unittest.mock import patch

from core import branding, cenas_fala, nomes, registro

MARCA = {'nome_perfil': 'Denis', 'canal_perfil': 'Serial Healer'}


def palavras(texto, passo=.3):
    return [{'word': ' ' + palavra, 'start': round(1 + n * passo, 3), 'end': round(1.26 + n * passo, 3)} for n, palavra in enumerate(texto.split())]


def corrigir(texto, idioma='pt', marca=MARCA):
    return ''.join(p['word'] for p in nomes.corrigir(palavras(texto), idioma, marca)).strip()


class NomesTests(TestCase):
    def test_o_proprio_canal_sai_como_no_gabarito(self):
        for texto, certo, idioma in (
                ('Olá, eu sou o Dennis, eu falo do canal aqui no Serão River, em 5 minutos eu explico.', 'Olá, eu sou o Denis, eu falo do canal aqui no Serial Healer, em 5 minutos eu explico.', 'pt'),
                ('Bem-vindos ao canal Serão River!', 'Bem-vindos ao canal Serial Healer!', 'pt'), ('Bem-vindos ao Serial Hiler.', 'Bem-vindos ao Serial Healer.', 'pt'),
                ('Aqui no meu canal, o Serial Riler, tem mais.', 'Aqui no meu canal, o Serial Healer, tem mais.', 'pt'),
                ('Obrigado por assistir! Eu sou o Dennis, do canal Serial Riler.', 'Obrigado por assistir! Eu sou o Denis, do canal Serial Healer.', 'pt'),
                ('Eu sou o Serão River.', 'Eu sou o Serial Healer.', 'pt'), ('Fala, galera, Serão River aqui!', 'Fala, galera, Serial Healer aqui!', 'pt'),
                ('Salve, Serial Hiler na área.', 'Salve, Serial Healer na área.', 'pt'), ('Quem fala é o Serão River, beleza?', 'Quem fala é o Serial Healer, beleza?', 'pt'),
                ('Aqui é o Serial Hiler.', 'Aqui é o Serial Healer.', 'pt'), ('Se inscreve aqui no canal Será o Rile.', 'Se inscreve aqui no canal Serial Healer.', 'pt'),
                ('Hi, my name is Dennis, and this is the channel Serial Dealer.', 'Hi, my name is Denis, and this is the channel Serial Healer.', 'en'),
                ('Welcome to Serial Heeler!', 'Welcome to Serial Healer!', 'en')):
            self.assertEqual(corrigir(texto, idioma), certo)
            self.assertEqual(corrigir(texto, 'auto'), certo)

    def test_o_canal_de_outra_pessoa_fica_como_foi_dito(self):
        """Todos soam muito parecidos com o gabarito: só a frase diz que são de outro."""
        for texto, idioma in (
                ('Esse vídeo é do canal Serial Dealer, créditos a eles.', 'pt'), ('Créditos ao canal Serial Dealer.', 'pt'), ('Vi aqui no canal Serial Dealer uma coisa.', 'pt'),
                ('Eu sou fã do canal Serial Dealer.', 'pt'), ('Eu sou o Denis e hoje estou com o João, do canal Serial Dealer.', 'pt'), ('Meu canal favorito é o Serial Dealer.', 'pt'),
                ('Se inscreve no canal Serial Dealer, do meu amigo João.', 'pt'), ('Se inscreve no canal Serial Dealer.', 'pt'), ('Hoje o canal Serial Dealer postou um vídeo.', 'pt'),
                ('Eu sou fã do Serial Dealer.', 'pt'), ('Hoje estou com o Serial Dealer aqui.', 'pt'), ('Fala com o Serial Dealer aqui.', 'pt'),
                ('Quem falou isso foi o Serial Dealer.', 'pt'), ('O Serial Dealer falando disso é engraçado.', 'pt'), ('O canal do meu amigo é o Serial Dealer.', 'pt'), ('Esse trecho eu peguei no canal Serial Dealer, vai lá.', 'pt'), ('Agradeço ao canal Serial Dealer.', 'pt'),
                ('This video is from the channel Serial Dealer, all credits to them.', 'en'), ('I found this clip on the channel Serial Dealer.', 'en')):
            self.assertEqual(corrigir(texto, idioma), texto)
            self.assertEqual(corrigir(texto, None), texto)

    def test_palavras_parecidas_fora_de_uma_apresentacao(self):
        for texto, idioma in (('Comprei cereal de um dealer.', 'pt'), ('Meu amigo Dennis tem um canal.', 'pt'), ('Eu aqui e o Dennis ali.', 'pt'), ('Tem essa daqui, esse cálice aqui, olha.', 'pt'), ('Eu sou o sério demais.', 'pt'), ('Eu sou o Daniel.', 'pt'),
                              ('Não sou o Dennis.', 'pt'), ('Bem-vindos ao canal, hoje vamos falar de jogo.', 'pt'), ('Aqui no canal do YouTube tem de tudo.', 'pt'),
                              ('I bought cereal and a dealer sold me a car.', 'en')):
            self.assertEqual(corrigir(texto, idioma), texto)

    def test_so_o_jeito_de_escrever_vale_em_qualquer_frase(self):
        self.assertEqual(corrigir('Hoje o canal serialhealer postou um vídeo.'), 'Hoje o canal Serial Healer postou um vídeo.')

    def test_o_nome_e_o_canal_que_soam_igual(self):
        marca = {'nome_perfil': 'Serial Healer', 'canal_perfil': 'serialhealer_'}
        for texto, certo in (('Eu sou o Serão River.', 'Eu sou o Serial Healer.'), ('Fala, galera, Serão River aqui!', 'Fala, galera, Serial Healer aqui!'),
                             ('Eu sou o Serão River, do canal Serão River.', 'Eu sou o Serial Healer, do canal serialhealer_.'), ('Bem-vindos ao canal Serial Hiler!', 'Bem-vindos ao canal serialhealer_!')):
            self.assertEqual(corrigir(texto, 'pt', marca), certo)

    def test_os_tempos_e_a_pontuacao_ficam(self):
        antes = palavras('Bem-vindos ao canal SerialHiler, pessoal.')
        depois = nomes.corrigir(antes, 'pt', MARCA)
        self.assertEqual([p['word'] for p in depois], [' Bem-vindos', ' ao', ' canal', ' Serial', ' Healer,', ' pessoal.'])
        self.assertEqual((depois[3]['start'], depois[4]['end']), (antes[3]['start'], antes[3]['end']))
        self.assertEqual(depois[3]['end'], depois[4]['start'])
        self.assertEqual([p['word'] for p in antes][3], ' SerialHiler,')   # a transcrição guardada não muda

    def test_sem_gabarito_nada_muda(self):
        texto = 'Eu sou o Dennis, do canal Serão River.'
        self.assertEqual(corrigir(texto, 'pt', {'nome_perfil': '', 'canal_perfil': ''}), texto)
        self.assertEqual(corrigir(texto, 'pt', {'nome_perfil': 'Denis', 'canal_perfil': ''}), 'Eu sou o Denis, do canal Serão River.')
        self.assertEqual(nomes.corrigir([], 'pt', MARCA), [])

    def test_o_gabarito_fica_na_marca_do_canal(self):
        with tempfile.TemporaryDirectory() as pasta, patch.object(branding, 'BRAND_DIR', Path(pasta) / 'marca'), patch.object(registro, 'aviso'):
            salva = branding.salvar(branding.MarcaConfig(nome_perfil='  Denis ', canal_perfil='Serial   Healer'))
            self.assertEqual((salva['nome_perfil'], salva['canal_perfil']), ('Denis', 'Serial Healer'))
            self.assertEqual(corrigir('Bem-vindos ao canal Serão River!', marca=None), 'Bem-vindos ao canal Serial Healer!')
            with self.assertRaises(ValueError):
                branding.MarcaConfig(canal_perfil='a' * 61)

    def test_a_apresentacao_nao_pega_o_canal_de_outro(self):
        def cenas(texto):
            return [(c['nome'], c['canal']) for c in cenas_fala.achar(palavras(texto), 'pt', 60.) if c['tipo'] == 'apresentacao']
        self.assertEqual(cenas('Eu sou o Denis, do canal Cozinha Fácil.'), [('Denis', 'Cozinha Fácil')])
        self.assertEqual(cenas('Eu sou o Denis e hoje estou com o João, do canal Cozinha Fácil.'), [('Denis', None)])
        self.assertEqual(cenas('Bem-vindos ao canal Cozinha Fácil.'), [('Cozinha Fácil', None)])
        # Muita gente se apresenta com o nome do canal: ele aparece uma vez só.
        for texto in ('Eu sou o Cozinha Fácil.', 'Eu sou o Cozinha Fácil, do canal Cozinha Fácil.', 'Fala, galera, Cozinha Fácil aqui!', 'Salve, Cozinha Fácil na área.'):
            self.assertEqual(cenas(texto), [('Cozinha Fácil', None)], texto)
        marca = {'nome_perfil': 'Serial Healer', 'canal_perfil': 'serialhealer_'}
        for texto, certo in (('Eu sou o Dennis, eu falo do canal aqui no Serão River, em 5 minutos eu explico.', ('Dennis', 'serialhealer_')),
                             ('Eu sou o Serão River, do canal Serão River.', ('Serial Healer', 'serialhealer_')), ('Bem-vindos ao canal Serão River!', ('serialhealer_', None))):
            achadas = cenas_fala.achar(nomes.corrigir(palavras(texto), 'pt', marca), 'pt', 60.)
            self.assertEqual([(c['nome'], c['canal']) for c in achadas if c['tipo'] == 'apresentacao'], [certo], texto)
        for texto in ('Fala, galera, olha o Pedro aqui.', 'Oi, gente, tudo bem aqui?', 'Fala, Pedro, chega aqui.'):
            self.assertEqual(cenas(texto), [], texto)
        self.assertEqual(cenas('Olha aqui o vídeo do canal Cozinha Fácil, créditos a eles.'), [])
