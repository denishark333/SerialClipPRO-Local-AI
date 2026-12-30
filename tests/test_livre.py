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

from core import cenas, cenas_troca, execution, livre as modulo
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
        self.executar = lambda execucao, preparar, completar, idioma: Resultado(CONCLUIDO, ['corte_1.mp4'])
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
        def executar(execucao, preparar, completar, idioma):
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
        execucao, feito, self.cortes = execution.Execucao(), {}, []
        with patch('core.livre.takes.ouvir', side_effect=ficam), patch('core.livre.atualizar_estado'), \
                patch('core.livre.takes.juntar', return_value={'duracao': 9., 'emendas': [4.]}) as juntar:
            volta = self.livre._preparar(self.livre.comecar(execucao), str(self.pasta), execucao, feito, self.cortes)
        return volta, feito, juntar

    def test_o_pipeline_recebe_um_video_so(self):
        (video, trechos, emendas), feito, juntar = self.preparar([([(1, 3), (5, 7)], 's0'), ([(2, 7)], 's1')])
        self.assertEqual((Path(video).name, trechos, emendas), ('takes.mp4', [{'inicio': 0., 'fim': 9.}], [4.]))
        self.assertEqual(feito, {'duracao': 9., 'silencio': 11., 'takes': 2})
        ouvidos, fps = juntar.call_args.args[:2]
        self.assertEqual((fps, [quadros for _, quadros, _ in ouvidos]), (30, [[(30, 90), (150, 210)], [(60, 210)]]))
        # Onde a imagem salta: o silêncio tirado do primeiro take, a emenda e o fim.
        self.assertEqual(self.cortes, [2., 4., 9.])

    def test_passou_de_3_minutos_avisa_antes_de_juntar(self):
        with self.assertRaises(ErroEsperado) as erro:
            self.preparar([([(0, 100)], 's0'), ([(0, 95)], 's1')], duracao=100.)
        self.assertIn('03:15', str(erro.exception))

    def test_porcentagem_so_anda_para_a_frente(self):
        valores = [modulo._porcentagem({'passo': passo, 'parte': parte}) for passo, _ in modulo.PASSOS for parte in (0., .5, 1.)]
        self.assertEqual(valores, sorted(valores))
        self.assertEqual((valores[0], valores[-1]), (0, 100))

    def por_cenas(self, texto, colocar=None, idioma='pt'):
        """Roda o que o Pipeline chama com o corte já transcrito; devolve (o corte, o que foi anotado, os passos que a tela viu)."""
        self.subir('a.mp4')
        execucao, feito, passos = execution.Execucao(), {'duracao': 9.}, []
        self.livre.comecar(execucao)
        pasta = Path(tempfile.mkdtemp(dir=self.prontos.parent))   # a temporária do Pipeline, uma por vídeo
        (pasta / 'takes.mp4').write_bytes(b'sem cenas')
        corte = {'trecho_path': str(pasta / 'takes.mp4'), 'duracao': 9., 'reserva_origem': {'a': 0.},
                 'palavras': [{'word': p, 'start': 1 + n * .3, 'end': 1.25 + n * .3} for n, p in enumerate(texto.split())]}

        def de_mentira(video, destino, achadas, duracao, pasta, config, em_curso, emendas, avisar, perfil):
            self.assertEqual(perfil, 'a foto do canal')
            for quantas in range(len(achadas) + 1):
                avisar(quantas, quantas / len(achadas))
                passos.append({c: self.livre.estado()['andamento'][c] for c in ('passo', 'cenas', 'colocadas', 'pct')})
            self.assertEqual((Path(video).name, duracao, emendas), ('takes.mp4', 9., [4.]))
            return [{**cena, 'forma': cenas.forma(cena), 'jeito': 'palco', 'legenda': .6} for cena in achadas]
        with patch('core.livre.cenas.colocar', colocar or de_mentira), patch('core.livre.perfil.redonda', return_value='a foto do canal'), \
                patch('core.livre.atualizar_estado'), patch('core.livre.registro.erro'):
            self.livre._por_cenas(corte, str(pasta), execucao, feito, [4.], idioma)
        return corte, feito, passos

    def test_as_cenas_entram_na_imagem_do_corte(self):
        corte, feito, passos = self.por_cenas('deixa o like e se inscreva no canal . O link do Discord tá na descrição')
        self.assertEqual((Path(corte['trecho_path']).name, [c['legenda'] for c in corte['cenas']]), ('com_cenas.mp4', [.6, .6]))
        self.assertNotIn('reserva_origem', corte)   # a base da Revisão é o vídeo com as cenas
        self.assertEqual([(c['tipo'], c['forma'], c['volta'], [campo['texto'] for campo in c['campos']]) for c in feito['cenas']],
                         [('like', corte['cenas'][0]['forma'], None, []), ('links', 'fichas', None, ['Discord'])])
        self.assertIn(feito['cenas'][0]['forma'], cenas.REVEZA)
        # Para trocar uma cena depois: o vídeo sem nenhuma e o que foi achado na fala.
        guardada = Path(corte['pasta_cenas'])
        self.assertEqual((guardada / cenas_troca.LIMPO).read_bytes(), b'sem cenas')
        self.assertEqual([c['tipo'] for c in json.loads((guardada / cenas_troca.ARQUIVO).read_text(encoding='utf-8'))['cenas']], ['like', 'links'])
        self.assertEqual([(p['passo'], p['cenas'], p['colocadas']) for p in passos], [('cenas', 2, 0), ('cenas', 2, 1), ('cenas', 2, 2)])
        self.assertEqual([p['pct'] for p in passos], sorted(p['pct'] for p in passos))
        self.assertEqual(self.livre.estado()['andamento']['passo'], 'salvar')

    def test_sem_nada_para_mostrar_o_video_segue_como_estava(self):
        for texto, idioma in (('hoje eu vou contar uma história', 'pt'), ('deja tu like y suscríbete', 'es'),
                               ('que el video es para los que no están aquí y la verdad es que con el link lo ves, deja el like', 'auto')):
            corte, feito, passos = self.por_cenas(texto, idioma=idioma)
            self.assertEqual((Path(corte['trecho_path']).name, 'cenas' in corte, 'pasta_cenas' in corte, feito['cenas'], passos),
                             ('takes.mp4', False, False, [], []), texto)
            self.assertIn('reserva_origem', corte)
            self.livre._andamento = None
        self.assertEqual(self.por_cenas('deixa o like', idioma='auto')[1]['cenas'][0]['tipo'], 'like')   # fala pouca: vale o idioma do app

    def test_cena_que_nao_da_certo_nao_perde_o_video_e_cancelar_para(self):
        def colocar(*_, **__):
            raise OSError('disco')
        corte, feito, _ = self.por_cenas('deixa o like', colocar)
        self.assertEqual((Path(corte['trecho_path']).read_bytes(), feito['cenas'], feito['cenas_falharam']), (b'sem cenas', [], True))
        self.livre._andamento = None

        def cancelar(*_, **__):
            raise execution.PipelineCancelado
        with self.assertRaises(execution.PipelineCancelado):
            self.por_cenas('deixa o like', cancelar)

    def test_a_lista_de_cenas_do_video_pronto_tem_miniatura(self):
        cenas = [{'tipo': 'valor', 'inicio': 1., 'fim': 4., 'falou': 2., 'frase': 'paguei 50 reais'}]

        def executar(execucao, preparar, completar, idioma):
            with patch.object(self.livre, '_por_cenas', lambda corte, pasta, em_curso, feito, cortes, idioma: feito.update(duracao=9., cenas=cenas)):
                completar({}, '', execucao)
            (self.prontos / 'corte_1.mp4').write_bytes(b'v')
            return Resultado(CONCLUIDO, ['corte_1.mp4'])
        self.executar = executar
        self.subir('a.mp4')
        with patch('core.livre._fotografar', side_effect=lambda caminho, duracao, destino, instante=1.: Path(destino).write_text(str(instante))):
            self.assertEqual(self.montar()['pronto']['cenas'], cenas)
        self.assertEqual(self.livre.miniatura_da_cena(0).read_text(), '2.1')   # com a palavra já dita
        self.assertEqual((self.livre.miniatura_da_cena(1), self.livre.miniatura_da_cena(-1)), (None, None))
        self.livre.voltar()
        self.assertIsNone(self.livre.miniatura_da_cena(0))


