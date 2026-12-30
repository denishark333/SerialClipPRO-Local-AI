"""Modo Livre: trocar, corrigir e tirar as cenas do vídeo pronto, com o resto do corte como estava."""
import io
import json
from contextlib import ExitStack
from pathlib import Path
import tempfile
import threading
from unittest import TestCase
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient
from PIL import Image

from core import cenas, cenas_fala, cenas_like, cenas_troca, execution, review
from core.erros import ErroEsperado
from core.livre import ErroLivre, Livre
from core.textos import tr

FALA = 'deixa o like no vídeo . paguei 15 reais nesse jogo . o link do Discorde tá na descrição'
CONFIG = {'enquadramento_vertical': 'preencher'}


def imagem(tamanho=(400, 300), formato='JPEG', cor='red', **mais):
    saida = io.BytesIO()
    Image.new('RGBA' if formato == 'PNG' else 'RGB', tamanho, cor).save(saida, formato, **mais)
    return saida.getvalue()


class Base(TestCase):
    """Um vídeo pronto de 12 s com três cenas, sem renderizar nada: o que o motor e a Revisão receberam fica anotado."""

    def setUp(self):
        self.pilha = ExitStack()
        self.addCleanup(self.pilha.close)
        self.raiz = Path(self.pilha.enter_context(tempfile.TemporaryDirectory(ignore_cleanup_errors=True)))
        (self.raiz / 'finais').mkdir()
        for alvo, valor in (('core.review.DATA_DIR', self.raiz), ('core.review.ROOT', self.raiz / 'cache_revisao'), ('core.review.PASTA_DESTINO', str(self.raiz / 'finais')),
                            ('core.review.PASTA_EXPORTADOS', str(self.raiz / 'exportados')), ('core.livre.PASTA_DESTINO', str(self.raiz / 'finais')),
                            ('core.livre._fotografar', lambda caminho, duracao, destino, instante=1.: Path(destino).write_text(f'{instante:.2f}')),
                            ('core.cenas_troca.cenas.colocar', self.colocar), ('core.cenas_troca.review.aplicar', self.aplicar),
                            ('core.cenas_troca._aproveitar_o_recorte', lambda *_: None), ('core.interface.idioma', lambda: 'pt-BR')):
            self.pilha.enter_context(patch(alvo, valor))
        palavras = [{'word': p, 'start': 1 + n * .5, 'end': 1.4 + n * .5} for n, p in enumerate(FALA.split())]
        self.achadas = cenas_fala.achar(palavras, 'pt', 12.)
        self.assertEqual([c['tipo'] for c in self.achadas], ['like', 'valor', 'links'])
        prontas = [{**c, 'forma': forma, 'jeito': 'palco', 'legenda': .6} for c, forma in zip(self.achadas, ('video', 'numero', 'fichas'), strict=True)]
        guardada, trecho = self.raiz / 'cenas', self.raiz / 'com_cenas.mp4'
        guardada.mkdir()
        trecho.write_bytes(b'com cenas')
        (guardada / cenas_troca.LIMPO).write_bytes(b'limpo')
        lista = cenas_troca.guardar(guardada, self.achadas, prontas, [4.], 12., CONFIG)
        self.base = review.guardar(dict(trecho_path=str(trecho), duracao=12., palavras=palavras, cenas=prontas, pasta_cenas=str(guardada)), 'corte_1.mp4', CONFIG, None,
                                   1080, 1920, 's')
        (self.raiz / 'finais' / 'corte_1.mp4').write_bytes(b'v')
        self.colocadas, self.aplicadas, self.no_meio = [], [], None
        self.livre = Livre(self.raiz / 'livre')
        self.livre._carregar()
        self.livre._pronto = {'corte': 'corte_1.mp4', 'base': self.base, 'duracao': 12., 'silencio': 1., 'takes': 1, 'cenas': [cenas_troca.para_a_tela(c) for c in lista]}
        self.livre.pasta.mkdir()

    def colocar(self, video, destino, cenas, duracao, pasta, config, execucao, cortes, avisar, perfil):
        self.assertEqual((Path(video).read_bytes(), duracao, config, cortes), (b'limpo', 12., CONFIG, [4.]))
        self.colocadas.append(cenas)
        avisar(0, .5)
        if self.no_meio:
            self.no_meio()
        execucao.verificar()
        Path(destino).write_bytes(b'novo')
        return [{**c, 'jeito': 'acima', 'legenda': None} for c in cenas]

    def aplicar(self, identificador, legendas, revisao, com_cenas):
        self.assertEqual(len(legendas) > 0, True)
        video, cenas = com_cenas
        self.aplicadas.append((Path(video).read_bytes(), [c['forma'] for c in cenas]))
        dados = review.carregar(identificador)
        self.assertEqual(dados['revisao'], revisao)
        (review.pasta(identificador) / 'dados.json').write_text(json.dumps({**dados, 'revisao': revisao + 1, 'cenas': cenas}), encoding='utf-8')

    def trocar(self, *dados, **mais):
        self.assertTrue(self.livre.trocar(*dados, **mais))
        self.livre.refazer()
        self.assertFalse(execution.operacao_em_andamento())
        return self.livre.estado()['pronto']

    def formas(self):
        return [c['forma'] for c in cenas_troca.ler(self.base)['cenas']]


