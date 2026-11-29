import json
import shutil
import subprocess
import tempfile
from contextlib import ExitStack
from pathlib import Path
from unittest import TestCase, skipUnless
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient
from core import review
from core.execution import reservar_execucao, finalizar_execucao, reservar_manutencao, liberar_manutencao
from api.review import router


class ReviewTests(TestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.root = Path(self.stack.enter_context(tempfile.TemporaryDirectory()))
        for nome, valor in [('DATA_DIR', self.root), ('ROOT', self.root/'cache_revisao'),
                            ('PASTA_DESTINO', str(self.root/'finais')), ('PASTA_EXPORTADOS', str(self.root/'exportados'))]:
            self.stack.enter_context(patch.object(review, nome, valor))
        Path(review.PASTA_DESTINO).mkdir()
        Path(review.PASTA_EXPORTADOS).mkdir()
        self.original = self.root/'original.mp4'
        self.original.write_bytes(b'original')
        self.corte = dict(trecho_path=str(self.original), duracao=1,
                          palavras=[dict(start=0, end=.8, word='Teste')])
        app = FastAPI()
        app.include_router(router)
        self.client = TestClient(app)

    def guardar(self, nome='corte.mp4', sessao='sessao1'):
        return review.guardar(self.corte, nome, {}, None, 320, 180, sessao)

    def test_isolamento_limpeza_e_preservacao(self):
        a = self.guardar()
        self.original.write_bytes(b'outra execucao')
        b = self.guardar('novo.mp4', 'sessao2')
        self.assertNotEqual(a, b)
        self.assertEqual((review.pasta(a)/'original.mp4').read_bytes(), b'original')
        final = Path(review.PASTA_DESTINO)/'corte.mp4'
        final.write_bytes(b'final')
        exportado = Path(review.PASTA_EXPORTADOS)/'corte.mp4'
        exportado.write_bytes(b'exportado')
        self.assertEqual(review.listar()[0]['id'], a)
        self.assertEqual(review.estatisticas()['bases'], 2)
        self.assertEqual(self.client.delete('/revisao/cache').status_code, 200)
        self.assertEqual(final.read_bytes(), b'final')
        self.assertEqual(exportado.read_bytes(), b'exportado')
        self.assertIsNone(review.listar()[0]['id'])

    def test_exclusao_mutua_e_validacao(self):
        identificador = self.guardar()
        execucao = reservar_execucao()
        self.assertIsNotNone(execucao)
        try:
            self.assertEqual(self.client.delete('/revisao/cache').status_code, 409)
            self.assertEqual(self.client.post(f'/revisao/clips/{identificador}', json={'revisao': 0, 'legendas': []}).status_code, 409)
        finally:
            finalizar_execucao(execucao)
        self.assertTrue(reservar_manutencao())
        try:
            self.assertIsNone(reservar_execucao())
        finally:
            liberar_manutencao()
        with self.assertRaises(ValueError):
            review.pasta('../fora')
        with self.assertRaises(ValueError):
            review.aplicar(identificador, [dict(start=.8, end=2, text='fora')], 0)
        with self.assertRaises(ValueError):
            review.aplicar(identificador, [], 99)

    def test_falha_preserva_final_e_edicao(self):
        identificador = self.guardar()
        final = Path(review.PASTA_DESTINO)/'corte.mp4'
        final.write_bytes(b'final anterior')
        with patch.object(review, 'executar_comando', return_value=subprocess.CompletedProcess([], 1, '', 'falha')):
            with self.assertRaises(RuntimeError):
                review.aplicar(identificador, [], 0)
        self.assertEqual(final.read_bytes(), b'final anterior')
        self.assertEqual(review.carregar(identificador)['revisao'], 0)

    def test_legenda_animada_usa_tempos_reais_e_estima_frases_editadas(self):
        self.corte['palavras'] = [dict(start=0, end=.2, word='Mano'), dict(start=.3, end=.5, word='eu'),
                                  dict(start=.6, end=.8, word='caí.'), dict(start=1.0, end=1.4, word='Socorro.')]
        self.corte['duracao'] = 2
        identificador = self.guardar()
        guardado = review.carregar(identificador)['legendas']
        self.assertEqual(guardado[0]['palavras'][1], dict(start=.3, end=.5, word='eu'))
        escritos = []
        with patch.object(review, 'escrever_ass', side_effect=lambda caminho, grupos, estilo, centro=False: escritos.append((grupos, estilo))),                 patch.object(review, 'estilo_legenda', return_value='destaque'),                 patch.object(review, 'executar_comando', return_value=subprocess.CompletedProcess([], 1, '', 'falha')):
            with self.assertRaises(RuntimeError):
                review.aplicar(identificador, [{k: guardado[0][k] for k in ('start', 'end', 'text')},
                                               dict(start=1.0, end=1.4, text='Socorro, gente!')], 0)
        grupos, estilo = escritos[0]
        self.assertEqual(estilo, 'destaque')
        self.assertEqual(grupos[0], guardado[0]['palavras'])
        self.assertEqual([p['word'] for p in grupos[1]], ['Socorro,', 'gente!'])

    ENQUADRAMENTO = dict(modo_estudio_ativo=True, foco_conteudo=20,
                         crop_jogo=dict(x=0, y=0, w=100, h=100), crop_webcam=dict(x=70, y=60, w=25, h=25))

    def test_enquadramento_individual_so_vale_apos_render_valido(self):
        identificador = self.guardar()
        usados = []
        compor = review.compor_video
        with patch.object(review, 'compor_video', side_effect=lambda config, *a: usados.append(config) or compor(config, *a)),                 patch.object(review, 'executar_comando', return_value=subprocess.CompletedProcess([], 1, '', 'falha')):
            with self.assertRaises(RuntimeError):
                review.aplicar(identificador, [], 0, self.ENQUADRAMENTO)
        self.assertEqual(usados[0]['crop_webcam'], self.ENQUADRAMENTO['crop_webcam'])
        self.assertEqual(usados[0]['foco_conteudo'], 20)
        # Render que falhou não muda a config guardada da base.
        self.assertEqual(review.carregar(identificador)['config'], {})

    def test_api_recusa_enquadramento_fora_do_video(self):
        identificador = self.guardar()
        fora = dict(self.ENQUADRAMENTO, crop_webcam=dict(x=90, y=60, w=25, h=25))
        resposta = self.client.post(f'/revisao/clips/{identificador}',
                                    json={'revisao': 0, 'legendas': [], 'enquadramento': fora})
        self.assertEqual(resposta.status_code, 422)

    @skipUnless(shutil.which('ffmpeg'), 'FFmpeg ausente')
    def test_revisao_real_do_original_sem_alterar_exportado(self):
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', 'color=blue:s=320x180:r=5:d=1',
                        '-f', 'lavfi', '-i', 'sine=frequency=440:duration=1', '-c:v', 'libx264',
                        '-c:a', 'aac', '-shortest', str(self.original)], check=True, capture_output=True, timeout=30)
        identificador = self.guardar()
        exportado = Path(review.PASTA_EXPORTADOS)/'corte.mp4'
        exportado.write_bytes(b'exportado anterior')
        resposta = self.client.post(f'/revisao/clips/{identificador}', json={'revisao': 0,
            'legendas': [dict(start=0, end=.9, text='Legenda corrigida')], 'enquadramento': self.ENQUADRAMENTO})
        self.assertEqual(resposta.status_code, 200)
        self.assertIsNone(self.client.get('/revisao/status').json()['erro'])
        salvo = review.carregar(identificador)
        self.assertEqual(salvo['legendas'][0]['text'], 'Legenda corrigida')
        self.assertEqual(salvo['config']['crop_webcam'], self.ENQUADRAMENTO['crop_webcam'])
        self.assertTrue(salvo['config']['enquadramento_feito'])
        self.assertEqual(exportado.read_bytes(), b'exportado anterior')
        self.assertGreater((Path(review.PASTA_DESTINO)/'corte.mp4').stat().st_size, 1000)
        self.assertTrue((review.pasta(identificador)/'original.mp4').is_file())