class PipelineTests(TestCase):
    def test_a_entrada_preparada_segue_como_um_corte_manual(self):
        from core import pipeline
        execucao = execution.reservar_execucao()
        recebido = {}

        def contextuais(entrada, audio, video, pasta, *resto, trechos, **opcoes):
            recebido.update(entrada=entrada, trechos=trechos, modo=opcoes['modo'])
            return [{'inicio': 0, 'trecho_path': entrada}]

        def renderizar(idx, corte, *, video_origem, config_estudio, **resto):
            self.assertEqual(corte['trecho_path'], 'com_cenas.mp4')
            recebido.update(emendas=corte['emendas'], origem=video_origem, config=config_estudio)
            return '/videos/corte_x.mp4'
        preparado = ('C:/tmp/takes.mp4', [{'inicio': 0., 'fim': 9.}], [4.])
        with patch.object(pipeline, 'preparar_cortes_contextuais', contextuais), patch.object(pipeline, '_renderizar_corte', renderizar), \
                patch.object(pipeline, '_preparar_fontes', lambda entrada, *_: (entrada, entrada)), \
                patch.object(pipeline, 'obter_dimensoes_video', return_value=(1080, 1920)), patch.object(pipeline, 'conferir_espaco'), \
                patch.object(pipeline.transcricao_nuvem, 'servico', return_value=None), patch.object(pipeline, '_fechar_relatorio'):
            resultado = modulo._executar(execucao, lambda pasta, em_curso: preparado, lambda corte, pasta, em_curso: corte.update(trecho_path='com_cenas.mp4'), 'pt')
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

        def executar(execucao, preparar, completar, idioma):
            execution.finalizar_execucao(execucao)
            (self.prontos / 'corte_1.mp4').write_bytes(b'v')
            return Resultado(CONCLUIDO, ['corte_1.mp4'], mensagem=idioma)
        self.executar = executar
        self.assertEqual(self.client.post('/livre/montar', json={'idioma': 'en'}).json()['situacao'], 'montando')
        self.assertEqual(self.client.get('/livre').json()['situacao'], 'pronto')
        self.assertEqual(self.client.get('/livre/cenas/0/miniatura').status_code, 404)
        self.livre._pronto['cenas'] = [{'tipo': 'like'}]
        (self.pasta / 'cena_0.jpg').write_bytes(b'jpg')
        self.assertEqual(self.client.get('/livre/cenas/0/miniatura').content, b'jpg')
        self.assertEqual(self.client.post('/livre/voltar').json()['situacao'], 'parado')
        self.assertEqual(self.client.post('/livre/montar', json={'idioma': 'xx'}).status_code, 422)

    def test_a_tela_pergunta_antes_de_mandar(self):
        cabe = lambda **dados: self.client.get('/livre/cabe', params={'nome': 'IMG 1.MOV', **dados})  # noqa: E731
        self.assertEqual(cabe(tamanho=1000).json(), {'recebido': False})
        self.assertEqual((cabe(nome='foto.jpg').status_code, cabe(envio='../x').status_code), (422, 422))
        grande = cabe(tamanho=modulo.TAMANHO_TAKE + 1)
        self.assertEqual((grande.status_code, grande.json()['detail']), (409, tr('livre.take_grande', maximo=8)))
        with patch('core.livre.MAXIMO_TAKES', 0):
            self.assertEqual(cabe().json()['detail'], tr('livre.cheio', maximo=0))

    def test_o_mesmo_envio_repetido_nao_vira_outro_take(self):
        # A resposta se perdeu com a tela do celular apagada, e ele mandou de novo.
        mandar = lambda: self.client.post('/livre/takes', params={'nome': 'IMG 1.MOV', 'envio': 'a' * 32}, content=b'video')  # noqa: E731
        self.assertEqual(mandar().json()['takes'][0]['id'], 'a' * 32)
        self.assertEqual(self.client.get('/livre/cabe', params={'nome': 'IMG 1.MOV', 'envio': 'a' * 32}).json(), {'recebido': True})
        arquivos = sorted(p.name for p in self.pasta.iterdir())
        self.assertEqual(len(mandar().json()['takes']), 1)
        with patch('core.livre._medir', side_effect=ErroLivre('quebrou')):
            self.assertEqual(mandar().status_code, 422)
        self.assertEqual(sorted(p.name for p in self.pasta.iterdir()), arquivos)   # nem sobra, nem falta a miniatura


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
