"""Modo Livre: onde cada cena fica na tela e o vídeo com elas, que não pode perder quadro, som nem o que está fora delas."""
from fractions import Fraction
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
from types import SimpleNamespace
from unittest import TestCase, skipUnless
from unittest.mock import patch

import numpy as np

from core import cenas, cenas_fala, cenas_like, cenas_pecas
from core.execution import Execucao, PipelineCancelado

CONFIG = {'modo_estudio_ativo': False, 'enquadramento_vertical': 'preencher', 'crop_jogo': {'x': 0, 'y': 0, 'w': 100, 'h': 100}, 'foco_conteudo': 50}


def fala(texto, inicio=1., passo=.3):
    return [{'word': p, 'start': inicio + n * passo, 'end': inicio + (n + .9) * passo} for n, p in enumerate(texto.split())]


def cena_de(texto, idioma='pt'):
    palavras = fala(texto)
    return cenas_fala.achar(palavras, idioma, palavras[-1]['end'] + 3)[0]


def visto(topo, queixo, x=540.):
    um = np.ones(30)
    return {'topo': um * topo, 'queixo': um * queixo, 'x': um * x}


class ElaDeMentira:
    """A pessoa ocupa a coluna do ``x`` com ``meia`` largura, da cabeça para baixo."""

    def __init__(self, x=540, meia=260):
        self.x, self.meia = x, meia

    def ocupa(self, q, x0, x1, y0, y1):
        return 1. if x1 > self.x - self.meia and x0 < self.x + self.meia else 0.


