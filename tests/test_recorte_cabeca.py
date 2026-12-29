"""A cabeça sem a cadeira (core/recorte_cabeca.py): o rosto no tempo, quem é cadeira e o que acontece quando não dá."""
import hashlib
from fractions import Fraction
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

import numpy as np

from core import pessoa, recorte_cabeca as rc

ROSA, PRETO, PAREDE, PELE = (230, 130, 140), (20, 20, 24), (90, 110, 160), (200, 150, 120)


def rosto(cx, cy=.4, h=.25):
    return {'cx': cx, 'y': cy - h / 2, 'w': h * .6, 'h': h, 'confianca': .9}


def sem_mudar(mascaras, brilho):
    return mascaras


class ModeloTests(TestCase):
    def test_o_modelo_e_o_original_tem_a_licenca_e_abre(self):
        self.assertEqual(hashlib.sha256(rc.MODELO.read_bytes()).hexdigest(), '552d8a984054e59b5d773d24b9b12022b22046ceb2bbc4c9aaeaceb36a9ddf24')
        licenca = (rc.MODELO.parent / 'LICENSE').read_text(encoding='utf-8')
        self.assertIn('Apache License', licenca)
        self.assertIn('PaddlePaddle Authors', licenca)
        self.assertEqual(rc.Modelo()(np.zeros((rc.LADO, rc.LADO, 3), np.uint8)).shape, (rc.LADO, rc.LADO))

    def test_sem_o_arquivo_o_diagnostico_do_pacote_acusa(self):
        with patch.object(rc, 'MODELO', Path('nao_existe.onnx')):
            self.assertFalse(pessoa.diagnostico()['modelo'])


class CaminhoTests(TestCase):
    """Onde está cada rosto em cada quadro visto."""

    def seguir(self, achados, quantos=31, trocas=()):
        quadros = np.zeros((quantos, 100, 200, 3), np.uint8)
        for k in trocas:
            quadros[k:] = 255 - quadros[k:]
        for k in range(quantos):
            quadros[k, 0, 0] = k   # o detector de mentira sabe qual quadro é pelo primeiro ponto
        vistos = []

        def detectar(imagem):
            vistos.append(int(imagem[0, 0, 0]))
            return achados(vistos[-1])
        return rc.seguir(quadros, detectar=detectar), vistos

    def test_anda_em_linha_reta_entre_um_quadro_olhado_e_o_outro(self):
        [caminho], vistos = self.seguir(lambda k: [rosto(.3 + k * .01)])
        self.assertEqual(vistos, list(range(0, 31, rc.CADA)))
        self.assertEqual((caminho.de, caminho.ate, caminho.pontos.shape), (0, 31, (31, 3)))
        for k in (8, 15, 21):
            self.assertAlmostEqual(caminho.pontos[k][0], (.3 + k * .01) * 200, delta=.2)
        self.assertAlmostEqual(caminho.pontos[15][2], 25, delta=.1)

    def test_dois_rostos_e_um_engano_do_detector(self):
        caminhos, _ = self.seguir(lambda k: [rosto(.2), rosto(.8, h=.3), *([rosto(.5)] if k == 12 else []), rosto(.45, h=.05)])
        self.assertEqual([round(c.pontos[0][0]) for c in caminhos], [160, 40])   # o maior primeiro; o de um quadro só e o minúsculo saem

    def test_na_troca_de_camera_o_rosto_de_antes_nao_continua(self):
        caminhos, _ = self.seguir(lambda k: [rosto(.2)] if k < 14 else [], trocas=(14,))
        self.assertEqual([(c.de, c.ate) for c in caminhos], [(0, 14)])

    def test_blocos_vizinhos_olham_os_mesmos_quadros_do_video(self):
        """Num vídeo de 60 quadros por segundo o app vê um sim e um não: os números andam de dois em dois."""
        olhados = []
        for primeiro in (100, 124):
            numeros, quadros = list(range(primeiro, primeiro + 80, 2)), np.zeros((40, 40, 40, 3), np.uint8)
            quadros[:, 0, 0, 0] = np.arange(40)
            vistos = []
            rc.seguir(quadros, numeros, lambda imagem, vistos=vistos, numeros=numeros: vistos.append(numeros[int(imagem[0, 0, 2])]) or [])
            olhados.append(set(vistos[1:]))
        comuns = range(130, 170)
        self.assertEqual({n for n in olhados[0] if n in comuns}, {n for n in olhados[1] if n in comuns})


