"""Modo Livre: a lista de takes, a montagem dentro da execução do Pipeline e as rotas."""
import json
import shutil
import subprocess
import tempfile
from pathlib import Path
from unittest import TestCase, skipUnless
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient

from core import execution, livre as modulo
from core.erros import ErroEsperado
from core.livre import ErroLivre, Livre
from core.resultado import CANCELADO, CONCLUIDO, FALHOU, Resultado
from core.textos import tr

MEDIDAS = {'duracao': 10., 'largura': 1080, 'altura': 1920, 'fps': 30.}


class Base(TestCase):
    def setUp(self):
        pasta = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(pasta.cleanup)
        self.pasta = Path(pasta.name) / 'livre'
        self.prontos = Path(pasta.name) / 'prontos'
        self.prontos.mkdir()
        self.medidas = dict(MEDIDAS)
        self.executar = lambda execucao, preparar, idioma: Resultado(CONCLUIDO, ['corte_1.mp4'])
        for troca in (patch('core.interface.idioma', return_value='pt-BR'), patch('core.livre._medir', lambda caminho: dict(self.medidas)),
                      patch('core.livre._fotografar', lambda caminho, duracao, destino: Path(destino).write_bytes(b'jpg')),
                      patch('core.livre.PASTA_DESTINO', str(self.prontos))):
            troca.start()
            self.addCleanup(troca.stop)
        self.livre = self.abrir()

    def abrir(self):
        return Livre(self.pasta, lambda *dados: self.executar(*dados))

    def subir(self, *nomes, livre=None):
        livre = livre or self.livre
        for nome in nomes:
            provisorio = livre.abrir_envio('.mp4')
            provisorio.write_bytes(nome.encode())
            estado = livre.guardar(provisorio, nome)
        return estado

    def nomes(self, livre=None):
        return [take['nome'] for take in (livre or self.livre).estado()['takes']]


class ListaTests(Base):
    def test_os_takes_entram_na_ordem_e_voltam_ao_reabrir_o_app(self):
        self.subir('a.mp4', 'b.mp4', 'c.mp4')
        ids = [take['id'] for take in self.livre.estado()['takes']]
        self.livre.ordenar([ids[2], ids[0], 'nao-existe', ids[2]])   # o que ficou de fora vai para o fim
        self.assertEqual(self.nomes(), ['c.mp4', 'a.mp4', 'b.mp4'])
        self.assertEqual(self.nomes(self.abrir()), ['c.mp4', 'a.mp4', 'b.mp4'])
        self.assertEqual(self.livre.miniatura(ids[0]).read_bytes(), b'jpg')
        self.assertIsNone(self.livre.miniatura('../livre'))

    def test_tirar_apaga_a_copia_e_a_miniatura(self):
        self.subir('a.mp4', 'b.mp4')
        primeiro = self.livre.estado()['takes'][0]['id']
        self.livre.tirar(primeiro)
        self.assertEqual(self.nomes(), ['b.mp4'])
        self.assertEqual([p for p in self.pasta.iterdir() if primeiro in p.name], [])
        with self.assertRaises(ErroLivre):
            self.livre.tirar(primeiro)
        self.livre.tirar()
        self.assertEqual([p.name for p in self.pasta.iterdir()], ['livre.json'])

    def test_arquivo_que_nao_serve_nao_deixa_sobra(self):
        self.medidas['duracao'] = 700.
        with self.assertRaises(ErroLivre) as erro:
            self.subir('live.mp4')
        self.assertIn('live.mp4 tem 11:40', str(erro.exception))
        self.assertEqual(list(self.pasta.iterdir()), [])

    def test_lista_cheia_recusa_antes_de_receber(self):
        with patch('core.livre.MAXIMO_TAKES', 2):
            self.subir('a.mp4', 'b.mp4')
            with self.assertRaises(ErroLivre):
                self.livre.abrir_envio('.mp4')

    def test_sem_espaco_a_frase_e_a_do_disco(self):
        with patch('core.livre.conferir_espaco', side_effect=ErroEsperado('Pouco espaço')):
            with self.assertRaisesRegex(ErroLivre, 'Pouco espaço'):
                self.livre.abrir_envio('.mp4', 10)

    def test_reabrir_tira_da_lista_o_take_sem_arquivo_e_apaga_o_envio_pela_metade(self):
        self.subir('a.mp4', 'b.mp4')
        guardados = json.loads(self.livre.arquivo.read_text('utf-8'))['takes']
        (self.pasta / guardados[0]['arquivo']).unlink()
        (self.pasta / 'meio.mp4.parcial').write_bytes(b'x')
        self.assertEqual(self.nomes(self.abrir()), ['b.mp4'])
        self.assertFalse((self.pasta / 'meio.mp4.parcial').exists())

    def test_lista_estragada_comeca_vazia(self):
        self.pasta.mkdir()
        for texto in ('{', '[]', '{"versao": 1, "takes": [{"id": 1}, 3], "pronto": []}'):
            self.livre.arquivo.write_text(texto, 'utf-8')
            self.assertEqual(self.abrir().estado()['takes'], [])


