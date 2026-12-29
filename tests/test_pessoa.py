"""Recorte da pessoa (core/pessoa.py): o que o modelo olha, os blocos de um segundo, a prévia e o encaixe no vídeo final."""
import gzip
import hashlib
import json
import shutil
import subprocess
import tempfile
import time
from contextlib import ExitStack
from fractions import Fraction
from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase, skipUnless
from unittest.mock import patch

import numpy as np

from core import pessoa, review, rostos

CHEIO = {'x': 0, 'y': 0, 'w': 100, 'h': 100}
CONFIG = {'modo_estudio_ativo': False, 'crop_jogo': CHEIO, 'crop_webcam': {'x': 60, 'y': 50, 'w': 37, 'h': 45}, 'foco_conteudo': 50}
ESTUDIO = {**CONFIG, 'modo_estudio_ativo': True, 'layout_estudio': 'webcam'}


class ModeloDeMentira:
    """Acha "pessoa" em tudo o que é branco."""

    def __call__(self, imagem):
        return np.clip((imagem.astype(np.float32).mean(2) - 120) / 100, 0, 1)


class ModeloTests(TestCase):
    def test_o_modelo_do_app_e_o_original_e_abre(self):
        self.assertEqual(hashlib.sha256(pessoa.MODELO.read_bytes()).hexdigest(), '07c308cf0fc7e6e8b2065a12ed7fc07e1de8febb7dc7839d7b7f15dd66584df9')
        self.assertIn('Apache License', (pessoa.MODELO.parent / 'LICENSE').read_text(encoding='utf-8'))
        self.assertEqual(pessoa.diagnostico(), {'modelo': True, 'carrega': True, 'erro': None})

    def test_diagnostico_conta_o_que_falta(self):
        with patch.object(pessoa, 'MODELO', Path('nao_existe.onnx')):
            self.assertEqual(pessoa.diagnostico(), {'modelo': False, 'carrega': False, 'erro': None})
        with patch.object(pessoa, 'Modelo', side_effect=OSError('DLL')):
            self.assertEqual(pessoa.diagnostico(), {'modelo': True, 'carrega': False, 'erro': 'OSError: DLL'})


class AreasTests(TestCase):
    """O modelo olha só o que aparece no corte, e só a webcam quando há uma."""

    def areas(self, config, **resto):
        return pessoa.areas_do_plano(config, 1920, 1080, **resto)

    def test_por_enquadramento(self):
        self.assertEqual(self.areas(CONFIG), [(608, 1080, 656, 0)])
        self.assertEqual(self.areas({**CONFIG, 'enquadramento_vertical': 'inteiro'}), [(1920, 1080, 0, 0)])
        [(w, h, x, y)] = self.areas(ESTUDIO)
        self.assertEqual((x, y), (1152, 540))
        self.assertTrue(710 <= w <= 712 and 486 <= h <= 488, (w, h))
        self.assertEqual(self.areas({**ESTUDIO, 'layout_estudio': 'podcast'}), [(1920, 1080, 0, 0)])

    def test_sempre_pares_e_dentro_do_video(self):
        for foco in (0, 33.3, 100):
            for w, h, x, y in self.areas({**CONFIG, 'foco_conteudo': foco}):
                self.assertFalse((w | h | x | y) & 1)
                self.assertLessEqual(x + w, 1920)
                self.assertLessEqual(y + h, 1080)