class CadeiraTests(TestCase):
    """Uma cena desenhada: a pessoa de preto, uma cadeira rosa atrás e o braço aberto, para fora da janela de perto."""

    def setUp(self):
        self.quadro = np.full((288, 448, 3), PAREDE, np.uint8)
        self.corpo = np.zeros((288, 448), np.float32)
        self.pessoa, self.cadeira = np.zeros((288, 448), bool), np.zeros((288, 448), bool)
        self.cadeira[40:200, 110:338] = True
        self.pessoa[90:170, 194:254] = True      # a cabeça
        self.pessoa[170:, 150:298] = True        # os ombros
        self.pessoa[200:240, 20:150] = True      # o braço, bem para fora
        self.cadeira &= ~self.pessoa
        self.quadro[self.cadeira], self.quadro[self.pessoa] = ROSA, PRETO
        self.quadro[95:165, 200:248] = PELE
        self.corpo[self.cadeira | self.pessoa] = 1   # o recorte do corpo leva a cadeira junto
        self.ponto = np.array([224., 130., 80.])

    def modelo(self, imagem):
        """De perto ele separa bem: a pessoa é o que não é rosa nem parede."""
        cor = imagem.astype(int)
        return (np.minimum(np.abs(cor - ROSA).sum(2), np.abs(cor - PAREDE).sum(2)) > 60).astype(np.float32)

    def recortar(self, achados, corpo=None, quantos=6):
        modelo = type('M', (), {'abrir': lambda _: None, '__call__': lambda _, imagem: self.modelo(imagem)})()
        corpos = np.stack([self.corpo if corpo is None else corpo] * quantos)
        return corpos, rc.recortar(np.stack([self.quadro] * quantos), corpos, modelo, sem_mudar, detectar=lambda _: achados)

    def test_a_cadeira_sai_e_o_braco_fica(self):
        antes, depois = self.recortar([rosto(224 / 448, 130 / 288, 80 / 288)])
        miolo = lambda onde: onde & (np.roll(onde, 8, 0) & np.roll(onde, -8, 0) & np.roll(onde, 8, 1) & np.roll(onde, -8, 1))  # noqa: E731
        self.assertEqual(antes[2][self.cadeira].mean(), 1)
        self.assertLess(depois[2][miolo(self.cadeira)].mean(), .03)
        self.assertGreater(depois[2][95:165, 200:248].min(), .9)      # o rosto inteiro
        self.assertGreater(depois[2][210:230, 30:140].mean(), .95)    # o braço, fora da janela de perto
        self.assertGreater(depois[2][miolo(self.pessoa)].mean(), .97)

    def test_sem_cadeira_o_corpo_fica_como_veio(self):
        so_pessoa = self.pessoa.astype(np.float32)
        antes, depois = self.recortar([rosto(224 / 448, 130 / 288, 80 / 288)], so_pessoa)
        longe = np.ones_like(self.pessoa)
        longe[20:220, 135:315] = False
        np.testing.assert_allclose(depois[2][longe], antes[2][longe], atol=.01)

    def test_o_tronco_que_o_recorte_do_corpo_perdeu_volta(self):
        """Uma camisa preta no escuro: o recorte do corpo só viu a cabeça e a cadeira."""
        self.corpo[170:] = 0
        _, depois = self.recortar([rosto(224 / 448, 130 / 288, 80 / 288)])
        self.assertGreater(depois[2][180:, 160:288].mean(), .97)
        self.assertLess(depois[2][60:160, 120:180].mean(), .05)   # e a cadeira não volta com ele
        # De corpo inteiro na imagem, o app não completa nada: ali o olhar aberto inventaria um corpo.
        self.assertEqual(rc._tronco(self.quadro, (224., 60., 40.), self.modelo).max(), 0)

    def test_sem_rosto_ou_com_o_rosto_de_um_poster_nada_muda(self):
        for achados in ([], [rosto(40 / 448, 40 / 288, 60 / 288)]):
            antes, depois = self.recortar(achados)
            self.assertTrue(np.array_equal(depois, antes))

    def test_a_media_em_volta_de_cada_ponto_conta_so_o_que_existe(self):
        a = np.random.default_rng(3).random((2, 9, 5)).astype(np.float32)
        certo = [[[c[max(0, y - 3):y + 4, max(0, x - 3):x + 4].mean() for x in range(5)] for y in range(9)] for c in a]
        guardado = a.copy()
        np.testing.assert_allclose(rc._caixa(a, 3), certo, atol=1e-5)
        np.testing.assert_array_equal(a, guardado)

    def test_quadros_que_o_modelo_pulou_so_mostram_o_caminho_do_rosto(self):
        """Dos seis quadros, só três têm recorte: cada um segue o rosto do próprio quadro."""
        vistos, modelo = [], type('M', (), {'abrir': lambda _: None, '__call__': lambda _, imagem: self.modelo(imagem)})()
        with patch.object(rc, '_de_perto', side_effect=lambda quadro, ponto, _: vistos.append(ponto) or np.zeros(quadro.shape[:2], np.float32)), \
                patch.object(rc, 'seguir', return_value=[rc.Caminho(0, 6, np.array([(200. + 4 * k, 130., 80.) for k in range(6)]))]):
            prontas = rc.recortar(np.stack([self.quadro] * 6), np.stack([self.corpo] * 3), modelo, sem_mudar, quais=[1, 3, 5])
        self.assertEqual((len(prontas), sorted(float(p[0]) for p in vistos)), (3, [204., 212., 220.]))

    def test_a_borda_vai_para_a_borda_da_imagem(self):
        self.quadro[self.pessoa] = PRETO
        fora_do_lugar = np.roll(rc._caixa(self.pessoa.astype(np.float32), 4), 3, 1)
        erro = lambda mascara: np.abs(np.clip((mascara - rc.BORDA[0]) / (rc.BORDA[1] - rc.BORDA[0]), 0, 1) - self.pessoa)[95:165, 170:280].mean()  # noqa: E731
        self.assertLess(erro(rc._encostar(self.quadro, fora_do_lugar)), erro(fora_do_lugar) / 2)