class MontagemTests(Base):
    def montar(self, lista=None):
        execucao = execution.Execucao()
        self.livre.montar(self.livre.comecar(execucao) if lista is None else lista, execucao, 'pt')
        return self.livre.estado()

    def test_pronto_aponta_o_corte_da_galeria(self):
        def executar(execucao, preparar, idioma):
            self.assertEqual((self.livre.estado()['situacao'], idioma), ('montando', 'pt'))
            for acao in (self.livre.tirar, lambda: self.livre.ordenar([]), lambda: self.livre.abrir_envio('.mp4'), self.livre.voltar,
                         lambda: self.livre.comecar(execucao)):
                self.assertRaises(ErroLivre, acao)   # montando, a lista fica como está
            (self.prontos / 'corte_1.mp4').write_bytes(b'v')
            return Resultado(CONCLUIDO, ['corte_1.mp4'])
        self.executar = executar
        self.subir('a.mp4')
        estado = self.montar()
        self.assertEqual((estado['situacao'], estado['pronto']['corte']), ('pronto', 'corte_1.mp4'))
        self.assertEqual(self.abrir().estado()['situacao'], 'pronto')   # continua lá ao reabrir o app
        (self.prontos / 'corte_1.mp4').unlink()                         # excluído na Galeria: volta aos takes
        self.assertEqual(self.livre.estado()['situacao'], 'parado')

    def test_voltar_guarda_os_takes(self):
        (self.prontos / 'corte_1.mp4').write_bytes(b'v')
        self.subir('a.mp4')
        self.montar()
        self.assertEqual((self.livre.voltar()['situacao'], self.nomes()), ('parado', ['a.mp4']))

    def test_falha_mostra_a_frase_e_cancelar_nao_mostra_nada(self):
        self.subir('a.mp4')
        self.executar = lambda *_: Resultado(FALHOU, [], 'video', 'Sem áudio')
        self.assertEqual((self.montar()['situacao'], self.livre.estado()['erro']), ('parado', 'Sem áudio'))
        self.executar = lambda *_: Resultado(CANCELADO, [])
        self.assertEqual(self.montar()['erro'], '')
        with patch('core.livre.registro.erro'):
            self.executar = lambda *_: 1 / 0
            self.assertEqual(self.montar()['erro'], tr('api.erro_inesperado'))
        self.subir('b.mp4')
        self.assertEqual(self.livre.estado()['erro'], '')

    def test_sem_takes_nao_comeca(self):
        with self.assertRaises(ErroLivre):
            self.livre.comecar(execution.Execucao())

    def preparar(self, ficam, duracao=10.):
        """Roda só o que o Pipeline chama, com o som e a junção trocados; devolve (o que ele recebe, o que foi anotado)."""
        self.medidas['duracao'] = duracao
        self.subir('a.mp4', 'b.mp4')
        execucao, feito = execution.Execucao(), {}
        with patch('core.livre.takes.ouvir', side_effect=ficam), patch('core.livre.atualizar_estado'), \
                patch('core.livre.takes.juntar', return_value={'duracao': 9., 'emendas': [4.]}) as juntar:
            volta = self.livre._preparar(self.livre.comecar(execucao), str(self.pasta), execucao, feito)
        return volta, feito, juntar

    def test_o_pipeline_recebe_um_video_so(self):
        (video, trechos, emendas), feito, juntar = self.preparar([([(1, 3), (5, 7)], 's0'), ([(2, 7)], 's1')])
        self.assertEqual((Path(video).name, trechos, emendas), ('takes.mp4', [{'inicio': 0., 'fim': 9.}], [4.]))
        self.assertEqual(feito, {'duracao': 9., 'silencio': 11., 'takes': 2})
        ouvidos, fps = juntar.call_args.args[:2]
        self.assertEqual((fps, [quadros for _, quadros, _ in ouvidos]), (30, [[(30, 90), (150, 210)], [(60, 210)]]))

    def test_passou_de_3_minutos_avisa_antes_de_juntar(self):
        with self.assertRaises(ErroEsperado) as erro:
            self.preparar([([(0, 100)], 's0'), ([(0, 95)], 's1')], duracao=100.)
        self.assertIn('03:15', str(erro.exception))

    def test_porcentagem_so_anda_para_a_frente(self):
        valores = [modulo._porcentagem({'passo': passo, 'parte': parte}) for passo, _ in modulo.PASSOS for parte in (0., .5, 1.)]
        self.assertEqual(valores, sorted(valores))
        self.assertEqual((valores[0], valores[-1]), (0, 100))

    def test_os_passos_do_pipeline_viram_os_da_tela(self):
        self.subir('a.mp4')
        self.livre.comecar(execution.Execucao())
        self.livre._marcar('legenda', 0.)
        for etapa, passo in ((1, 'legenda'), (2, 'legenda'), (3, 'salvar')):
            with patch.dict('core.config.estado_pipeline', etapa=etapa):
                self.assertEqual(self.livre.estado()['andamento']['passo'], passo)


