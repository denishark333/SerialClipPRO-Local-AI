"""Legenda Palavra forte: a escolha da palavra, a divisão das frases e o arquivo que vai para o vídeo."""
import re
import tempfile
import unittest
from pathlib import Path

from pydantic import ValidationError

from api.review import Grupo
from core import efeitos, legenda_forte
from core.subtitles import agrupar_palavras, grupos_para_revisao

OPCOES = dict(estilo_legenda='forte', fonte_legenda='anton', cor_legenda='ciano', tamanho_legenda=100)
CIANO = '\\1c&HFFFF00&'


def fala(texto, inicio=0.0, passo=.3):
    """Uma palavra a cada ``passo`` segundos."""
    return [dict(start=round(inicio + i * passo, 3), end=round(inicio + i * passo + passo - .05, 3), word=p) for i, p in enumerate(texto.split())]


def forte(texto, escolhida=None):
    return next(peca for peca, _, papel in legenda_forte.pecas(texto.split(), escolhida) if papel == 'forte')


class EscolhaTests(unittest.TestCase):
    def test_a_mais_longa_fora_das_comuns_e_a_ultima_no_empate(self):
        for texto, esperada in (('eu vou ficar pagando', 'pagando'), ('pra você também', 'também'), ('então quando chefe', 'chefe'),
                                ('um corte outro ponto', 'ponto'), ('this would work', 'work'), ('I died because', 'died'), ('pero este juego', 'juego'),
                                ('É muita coisa.', 'coisa'), ('Это очень важно', 'важно')):
            with self.subTest(texto=texto):
                self.assertEqual(forte(texto), esperada)

    def test_nome_de_duas_palavras_e_uma_so_e_um_titulo_inteiro_nao(self):
        self.assertEqual(forte('que eu usava o Pirate Bay,'), 'Pirate Bay')
        self.assertEqual(forte('que eu usava o Pirate Bay,', 5), 'Pirate Bay')
        self.assertEqual(legenda_forte.unidades('Marcos, Pedro saiu'.split()), [[0], [1], [2]])
        self.assertEqual(legenda_forte.unidades('Chefe Final Mais Rápido Jogo Antigo Novo Bom'.split()),
                         [[0, 1], [2], [3], [4], [5], [6], [7]])

    def test_a_escolhida_na_revisao_vale_e_uma_que_nao_existe_mais_nao(self):
        self.assertEqual(forte('eu sou da época', 1), 'sou')
        self.assertEqual(forte('eu sou da época', 9), 'época')

    def test_marca_a_palavra_escolhida_mesmo_com_duas_no_mesmo_pedaco(self):
        palavras = [dict(start=0, end=1, word='vai no'), dict(start=1, end=2, word='mercado')]
        self.assertEqual([p.get('forte') for p in legenda_forte.marcar(dict(palavras=palavras, forte=2))], [None, True])
        self.assertEqual([p.get('forte') for p in legenda_forte.marcar(dict(palavras=palavras, forte=1))], [True, None])
        self.assertEqual(legenda_forte.marcar(dict(palavras=palavras)), palavras)

    def test_api_aceita_a_escolha_e_recusa_um_indice_impossivel(self):
        grupo = dict(start=0, end=1, text='eu sou')
        self.assertEqual(Grupo(**grupo, forte=1).forte, 1)
        self.assertNotIn('forte', Grupo(**grupo).model_dump(exclude_none=True))
        for ruim in (-1, 501, 'sou'):
            with self.subTest(forte=ruim), self.assertRaises(ValidationError):
                Grupo(**grupo, forte=ruim)


class DivisaoTests(unittest.TestCase):
    def frases(self, palavras):
        return [' '.join(p['word'] for p in g) for g in agrupar_palavras(palavras, 'forte')]

    def test_frases_curtas_com_a_palavra_forte_no_fim_e_o_nome_inteiro(self):
        frases = self.frases(fala('mano eu sou da época que eu usava o Pirate Bay pra ouvir música'))
        self.assertEqual(' '.join(frases), 'mano eu sou da época que eu usava o Pirate Bay pra ouvir música')
        self.assertIn('Pirate Bay', ' | '.join(frases))
        for frase in frases:
            self.assertLessEqual(len(frase.split()), 7, frase)
        self.assertTrue(any(frase.endswith(forte(frase)) for frase in frases))

    def test_pausa_e_fim_de_frase_separam(self):
        self.assertEqual(self.frases([*fala('não aceito.'), *fala('acabou', .6), *fala('voltei', 3)]), ['não aceito.', 'acabou', 'voltei'])
        self.assertEqual(self.frases([]), [])

    def test_reticencias_de_quem_hesita_nao_deixam_uma_palavrinha_sozinha(self):
        frases = self.frases(fala('aí todas as assinaturas de... de... streaming pra você ver'))
        self.assertNotIn('de...', frases)
        self.assertTrue(all(len(frase.split()) > 1 for frase in frases), frases)

    def test_a_base_da_revisao_guarda_as_frases_do_estilo(self):
        palavras = fala('eu vou ficar pagando assinatura de streaming de música todo mês')
        self.assertNotEqual([g['text'] for g in grupos_para_revisao(palavras, 'forte')], [g['text'] for g in grupos_para_revisao(palavras)])
        self.assertEqual([p for g in grupos_para_revisao(palavras, 'forte') for p in g['palavras']], palavras)