class TrocarTests(Base):
    def test_tirar_deixa_as_outras_e_a_cena_pode_voltar(self):
        antes = self.livre.estado()['pronto']
        self.assertEqual((antes['trocavel'], antes['mudando'], antes['versao'], [c['forma'] for c in antes['cenas']]), (True, None, 0, ['video', 'numero', 'fichas']))
        self.assertNotIn('base', antes)
        pronto = self.trocar(1, 'nenhuma')
        self.assertEqual([c['forma'] for c in pronto['cenas']], ['video', 'nenhuma', 'fichas'])
        self.assertEqual((pronto['cenas'][1]['volta'], pronto['versao'], pronto['erro']), ('numero', 1, ''))
        self.assertEqual(self.aplicadas, [(b'novo', ['video', 'fichas'])])
        self.assertEqual(self.livre.miniatura_da_cena(1).read_text(), f"{self.achadas[1]['falou'] + .1:.2f}")
        self.trocar(1, pronto['cenas'][1]['volta'])
        self.assertEqual(self.formas(), ['video', 'numero', 'fichas'])
        self.assertEqual(Livre(self.raiz / 'livre').estado()['pronto']['versao'], 2)   # o app abre de novo com a lista de agora

    def test_um_video_de_antes_aceita_os_modelos_novos_de_like(self):
        arquivo = review.pasta(self.base) / 'cenas' / cenas_troca.ARQUIVO
        guardado = json.loads(arquivo.read_text(encoding='utf-8'))
        guardado['cenas'][0].update(formas=['video', 'objetos', 'foto'])
        for campo in ('comentar', 'compartilhar'):
            guardado['cenas'][0].pop(campo)
        arquivo.write_text(json.dumps(guardado), encoding='utf-8')
        self.livre._pronto['cenas'][0]['formas'] = ['video', 'objetos', 'foto']
        self.assertEqual(self.livre.estado()['pronto']['cenas'][0]['formas'], list(cenas.FORMAS['like']))
        self.trocar(0, 'barra')
        self.assertEqual(self.formas(), ['barra', 'numero', 'fichas'])
        self.assertEqual([nome for _, nome in cenas_like.pedidos(self.colocadas[-1][0])], ['gostei'])

    def test_sem_nenhuma_cena_volta_o_video_limpo(self):
        for numero in range(3):
            self.trocar(numero, 'nenhuma')
        self.assertEqual((len(self.colocadas), self.aplicadas[-1]), (2, (b'limpo', [])))
        self.assertEqual([p.name for p in (review.pasta(self.base) / 'cenas').glob('com_*')], [])

    def test_corrige_o_numero_e_o_nome_que_ouviu_errado(self):
        self.trocar(1, 'numero', {'numero0': '1.550,5'})
        self.trocar(2, 'fichas', {'link0': '  Meu   Discord '})
        numero, links = self.colocadas[-1][1:]
        self.assertEqual((cenas_fala.escrever(numero['passos'][0]), links['itens'][0]['texto']), ('R$ 1.550,5', 'Meu Discord'))
        self.assertEqual(numero['passos'][0]['em'], self.achadas[1]['passos'][0]['em'])   # na mesma palavra
        for textos, frase in (({'numero0': 'dois'}, 'livre.numero_invalido'), ({'numero0': '0'}, 'livre.numero_invalido'), ({'numero0': ''}, 'livre.numero_invalido')):
            with self.assertRaisesRegex(ErroLivre, tr(frase)[:20]):
                self.livre.trocar(1, 'numero', textos)
        with self.assertRaisesRegex(ErroLivre, tr('livre.nome_vazio')[:20]):
            self.livre.trocar(2, 'fichas', {'link0': ' '})
        self.assertFalse(execution.operacao_em_andamento())

    def test_o_item_corrigido_numa_cena_vale_na_lista_toda(self):
        palavras = [{'word': p, 'start': 1 + n * .4, 'end': 1.35 + n * .4} for n, p in enumerate('Primeiro, luz de frente. Segundo, celular em pé. E terceiro, falas curtas.'.split())]
        lista = cenas_fala.achar(palavras, 'pt', 12.)
        self.assertEqual([len(c['itens']) for c in lista], [1, 2, 3])
        nova = cenas_troca.com_a_nova([self.achadas[0], *lista], 2, cenas_fala.corrigir(lista[1], {'item0': 'Luz no rosto'}))
        self.assertEqual([[i['texto'] for i in c['itens']] for c in nova[1:]],
                         [['Luz no rosto'], ['Luz no rosto', 'Celular em pé'], ['Luz no rosto', 'Celular em pé', 'Falas curtas']])
        self.assertEqual((nova[0], lista[0]['itens'][0]['texto']), (self.achadas[0], 'Luz de frente'))   # as outras cenas e a lista de antes não mudam

    def test_so_aceita_o_que_serve_para_a_cena(self):
        for dados, frase in (((0, 'regua'), 'livre.cena_forma'), ((0, 'foto'), 'livre.sem_foto'), ((0, 'foto', None, 'foto_que_sumiu.jpg'), 'livre.sem_foto'),
                             ((0, 'foto', None, '../dados.json'), 'livre.sem_foto'), ((9, 'video'), 'livre.cena_ausente'), ((-1, 'video'), 'livre.cena_ausente')):
            with self.subTest(dados=dados), self.assertRaisesRegex(ErroLivre, tr(frase)[:20]):
                self.livre.trocar(*dados)
        self.assertEqual(self.colocadas, [])

    def test_mudar_de_ideia_no_meio_vale_a_ultima_escolha(self):
        def outra():
            self.no_meio = None
            estado = self.livre.estado()['pronto']
            self.assertEqual((estado['mudando'], estado['cenas'][0]['forma']), ({'cena': 0, 'salvando': False, 'pct': 30}, 'nenhuma'))
            self.assertFalse(self.livre.trocar(2, 'objetos'))    # quem já está refazendo cuida dela
            with self.assertRaisesRegex(ErroLivre, tr('livre.refazendo')[:20]):
                self.livre.voltar()
        self.no_meio = outra
        self.trocar(0, 'nenhuma')
        self.assertEqual(self.formas(), ['nenhuma', 'numero', 'objetos'])
        self.assertEqual(self.aplicadas, [(b'novo', ['numero', 'objetos'])])   # um vídeo só

    def test_voltar_atras_no_meio_nao_refaz_nada(self):
        def desfazer():
            self.no_meio = None
            self.livre.trocar(0, 'video')
        self.no_meio = desfazer
        self.assertEqual(self.trocar(0, 'nenhuma')['versao'], 0)
        self.assertEqual((self.aplicadas, self.formas()), ([], ['video', 'numero', 'fichas']))

    def test_se_nao_der_certo_o_video_e_a_lista_ficam_como_estavam(self):
        for falha, frase in ((OSError('disco'), tr('livre.cena_falhou')), (ErroEsperado('O vídeo está aberto em outro programa.'), 'O vídeo está aberto em outro programa.')):
            def quebrar(erro=falha):
                raise erro
            self.no_meio = quebrar
            with patch('core.livre.registro.erro'):
                pronto = self.trocar(0, 'objetos')
            self.assertEqual((pronto['erro'], [c['forma'] for c in pronto['cenas']], pronto['mudando']), (frase, ['video', 'numero', 'fichas'], None))
        self.no_meio = None
        self.assertEqual(self.trocar(0, 'objetos')['erro'], '')

    def test_espera_o_app_ficar_livre(self):
        execucao = execution.reservar_execucao()
        try:
            with self.assertRaisesRegex(ErroLivre, tr('revisao.aguarde')[:20]):
                self.livre.trocar(0, 'nenhuma')
        finally:
            execution.finalizar_execucao(execucao)
        self.assertIsNone(self.livre.estado()['pronto']['mudando'])

    def test_video_de_antes_ou_sem_a_base_nao_oferece_troca(self):
        (review.pasta(self.base) / 'cenas' / cenas_troca.LIMPO).unlink()
        self.assertFalse(self.livre.estado()['pronto']['trocavel'])
        with self.assertRaisesRegex(ErroLivre, tr('livre.cena_sem_base')[:20]):
            self.livre.trocar(0, 'nenhuma')
        self.livre._pronto['base'], self.livre._visto = 'f' * 32, None
        self.assertEqual((self.livre.estado()['situacao'], self.livre.estado()['pronto']['trocavel']), ('pronto', False))

    def test_a_edicao_muda_os_tempos_da_lista(self):
        dados = review.carregar(self.base)
        inicio = self.achadas[1]['inicio']   # o corte passa a começar no número: o like ficou para trás
        (review.pasta(self.base) / 'dados.json').write_text(json.dumps({**dados, 'inicio_corte': inicio, 'revisao': 3}), encoding='utf-8')
        pronto = self.livre.estado()['pronto']
        self.assertEqual((pronto['versao'], round(pronto['duracao'], 3)), (3, round(12 - inicio, 3)))
        self.assertTrue(pronto['cenas'][0]['fora'])
        self.assertAlmostEqual(pronto['cenas'][1]['inicio'], 0)
        self.assertAlmostEqual(pronto['cenas'][2]['falou'], self.achadas[2]['falou'] - inicio, places=2)