class PipelineTests(TestCase):
    def test_a_entrada_preparada_segue_como_um_corte_manual(self):
        from core import pipeline
        execucao = execution.reservar_execucao()
        recebido = {}

        def contextuais(entrada, audio, video, pasta, *resto, trechos, **opcoes):
            recebido.update(entrada=entrada, trechos=trechos, modo=opcoes['modo'])
            return [{'inicio': 0, 'trecho_path': entrada}]

        def renderizar(idx, corte, *, video_origem, config_estudio, **resto):
            recebido.update(emendas=corte['emendas'], origem=video_origem, config=config_estudio)
            return '/videos/corte_x.mp4'
        preparado = ('C:/tmp/takes.mp4', [{'inicio': 0., 'fim': 9.}], [4.])
        with patch.object(pipeline, 'preparar_cortes_contextuais', contextuais), patch.object(pipeline, '_renderizar_corte', renderizar), \
                patch.object(pipeline, '_preparar_fontes', lambda entrada, *_: (entrada, entrada)), \
                patch.object(pipeline, 'obter_dimensoes_video', return_value=(1080, 1920)), patch.object(pipeline, 'conferir_espaco'), \
                patch.object(pipeline.transcricao_nuvem, 'servico', return_value=None), patch.object(pipeline, '_fechar_relatorio'):
            resultado = modulo._executar(execucao, lambda pasta, em_curso: preparado, 'pt')
        self.assertEqual((resultado.situacao, resultado.cortes), (CONCLUIDO, ['corte_x.mp4']), resultado.mensagem)
        self.assertEqual((recebido['entrada'], recebido['trechos'], recebido['modo'], recebido['emendas']), (*preparado[:2], 'manual', [4.]))
        # A Galeria separa por aqui, e o enquadramento salvo no Modo Estúdio não entra no vídeo.
        self.assertEqual(recebido['origem'], 'modo-livre')
        self.assertFalse(recebido['config']['modo_estudio_ativo'])
        self.assertEqual(recebido['config']['enquadramento_vertical'], 'preencher')
        self.assertFalse(execution.operacao_em_andamento())