class ContasTests(TestCase):
    def test_a_piscada_de_um_quadro_sai_mas_quem_passa_depressa_fica(self):
        mascaras = np.ones((5, 20, 20), np.float32)
        mascaras[2, :8, :8] = 0
        parada = np.full((5, 20, 20), 90, np.uint8)
        self.assertEqual(pessoa._firmar(mascaras, parada)[2, 2, 2], 1)
        mexeu = parada.copy()
        mexeu[2, :8, :8] = 200
        self.assertEqual(pessoa._firmar(mascaras, mexeu)[2, 2, 2], 0)

    def test_quadro_em_que_a_pessoa_some_de_repente_e_olhado_de_novo(self):
        quadros = np.zeros((9, 512, 288, 3), np.uint8)
        cheia = np.zeros((512, 288), np.float32)
        cheia[100:] = 1
        tentativas = []

        def modelo(imagem):
            tentativas.append(min(imagem.shape[:2]))
            m = np.zeros(imagem.shape[:2], np.float32)
            if tentativas[-1] == 416:
                m[round(imagem.shape[0] * 100 / 512):] = 1
            return m
        mascaras = [cheia.copy() for _ in range(9)]
        mascaras[4][:] = 0
        novas = pessoa._insistir(quadros, mascaras, modelo)
        self.assertEqual(tentativas, [288, 416])
        self.assertEqual([round(float(m.mean()), 1) for m in novas], [.8] * 9)
        # Quem sai devagar da imagem não faz o app insistir.
        pessoa._insistir(quadros, [cheia * (k < 8) if k == 8 else cheia[:, :] for k in range(8)] + [cheia], modelo)
        self.assertEqual(len(tentativas), 2)

    def test_o_quadro_do_meio_segue_o_vizinho_mais_parecido(self):
        brilho = np.zeros((3, 40, 40), np.uint8)
        brilho[1:, :, 20:] = 255   # do segundo quadro em diante, alguém já está ali
        mascaras = np.stack([np.zeros((40, 40)), (brilho[2] > 0)]).astype(np.float32)
        do_meio = pessoa._completar([0, 2], mascaras, brilho)[1]
        self.assertGreater(do_meio[:, 26:].min(), .9)
        self.assertLess(do_meio[:, :14].max(), .1)

    def test_o_modelo_pula_um_sim_e_um_nao_so_enquanto_a_pessoa_quase_nao_muda(self):
        brilho = np.full((9, 64, 64), 60, np.uint8)
        brilho[:, 30:34, 30:34] = (np.arange(9) % 2)[:, None, None] * 190   # a boca mexe, pouco perto do tamanho dela

        def olhados(mascara, brilho=brilho, primeiro=0, passo=1):
            prontas = pessoa._so_os_que_mudam(lambda k: mascara, brilho, list(range(0, 9, passo)), primeiro, passo)
            self.assertIs(prontas[0], mascara)
            return list(prontas)
        grande, pequena = np.ones((64, 64), np.float32), np.zeros((64, 64), np.float32)
        pequena[28:36, 28:36] = 1
        self.assertEqual(olhados(grande), [0, 2, 4, 6, 8])
        # Contando do começo do vídeo: o bloco vizinho pula os mesmos quadros. As pontas entram sempre.
        self.assertEqual(olhados(grande, primeiro=31), [0, 1, 3, 5, 7, 8])
        self.assertEqual(olhados(grande, passo=2), [0, 4, 8])
        # A mesma mudança é grande para uma pessoa pequena, e um gesto no meio pede os quadros dele.
        self.assertEqual(olhados(pequena), list(range(9)))
        gesto = brilho.copy()
        gesto[5, :, :40] = 200
        self.assertEqual(olhados(grande, gesto), [0, 2, 4, 5, 6, 8])

    def test_a_cabeca_vai_para_o_lugar_dela_na_tela_do_corte(self):
        fonte = pessoa.Fonte(None, None, Fraction(30), 5.0, [])

        def achar(config, area, *rosto):
            faixa = pessoa.Faixa(area, 0, 30, None, [(k, *rosto) for k in (0, 15, 29)], 30)
            return pessoa.cabeca(fonte, [faixa], config, 1920, 1080, 0, 1)
        self.assertEqual(achar(CONFIG, (608, 1080, 656, 0), .5, .25, .2), {'x': 50.0, 'y': 25.0})
        em_cima = achar(ESTUDIO, (710, 486, 1152, 540), .5, .5, .3)
        self.assertAlmostEqual(em_cima['x'], 50, delta=.5)
        self.assertAlmostEqual(em_cima['y'], 608 / 1920 * 50, delta=.5)
        self.assertIsNone(achar({**ESTUDIO, 'layout_estudio': 'podcast'}, (1920, 1080, 0, 0), .5, .25, .2))
        self.assertIsNone(pessoa.cabeca(fonte, [], CONFIG, 1920, 1080, 0, 1))

    def test_tem_pessoa(self):
        faixa = lambda presentes: pessoa.Faixa((2, 2, 0, 0), 0, 30, None, [], presentes)  # noqa: E731
        self.assertTrue(pessoa.tem_pessoa([faixa(30)]))
        self.assertTrue(pessoa.tem_pessoa([faixa(0), faixa(20)]))
        self.assertFalse(pessoa.tem_pessoa([faixa(3)]))
        self.assertFalse(pessoa.tem_pessoa([]))


@skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'), 'FFmpeg necessário')
class RecorteTests(TestCase):
    """Um quadrado branco que corre num fundo escuro faz a vez da pessoa."""

    @classmethod
    def setUpClass(cls):
        cls.pasta_video = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.pasta_video.cleanup)
        cls.video = Path(cls.pasta_video.name) / 'original.mp4'
        # Com o tempo do quadro impresso no lugar: ele anda 200 px por segundo.
        subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'color=c=0x303038:s=640x360:r=30:d=3', '-f', 'lavfi', '-i', 'color=c=white:s=80x80:r=30:d=3',
                        '-f', 'lavfi', '-i', 'sine=300:d=3', '-filter_complex', "[0:v][1:v]overlay=x='230+200*abs(mod(t,1)-.5)':y=100:eval=frame[v]",
                        '-map', '[v]', '-map', '2:a', '-c:v', 'libx264', '-crf', '12', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-t', '3', str(cls.video)], check=True)

    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.root = Path(self.stack.enter_context(tempfile.TemporaryDirectory()))
        self.addCleanup(self.esperar)
        self.stack.enter_context(patch.object(review, 'ROOT', self.root / 'cache_revisao'))
        self.stack.enter_context(patch.object(review, 'PASTA_DESTINO', str(self.root / 'finais')))
        self.stack.enter_context(patch.object(pessoa, 'Modelo', ModeloDeMentira))
        self.stack.enter_context(patch.object(rostos, 'detectar', lambda *a, **k: []))
        (self.root / 'finais').mkdir()

    def esperar(self):
        """O recorte em segundo plano acaba antes de a pasta de teste sumir."""
        pessoa._pedidos.clear()
        while pessoa._fio:
            time.sleep(.02)
        pessoa._falhas.clear()

    def base(self, config=CONFIG, nome='corte_20261227_120000_abcdef01_1.mp4'):
        identificador = hashlib.md5(nome.encode()).hexdigest()
        pasta = review.ROOT / identificador
        pasta.mkdir(parents=True)
        shutil.copyfile(self.video, pasta / 'original.mp4')
        dados = dict(id=identificador, sessao='s', nome=nome, duracao=3.0, config=config, marca=None, largura=640, altura=360, legendas=[], revisao=0, titulo='')
        (pasta / 'dados.json').write_text(json.dumps(dados), encoding='utf-8')
        return identificador, pasta, dados

    def test_blocos_de_um_segundo_com_a_mascara_no_quadro_certo(self):
        _, pasta, dados = self.base()
        fonte = pessoa.fonte_do_original(pasta, dados)
        self.assertEqual(list(pessoa.blocos_do_trecho(fonte, .5, 1.5)), [0, 1])
        self.assertEqual(list(pessoa.blocos_do_trecho(fonte, 1.0, 2.0)), [1])
        self.assertEqual(list(pessoa.blocos_do_trecho(fonte, 2.9, 9)), [2])
        pessoa.preparar(fonte, [1])
        [faixa] = pessoa.ler_bloco(fonte.pasta, 1)
        self.assertEqual((faixa.primeiro, faixa.quantos, faixa.presentes), (30, 30, 30))
        w, _, x, _ = faixa.area
        for k in (0, 7, 15, 29):
            colunas = np.nonzero((faixa.mascaras[k] > 127).any(0))[0]
            meio = x + (colunas[0] + colunas[-1] + 1) / 2 / faixa.mascaras.shape[2] * w
            self.assertAlmostEqual(meio, 230 + 200 * abs(k / 30 - .5) + 40, delta=3, msg=k)

    def test_pedir_recorta_em_segundo_plano_so_o_trecho_e_diz_como_esta(self):
        _, pasta, dados = self.base()
        primeiro = pessoa.pedir(pasta, dados, [(1.2, 1.9)])
        self.assertEqual((primeiro['falhou'], primeiro['passo'], primeiro['trechos'][0]['blocos']), (False, 1, [1]))
        for _ in range(400):
            atual = pessoa.pedir(pasta, dados, [(1.2, 1.9)])
            if atual['trechos'][0]['pronto']:
                break
            time.sleep(.02)
        self.assertEqual((atual['prontos'], atual['trechos'][0]['progresso'], atual['trechos'][0]['pessoa']), ([1], 1.0, True))
        self.assertAlmostEqual(atual['trechos'][0]['cabeca']['y'], (100 + 40) / 360 * 100, delta=8)
        self.assertEqual([p.name for p in (pasta / 'pessoa' / atual['recorte']).iterdir()], ['1.npz'])

    def test_se_o_modelo_nao_abre_a_tela_fica_sabendo_e_pode_tentar_de_novo(self):
        _, pasta, dados = self.base()
        with patch.object(pessoa, 'preparar', side_effect=OSError('sem o modelo')), patch.object(pessoa.registro, 'erro') as erro:
            pessoa.pedir(pasta, dados, [(0, 1)])
            for _ in range(200):
                if pessoa.pedir(pasta, dados, [(0, 1)])['falhou']:
                    break
                time.sleep(.02)
            self.assertTrue(pessoa.pedir(pasta, dados, [(0, 1)])['falhou'])
            erro.assert_called_once()
        self.assertFalse(pessoa.pedir(pasta, dados, [(0, 1)], de_novo=True)['falhou'])

    def test_so_os_ultimos_recortes_ficam_guardados(self):
        _, pasta, dados = self.base()
        for foco in range(pessoa.GUARDADOS + 3):
            fonte = pessoa.fonte_do_original(pasta, dados, {**CONFIG, 'foco_conteudo': foco * 10})
            fonte.pasta.mkdir(parents=True)
        pessoa._sem_os_antigos(fonte.pasta.parent, fonte.pasta)
        self.assertEqual(len(list(fonte.pasta.parent.iterdir())), pessoa.GUARDADOS)
        self.assertTrue(fonte.pasta.is_dir())

    def test_o_video_com_outra_cena_aproveita_o_recorte_fora_dela(self):
        _, pasta, dados = self.base()
        antes = pessoa.fonte_do_original(pasta, dados)
        pessoa.preparar(antes, [0, 1, 2])
        with patch('core.pessoa._vistas_guardadas', lambda fonte: {k: [] for k in range(3 * pessoa.OLHADAS)} if fonte == antes else {}):
            novo = pasta / 'com_cenas.mp4'
            novo.write_bytes(self.video.read_bytes() + b'0')   # outro tamanho, outro vídeo
            depois = pessoa.fonte_do_original(pasta, dados, original=novo)
            self.assertNotEqual(antes.pasta, depois.pasta)
            pessoa.aproveitar(depois, [(antes, [(1.4, 1.6)]), (antes._replace(pasta=pasta / 'nao-existe'), [])])
        self.assertEqual(sorted(p.name for p in depois.pasta.iterdir()), ['0.npz', '2.npz', 'vistas.json'])
        olhados = [int(k) / pessoa.OLHADAS for k in json.loads((depois.pasta / 'vistas.json').read_text(encoding='utf-8'))]
        self.assertEqual([t for t in olhados if 1.4 - pessoa.EM_VOLTA < t < 1.6 + pessoa.EM_VOLTA], [])
        self.assertTrue({0., 2.5} <= set(olhados))
        # De um vídeo com outro enquadramento, nada serve.
        outra = depois._replace(pasta=pasta / 'pessoa' / 'outra', areas=[(0, 1e9, [(2, 2, 0, 0)])])
        pessoa.aproveitar(outra, [(antes, [])])
        self.assertFalse(outra.pasta.exists())

    def test_a_previa_recebe_o_mesmo_recorte_em_tamanho_pequeno(self):
        from fastapi import FastAPI
        from fastapi.testclient import TestClient
        from api.review import router
        app = FastAPI()
        app.include_router(router)
        cliente = TestClient(app)
        identificador, pasta, dados = self.base()
        fonte = pessoa.fonte_do_original(pasta, dados)
        pessoa.preparar(fonte, [0])
        rota = f'/revisao/clips/{identificador}/pessoa'
        resposta = cliente.post(rota, json={'trechos': [[0.2, 0.9]]})
        self.assertEqual(resposta.json()['trechos'][0]['pronto'], True)
        bloco = cliente.get(f'{rota}/{fonte.pasta.name}/0?passo=3')
        self.assertEqual(bloco.headers['content-encoding'], 'gzip')
        conteudo = bloco.content if bloco.content[:2] != b'\x1f\x8b' else gzip.decompress(bloco.content)
        tamanho = int.from_bytes(conteudo[:4], 'little')
        [faixa] = json.loads(conteudo[4:4 + tamanho])
        self.assertEqual((faixa['primeiro'], faixa['quadros'], max(faixa['largura'], faixa['altura'])), (0, 10, pessoa.LADO_PREVIA))
        self.assertAlmostEqual(faixa['area']['width'], 202 / 640 * 100, delta=.7)
        self.assertEqual(len(conteudo), 4 + tamanho + 10 * faixa['largura'] * faixa['altura'])
        for errado in (f'{rota}/{fonte.pasta.name}/7', f'{rota}/{"0" * 16}/0', f'{rota}/nao-e-um-recorte/0'):
            self.assertEqual(cliente.get(errado).status_code, 404, errado)
        for corpo in ({'trechos': [[5, 6]]}, {'trechos': []}, {'trechos': [[-1, 2]]}, {}):
            self.assertEqual(cliente.post(rota, json=corpo).status_code, 422, corpo)

    def quadros(self, nome):
        saida = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(self.root / 'finais' / nome), '-vf', 'scale=270:480:flags=area', '-f', 'rawvideo',
                                '-pix_fmt', 'rgb24', '-'], stdout=subprocess.PIPE, check=True).stdout
        return np.frombuffer(saida, np.uint8).reshape(-1, 480, 270, 3).astype(int)

    def aplicar(self, nome, config, efeitos, **resto):
        identificador, _, _ = self.base(config, nome)
        review.aplicar(identificador, [], 0, efeitos=efeitos, titulo='', **resto)
        return self.quadros(nome)

    @staticmethod
    def pior_na_pessoa(sem, mudou):
        """No pior quadro, a parte do miolo da "pessoa" que o texto mudou."""
        piores = []
        for k in range(len(sem)):
            branco = sem[k].min(2) > 225
            miolo = branco.copy()
            for passo in (1, 2, 3, 4):
                miolo[passo:-passo, passo:-passo] &= branco[2 * passo:, passo:-passo] & branco[:-2 * passo, passo:-passo] \
                    & branco[passo:-passo, 2 * passo:] & branco[passo:-passo, :-2 * passo]
            if miolo.any():
                piores.append((mudou[k][miolo] > 40).mean())
        return max(piores)

    def olhar(self, fonte, trechos, *resto):
        """Onde o quadrado está em cada olhada, como ``pessoa.vistas`` diria."""
        [(_, _, [(w, h, x, y)])] = fonte.areas
        saida = {}
        for k in pessoa.olhadas(fonte, trechos):
            de = (230 + 200 * abs(k / pessoa.OLHADAS % 1 - .5) - x) / w
            colunas = (np.arange(pessoa.COLUNAS) + .5) / pessoa.COLUNAS
            saida[k] = [pessoa.Vista((w, h, x, y), [de + 40 / w, 140 / h, 80 / h], [100 / h if de <= c < de + 80 / w else 1.0 for c in colunas])]
        return saida

    def test_a_fala_na_cena_passa_por_tras_e_a_pessoa_nao_muda(self):
        opcoes = dict(estilo_legenda='cena', fonte_legenda='anton', cor_legenda='vermelho', tamanho_legenda=100, posicao_legenda='automatica',
                      altura_legenda=50, mostrar_titulo=False)
        videos = []
        for mostrar in (False, True):
            nome = f'fala_{mostrar}.mp4'
            identificador, _, _ = self.base(CONFIG, nome)
            with patch.object(review, 'config_legenda', return_value={**opcoes, 'mostrar_legenda': mostrar}), patch.object(pessoa, 'vistas', self.olhar):
                review.aplicar(identificador, [dict(start=.5, end=1.3, text='assinaturas')], 0, titulo='', inicio=.2, fim=2.6)
            videos.append(self.quadros(nome))
        sem, com = videos
        mudou = np.abs(com - sem).max(3)
        # A palavra passa na altura do topo do quadrado, e o quadrado fica inteiro.
        self.assertGreater(((mudou[:, 60:200] > 60).mean((1, 2)) > .05).sum(), 20)
        self.assertLess(self.pior_na_pessoa(sem, mudou), .05)
        self.assertLess(mudou[-10:].max(), 25)

    def test_no_zoom_a_pessoa_recortada_anda_junto_com_a_imagem(self):
        opcoes = dict(estilo_legenda='cena', fonte_legenda='anton', cor_legenda='vermelho', tamanho_legenda=100, posicao_legenda='automatica',
                      altura_legenda=50, mostrar_titulo=False, mostrar_legenda=True)
        videos, escrever = {}, review.fala_na_cena.escrever
        for nome, zoom, escrita in (('parado', False, lambda *resto: {}), ('sem_texto', True, lambda *resto: {}), ('com_texto', True, escrever)):
            identificador, _, _ = self.base(CONFIG, f'zoom_{nome}.mp4')
            with patch.object(review, 'config_legenda', return_value=opcoes), patch.object(pessoa, 'vistas', self.olhar), \
                    patch.object(review.fala_na_cena, 'escrever', escrita):
                review.aplicar(identificador, [dict(start=.5, end=1.3, text='assinaturas', lugar='atras', zoom=zoom)], 0, titulo='', inicio=.2, fim=2.6)
            videos[nome] = self.quadros(f'zoom_{nome}.mp4')
        tamanho = {nome: [(quadro.min(2) > 200).sum() for quadro in video] for nome, video in videos.items()}
        # Com 1 s de corte, no meio da tela, o quadrado está maior; no fim, do tamanho de sempre.
        self.assertGreater(tamanho['sem_texto'][31], tamanho['parado'][31] * 1.3)
        self.assertAlmostEqual(tamanho['sem_texto'][-5] / tamanho['parado'][-5], 1, delta=.03)
        mudou = np.abs(videos['com_texto'] - videos['sem_texto']).max(3)
        self.assertGreater(((mudou[:, 60:200] > 60).mean((1, 2)) > .05).sum(), 20)
        self.assertLess(self.pior_na_pessoa(videos['sem_texto'], mudou), .05)

    def test_a_previa_pergunta_onde_a_pessoa_esta_sem_esperar(self):
        _, pasta, dados = self.base()
        fonte = pessoa.fonte_do_original(pasta, dados)
        rosto = [{'cx': .5, 'y': .3, 'h': .25, 'w': .3}]
        with patch.object(rostos, 'detectar', lambda *a, **k: rosto), patch.object(pessoa, '_ver', wraps=pessoa._ver) as ver:
            self.assertEqual(pessoa.vistas_adiantadas(fonte, [(0, 1), (1.2, 2.8)])[2], False)
            for _ in range(400):
                prontas, parte, falhou = pessoa.vistas_adiantadas(fonte, [(0, 1), (1.2, 2.8)])
                if parte == 1:
                    break
                time.sleep(.02)
            self.assertEqual((sorted(prontas), falhou, ver.call_count), ([1, 3, 4], False, 3))
            # Guardadas: o Aplicar não olha de novo, e um trecho novo só olha o que falta.
            self.assertEqual(sorted(pessoa.vistas(fonte, [(0, 1)])), [1, 3, 4])
            self.assertEqual(ver.call_count, 3)
            self.assertEqual(sorted(pessoa.vistas(fonte, [(0, 1), (2.6, 3)])), [1, 3, 4, 5])
            self.assertEqual(ver.call_count, 4)
        self.assertEqual(pessoa._olhares, {})

    def test_o_recorte_pronto_diz_onde_a_pessoa_esta_varias_vezes_por_segundo(self):
        _, pasta, dados = self.base()
        fonte = pessoa.fonte_do_original(pasta, dados)
        self.assertIsNone(pessoa.de_perto(fonte, 0, 1))
        rosto = [{'cx': .5, 'y': .3, 'h': .25, 'w': .3}]
        with patch.object(rostos, 'detectar', lambda *a, **k: rosto):
            partes = []
            pessoa.recortar_trechos(fonte, [(0, .5), (.2, 1)], partes.append)
        self.assertEqual((sorted(int(a.stem) for a in fonte.pasta.glob('*.npz')), partes[-1]), ([0], 1))
        vistas = pessoa.de_perto(fonte, .2, .9)
        self.assertGreaterEqual(len(vistas), 4)
        self.assertTrue(all(.2 <= t < .9 for t, _ in vistas))
        self.assertTrue(any(v.topos and min(v.topos) < 1 for _, dela in vistas for v in dela))
        self.assertIsNone(pessoa.de_perto(fonte, .5, 1.5))   # falta o segundo bloco

    def test_bloco_e_olhada_estragados_numa_queda_de_energia_sao_refeitos(self):
        _, pasta, dados = self.base()
        fonte = pessoa.fonte_do_original(pasta, dados)
        pessoa.preparar(fonte, [0])
        pessoa.vistas(fonte, [(0, 1)])
        for nome in ('0.npz', 'vistas.json'):
            arquivo = fonte.pasta / nome
            arquivo.write_bytes(bytes(arquivo.stat().st_size))
        self.assertFalse(pessoa.pronto(fonte, 0))
        pessoa.preparar(fonte, [0])
        self.assertTrue(pessoa.pronto(fonte, 0))
        self.assertEqual(pessoa.ler_bloco(fonte.pasta, 0)[0].quantos, 30)
        self.assertEqual(sorted(pessoa.vistas(fonte, [(0, 1)])), [1])

    def test_se_nao_der_para_olhar_a_previa_fica_sabendo(self):
        _, pasta, dados = self.base()
        fonte = pessoa.fonte_do_original(pasta, dados)
        self.addCleanup(pessoa._olhares.clear)
        with patch.object(pessoa, 'vistas', side_effect=OSError('sem o modelo')), patch.object(pessoa.registro, 'erro') as erro:
            for _ in range(200):
                if pessoa.vistas_adiantadas(fonte, [(0, 1)])[2]:
                    break
                time.sleep(.02)
            self.assertTrue(pessoa.vistas_adiantadas(fonte, [(0, 1)])[2])
            erro.assert_called_once()

    def test_a_tela_recebe_o_plano_da_fala(self):
        from fastapi import FastAPI
        from fastapi.testclient import TestClient
        from api.review import router
        app = FastAPI()
        app.include_router(router)
        cliente = TestClient(app)
        identificador, _, _ = self.base()
        rota = f'/revisao/clips/{identificador}/fala'
        opcoes = dict(estilo_legenda='cena', fonte_legenda='anton', posicao_legenda='automatica', altura_legenda=50, tamanho_legenda=100)
        legendas = [dict(start=.5, end=1.3, text='assinaturas'), dict(start=1.4, end=2.4, text='de streaming', forte=0)]
        with patch.object(review, 'config_legenda', return_value=opcoes), \
                patch.object(pessoa, 'vistas_adiantadas', lambda fonte, trechos: (self.olhar(fonte, trechos), 1.0, False)):
            plano = cliente.post(rota, json={'legendas': legendas, 'inicio': .2, 'fim': 2.6}).json()
            self.assertEqual([(f['lugar'], f['inicio']) for f in plano['frases']], [('atras', .5), ('frente', 1.4)])
            self.assertEqual([p['texto'] for p in plano['frases'][1]['pecas']], ['DE', 'streaming'])
            self.assertAlmostEqual(plano['janelas'][0][0], .5)
            alto = cliente.post(rota, json={'legendas': legendas, 'altura_legenda': 80}).json()
            self.assertAlmostEqual(alto['frases'][1]['meio'], 1536, delta=1)
            # O enquadramento mudado na Revisão, ainda sem aplicar.
            inteiro = {**CONFIG, 'enquadramento_vertical': 'inteiro'}
            sem_ninguem = cliente.post(rota, json={'legendas': legendas, 'enquadramento': inteiro}).json()
            self.assertEqual([f['lugar'] for f in sem_ninguem['frases']], ['frente', 'frente'])
            # O que a pessoa escolheu em cada frase.
            escolhido = [{**legendas[0], 'lugar': 'frente', 'zoom': True}, {**legendas[1], 'zoom': False}]
            frases = cliente.post(rota, json={'legendas': escolhido, 'inicio': .2, 'fim': 2.6}).json()['frases']
            self.assertEqual([(f['lugar'], bool(f['zoom']), f['do_app']['lugar']) for f in frases], [('frente', True, 'atras'), ('frente', False, 'frente')])
            self.assertAlmostEqual(frases[0]['zoom']['inicio'], .5)
            for corpo in ({}, {'legendas': [dict(start=0, end=1, text='')]}, {'legendas': legendas, 'altura_legenda': 200}, {'legendas': legendas, 'inicio': 2, 'fim': 1},
                          {'legendas': [{**legendas[0], 'lugar': 'do lado'}]}, {'legendas': [{**legendas[0], 'zoom': 'muito'}]}):
                self.assertEqual(cliente.post(rota, json=corpo).status_code, 422, corpo)

    def test_no_video_final_o_texto_passa_por_tras_e_a_pessoa_nao_muda(self):
        zoom = {'tipo': 'zoom', 'inicio': 1.6, 'fim': 2.4, 'intensidade': 'forte'}
        texto = {'tipo': 'animado', 'movimento': 'paredao', 'texto': 'WMWMWM', 'fonte': 'anton', 'tamanho': 'grande', 'cor': 'vermelho',
                 'inicio': .8, 'fim': 2.6, 'x': 50, 'y': 40}
        lenta = {'tipo': 'velocidade', 'inicio': 1, 'fim': 1.5, 'fator': .5}
        for nome, extras, resto in (('direto', [zoom], {'inicio': .3, 'fim': 3.0}), ('lento', [lenta], {})):
            sem = self.aplicar(f'{nome}_sem.mp4', CONFIG, extras, **resto)
            com = self.aplicar(f'{nome}_com.mp4', CONFIG, [texto, *extras], **resto)
            self.assertEqual(len(sem), len(com))
            mudou = np.abs(com - sem).max(3)
            self.assertGreater(((mudou > 60).mean((1, 2)) > .05).sum(), 30)   # o texto apareceu
            self.assertLess(self.pior_na_pessoa(sem, mudou), .05, nome)
            # Fora do trecho do texto, a imagem é a mesma.
            self.assertLess(mudou[:10].max(), 25)

    def test_sem_o_recorte_o_corte_sai_com_o_texto_na_frente(self):
        texto = {'tipo': 'animado', 'movimento': 'leque', 'texto': 'oi', 'inicio': .5, 'fim': 2}
        with patch.object(pessoa, 'preparar', side_effect=OSError('sem o modelo')), patch.object(pessoa.registro, 'erro') as erro:
            com = self.aplicar('sem_modelo.mp4', CONFIG, [texto])
        erro.assert_called_once()
        self.assertGreater(len(com), 80)

    def test_cada_trecho_da_pessoa_leva_so_os_zooms_dele(self):
        # Um corte de 3 minutos, com um zoom a cada 6 s e uma frase atrás da pessoa a cada 9 s.
        zooms = [{'area': 'cheia', 'inicio': float(a), 'ate': a + 1.2, 'acaba': a + 1.5, 'x': 540.0, 'y': 300.0, 'quanto': .12} for a in range(3, 180, 6)]
        config = {**CONFIG, 'modo_estudio_ativo': False, 'zoom_da_fala': {'taxa': Fraction(30), 'zooms': zooms}}
        janelas = [(float(a), a + 3.0) for a in range(0, 180, 9)]
        with patch.object(pessoa, '_gravar_trilha', side_effect=lambda arquivo, fonte, inicio, fim, *_: (inicio, (640, 360, 0, 0))):
            entradas, filtro, _ = pessoa.no_video('.', janelas, SimpleNamespace(taxa=Fraction(30)), config, {'largura': 640, 'altura': 360},
                                                  None, '', 0.0, 1)
        por_trecho = [filtro.split(f'[pes{n}_entra];')[1].split(f'[pes{n}_v_final]format')[0].count('perspective=') for n in range(len(janelas))]
        self.assertEqual(len(entradas), 20)
        self.assertEqual((min(por_trecho), max(por_trecho)), (1, 1))

    def test_sem_ninguem_no_trecho_o_corte_sai_igual_e_nada_e_gravado(self):
        with patch.object(pessoa, 'Modelo', lambda: lambda imagem: np.zeros(imagem.shape[:2], np.float32)), patch.object(pessoa, '_gravar_trilha') as gravar:
            self.aplicar('ninguem.mp4', CONFIG, [{'tipo': 'animado', 'movimento': 'leque', 'texto': 'oi', 'inicio': .5, 'fim': 1}])
        gravar.assert_not_called()