class FotoTests(Base):
    def test_a_foto_entra_de_pe_e_fica_guardada_com_a_cena(self):
        de_lado = Image.Exif()
        de_lado[0x0112] = 6   # o celular grava deitada e anota que é em pé
        nome = self.livre.guardar_foto(imagem((3000, 2000), exif=de_lado))
        self.trocar(0, 'foto', None, nome)
        cena = self.colocadas[-1][0]
        self.assertEqual((cena['medidas'], Path(cena['foto']).is_file()), ([933, 1400], True))
        self.trocar(0, 'video')
        self.assertNotIn('foto', self.colocadas[-1][0])
        self.trocar(0, 'foto')   # a mesma foto continua à mão
        self.assertEqual(Path(self.colocadas[-1][0]['foto']).name, nome)

    def test_o_transparente_vira_branco(self):
        nome = self.livre.guardar_foto(imagem(formato='PNG', cor=(255, 0, 0, 0)))
        with Image.open(review.pasta(self.base) / 'cenas' / nome) as foto:
            self.assertGreater(min(foto.getpixel((200, 150))), 250)

    def test_o_que_nao_e_foto_e_recusado(self):
        gif = io.BytesIO()
        Image.new('RGB', (50, 50)).save(gif, 'GIF')
        for conteudo in (b'', b'nada', gif.getvalue(), imagem((900, 40)), imagem((9000, 9000)), imagem()[:400]):
            with self.assertRaisesRegex(ErroLivre, tr('livre.foto_invalida')[:20]):
                self.livre.guardar_foto(conteudo)
        with patch.object(cenas_troca, 'MAXIMO_DA_FOTO', 10), self.assertRaises(ErroLivre):
            self.livre.guardar_foto(imagem())
        self.assertEqual(list((review.pasta(self.base) / 'cenas').glob('foto*')), [])


