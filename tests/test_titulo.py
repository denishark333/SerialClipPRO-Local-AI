import re
import subprocess
import tempfile
from pathlib import Path
from unittest import TestCase

import numpy as np

from core import titulo
from core.sobreposicoes import texto_temporario
from core.subtitles import FONTES, _tempo, escrever_ass, filtro_legenda, linha_titulo

OPCOES = dict(mostrar_titulo=True, altura_titulo=22, tamanho_titulo=100, cor_titulo='amarelo', fonte_legenda='bangers')


def arquivo(fonte):
    return titulo.arquivo_da_fonte(FONTES[fonte][1])


def quadro(ass, opcoes, fundo='color=c=0x2040a0:size=1080x1920:d=0.2'):
    """O quadro 1080 x 1920 queimado com o ASS, em RGB."""
    dados = subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', fundo, '-vf', 'null' + filtro_legenda(ass, opcoes),
                            '-frames:v', '1', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], capture_output=True, timeout=60).stdout
    return np.frombuffer(dados, np.uint8).reshape(1920, 1080, 3)


class EstilosTests(TestCase):
    def linhas(self, estilo, texto='Que jogada incrível', **extra):
        return linha_titulo(texto, 3, {**OPCOES, 'estilo_titulo': estilo, **extra}, extra.pop('destaque', None))

    def test_simples_continua_a_linha_de_antes(self):
        self.assertEqual(self.linhas('simples'), linha_titulo('Que jogada incrível', 3, OPCOES))
        self.assertEqual(self.linhas('simples').count('Dialogue'), 1)

    def test_estilos_com_forma_desenham_por_baixo_do_texto(self):
        for estilo in ('caixa', 'faixa', 'tarja'):
            with self.subTest(estilo=estilo):
                eventos = self.linhas(estilo).splitlines()
                formas = [e for e in eventos if '\\p1' in e]
                textos = [e for e in eventos if '\\p1' not in e]
                self.assertTrue(formas and textos)
                self.assertTrue(all(e.startswith('Dialogue: 1,') for e in formas))  # a forma fica embaixo
                self.assertTrue(all(e.startswith('Dialogue: 2,') for e in textos))
                self.assertTrue(re.sub(r'\{[^}]*\}', '', textos[-1]).endswith('incrível'))

    def test_cor_da_forma_e_contraste_do_texto(self):
        caixa_branca = self.linhas('caixa', cor_titulo='branco')
        self.assertIn('\\1c&HFFFFFF&\\p1', caixa_branca)
        self.assertIn('\\1c&H000000&}', caixa_branca)  # texto preto na caixa branca
        faixa_vermelha = self.linhas('faixa', cor_titulo='vermelho')
        self.assertIn('\\1c&H4D4DFF&\\p1', faixa_vermelha)
        self.assertIn('\\1c&HFFFFFF&}', faixa_vermelha)  # texto branco na faixa escura

    def test_tarja_destaca_a_palavra_escolhida_ou_a_mais_longa(self):
        automatica = self.linhas('tarja', 'O chefe caiu de novo')
        self.assertIn('{\\1c&H00FFFF&}chefe{\\1c&HFFFFFF&}', automatica)  # amarelo: a mais longa (a última no empate)
        escolhida = linha_titulo('O chefe caiu de novo', 3, {**OPCOES, 'estilo_titulo': 'tarja'}, 2)
        self.assertIn('{\\1c&H00FFFF&}caiu{\\1c&HFFFFFF&}', escolhida)
        fora = linha_titulo('O chefe caiu de novo', 3, {**OPCOES, 'estilo_titulo': 'tarja'}, 9)
        self.assertEqual(fora, automatica)
        branca = linha_titulo('O chefe caiu', 3, {**OPCOES, 'estilo_titulo': 'tarja', 'cor_titulo': 'branco'})
        self.assertIn('{\\1c&H00FFFF&}chefe', branca)  # destaque branco sumiria no texto branco: vira amarelo

    def test_maiusculas_com_acento(self):
        self.assertTrue(self.linhas('simples', 'É épico', maiusculas_titulo=True).endswith('É ÉPICO\n'))
        self.assertIn('INCRÍVEL', self.linhas('caixa', maiusculas_titulo=True))

    def test_adesivo_tem_contorno_branco_por_baixo_e_letra_na_cor(self):
        eventos = self.linhas('adesivo').splitlines()
        self.assertEqual(len(eventos), 2)
        self.assertIn('\\3c&HFFFFFF&', eventos[0])
        self.assertIn('\\1c&H00FFFF&', eventos[1])
        self.assertNotIn('\\bord0', eventos[1])
        # A letra preta (cor branca) vai sem o contorno escuro: com ele, as letras grudavam.
        self.assertIn('\\bord0\\shad0}', self.linhas('adesivo', cor_titulo='branco').splitlines()[1])

    def test_titulo_longo_quebra_e_nenhuma_linha_passa_da_tela(self):
        texto = 'Que jogada incrível na arena de hoje com todo mundo'
        maximo = 384 / titulo.ASPECTO * titulo.LARGURA_MAXIMA
        for fonte in ('orbitron', 'bangers'):
            with self.subTest(fonte=fonte):
                linhas = titulo.quebrar(texto, arquivo(fonte), 24, maximo)
                self.assertGreater(len(linhas), 1)
                self.assertEqual(' '.join(linhas), texto)
                self.assertTrue(all(titulo.largura_texto(linha, arquivo(fonte), 24) <= maximo for linha in linhas))

    def test_faixa_rasgada_sai_igual_para_o_mesmo_titulo(self):
        self.assertEqual(self.linhas('faixa'), self.linhas('faixa'))
        self.assertNotEqual(self.linhas('faixa'), self.linhas('faixa', 'Outro título'))