class NoRecorteTests(TestCase):
    """O encaixe no recorte da pessoa (core/pessoa.py)."""

    def bloco(self, cabeca):
        """Recorta o segundo 1 de um vídeo de 3 s que não existe no disco: só a conta dos quadros importa aqui."""
        lidos, guardado = [], {}

        def ler(fonte, area, primeiro, ultimo):
            lidos.append((primeiro, ultimo))
            quadros = np.full((ultimo - primeiro, 64, 64, 3), 90, np.uint8)
            quadros[:, 0, 0, 0] = np.arange(primeiro, ultimo)
            return quadros
        fonte = pessoa.Fonte(Path(__file__), Path('pasta'), Fraction(60), 3.0, [(0, 1e9, [(64, 64, 0, 0)])])
        modelo = type('M', (), {'cabeca': cabeca, '__call__': lambda _, imagem: np.ones(imagem.shape[:2], np.float32)})()
        with patch.object(pessoa, '_ler', ler), patch.object(pessoa, '_rostos', lambda *a: []), patch.object(Path, 'mkdir'), \
                patch.object(pessoa.np, 'savez_compressed', lambda onde, **tudo: guardado.update(tudo)), patch.object(pessoa.os, 'replace'):
            pessoa._recortar_bloco(fonte, 1, modelo, lambda parte: None)
        return lidos, guardado['m0']

    def test_le_o_video_uma_vez_e_manda_os_quadros_de_antes_e_depois(self):
        with patch.object(rc, 'recortar', side_effect=lambda quadros, corpos, *a: corpos) as recortar:
            lidos, mascaras = self.bloco('cabeca')
        quadros, corpos, _, _, numeros, quais = recortar.call_args.args
        self.assertEqual((len(lidos), mascaras.shape), (1, (60, 64, 64)))
        self.assertEqual([int(q[0, 0, 0]) for q in quadros], numeros)
        self.assertEqual((quais[0], numeros[quais[0]]), (pessoa.ANTES_DO_ROSTO, 56))   # 60 menos os vizinhos da emenda
        # Imagem parada: o modelo pula um sim e um não, mas o caminho do rosto vê todos.
        self.assertEqual((len(quais), np.unique(np.diff(quais[:-1])).tolist()), (len(corpos), [2]))
        self.assertEqual(len(numeros), quais[-1] + 1 + pessoa.ANTES_DO_ROSTO)

    def test_se_o_olhar_de_perto_falha_vale_o_recorte_do_corpo(self):
        with patch.object(rc, 'recortar', side_effect=OSError('sem o modelo')), patch.object(pessoa.registro, 'erro') as erro:
            _, mascaras = self.bloco('cabeca')
        erro.assert_called_once()
        self.assertEqual(mascaras.min(), 255)
