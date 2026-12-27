"""Editor: Texto animado (core/texto_animado.py), a frase com movimento num arquivo próprio, embaixo da legenda."""
import re
import tempfile
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from core import efeitos, subtitles, texto_animado

BASE = {'tipo': 'animado', 'inicio': 12, 'fim': 15, 'texto': 'Não acredito nisso', 'movimento': 'quique'}
#: Os movimentos só na frente da pessoa, palavra por palavra.
FRENTE = [m for m in texto_animado.MOVIMENTOS if m not in texto_animado.ATRAS]


def conferido(**mudancas):
    return efeitos.validar([{**BASE, **mudancas}], 10, 20)[0]


def segundos(texto):
    h, m, s = texto.split(':')
    return int(h) * 3600 + int(m) * 60 + float(s)


def eventos(camada='frente', **mudancas):
    """[(início, fim, comandos, peça)] do efeito, de 2 a 5 s do corte, na ``camada`` (na frente ou por trás da pessoa)."""
    efeito = conferido(**mudancas)
    saida = []
    for linha in texto_animado.eventos(efeito, 2.0, 2.0 + efeito['fim'] - efeito['inicio'])[camada]:
        _, de, ate, resto = linha.rstrip('\n').split(',', 3)
        comandos, palavra = re.search(r'\{(.*)\}(.*)$', resto).groups()
        saida.append((segundos(de), segundos(ate), comandos, palavra))
    return saida


class ConferirTests(TestCase):
    def test_campos_conferidos_com_os_padroes(self):
        self.assertEqual(conferido(), {'tipo': 'animado', 'inicio': 12.0, 'fim': 15.0, 'texto': 'Não acredito nisso', 'movimento': 'quique',
                                       'fonte': 'bangers', 'tamanho': 'medio', 'cor': 'dourado', 'y': 57.0})

    def test_recusa_o_que_nao_existe(self):
        for errado in ({'texto': '  '}, {'texto': None}, {'texto': 'a' * 61}, {'movimento': 'voando'}, {'movimento': None}, {'fonte': 'arial'},
                       {'cor': 'marrom'}, {'tamanho': 'enorme'}, {'y': 101}, {'y': 'meio'}):
            with self.assertRaises(ValueError, msg=errado):
                conferido(**errado)

    def test_por_tras_da_pessoa_o_lugar_so_vem_quando_foi_escolhido(self):
        for movimento in texto_animado.ATRAS:
            self.assertFalse({'x', 'y'} & set(conferido(movimento=movimento)), movimento)
            self.assertEqual([conferido(movimento=movimento, x=30, y=20)[eixo] for eixo in 'xy'], [30.0, 20.0])
            with self.assertRaises(ValueError):
                conferido(movimento=movimento, x=-1)
        self.assertNotIn('x', conferido(x=30))   # na frente, só a altura conta

    def test_so_o_espia_tem_o_segundo_texto(self):
        self.assertEqual(conferido(movimento='espia', texto_frente=' de novo  não! ')['texto_frente'], 'de novo não!')
        self.assertNotIn('texto_frente', conferido(movimento='espia', texto_frente=' '))
        self.assertNotIn('texto_frente', conferido(movimento='volta', texto_frente='de novo'))
        with self.assertRaises(ValueError):
            conferido(movimento='espia', texto_frente='a' * 61)

    def test_nao_deixa_passar_comando_do_ass(self):
        self.assertNotRegex(conferido(texto='Oi {\\b1} tudo')['texto'], r'[{}\\]')

    def test_api_aceita_o_efeito_inteiro_e_recusa_movimento_desconhecido(self):
        from pydantic import ValidationError
        from api.review import Efeito
        for efeito in (conferido(), conferido(movimento='espia', texto_frente='de novo não!', x=40, y=20)):
            self.assertEqual(Efeito(**efeito).model_dump(exclude_none=True), efeito)
        with self.assertRaises(ValidationError):
            Efeito(**{**conferido(), 'movimento': 'voando'})