class RenderTests(TestCase):
    """Render de verdade: a forma tem a largura do texto que o libass desenha."""

    @classmethod
    def setUpClass(cls):
        cls.pasta = tempfile.TemporaryDirectory()

    @classmethod
    def tearDownClass(cls):
        cls.pasta.cleanup()

    def test_largura_medida_bate_com_a_desenhada_em_cada_fonte(self):
        for fonte in ('bangers', 'oswald', 'freckleface'):
            with self.subTest(fonte=fonte):
                ass = Path(self.pasta.name) / f'{fonte}.ass'
                texto = 'Que jogada'
                largura = titulo.largura_texto(texto, arquivo(fonte), 24) * titulo.ASPECTO
                nome = FONTES[fonte][0]
                escrever_ass(ass, [], titulo=(
                    f'Dialogue: 2,0:00:00.00,0:00:01.00,Default,,0,0,0,,{{\\an5\\pos(192,80)\\fn{nome}\\bord0\\shad0}}{texto}\n'
                    f'Dialogue: 2,0:00:00.00,0:00:01.00,Default,,0,0,0,,{{\\an5\\pos(192,160)\\bord0\\shad0\\p1}}'
                    f'm 0 0 l {largura:.2f} 0 {largura:.2f} 10 0 10{{\\p0}}\n'))
                imagem = quadro(ass, {'fonte_legenda': fonte}, 'color=black:size=1080x1920:d=0.2').max(axis=2)

                def extensao(y0, y1):
                    colunas = np.nonzero((imagem[y0:y1] > 128).any(axis=0))[0]
                    return colunas.max() - colunas.min()
                self.assertAlmostEqual(extensao(1000, 1200) / extensao(300, 800), 1, delta=.03)

    def test_legenda_menor_nao_muda_o_titulo(self):
        # A legenda abaixo de 100% aumenta a margem do estilo; o título não pode quebrar de novo por causa dela.
        ass = Path(self.pasta.name) / 'margem.ass'
        for estilo in titulo.ESTILOS_TITULO:
            opcoes = {**OPCOES, 'estilo_titulo': estilo}
            linhas = linha_titulo('Ele disse que está com proteção', 3, opcoes)
            temporario = texto_temporario({'texto': 'Ele disse que está com proteção'}, 0, 3, _tempo, opcoes, linha_titulo)
            for nome, texto in (('titulo', linhas), ('temporario', ''.join(temporario))):
                with self.subTest(estilo=estilo, texto=nome):
                    escrever_ass(ass, [], titulo=texto)
                    normal, menor = (quadro(ass, {**opcoes, 'tamanho_legenda': t}) for t in (100, 50))
                    self.assertTrue(np.array_equal(normal, menor))

    def test_caixa_envolve_o_texto_sem_sobrar_nem_faltar(self):
        ass = Path(self.pasta.name) / 'caixa.ass'
        opcoes = {**OPCOES, 'estilo_titulo': 'caixa', 'cor_titulo': 'branco'}
        escrever_ass(ass, [], titulo=linha_titulo('Que jogada', 3, opcoes))
        imagem = quadro(ass, opcoes).astype(int)
        branco = (imagem > 230).all(axis=2)
        escuro = (imagem < 60).all(axis=2)
        linhas, colunas = np.nonzero(branco)
        caixa = (colunas.min(), colunas.max(), linhas.min(), linhas.max())
        linhas_t, colunas_t = np.nonzero(escuro[caixa[2]:caixa[3], caixa[0]:caixa[1]])
        self.assertGreater(len(colunas_t), 500)  # o texto preto está dentro da caixa
        folga_esq = colunas_t.min()
        folga_dir = (caixa[1] - caixa[0]) - colunas_t.max()
        self.assertGreater(min(folga_esq, folga_dir), 20)  # sobra espaço dos dois lados
        self.assertLess(abs(folga_esq - folga_dir), 25)  # e o texto fica no meio
        self.assertLess(max(folga_esq, folga_dir), 120)  # a caixa não é maior que o texto à toa
        self.assertTrue(re.search(r'Dialogue: 1,.*\\p1', ass.read_text(encoding='utf-8')))