class RotasTests(Base):
    def setUp(self):
        super().setUp()
        from api import livre as rotas
        troca = patch.object(rotas, 'livre', self.livre)
        troca.start()
        self.addCleanup(troca.stop)
        app = FastAPI()
        app.include_router(rotas.router)
        self.client = TestClient(app)

    def enviar(self, nome='IMG 1.MOV', conteudo=b'video' * 1000):
        return self.client.post('/livre/takes', params={'nome': nome}, content=conteudo)

    def test_envio_grava_o_arquivo_inteiro(self):
        with patch('api.livre.BLOCO', 64):
            resposta = self.enviar()
        self.assertEqual(resposta.status_code, 200, resposta.text)
        take = resposta.json()['takes'][0]
        self.assertEqual((take['nome'], take['duracao']), ('IMG 1.MOV', 10.))
        self.assertEqual((self.pasta / f"{take['id']}.mov").read_bytes(), b'video' * 1000)
        self.assertEqual(self.client.get(f"/livre/takes/{take['id']}/miniatura").content, b'jpg')
        self.assertEqual(self.client.delete(f"/livre/takes/{take['id']}").json()['takes'], [])
        self.assertEqual(self.client.get(f"/livre/takes/{take['id']}/miniatura").status_code, 404)

    def test_envio_recusado_explica_e_nao_deixa_sobra(self):
        for nome, conteudo in (('foto.jpg', b'x'), ('sem_extensao', b'x'), ('vazio.mp4', b'')):
            with self.subTest(nome=nome):
                resposta = self.enviar(nome, conteudo)
                self.assertEqual((resposta.status_code, resposta.json()['detail']), (422, tr('livre.nao_e_video')))
        self.assertEqual(list(self.pasta.iterdir()) if self.pasta.exists() else [], [])

    def test_o_nome_nao_escolhe_a_pasta(self):
        self.assertEqual(self.enviar('..\\..\\C:/x/take.mp4').json()['takes'][0]['nome'], 'take.mp4')
        self.assertEqual({p.parent for p in self.pasta.rglob('*')}, {self.pasta})

    def test_montar_devolve_o_estado_e_solta_o_app_quando_nao_da(self):
        self.assertEqual(self.client.post('/livre/montar', json={}).status_code, 409)   # sem takes
        self.assertFalse(execution.operacao_em_andamento())
        self.enviar()
        execucao = execution.reservar_execucao()
        self.assertEqual(self.client.post('/livre/montar', json={}).json()['detail'], tr('pipeline.ja_em_execucao'))
        execution.finalizar_execucao(execucao)

        def executar(execucao, preparar, idioma):
            execution.finalizar_execucao(execucao)
            (self.prontos / 'corte_1.mp4').write_bytes(b'v')
            return Resultado(CONCLUIDO, ['corte_1.mp4'], mensagem=idioma)
        self.executar = executar
        self.assertEqual(self.client.post('/livre/montar', json={'idioma': 'en'}).json()['situacao'], 'montando')
        self.assertEqual(self.client.get('/livre').json()['situacao'], 'pronto')
        self.assertEqual(self.client.post('/livre/voltar').json()['situacao'], 'parado')
        self.assertEqual(self.client.post('/livre/montar', json={'idioma': 'xx'}).status_code, 422)

    def test_o_celular_ainda_nao_alcanca(self):
        from api.porta_celular import permitido
        for metodo, caminho in (('GET', '/api/livre'), ('POST', '/api/livre/takes'), ('POST', '/api/livre/montar')):
            self.assertFalse(permitido(metodo, caminho))


@skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'), 'FFmpeg/ffprobe ausentes')
class MedidaTests(TestCase):
    def test_mede_o_take_e_recusa_o_que_nao_e_video(self):
        with tempfile.TemporaryDirectory() as pasta:
            video, som, foto = Path(pasta) / 'a.mp4.parcial', Path(pasta) / 'b.mp4', Path(pasta) / 'a.jpg'
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', 'testsrc2=s=360x640:r=30000/1001:d=2', '-c:v', 'libx264',
                            '-preset', 'ultrafast', '-f', 'mp4', str(video)], check=True, capture_output=True, timeout=60)
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', 'sine=duration=1', str(som)], check=True, capture_output=True, timeout=60)
            medidas = modulo._medir(video)
            self.assertAlmostEqual(medidas.pop('duracao'), 2., delta=.05)
            self.assertEqual(medidas, {'largura': 360, 'altura': 640, 'fps': 29.97})
            modulo._fotografar(video, 2., foto)
            self.assertEqual(foto.read_bytes()[:2], b'\xff\xd8')
            (Path(pasta) / 'c.mp4').write_bytes(b'nada')
            for caminho in (som, Path(pasta) / 'c.mp4'):
                with self.assertRaises(ErroLivre), patch('core.registro.aviso'):
                    modulo._medir(caminho)