class EventosTests(TestCase):
    def test_cada_palavra_segue_sem_buraco_do_primeiro_ao_ultimo_evento(self):
        for movimento in FRENTE:
            por_palavra = {}
            for de, ate, _, palavra in eventos(movimento=movimento):
                self.assertLess(de, ate)
                por_palavra.setdefault(palavra, []).append((de, ate))
            self.assertEqual(set(por_palavra), {'NÃO', 'ACREDITO', 'NISSO'}, movimento)
            for palavra, trechos in por_palavra.items():
                for (_, ate), (de, _) in zip(trechos, trechos[1:], strict=False):
                    self.assertEqual(ate, de, (movimento, palavra))
                self.assertGreaterEqual(trechos[0][0], 2.0)
                self.assertLessEqual(trechos[-1][1], 5.0)

    def test_as_palavras_entram_uma_depois_da_outra(self):
        for movimento in FRENTE:
            entradas = {}
            for de, _, _, palavra in eventos(movimento=movimento):
                entradas.setdefault(palavra, de)
            self.assertLess(entradas['NÃO'], entradas['ACREDITO'])
            self.assertLess(entradas['ACREDITO'], entradas['NISSO'])

    def test_parado_vira_um_evento_so(self):
        # Dois segundos de frase parada não viram 120 eventos iguais por palavra.
        self.assertGreater(max(ate - de for de, ate, _, _ in eventos()), 1.0)

    def test_a_cor_vai_na_palavra_mais_longa_e_as_outras_ficam_brancas(self):
        cores = {palavra: re.search(r'\\1c(&H\w+&)', comandos).group(1) for _, _, comandos, palavra in eventos(cor='ciano')}
        self.assertEqual(cores, {'NÃO': '&HFFFFFF&', 'ACREDITO': '&HFFFF00&', 'NISSO': '&HFFFFFF&'})

    def test_na_montada_as_linhas_de_cor_alternam_e_a_ultima_e_colorida(self):
        cores = {palavra: '&HFFFFFF&' not in comandos for _, _, comandos, palavra in eventos(movimento='montada')}
        self.assertEqual(cores, {'NÃO': True, 'ACREDITO': False, 'NISSO': True})

    def test_bloco_no_menor_tamanho_possivel_ainda_mostra_a_frase(self):
        for movimento in FRENTE:
            self.assertEqual({palavra for *_, palavra in eventos(movimento=movimento, fim=12.3)}, {'NÃO', 'ACREDITO', 'NISSO'})
        letras = set('NÃOACREDITONISSO')
        for movimento, esperado in (('volta', letras), ('anel', letras | {'•'}), ('espia', {'NÃO', 'ACREDITO', 'NISSO'}),
                                    ('paredao', {'NÃO ACREDITO NISSO'}), ('leque', {'NÃO ACREDITO NISSO'})):
            pecas = {peca for camada in ('atras', 'frente') for *_, peca in eventos(camada, movimento=movimento, fim=12.3)}
            self.assertEqual(pecas, esperado, movimento)

    def test_em_que_lado_da_pessoa_cada_movimento_passa(self):
        # Quem dá a volta passa pelos dois lados; parede e cópias ficam sempre atrás; os três primeiros aprovados, só na frente.
        for movimento in texto_animado.MOVIMENTOS:
            lados = {camada for camada in ('atras', 'frente') if eventos(camada, movimento=movimento)}
            esperado = {'volta': {'atras', 'frente'}, 'anel': {'atras', 'frente'}}.get(movimento, {'atras'} if movimento in texto_animado.ATRAS else {'frente'})
            self.assertEqual(lados, esperado, movimento)

    def test_no_espia_o_segundo_texto_cai_na_frente_depois_do_primeiro_sair(self):
        atras = eventos('atras', movimento='espia', texto_frente='de novo')
        frente = eventos('frente', movimento='espia', texto_frente='de novo')
        self.assertEqual({peca for *_, peca in atras}, {'NÃO', 'ACREDITO', 'NISSO'})
        self.assertEqual({peca for *_, peca in frente}, set('DENOVO'))
        self.assertGreaterEqual(min(de for de, *_ in frente), max(ate for _, ate, *_ in atras) - 0.02)

    def test_nas_letras_soltas_o_contorno_de_todas_fica_embaixo_do_miolo(self):
        linhas = texto_animado.eventos(conferido(movimento='anel'), 0.0, 3.0)['frente']
        for linha in linhas:
            self.assertEqual(linha.startswith('Dialogue: 2,'), '\\bord0\\1c' in linha, linha)


