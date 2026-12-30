"""As redes da pessoa e a cena de "me segue": só a que foi dita, ou todas quando nenhuma foi."""
from pathlib import Path
import tempfile
from unittest import TestCase
from unittest.mock import patch

import numpy as np
from PIL import Image

from core import branding, cenas, cenas_fala, cenas_redes, redes, registro

MARCA = {'nome_perfil': 'Serial Healer', 'canal_perfil': 'serialhealer_', 'redes': {'kick': 'SerialHealer', 'twitch': '', 'youtube': '@serialhealer', 'instagram': '', 'tiktok': ''}}
DELE = redes.da_pessoa(MARCA)


def palavras(texto, passo=.3):
    saida, t = [], 1.
    for palavra in texto.split():
        saida.append({'word': ' ' + palavra, 'start': round(t, 2), 'end': round(t + passo - .04, 2)})
        t += passo + (.3 if palavra[-1] in '.!?' else .1 if palavra[-1] == ',' else 0)
    return saida


def achar(texto, idioma='pt', dele=DELE, duracao=60.):
    return cenas_fala.achar(palavras(texto), idioma, duracao, dele)


def ditas(cena):
    return 'todas' if cena['todas'] else [item['rede'] for item in cena['itens']]


class PedidosTests(TestCase):
    def test_a_rede_dita_ou_todas(self):
        for idioma, frases in {
            'pt': {'Me segue na Twitch.': ['twitch'], 'Me segue no Insta e no TikTok.': ['instagram', 'tiktok'], 'Me sigam na Twitch e no YouTube.': ['twitch', 'youtube'],
                   'Me segue lá no Instagram, no TikTok e na Twitch também.': ['instagram', 'tiktok', 'twitch'], 'Me segue no Insta, TikTok, YouTube e Kick.': ['instagram', 'tiktok', 'youtube', 'kick'],
                   'Lá na Twitch, me segue também.': ['twitch'], 'Me acha no Instagram.': ['instagram'], 'Passa lá na minha Twitch.': ['twitch'], 'Me segue na tuite.': ['twitch'],
                   'Se você ainda não me segue no Tik Tok, me segue lá.': ['tiktok'], 'Me segue na Kick, que hoje tem live na Twitch.': ['kick'],
                   'Me segue na Twitch, serialhealer, e no YouTube, arroba serialhealer.': ['twitch', 'youtube'],
                   'Me segue nas redes sociais.': 'todas', 'Me segue aí.': 'todas', 'Segue meus canais.': 'todas', 'Segue a gente nas redes.': 'todas', 'Me segue em todas as redes.': 'todas',
                   'Confere minhas outras redes.': 'todas'},
            'en': {'Follow me on Twitch.': ['twitch'], 'Follow me on Instagram and TikTok.': ['instagram', 'tiktok'], 'Find me on YouTube.': ['youtube'], 'Follow me on all my socials.': 'todas',
                   'Follow us.': 'todas', 'Check out my other channels.': 'todas'}}.items():
            for frase, certo in frases.items():
                self.assertEqual([(c['tipo'], ditas(c)) for c in achar(frase, idioma)], [('redes', certo)], frase)

    def test_falar_de_uma_rede_nao_e_pedir(self):
        for idioma, frases in {
            'pt': ('Segue o João na Twitch.', 'Hoje a Twitch mudou a regra.', 'Quem me segue no Instagram sabe.', 'Ele me segue na Twitch.', 'Cola lá na casa do João.', 'Eu faço live na Twitch.',
                   'O YouTube derrubou o vídeo.', 'Me acha bonito.', 'A galera que me segue é demais.', 'O cara não vai parar de me seguir.', 'Esse bicho não para de me seguir.', 'Segue o vídeo aí.', 'Vem na minha.'),
            'en': ('Follow John on Twitch.', 'People who follow me on Twitch know.', 'Twitch changed the rules.', 'I found a clip on YouTube.')}.items():
            for frase in frases:
                self.assertEqual(achar(frase, idioma), [], frase)

    def test_a_que_a_pessoa_nao_tem_ou_e_de_outro_fica_com_o_cartao_de_seguir(self):
        for frase in ('Me segue no Facebook.', 'Me segue no Discord.', 'Me segue na Twitch do João.'):
            self.assertEqual([(c['tipo'], c.get('seguir')) for c in achar(frase)], [('like', True)], frase)
        self.assertEqual([c['tipo'] for c in achar('Me segue na Twitch.', dele=None)], ['like'])   # sem nenhuma rede ligada

    def test_siga_o_meu_canal_vira_cena_com_ou_sem_redes(self):
        for idioma, frases in {'pt': ('Siga o canal.', 'Siga o meu canal.', 'Segue meu canal.', 'Sigam o nosso canal.', 'Segue a minha página.', 'Acompanhe o meu perfil.', 'Já segue o canal aí.',
                                      'Peço que siga o meu canal.'),
                               'en': ('Follow the channel.', 'Follow my channel.', 'Please follow our page.')}.items():
            for frase in frases:
                self.assertEqual([(c['tipo'], ditas(c)) for c in achar(frase, idioma)], [('redes', 'todas')], frase)
                self.assertEqual([(c['tipo'], c['seguir']) for c in achar(frase, idioma, dele=None)], [('like', True)], frase)
        for idioma, frases in {'pt': ('Quem segue o canal já sabe.', 'Quem já segue o meu canal sabe.', 'Ele segue o meu canal desde ontem.', 'A galera que segue o meu canal é demais.', 'Siga o meu conselho.'),
                               'en': ('People who follow my channel know.', 'Follow my advice.', 'Follow my lead.')}.items():
            for frase in frases:
                self.assertEqual([achar(frase, idioma), achar(frase, idioma, dele=None)], [[], []], frase)

    def test_cada_rede_so_aparece_na_palavra_dela(self):
        cena, = achar('Me segue no Insta e no TikTok.')
        tempos = {p['word'].strip(' .'): p['start'] for p in palavras('Me segue no Insta e no TikTok.')}
        self.assertEqual([item['em'] for item in cena['itens']], [tempos['Insta'], tempos['TikTok']])
        self.assertEqual(cenas_fala.informa(cena), tempos['Insta'])
        todas, = achar('Me segue nas redes.')
        self.assertEqual(todas['em'], palavras('Me segue nas redes.')[1]['start'])   # nenhuma foi dita: elas vêm já no "segue"
        for modelo in cenas_redes.BLOCOS:
            da_pessoa, quando = cenas_redes.tempos(todas, modelo)
            self.assertGreaterEqual(min([*quando, da_pessoa or 99]), todas['em'])
            self.assertLess(max(quando), todas['fim'] - 1.)   # dá tempo de ler a última

    def test_junto_do_like_e_da_inscricao(self):
        like, seguir = achar('Deixa o like, se inscreve no canal e me segue lá na Twitch.')
        self.assertEqual((like['tipo'], like['seguir'], seguir['tipo'], ditas(seguir)), ('like', False, 'redes', ['twitch']))
        # Colados demais para duas cenas: o cartão do like mostra os dois.
        self.assertEqual([(c['tipo'], c['seguir']) for c in achar('Deixa o like e me segue.')], [('like', True)])

    def test_logo_depois_so_aparece_a_rede_que_ainda_nao_apareceu(self):
        meio = ' Hoje eu vou mostrar uma coisa bem legal para vocês. '
        for segunda, certo in (('Me segue também no Instagram e no TikTok.', [['twitch'], ['instagram', 'tiktok']]), ('Me segue na Twitch.', [['twitch']]), ('Me segue nas redes.', [['twitch'], 'todas'])):
            self.assertEqual([ditas(c) for c in achar('Me segue lá na Twitch.' + meio + segunda) if c['tipo'] == 'redes'], certo, segunda)
        self.assertEqual([ditas(c) for c in achar('Me segue nas redes.' + meio + 'Me segue lá na Twitch.')], ['todas'])
        self.assertEqual([ditas(c) for c in achar('Me segue nas redes.' + meio * 4 + 'Me segue lá na Twitch.')], ['todas', ['twitch']])

    def test_com_outra_cena_logo_atras_da_tempo_de_ler(self):
        # A lista espera, e mostra junto o que já foi dito.
        cenas_dela = achar('Primeiro, luz de frente. Segundo, celular em pé. Me segue nas redes e o terceiro passo, uma boa ideia na cabeça.')
        n = [c['tipo'] for c in cenas_dela].index('redes')
        das_redes, terceiro = cenas_dela[n:n + 2]
        self.assertEqual((terceiro['tipo'], len(terceiro['itens'])), ('lista', 3))
        self.assertGreaterEqual(das_redes['fim'] - das_redes['falou'], 1.2)
        self.assertEqual(das_redes['fim'], terceiro['inicio'])
        self.assertLess(terceiro['em'], terceiro['inicio'])
        self.assertLess(terceiro['inicio'], terceiro['falou'])
        # As outras contam na palavra delas: as redes saem só em cima da hora.
        das_redes, tempo = achar('Me segue nas redes que o vídeo dura uns cinco minutos.')
        self.assertEqual((das_redes['tipo'], tempo['tipo'], das_redes['fim']), ('redes', 'tempo', tempo['inicio']))
        self.assertAlmostEqual(cenas_fala.informa(tempo) - tempo['inicio'], cenas_fala.CHEGA, delta=.01)

    def test_so_as_ligadas_com_o_nome_de_cada_uma(self):
        self.assertEqual(DELE['itens'], [('twitch', 'serialhealer_'), ('youtube', '@serialhealer'), ('kick', 'SerialHealer'), ('instagram', 'serialhealer_'), ('tiktok', 'serialhealer_')])
        self.assertEqual(DELE['apelido'], 'Serial Healer')   # o mesmo nome do canal, escrito como se fala
        self.assertEqual(redes.da_pessoa({**MARCA, 'nome_perfil': 'Denis'})['apelido'], 'serialhealer_')
        self.assertIsNone(redes.da_pessoa({**MARCA, 'redes': {}}))
        self.assertIsNone(redes.da_pessoa({'nome_perfil': '', 'canal_perfil': '', 'redes': {'kick': ''}}))
        self.assertEqual(redes.da_pessoa({'nome_perfil': '', 'canal_perfil': '', 'redes': {'kick': 'eu'}}), {'apelido': 'eu', 'itens': [('kick', 'eu')]})

    def test_a_marca_do_canal_guarda_as_redes(self):
        with tempfile.TemporaryDirectory() as pasta, patch.object(branding, 'BRAND_DIR', Path(pasta) / 'marca'), patch.object(registro, 'aviso'):
            self.assertEqual(branding.carregar()['redes'], {})
            salva = branding.salvar(branding.MarcaConfig(canal_perfil='Meu Canal', redes={'twitch': '  meu   canal ', 'kick': ''}))
            self.assertEqual(salva['redes'], {'twitch': 'meu canal', 'kick': ''})
            self.assertEqual(redes.da_pessoa()['itens'], [('twitch', 'meu canal'), ('kick', 'Meu Canal')])
            for errada in ({'orkut': 'eu'}, {'twitch': 'a' * 41}):
                with self.assertRaises(ValueError):
                    branding.MarcaConfig(redes=errada)

    def test_corrigir_o_que_esta_escrito(self):
        todas, uma = achar('Me segue nas redes.')[0], achar('Me segue na Twitch.')[0]
        self.assertEqual([c['id'] for c in cenas_fala.campos(todas)], ['apelido', 'twitch', 'youtube', 'kick', 'instagram', 'tiktok'])
        self.assertEqual([c['id'] for c in cenas_fala.campos(uma)], ['twitch'])
        nova = cenas_fala.corrigir(todas, {'apelido': 'SerialHealer', 'kick': 'outro'})
        self.assertEqual((nova['apelido'], nova['itens'][2]['texto'], todas['itens'][2]['texto']), ('SerialHealer', 'outro', 'SerialHealer'))
        with self.assertRaises(ValueError):
            cenas_fala.corrigir(uma, {'twitch': ' '})


