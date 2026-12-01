import unittest
from unittest.mock import patch
from fastapi import FastAPI
from fastapi.testclient import TestClient
from api.routes import router
from core.execution import finalizar_execucao


class APITests(unittest.TestCase):
    def setUp(self):
        app = FastAPI()
        app.include_router(router, prefix='/api')
        self.client = TestClient(app)

    def test_start_stop_status_sem_modelos(self):
        with patch('api.routes.executar_pipeline_background') as worker:
            resposta = self.client.post('/api/iniciar-pipeline', json={'entrada': 'video.mp4'})
            self.assertEqual(resposta.status_code, 200)
            execucao = worker.call_args.args[2]
            try:
                self.assertTrue(self.client.get('/api/status').json()['executando'])
                self.assertEqual(self.client.post('/api/iniciar-pipeline', json={'entrada': 'video.mp4'}).status_code, 409)
                self.assertEqual(self.client.post('/api/stop-pipeline').json()['status'], 'cancelando')
                self.assertTrue(self.client.get('/api/status').json()['executando'])
            finally:
                finalizar_execucao(execucao)
            self.assertFalse(self.client.get('/api/status').json()['executando'])

    def test_rejeita_requisicoes_invalidas_antes_de_agendar(self):
        with patch('api.routes.executar_pipeline_background') as worker:
            for dados in ({'entrada': ' '}, {'entrada': 'video.mp4', 'max_cortes': 0}):
                self.assertEqual(self.client.post('/api/iniciar-pipeline', json=dados).status_code, 422)
            worker.assert_not_called()

    def test_studio_config_guarda_foco_do_conteudo(self):
        base = {'modo_estudio_ativo': False, 'crop_jogo': {'x': 0, 'y': 0, 'w': 100, 'h': 100},
                'crop_webcam': {'x': 60, 'y': 55, 'w': 35, 'h': 35}}
        with patch('api.routes.salvar_config_estudio') as salvar:
            self.assertEqual(self.client.post('/api/studio-config', json={**base, 'foco_conteudo': 30}).status_code, 200)
            self.assertEqual(salvar.call_args.args[0]['foco_conteudo'], 30)
            # Cliente antigo, sem o campo: fica no centro.
            self.assertEqual(self.client.post('/api/studio-config', json=base).status_code, 200)
            self.assertEqual(salvar.call_args.args[0]['foco_conteudo'], 50)
            self.assertEqual(self.client.post('/api/studio-config', json={**base, 'foco_conteudo': 101}).status_code, 422)

    def test_studio_config_guarda_o_modo_podcast(self):
        base = {'modo_estudio_ativo': True, 'crop_jogo': {'x': 0, 'y': 0, 'w': 100, 'h': 100},
                'crop_webcam': {'x': 60, 'y': 55, 'w': 35, 'h': 35}}
        pessoas = {'crop_esquerda': {'x': 0, 'y': 10.5, 'w': 50, 'h': 79},
                   'crop_direita': {'x': 50, 'y': 10.5, 'w': 50, 'h': 79}, 'podcast_direita_em_cima': True}
        with patch('api.routes.salvar_config_estudio') as salvar:
            self.assertEqual(self.client.post('/api/studio-config', json=base).status_code, 200)
            self.assertEqual(salvar.call_args.args[0]['layout_estudio'], 'webcam')  # Cliente antigo.
            self.assertEqual(self.client.post('/api/studio-config',
                json={**base, **pessoas, 'layout_estudio': 'podcast'}).status_code, 200)
            salvo = salvar.call_args.args[0]
            self.assertEqual(salvo['layout_estudio'], 'podcast')
            self.assertEqual(salvo['crop_direita']['x'], 50)
            self.assertTrue(salvo['podcast_direita_em_cima'])
            self.assertEqual(salvo['perfil_podcast'], 'dividido')
            self.assertEqual(self.client.post('/api/studio-config',
                json={**base, **pessoas, 'layout_estudio': 'podcast', 'perfil_podcast': 'centralizado'}).status_code, 200)
            self.assertEqual(salvar.call_args.args[0]['perfil_podcast'], 'centralizado')
            # Referências do Automático antigo (antes da detecção de rostos) são aceitas e descartadas.
            self.assertEqual(self.client.post('/api/studio-config', json={**base, **pessoas, 'layout_estudio': 'podcast',
                'perfil_podcast': 'automatico', 'referencia_plano_aberto': 'AAAA', 'referencia_origem': 'x',
                'referencia_miniatura': 'javascript:alert(1)'}).status_code, 200)
            salvo = salvar.call_args.args[0]
            self.assertEqual(salvo['perfil_podcast'], 'automatico')
            self.assertFalse(any(campo.startswith('referencia') for campo in salvo))
            self.assertEqual(self.client.post('/api/studio-config',
                json={**base, 'layout_estudio': 'podcast', 'perfil_podcast': 'outro'}).status_code, 422)
            self.assertEqual(self.client.post('/api/studio-config',
                json={**base, 'layout_estudio': 'trio'}).status_code, 422)
            # Um lado invadindo a metade do outro é recusado.
            for fora in ({**pessoas, 'crop_esquerda': {'x': 20, 'y': 0, 'w': 40, 'h': 50}},
                         {**pessoas, 'crop_direita': {'x': 45, 'y': 0, 'w': 40, 'h': 50}}):
                self.assertEqual(self.client.post('/api/studio-config',
                    json={**base, **fora, 'layout_estudio': 'podcast'}).status_code, 422)
            fora = {**pessoas, 'crop_esquerda': {'x': 70, 'y': 0, 'w': 40, 'h': 50}}
            self.assertEqual(self.client.post('/api/studio-config',
                json={**base, **fora, 'layout_estudio': 'podcast'}).status_code, 422)

    def test_abrir_pasta_exportados_so_para_a_propria_interface(self):
        from core.config import PASTA_EXPORTADOS
        with patch('api.routes.os.name', 'nt'), patch('api.routes.os.startfile', create=True) as abrir:
            self.assertEqual(self.client.post('/api/abrir-pasta-exportados').status_code, 200)
            abrir.assert_called_once_with(PASTA_EXPORTADOS)
            resposta = self.client.post('/api/abrir-pasta-exportados', headers={'origin': 'http://ataque.exemplo.com'})
            self.assertEqual(resposta.status_code, 403)
            self.assertEqual(abrir.call_count, 1)
        with patch('api.routes.os.name', 'posix'):
            self.assertEqual(self.client.post('/api/abrir-pasta-exportados').status_code, 503)

    def test_dist_e_api_compartilham_servidor(self):
        from main import app
        client = TestClient(app, base_url='http://127.0.0.1')
        self.assertEqual(client.get('/').status_code, 200)
        self.assertEqual(client.get('/api/status').status_code, 200)

    def test_recusa_host_externo_contra_dns_rebinding(self):
        from main import app
        for host in ('http://127.0.0.1:8765', 'http://localhost:5173'):
            self.assertEqual(TestClient(app, base_url=host).get('/api/status').status_code, 200)
        for host in ('http://ataque.exemplo.com', 'http://testserver'):
            cliente = TestClient(app, base_url=host)
            self.assertEqual(cliente.get('/api/status').status_code, 400)
            self.assertEqual(cliente.post('/api/stop-pipeline').status_code, 400)

    def test_pedido_que_altera_algo_de_outro_site_e_recusado(self):
        from main import app
        cliente = TestClient(app, base_url='http://127.0.0.1:8765')
        with patch('api.routes.solicitar_cancelamento', return_value=False) as cancelar:
            for rota in ('/api/stop-pipeline', '/api/atualizacao/baixar', '/api/atualizacao/instalar',
                         '/api/atualizacao/cancelar'):
                for origem in ('http://ataque.exemplo.com', 'null', 'http://127.0.0.1:9999'):
                    resposta = cliente.post(rota, headers={'origin': origem})
                    self.assertEqual(resposta.status_code, 403, (rota, origem))
            self.assertEqual(cliente.delete('/api/revisao/cache', headers={'origin': 'http://ataque.exemplo.com'}).status_code, 403)
            cancelar.assert_not_called()
            # A própria interface, o Vite e pedidos sem Origin (curl) continuam valendo.
            for cabecalhos in ({'origin': 'http://127.0.0.1:8765'}, {'origin': 'http://localhost:5173'}, {}):
                self.assertEqual(cliente.post('/api/stop-pipeline', headers=cabecalhos).status_code, 200)
            self.assertEqual(cancelar.call_count, 3)
        # Leitura de outra origem não é bloqueada aqui: o CORS já impede o site de ler a resposta.
        self.assertEqual(cliente.get('/api/status', headers={'origin': 'http://ataque.exemplo.com'}).status_code, 200)

    def test_cors_usa_origem_conhecida_sem_credenciais(self):
        from main import app
        middleware = next(
            item for item in app.user_middleware
            if getattr(item, 'cls', None).__name__ == 'CORSMiddleware'
        )
        self.assertNotEqual(middleware.kwargs.get('allow_origins'), ['*'])
        self.assertFalse(middleware.kwargs.get('allow_credentials', False))


if __name__ == '__main__':
    unittest.main()