class ArquivoTests(unittest.TestCase):
    def gravar(self, grupos, opcoes=None, centro=.5, duracao=20.0, pausas=()):
        with tempfile.TemporaryDirectory() as pasta:
            filtro = legenda_forte.filtro(pasta, grupos, {**OPCOES, **(opcoes or {})}, centro, duracao, pausas)
            arquivo = Path(pasta) / 'legenda_forte.ass'
            linhas = arquivo.read_text(encoding='utf-8').splitlines() if arquivo.exists() else []
        eventos = []
        for linha in linhas:
            if linha.startswith('Dialogue: '):
                camada, de, ate, *_, texto = linha[10:].split(',', 9)
                segundos = [sum(float(v) * f for v, f in zip(t.split(':'), (3600, 60, 1), strict=True)) for t in (de, ate)]
                comandos, palavra = re.fullmatch(r'\{(.*)\}([^}]*)', texto).groups()
                eventos.append((int(camada), *segundos, comandos, palavra))
        return filtro, eventos

    def alturas(self, eventos, palavra):
        return [float(re.search(r'\\(?:pos|move)\([\d.]+,([\d.]+)', e[3]).group(1)) for e in eventos if e[4] == palavra]

    def test_cada_palavra_entra_com_a_fala_e_so_a_forte_tem_a_cor(self):
        filtro, eventos = self.gravar([fala('eu fico maluco', 1.0)])
        self.assertIn('legenda_forte.ass', filtro)
        for i, palavra in enumerate(('eu', 'fico', 'maluco')):
            with self.subTest(palavra=palavra):
                dela = [e for e in eventos if e[4] == palavra]
                self.assertAlmostEqual(min(e[1] for e in dela), 1 + i * .3, delta=.02)
                self.assertEqual(any(CIANO in e[3] for e in dela), palavra == 'maluco')
        # O bloco sobe devagar enquanto está na tela.
        alturas = self.alturas(eventos, 'maluco')
        self.assertLess(alturas[-1], alturas[0])

    def test_sem_buraco_nem_sobra_entre_os_eventos_de_uma_palavra(self):
        _, eventos = self.gravar([fala('eu fico maluco', 1.013)])
        for palavra, camada in (('eu', 2), ('maluco', 3)):
            dela = [e for e in eventos if e[4] == palavra and e[0] == camada]
            for antes, depois in zip(dela, dela[1:], strict=False):
                self.assertAlmostEqual(antes[2], depois[1], places=2)

    def test_o_brilho_so_com_a_chave_ligada_e_so_na_palavra_forte(self):
        grupos = [fala('eu fico maluco')]
        self.assertFalse([e for e in self.gravar(grupos)[1] if e[0] == 1])
        self.assertEqual({e[4] for e in self.gravar(grupos, dict(brilho_legenda=True))[1] if e[0] == 1}, {'maluco'})

    def test_a_frase_sai_antes_da_proxima_da_repeticao_e_do_fim_do_corte(self):
        grupos = [fala('eu fico maluco'), fala('muita coisa', 1.0)]
        _, eventos = self.gravar(grupos, duracao=1.8)
        self.assertLessEqual(max(e[2] for e in eventos if e[4] == 'maluco'), 1.0)
        self.assertLessEqual(max(e[2] for e in eventos), 1.8)
        fim = grupos[0][-1]['end']
        self.assertAlmostEqual(max(e[2] for e in self.gravar(grupos[:1], pausas=[(fim, fim + 2)])[1]), fim, places=1)
        self.assertAlmostEqual(max(e[2] for e in self.gravar(grupos[:1])[1]), fim + .55, places=1)

    def test_lugares_da_legenda(self):
        def meio(centro, **opcoes):
            return self.alturas(self.gravar([fala('eu fico maluco')], opcoes, centro)[1], 'maluco')[-1]
        embaixo, no_topo, no_centro, manual = meio(False), meio('topo'), meio(True), meio(.25)
        self.assertGreater(embaixo, 1600)
        self.assertLess(no_topo, 400)
        self.assertAlmostEqual(no_centro - manual, 1920 * .25, delta=.1)
        # Por plano (Podcast), a frase fica onde pede o plano em que ela começa.
        self.assertAlmostEqual(meio(lambda instante: 'topo' if instante < 1 else False), no_topo, delta=.1)
        # Menor, a letra encolhe e o bloco continua encostado embaixo.
        self.assertGreater(meio(False, tamanho_legenda=60), embaixo)

    def test_texto_nao_vira_comando_e_frase_vazia_nao_cria_arquivo(self):
        _, eventos = self.gravar([[dict(start=0, end=1, word='{\\b1}oi')]])
        self.assertEqual({e[4] for e in eventos}, {'(/b1)oi'})
        self.assertEqual(self.gravar([[], []]), ('', []))

    def test_a_escolha_sobrevive_aos_cortes_de_tempo(self):
        grupo = dict(palavras=fala('eu sou da época', 2.0), forte=1)
        partes = efeitos.pedacos([dict(tipo='remover', inicio=0.0, fim=1.0)], 0.0, 10.0)
        palavras = efeitos.remapear_palavras([dict(palavras=legenda_forte.marcar(grupo))], partes)
        _, eventos = self.gravar(palavras)
        self.assertEqual({e[4] for e in eventos if CIANO in e[3]}, {'sou'})
        self.assertAlmostEqual(min(e[1] for e in eventos), 1.0, delta=.02)


if __name__ == '__main__':
    unittest.main()