class EscolherTests(TestCase):
    def jeito(self, texto, onde, dela=None):
        return cenas.escolher(cena_de(texto), dela or ElaDeMentira(), onde, 10)

    def test_o_numero_procura_o_lugar_vazio(self):
        valor = 'paguei cinquenta reais nisso'
        altura = cenas_pecas.tamanho_do_cartao(cena_de(valor))[1]
        acima = self.jeito(valor, visto(700, 1000))
        self.assertEqual((acima['jeito'], acima['legenda']), ('acima', None))
        # A cabeça fica na frente só da beirada do cartão, e nem encosta na barra da porcentagem.
        self.assertAlmostEqual(acima['y'] + altura / 2, 700 + cenas.ENCOSTA)
        porcento = '90% das pessoas erram'
        self.assertLess(self.jeito(porcento, visto(700, 1000))['y'] + cenas_pecas.tamanho_do_cartao(cena_de(porcento))[1] / 2, 700)
        peito = self.jeito(valor, visto(150, 600))
        self.assertEqual(peito['jeito'], 'peito')
        self.assertGreaterEqual(peito['y'] - altura / 2, 600)          # não cobre o rosto
        self.assertGreater(peito['legenda'] * 1920, peito['y'] + altura / 2)   # nem a legenda cobre o número
        self.assertEqual(self.jeito(valor, visto(150, 1400))['jeito'], 'palco')   # de perto demais: a imagem abre espaço
        self.assertEqual(self.jeito(valor, None)['jeito'], 'acima')               # ninguém na imagem

    def test_a_regua_fica_do_lado_vazio_sem_cobrir_o_rosto(self):
        medida = 'uma espada de 2 metros'
        esquerda = self.jeito(medida, visto(500, 800), ElaDeMentira(700, 200))
        self.assertEqual((esquerda['jeito'], esquerda['regua']['lado']), ('regua', 1))
        self.assertEqual(self.jeito(medida, visto(500, 800, 300.), ElaDeMentira(300, 200))['regua']['lado'], -1)
        # A pessoa toma a tela toda: o número vai para o cartão.
        self.assertNotEqual(self.jeito(medida, visto(500, 800), ElaDeMentira(540, 600))['jeito'], 'regua')

    def test_like_e_links_abrem_o_palco_e_dizem_onde_a_legenda_vai(self):
        for texto in ('deixa o like e se inscreva', 'o link do Discord tá na bio'):
            escolha = self.jeito(texto, visto(500, 900))
            self.assertEqual(escolha['jeito'], 'palco')
            self.assertTrue(.5 < escolha['legenda'] < .9)

    def test_os_modelos_de_like_nao_cobrem_o_rosto(self):
        cena = cena_de('curte , comenta , compartilha e se inscreve no canal')
        for modelo in cenas_like.BLOCOS:
            altura = cenas_like.altura_do_bloco(cena, modelo)
            onde = lambda *v, m=modelo: cenas.escolher({**cena, 'forma': m}, ElaDeMentira(), visto(*v), 10)   # noqa: E731
            peito = onde(150, 900)
            self.assertEqual((peito['forma'], peito['jeito']), (modelo, 'peito'))
            self.assertGreaterEqual(peito['y'] - altura / 2, 900)
            self.assertGreater(peito['legenda'] * 1920, peito['y'] + altura / 2 + 80)
            acima = onde(900, 1500)
            self.assertEqual(acima['jeito'], 'acima')
            self.assertLess(acima['y'] + altura / 2, 900)
            palco = onde(80, 1450)
            self.assertEqual(palco['jeito'], 'palco')
            self.assertGreater(cenas.PALCOS[modelo]['alto'] - cenas.SAI - altura, 60)   # cabe em cima da cabeça no palco
            self.assertEqual(cenas.escolher({**cena, 'forma': modelo}, None, None, 10)['jeito'], 'peito')
        # A coluna fica na esquerda e só troca se o rosto estiver lá.
        for x, lado in ((540., -1), (800., -1), (250., 1)):
            coluna = cenas.escolher({**cena, 'forma': 'coluna'}, ElaDeMentira(), visto(300, 900, x), 10)
            self.assertEqual((coluna['jeito'], coluna['lugar']['lado']), ('por_cima', lado))
            self.assertLess(coluna['lugar']['y'] + cenas_like.altura_da_coluna(cena), coluna['legenda'] * 1920 - 20)
        self.assertEqual(cenas.escolher({**cena, 'forma': 'reacoes'}, ElaDeMentira(), visto(300, 900, 250.), 10)['lados'], [False, True])

    def test_o_app_reveza_os_modelos_de_like(self):
        pedido = 'deixa o like e se inscreva no canal'
        def video(sobra, texto=pedido, quantas=8):   # noqa: E306
            achadas = [{**cena_de(texto), 'inicio': sobra + 20. * n} for n in range(quantas)] + [cena_de('paguei cinquenta reais nisso')]
            cenas.variar(achadas)
            return [c.get('forma') for c in achadas]
        formas = video(1.)
        self.assertIsNone(formas.pop())   # as outras cenas não mudam
        self.assertEqual((set(formas[:6]), formas[6:]), (set(cenas.REVEZA), formas[:2]))
        self.assertEqual(video(1.), video(1.))
        self.assertGreater(len({video(n / 7)[0] for n in range(30)}), 3)   # cada vídeo começa num
        # O cartão do vídeo não tem onde mostrar comentar e compartilhar.
        self.assertNotIn('video', {f for n in range(12) for f in video(n / 7, 'curte , comenta e compartilha', 3)})
        self.assertLessEqual(set(cenas.REVEZA), set(cenas.FORMAS['like']))

    def test_palcos_vizinhos_viram_um_so(self):
        palco = lambda a, b: {'jeito': 'palco', 'inicio': a, 'fim': b}   # noqa: E731
        grupos = cenas._juntar_palcos([palco(1., 3.), palco(3.5, 5.), palco(7., 8.), {'jeito': 'acima', 'inicio': 8.2, 'fim': 9.8}], 10.)
        self.assertEqual([len(g) for g in grupos], [2, 1, 1])
        self.assertEqual(grupos[0][0]['fim'], 3.5)      # a imagem não volta por um instante entre as duas
        self.assertEqual(grupos[-1][0]['fim'], 10.)     # acabaria junto com o vídeo: fica até o fim