class LugarTests(TestCase):
    """A frase parada cabe na tela, em qualquer fonte, tamanho e altura."""

    def test_nada_passa_da_tela(self):
        frases = ('OI', 'GANHEI!', 'EU NÃO ACREDITO QUE ELE FEZ ISSO SOZINHO CONTRA CINCO', 'Inconstitucionalissimamente falando', 'W' * 60)
        for fonte in ('bangers', 'audiowide'):
            letra, maiuscula, _, _ = texto_animado._medida(fonte)
            for frase in frases:
                palavras = frase.upper().split()
                larguras = [letra.getlength(p) / maiuscula for p in palavras]
                for movimento in FRENTE:
                    for tamanho in texto_animado.TAMANHOS:
                        for y in (0, 57, 100):
                            plano = texto_animado.montar(movimento, tamanho, y, larguras, [len(p) for p in palavras], 5.0)
                            estados = texto_animado.no_instante(plano, 5.0 - plano['saida'])
                            self.assertEqual(len(estados), len(palavras))
                            for e in estados:
                                meia = larguras[e['i']] * e['altura'] * e['escala'] / 2
                                caso = (fonte, frase, movimento, tamanho, y)
                                self.assertGreaterEqual(e['x'] - meia, 0, caso)
                                self.assertLessEqual(e['x'] + meia, 1080, caso)
                                self.assertGreaterEqual(e['y'] - e['altura'] * e['escala'] / 2, 0, caso)
                                self.assertLessEqual(e['y'] + e['altura'] * e['escala'] / 2, 1920, caso)


    def test_o_que_pousa_na_frente_e_o_que_espia_cabem_na_tela_com_a_cabeca_em_qualquer_lugar(self):
        for frase in ('OI', 'EU NÃO ACREDITO QUE ELE FEZ ISSO SOZINHO CONTRA CINCO'):
            for movimento, na_frente in (('volta', ''), ('espia', ''), ('espia', frase)):
                lista, letras, frente = texto_animado.pecas(movimento, frase, na_frente)
                letra, maiuscula, _, _ = texto_animado._medida('bangers')
                larguras = [letra.getlength(p) / maiuscula for p in lista]
                for x in (0, 50, 100):
                    for y in (0, 26, 100):
                        plano = texto_animado.montar(movimento, 'grande', y, larguras, letras, 5.0, x, frente)
                        quando = plano['volta'] if movimento == 'espia' and not na_frente else 5.0 - plano['saida']
                        estados = texto_animado.no_instante(plano, quando)
                        self.assertTrue(estados)
                        for e in estados:
                            caso = (frase, movimento, x, y, e)
                            self.assertGreaterEqual(e['x'], 0, caso)
                            self.assertLessEqual(e['x'], 1080, caso)
                            self.assertGreaterEqual(e['y'], 0, caso)
                            self.assertLessEqual(e['y'], 1920, caso)


class ArquivoTests(TestCase):
    def test_arquivo_proprio_so_quando_ha_texto_animado(self):
        with tempfile.TemporaryDirectory() as pasta:
            lista = efeitos.validar([{'tipo': 'seta', 'inicio': 11, 'fim': 13}], 10, 20)
            self.assertEqual(texto_animado.escrever(pasta, lista, efeitos.pedacos(lista, 10, 20)), {})
            self.assertEqual(list(Path(pasta).iterdir()), [])
            lista = efeitos.validar([BASE, {**BASE, 'inicio': 16, 'fim': 18, 'fonte': 'anton'}], 10, 20)
            caminho = Path(pasta) / 'animado_frente.ass'
            self.assertEqual(texto_animado.escrever(pasta, lista, efeitos.pedacos(lista, 10, 20)), {'frente': (caminho, {'bangers', 'anton'})})
            texto = caminho.read_text(encoding='utf-8')
            self.assertIn('PlayResX: 1080\nPlayResY: 1920\n', texto)
            self.assertIn('\\fnAnton', texto)
            lista = efeitos.validar([{**BASE, 'movimento': 'volta'}], 10, 20)
            self.assertEqual(set(texto_animado.escrever(pasta, lista, efeitos.pedacos(lista, 10, 20))), {'atras', 'frente'})

    def test_segue_o_tempo_do_corte_depois_da_velocidade(self):
        lista = efeitos.validar([{'tipo': 'velocidade', 'inicio': 10, 'fim': 12, 'fator': 2.0}, BASE], 10, 20)
        with tempfile.TemporaryDirectory() as pasta:
            caminho, _ = texto_animado.escrever(pasta, lista, efeitos.pedacos(lista, 10, 20))['frente']
            primeiro = next(linha for linha in caminho.read_text(encoding='utf-8').splitlines() if linha.startswith('Dialogue'))
        self.assertAlmostEqual(segundos(primeiro.split(',')[1]), 1.0, places=1)

    def test_nao_entra_no_arquivo_da_legenda_nem_tira_o_titulo_do_corte(self):
        lista = efeitos.validar([BASE], 10, 20)
        partes = efeitos.pedacos(lista, 10, 20)
        opcoes = dict(fonte_legenda='bangers', estilo_titulo='simples', cor_titulo='amarelo', tamanho_titulo=100, altura_titulo=22)
        self.assertEqual(efeitos.desenhos_ass(lista, partes, subtitles._tempo, opcoes, subtitles.linha_titulo, 'Schoolbell'), '')
        self.assertEqual(efeitos.trechos_do_titulo(lista, partes, 10.0), [(0.0, 10.0)])

    def test_filtro_leva_as_fontes_e_nao_muda_o_estilo(self):
        with patch.object(subtitles, 'pasta_fontes', return_value=Path("C:/Meu d'or/fontes")) as pasta:
            filtro = subtitles.filtro_desenhado('C:\\corte\\animado.ass', {'anton'})
        pasta.assert_called_once_with({'anton'})
        self.assertTrue(filtro.startswith(",subtitles=filename='C\\:/corte/animado.ass':fontsdir='C\\:/Meu d"))
        self.assertNotIn('force_style', filtro)

    def test_no_capcut_fica_na_lista_do_que_nao_vai(self):
        from core.linha_do_tempo import EFEITOS_LEVADOS
        self.assertNotIn('animado', EFEITOS_LEVADOS)
