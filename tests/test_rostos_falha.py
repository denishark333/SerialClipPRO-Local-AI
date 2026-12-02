"""Uma falha no detector de rostos não derruba a geração: o corte sai com o layout fixo do estúdio."""
import logging
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
from fastapi import FastAPI
from fastapi.testclient import TestClient

from core import planos, rostos
from core.execution import PipelineCancelado

PODCAST = {'modo_estudio_ativo': True, 'layout_estudio': 'podcast', 'perfil_podcast': 'automatico'}
WEBCAM = {'modo_estudio_ativo': True, 'layout_estudio': 'webcam',
          'crop_webcam': {'x': 70, 'y': 5, 'w': 25, 'h': 30}, 'crop_jogo': {'x': 0, 'y': 0, 'w': 100, 'h': 100}}
REACT = {**WEBCAM, 'layout_estudio': 'react'}


class Coletor(logging.Handler):
    def __init__(self):
        super().__init__()
        self.registros = []

    def emit(self, registro):
        self.registros.append(registro)


class SegmentosComDetectorQuebradoTests(unittest.TestCase):
    def setUp(self):
        self.erros = Coletor()
        logging.getLogger('clippro.rostos').addHandler(self.erros)
        self.addCleanup(logging.getLogger('clippro.rostos').removeHandler, self.erros)
        # Duas cenas com quadro válido: só o detector falha.
        for nome, valor in (('trocas', lambda *a, **k: [30.0]),
                            ('quadro', lambda *a, **k: np.zeros((180, 320, 3), np.uint8))):
            alteracao = patch.object(planos, nome, side_effect=valor)
            alteracao.start()
            self.addCleanup(alteracao.stop)

    def test_detector_que_nao_carrega_vira_layout_fixo_em_todos_os_layouts(self):
        quebra = RuntimeError('onnxruntime: LoadLibrary failed with error 126')
        for config in (PODCAST, WEBCAM, REACT):
            with self.subTest(layout=config['layout_estudio']), \
                    patch.object(planos.detector, 'detectar', side_effect=quebra):
                self.assertIsNone(planos.segmentos_do_corte(config, 'corte_1.mp4', 60, lambda *a, **k: None))
        self.assertEqual(len(self.erros.registros), 3)
        registro = self.erros.registros[0]
        self.assertEqual(registro.levelno, logging.ERROR)
        self.assertIn('corte_1.mp4', registro.getMessage())
        self.assertIn('layout fixo', registro.getMessage())
        # O traceback vai junto: é uma falha inesperada, útil para diagnosticar a máquina.
        self.assertIs(registro.exc_info[1], quebra)

    def test_cancelamento_continua_cancelando(self):
        with patch.object(planos.detector, 'detectar', side_effect=PipelineCancelado('cancelado')):
            with self.assertRaises(PipelineCancelado):
                planos.segmentos_do_corte(PODCAST, 'corte_1.mp4', 60, lambda *a, **k: None)
        self.assertEqual(self.erros.registros, [])

    def test_detector_funcionando_continua_igual(self):
        with patch.object(planos.detector, 'detectar', return_value=[]):
            # Sem rosto nenhum: None também, mas sem erro no registro.
            self.assertIsNone(planos.segmentos_do_corte(PODCAST, 'corte_1.mp4', 60, lambda *a, **k: None))
        self.assertEqual(self.erros.registros, [])


class DiagnosticoTests(unittest.TestCase):
    def test_modelo_do_pacote_carrega(self):
        self.assertEqual(rostos.diagnostico(), {'modelo': True, 'carrega': True, 'erro': None})

    def test_modelo_que_nao_carrega_fica_registrado(self):
        with patch.object(rostos, '_sessao_onnx', side_effect=OSError('DLL load failed')):
            resultado = rostos.diagnostico()
        self.assertEqual(resultado['modelo'], True)
        self.assertEqual(resultado['carrega'], False)
        self.assertIn('DLL load failed', resultado['erro'])

    def test_pacote_sem_o_modelo(self):
        with patch.object(rostos, 'MODELO', Path('nao_existe.onnx')):
            self.assertEqual(rostos.diagnostico(), {'modelo': False, 'carrega': False, 'erro': None})


class PreviaDoEstudioTests(unittest.TestCase):
    def setUp(self):
        from api import routes
        self.routes = routes
        app = FastAPI()
        app.include_router(routes.router, prefix='/api')
        self.client = TestClient(app)
        marcador = patch.object(routes, '_rostos_falha_registrada', False)
        marcador.start()
        self.addCleanup(marcador.stop)
        self.erros = Coletor()
        logging.getLogger('clippro.rostos').addHandler(self.erros)
        self.addCleanup(logging.getLogger('clippro.rostos').removeHandler, self.erros)

    def pedir(self):
        return self.client.post('/api/studio/planos-preview', json={'midia': '/temp_clip_cache/preview_x.mp4',
                                                                    'layout_estudio': 'webcam'})

    def test_detector_quebrado_avisa_com_frase_clara_e_registra_uma_vez(self):
        with patch.object(self.routes, '_planos_preview', side_effect=RuntimeError('onnxruntime quebrou')), \
                patch('core.textos.interface.idioma', return_value='pt-BR'):
            respostas = [self.pedir() for _ in range(3)]
        self.assertTrue(all(r.status_code == 503 for r in respostas))
        self.assertIn('análise de rostos não está disponível', respostas[0].json()['detail'])
        # Cada ajuste do quadro pede a prévia de novo: o erro vai para o log uma vez só.
        self.assertEqual(len(self.erros.registros), 1)

    def test_erros_conhecidos_da_previa_continuam_os_mesmos(self):
        resposta = self.pedir()
        self.assertEqual(resposta.status_code, 400)
        self.assertEqual(self.erros.registros, [])


if __name__ == '__main__':
    unittest.main()