class PecasTests(TestCase):
    def test_todas_as_pecas_se_desenham_do_comeco_ao_fim(self):
        capa = cenas._capa(cenas_pecas.Image.new('RGB', (1080, 1920), 'gray'), None)
        for idioma, textos in (('pt', ('deixa o like se inscreva no canal e ativa o sininho', 'de 100 reais por 50 reais', 'quase 2 mil fãs', '90% das pessoas',
                                       'uma espada de 2 metros e pouquinho')),
                               ('en', ('smash the like button and subscribe', 'it costs 50 dollars', 'he is 6 feet tall'))):
            for texto in textos:
                cena = cena_de(texto, idioma)
                vistos = set()
                for t in np.linspace(cena['inicio'], cena['fim'], 12):
                    if cena['tipo'] == 'like':
                        peca = cenas_pecas.cartao_do_video(cena, t, capa, .5)
                    else:
                        peca = cenas_pecas.cartao_do_numero(cena, t)
                    vistos.add(peca.size)
                    self.assertEqual(peca.mode, 'RGBA')
                self.assertEqual(len(vistos), 1, texto)   # o cartão não muda de tamanho enquanto o número conta

    def test_o_numero_so_aparece_inteiro_na_palavra(self):
        cena = cena_de('paguei cinquenta reais nisso')
        passo = cena['passos'][0]
        antes = cenas_pecas.cartao_do_numero(cena, passo['em'] - .05).tobytes()
        self.assertNotEqual(antes, cenas_pecas.cartao_do_numero(cena, passo['em'] + .4).tobytes())


class ModelosDeLikeTests(TestCase):
    """Os modelos que ficam por cima do vídeo, desenhados numa imagem lisa."""
    LUGAR = {'x': 132, 'y': 600., 'lado': -1}

    def desenhar(self, modelo, cena, t, sai=0.):
        imagem = cenas_pecas.Image.new('RGB', (1080, 1920), (70, 80, 90))
        rosto = cenas._rosto_redondo(cenas_pecas.Image.new('RGB', (904, 508), 'red'))
        if modelo == 'coluna':
            cenas_like.coluna(imagem, cena, t, self.LUGAR, rosto, sai)
        elif modelo == 'reacoes':
            for na_frente in (False, True):
                cenas_like.reacoes(imagem, cena, t, na_frente, sai)
        elif modelo == 'barra':
            cenas_like.barra(imagem, cena, t, 1370, rosto, sai)
        else:
            getattr(cenas_like, modelo)(imagem, cena, t, 1200, sai)
        return np.asarray(imagem).astype(int)

    MODELOS = ('coluna', 'avisos', 'barra', 'botao', 'reacoes')
    TUDO = 'curte , comenta , compartilha , se inscreve no canal e ativa o sininho'

    def test_nada_aparece_antes_da_palavra(self):
        """Um pouco antes de cada palavra, a tela é a mesma de quando aquele pedido só vem muito depois."""
        for modelo in self.MODELOS:
            cena = cena_de(self.TUDO)
            self.assertEqual([nome for _, nome in cenas_like.pedidos(cena)], ['gostei', 'comentar', 'compartilhar', 'inscrever', 'sino'])
            for n, (em, nome) in enumerate(cenas_like.pedidos(cena)):
                with self.subTest(modelo=modelo, pedido=nome):
                    depois = {**cena, **{outro: cena[outro] + 100 for _, outro in cenas_like.pedidos(cena)[n:]}}
                    antes = self.desenhar(modelo, cena, em - .13)
                    self.assertEqual(np.abs(antes - self.desenhar(modelo, depois, em - .13)).max(), 0)
                    if n == 0:
                        self.assertEqual(antes.std(axis=(0, 1)).max(), 0)   # a imagem lisa, sem nada
                    self.assertGreater(np.abs(self.desenhar(modelo, cena, em + .4) - self.desenhar(modelo, depois, em + .4)).max(), 60)
            self.assertEqual(self.desenhar(modelo, cena, cena['fim'], sai=1.).std(axis=(0, 1)).max(), 0)   # e no fim não sobra nada

    def test_so_o_que_foi_pedido_nos_dois_idiomas(self):
        for idioma, textos in (('pt', ('deixa o like', 'me segue', 'se inscreve')), ('en', ('smash the like button', 'follow me for more', 'like, comment, share, subscribe'))):
            for texto in textos:
                cena = cena_de(texto, idioma)
                for modelo in self.MODELOS:
                    self.assertGreater(self.desenhar(modelo, cena, cena['falou'] + .3).std(), 1, (modelo, texto))
                self.assertGreater(len(cenas_pecas.objetos(cena)), 1)

    def test_no_maximo_tres_avisos_na_tela(self):
        cena = cena_de(self.TUDO)
        base = 1200 + cenas_like.altura_do_bloco(cena, 'avisos') / 2
        for t in np.arange(cena['gostei'], cena['fim'], .1):
            # Embaixo do terceiro só pode haver a sombra dele, ou o que está indo embora.
            self.assertLess(np.abs(self.desenhar('avisos', cena, t)[round(base) + 60:] - (70, 80, 90)).max(), 75, t)
        self.assertEqual(cenas_like.altura_do_bloco(cena_de('curte , comenta , compartilha'), 'avisos'), cenas_like.altura_do_bloco(cena, 'avisos'))


@skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'), 'FFmpeg/ffprobe ausentes')
class VideoTests(TestCase):
    """Um vídeo em que cada quadro tem o próprio número na cor do canto: dá para ver se algum faltou ou mudou de lugar."""
    TAXA, QUADROS = 10, 60

    @classmethod
    def setUpClass(cls):
        pasta = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        cls.addClassCleanup(pasta.cleanup)
        cls.video = Path(pasta.name) / 'takes.mp4'
        cru = b''.join(bytes([20 + 3 * n]) * (108 * 192) for n in range(cls.QUADROS))
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'gray', '-s', '108x192', '-r', str(cls.TAXA), '-i', '-',
                        '-f', 'lavfi', '-i', f'sine=duration={cls.QUADROS / cls.TAXA}', '-vf', 'scale=1080:1920:out_color_matrix=bt709:out_range=tv',
                        '-c:v', 'libx264', '-preset', 'ultrafast', '-crf', '4', '-pix_fmt', 'yuv420p', '-colorspace', 'bt709', '-color_primaries', 'bt709',
                        '-color_trc', 'bt709', '-color_range', 'tv', '-c:a', 'aac', str(cls.video)], input=cru, check=True, capture_output=True, timeout=120)

    def setUp(self):
        pasta = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(pasta.cleanup)
        self.pasta = Path(pasta.name)
        self.destino = self.pasta / 'com_cenas.mp4'

    def cinzas(self, video):
        """O cinza do meio da última linha de cada quadro, longe das cenas de número sem ninguém na imagem."""
        cru = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(video), '-vf', 'crop=64:16:500:1896,scale=1:1,format=gray', '-f', 'rawvideo', '-'],
                             check=True, capture_output=True, timeout=60).stdout
        return np.frombuffer(cru, np.uint8).astype(int)

    def colocar(self, achadas, **resto):
        # Sem o modelo da pessoa: aqui interessa o vídeo, e a imagem é lisa.
        with patch('core.cenas.pessoa.preparar', side_effect=OSError('sem o modelo')), patch('core.cenas.registro.aviso'):
            return cenas.colocar(self.video, self.destino, achadas, self.QUADROS / self.TAXA, self.pasta, CONFIG, resto.pop('execucao', Execucao()), **resto)

    def test_nenhum_quadro_falta_nem_anda_e_o_som_e_o_mesmo(self):
        palavras = fala('isso custa 50 reais', .6)
        achadas = cenas_fala.achar(palavras, 'pt', self.QUADROS / self.TAXA)
        andou = []
        prontas = self.colocar(achadas, avisar=lambda feitas, parte: andou.append((feitas, round(parte, 6))))
        self.assertEqual((len(prontas), prontas[0]['jeito']), (1, 'acima'))
        json.dumps(prontas)   # vai para a base da Revisão
        self.assertEqual((andou, andou[-1]), (sorted(andou), (1, 1.)))
        antes, depois = self.cinzas(self.video), self.cinzas(self.destino)
        self.assertEqual(len(depois), self.QUADROS)
        self.assertLess(np.abs(antes - depois).max(), 3)   # de um quadro para o seguinte são 3
        self.assertLess(np.abs((antes - depois).mean()), .5)
        som = [subprocess.run(['ffmpeg', '-v', 'error', '-i', str(v), '-map', '0:a', '-c', 'copy', '-f', 'md5', '-'], check=True, capture_output=True,
                              timeout=60).stdout for v in (self.video, self.destino)]
        self.assertEqual(*som)
        # O trecho redesenhado fica guardado: o mesmo pedido não desenha nada, e o vídeo sai igual.
        trecho = [p.read_bytes() for p in self.pasta.glob('cena_*.mp4')]
        self.assertEqual(len(trecho), 1)
        self.assertFalse((self.pasta / 'parcial.mp4').exists())
        with patch('core.cenas._gravar_janela', side_effect=AssertionError('desenhou de novo')):
            self.assertEqual(self.colocar(achadas), prontas)
        self.assertEqual(self.cinzas(self.destino).tolist(), depois.tolist())
        # Outro número é outro desenho; os trechos de antes ficam por perto, só os últimos.
        for n in range(cenas.GUARDADOS + 2):
            with patch('core.cenas._gravar_janela', lambda video, desenho, a, b, taxa, saida, *_: Path(saida).write_bytes(trecho[0])):
                self.colocar([{**achadas[0], 'passos': [{**achadas[0]['passos'][0], 'valor': 60 + n}]}])
        self.assertEqual(len(list(self.pasta.glob('cena_*.mp4'))), cenas.GUARDADOS + 1)

    def test_a_foto_de_perfil_nova_so_refaz_as_cenas_que_mostram_o_canal(self):
        cor = cenas_pecas.Image.new
        for frase, refaz in (('eu sou o Denis', 1), ('isso custa 50 reais', 0)):
            palavras, desenhadas = fala(frase, .6), []

            def gravar(video, desenho, a, b, taxa, saida, *_, desenhadas=desenhadas):
                desenhadas.append(desenho.rosto.getpixel((160, 160)) if desenho.rosto else None)
                Path(saida).write_bytes(b'x')
            with patch('core.cenas._gravar_janela', gravar), patch('core.cenas._encaixar_no_video'):
                for foto in ('red', 'red', 'blue'):
                    self.colocar(cenas_fala.achar(palavras, 'pt', self.QUADROS / self.TAXA), perfil=cor('RGBA', (320, 320), foto))
            self.assertEqual(len(desenhadas), 1 + refaz, frase)
            if refaz:
                self.assertEqual(desenhadas, [(255, 0, 0, 255), (0, 0, 255, 255)])

    def test_a_cena_aparece_so_na_hora_dela(self):
        achadas = cenas_fala.achar(fala('deixa o like no vídeo', .8), 'pt', self.QUADROS / self.TAXA)
        cena, = self.colocar(achadas)

        def quadro(video, t):
            cru = subprocess.run(['ffmpeg', '-v', 'error', '-ss', f'{t + .01}', '-i', str(video), '-frames:v', '1', '-vf', 'scale=108:192,format=gray',
                                  '-f', 'rawvideo', '-'], check=True, capture_output=True, timeout=60).stdout
            return np.frombuffer(cru, np.uint8).astype(int)
        muda = lambda t: np.abs(quadro(self.video, t) - quadro(self.destino, t)).max()   # noqa: E731
        self.assertGreater(muda(cena['gostei'] + .4), 60)
        self.assertLessEqual(muda(cena['fim'] + .2), 4)

    def test_cancelar_para_e_nao_deixa_o_video(self):
        execucao = Execucao()

        def avisar(feitas, parte):
            if parte > .6:
                execucao.cancelamento.set()
        with self.assertRaises(PipelineCancelado):
            self.colocar(cenas_fala.achar(fala('isso custa 50 reais', .6), 'pt', 6.), execucao=execucao, avisar=avisar)
        self.assertFalse(self.destino.exists())

    def test_quem_aparece_depois_do_corte_de_camera_nao_tira_a_regua(self):
        class Dela(ElaDeMentira):
            def medir(self, a, b):
                # Outra pessoa, mais alta, entra no lugar da primeira no quadro 40.
                return {'topo': np.r_[np.full(40 - a, 450.), np.full(max(0, b - 40), 150.)][:b - a], 'queixo': np.full(b - a, 700.), 'x': np.full(b - a, 760.)}
        achadas = cenas_fala.achar(fala('uma espada de 2 metros e pouquinho', 1.), 'pt', self.QUADROS / self.TAXA)
        for corte, jeito, fim in ((40, 'regua', 4.), (24, None, None)):
            with self.subTest(corte=corte), patch('core.cenas.pessoa.preparar'), patch('core.cenas.Pessoa', lambda *_: Dela(760, 200)), \
                    patch('core.cenas.Camera', lambda *_: SimpleNamespace(corte=corte)), patch('core.cenas.Desenho'), \
                    patch('core.cenas._gravar_janela', lambda video, desenho, a, b, taxa, saida, *_: Path(saida).write_bytes(b'')), \
                    patch('core.cenas._encaixar_no_video'):
                cena, = cenas.colocar(self.video, self.destino, achadas, self.QUADROS / self.TAXA, self.pasta, CONFIG, Execucao())
            if jeito:
                self.assertEqual((cena['jeito'], cena['fim'], cena['corta']), (jeito, fim, True))   # a régua sai junto com o lugar em que estava
            else:   # não daria tempo de ler: o número vai para o cartão, que não depende do lugar
                self.assertNotEqual(cena['jeito'], 'regua')
                self.assertGreater(cena['fim'], 4.)

    def test_a_camera_que_anda_leva_a_regua_e_o_corte_a_encerra(self):
        """Uma textura que anda 6 px por quadro para a direita e muda de vez no quadro 30."""
        rng, quadros = np.random.default_rng(1), []
        for _ in range(2):
            textura = cenas_pecas.Image.fromarray(rng.integers(0, 255, (48, 60), np.uint8)).resize((1500, 1920), cenas_pecas.Image.BICUBIC)
            quadros.append(np.asarray(textura))
        video = self.pasta / 'anda.mp4'
        cru = b''.join(np.ascontiguousarray(quadros[n >= 30][:, 400 - 6 * n:1480 - 6 * n]).tobytes() for n in range(self.QUADROS))
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'gray', '-s', '1080x1920', '-r', str(self.TAXA), '-i', '-',
                        '-c:v', 'libx264', '-preset', 'ultrafast', '-pix_fmt', 'yuv420p', str(video)], input=cru, check=True, capture_output=True, timeout=120)
        executar = lambda comando: subprocess.run(comando, stdout=subprocess.PIPE, check=False)   # noqa: E731
        camera = cenas.Camera(str(video), Fraction(self.TAXA), 5, 45, 15, None, executar)
        self.assertEqual(camera.corte, 30)
        for q in (8, 15, 25):
            (x, y), escala = camera.ponto(q, 300, 900)
            self.assertAlmostEqual(x, 300 + 6 * (q - 15), delta=4)
            self.assertAlmostEqual(y, 900, delta=4)
            self.assertAlmostEqual(escala, 1, delta=.02)