class DesenhoTests(TestCase):
    def desenhar(self, cena, modelo, t, rosto=None):
        imagem = Image.new('RGB', (1080, 1920))
        getattr(cenas_redes, modelo)(imagem, cena, t, 960., rosto, 0.)
        return np.asarray(imagem).max(2)

    def test_cada_modelo_cabe_na_tela_e_nao_conta_nada_antes(self):
        muitas = {**MARCA, 'redes': dict.fromkeys(redes.NOMES, 'um_nome_bem_comprido_de_quarenta_letras')}
        for quantas in range(1, 7):
            dele = redes.da_pessoa({**muitas, 'redes': dict(list(muitas['redes'].items())[:quantas])})
            for frase in ('Me segue nas redes.', 'Me segue na Twitch.'):
                cena, = achar(frase, dele=dele)
                for modelo in cenas_redes.BLOCOS:
                    self.assertEqual(self.desenhar(cena, modelo, cena['em'] - .1).max(), 0, modelo)
                    pronta = self.desenhar(cena, modelo, cena['fim'] - .6)
                    linhas, colunas = np.nonzero(pronta.max(1) > 40)[0], np.nonzero(pronta.max(0) > 40)[0]
                    altura = cenas_redes.altura_do_bloco(cena, modelo)
                    self.assertTrue(linhas.min() >= 960 - altura / 2 - 12 and linhas.max() <= 960 + altura / 2 + 12, (modelo, quantas))
                    self.assertTrue(colunas.min() >= 10 and colunas.max() <= 1069, (modelo, quantas))

    def test_a_faixa_da_pessoa_mostra_a_foto(self):
        cena, = achar('Me segue nas redes.')
        verde = Image.new('RGBA', (320, 320), (0, 200, 0, 255))
        sem, com = (self.desenhar(cena, 'faixas', cena['fim'] - .6, rosto) for rosto in (None, verde))
        self.assertGreater(np.count_nonzero(sem != com), 4000)

    def test_ha_um_logo_para_cada_rede(self):
        self.assertEqual(set(cenas_redes.CORES) - {None}, set(redes.NOMES))
        for nome in (*redes.NOMES, *cenas_redes._NO_CLARO.values()):
            self.assertTrue((cenas_redes.BASE_DIR / 'assets' / 'cenas' / 'redes' / f'{nome}.png').is_file(), nome)

    def test_o_app_reveza_os_modelos(self):
        vistos = set()
        for n in range(12):
            cena, = achar('Me segue nas redes.')
            cena['inicio'] += n / 100
            cenas.variar([cena])
            vistos.add(cena['forma'])
        self.assertEqual(vistos, set(cenas.REVEZA_REDES))
        for n in range(12):   # no fim do vídeo não dá tempo de ler uma por uma
            cena, = achar('Me segue nas redes.', duracao=3.2)
            cena['inicio'] += n / 100
            cenas.variar([cena])
            self.assertNotEqual(cena['forma'], 'pilha')
        uma, = achar('Me segue na Twitch.')
        cenas.variar([uma])
        self.assertEqual((cenas.formas(uma), cenas.forma(uma)), (['faixas', 'foto'], 'faixas'))