class RotasTests(Base):
    def setUp(self):
        super().setUp()
        from api import livre as rotas
        self.pilha.enter_context(patch.object(rotas, 'livre', self.livre))
        app = FastAPI()
        app.include_router(rotas.router)
        self.client = TestClient(app)

    def test_a_api_conhece_todas_as_formas(self):
        from api.livre import Cena
        self.assertEqual({f for deles in cenas.FORMAS.values() for f in deles} | {cenas_troca.NENHUMA}, set(Cena.model_fields['forma'].annotation.__args__))

    def test_troca_mostra_e_recebe_a_foto(self):
        resposta = self.client.post('/livre/cenas/0', json={'forma': 'nenhuma'})
        self.assertEqual((resposta.status_code, resposta.json()['pronto']['mudando']['cena']), (200, 0))
        self.assertEqual(self.client.get('/livre').json()['pronto']['cenas'][0]['forma'], 'nenhuma')
        self.assertEqual(self.client.post('/livre/cenas/1', json={'forma': 'numero', 'textos': {'numero0': 'x'}}).json()['detail'], tr('livre.numero_invalido'))
        for errado in ({'forma': 'outra'}, {}, {'forma': 'foto', 'foto': '../dados.json'}):
            self.assertEqual(self.client.post('/livre/cenas/1', json=errado).status_code, 422, errado)
        nome = self.client.post('/livre/fotos', content=imagem()).json()['foto']
        self.assertEqual(self.client.post('/livre/fotos', content=b'nada').status_code, 409)
        with patch('core.cenas_troca.cenas.amostra', return_value=Image.new('RGB', (1080, 1920), 'blue')) as amostra, \
                patch('core.cenas_troca.perfil.redonda', return_value='a foto do canal'):
            resposta = self.client.post('/livre/cenas/1/amostra', json={'forma': 'foto', 'foto': nome})
        self.assertEqual((resposta.headers['content-type'], Image.open(io.BytesIO(resposta.content)).size), ('image/jpeg', (360, 640)))
        self.assertEqual((Path(amostra.call_args[0][1]['foto']).name, amostra.call_args[0][-1]), (nome, 'a foto do canal'))
        self.assertEqual(self.formas()[1], 'numero')   # ver não muda nada

    def test_o_app_continua_respondendo_enquanto_o_video_e_refeito(self):
        chegou, segue = threading.Event(), threading.Event()
        self.no_meio = lambda: (chegou.set(), segue.wait(10))
        self.assertTrue(self.livre.trocar(0, 'objetos'))
        fio = threading.Thread(target=self.livre.refazer)
        fio.start()
        self.assertTrue(chegou.wait(10))
        self.assertEqual(self.client.get('/livre').json()['pronto']['mudando']['pct'], 30)
        self.assertEqual(self.client.post('/livre/montar', json={}).status_code, 409)
        segue.set()
        fio.join(10)
        self.assertEqual(self.formas()[0], 'objetos')
