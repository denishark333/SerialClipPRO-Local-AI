import contextlib
import io
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import MagicMock, patch

from fastapi import FastAPI
from fastapi.testclient import TestClient
from PIL import Image
from api.branding import router
from core import branding
from core.audio import detectar_segmentos_narrativos
from core.execution import executar_comando
from core import social
from api.social import router as social_router


class BrandTests(unittest.TestCase):
    def test_upload_validacao_persistencia_snapshot_e_remocao(self):
        with tempfile.TemporaryDirectory() as pasta, patch.object(branding, 'BRAND_DIR', Path(pasta) / 'marca'):
            app = FastAPI()
            app.include_router(router)
            client = TestClient(app)
            self.assertEqual(client.put('/marca/imagem', content=b'not png').status_code, 422)
            png = io.BytesIO()
            Image.new('RGBA', (120, 40), (255, 0, 0, 128)).save(png, format='PNG')
            self.assertEqual(client.put('/marca/imagem', content=png.getvalue()).status_code, 200)
            self.assertTrue(client.get('/marca').json()['ativo'])
            self.assertIsNotNone(branding.snapshot(pasta))
            client.put('/marca', json={'ativo': False})
            self.assertIsNone(branding.snapshot(pasta))
            self.assertEqual(client.put('/marca', json={'ativo': True, 'x_pct': 101}).status_code, 422)
            self.assertEqual(client.put('/marca', json={'ativo': True}).status_code, 200)
            copia = branding.snapshot(pasta)
            self.assertTrue(Path(copia['arquivo']).is_file())
            self.assertEqual(client.delete('/marca').status_code, 200)
            self.assertEqual(client.get('/marca/imagem').status_code, 404)
            self.assertTrue(Path(copia['arquivo']).is_file())
            self.assertFalse(client.get('/marca').json()['ativo'])


class SocialTests(unittest.TestCase):
    def test_nomes_persistem_sem_simular_autenticacao(self):
        with tempfile.TemporaryDirectory() as pasta, patch.object(social, 'CONFIG_PATH', Path(pasta) / 'social.json'):
            app = FastAPI()
            app.include_router(social_router)
            client = TestClient(app)
            self.assertEqual(client.put('/social', json={'plataforma': 'instagram', 'nome': ' @canal '}).status_code, 200)
            plataformas = client.get('/social').json()['plataformas']
            self.assertEqual(plataformas[0]['canal'], '@canal')
            self.assertNotIn('connected', plataformas[0])
            self.assertEqual(client.put('/social', json={'plataforma': 'bilibili', 'nome': 'x'}).status_code, 422)
            self.assertEqual(client.put('/social', json={'plataforma': 'instagram', 'nome': 'x'*101}).status_code, 422)

    def test_ponte_abre_somente_destinos_oficiais_sem_api_nas_janelas(self):
        import sys
        from unittest.mock import MagicMock
        fake = MagicMock()
        fake.windows = []
        with patch.dict(sys.modules, {'webview': fake}):
            bridge = social.DesktopSocial()
            bridge.abrir_rede('instagram')
            self.assertEqual(fake.create_window.call_args.args[1], 'https://www.instagram.com/')
            self.assertNotIn('js_api', fake.create_window.call_args.kwargs)
            with self.assertRaises(ValueError):
                bridge.abrir_rede('https://example.com')
            fake.create_window.assert_called_once()

    def test_seletor_do_site_abre_em_exportados_e_entrega_o_arquivo(self):
        import json
        import sys
        from unittest.mock import MagicMock
        fake = MagicMock()
        janela, core = MagicMock(), MagicMock()
        janela.create_file_dialog.return_value = ['C:/dados/Cortes_Exportados/corte_1.mp4']
        with tempfile.TemporaryDirectory() as pasta, patch.dict(sys.modules, {'webview': fake}), \
                patch('core.config.PASTA_EXPORTADOS', pasta), \
                patch.object(social, '_na_interface', lambda _janela, funcao: funcao()):
            social._entregar_arquivo(janela, core, {'backendNodeId': 7, 'mode': 'selectSingle'})
            self.assertEqual(janela.create_file_dialog.call_args.kwargs['directory'], pasta)
            self.assertFalse(janela.create_file_dialog.call_args.kwargs['allow_multiple'])
            metodo, corpo = core.CallDevToolsProtocolMethodAsync.call_args.args
            self.assertEqual(metodo, 'DOM.setFileInputFiles')
            self.assertEqual(json.loads(corpo), {'files': ['C:/dados/Cortes_Exportados/corte_1.mp4'], 'backendNodeId': 7})

            # Cancelar o seletor não entrega nada ao site.
            core.reset_mock()
            janela.create_file_dialog.return_value = None
            social._entregar_arquivo(janela, core, {'backendNodeId': 7, 'mode': 'selectMultiple'})
            self.assertTrue(janela.create_file_dialog.call_args.kwargs['allow_multiple'])
            core.CallDevToolsProtocolMethodAsync.assert_not_called()

    def test_logado_so_com_o_cookie_de_sessao_de_cada_site(self):
        import sys
        cookies = {'https://www.youtube.com': {'PREF', 'LOGIN_INFO'}, 'https://www.tiktok.com': {'ttwid', 'msToken'},
                   'https://www.instagram.com': {'csrftoken', 'sessionid'}, 'https://www.twitch.tv': {'unique_id'},
                   # A Kick dá kick_session a qualquer visitante; só o login grava session_token.
                   'https://kick.com': {'kick_session', 'cf_clearance'}}
        with patch.dict(sys.modules, {'webview': MagicMock()}), \
                patch.object(social, '_nomes_de_cookies', lambda _janela, site: cookies.get(site, set())):
            self.assertEqual(social.DesktopSocial().sessoes(),
                             {'youtube': True, 'tiktok': False, 'instagram': True, 'twitch': False, 'kick': False})
            cookies['https://kick.com'].add('session_token')
            self.assertTrue(social.DesktopSocial().sessoes()['kick'])

    def test_sem_webview2_o_seletor_continua_o_do_windows(self):
        janela = MagicMock()
        janela.native.Invoke.side_effect = RuntimeError('sem WebView2')
        with self.assertLogs('clippro.app', 'WARNING') as registro:
            social.seletor_em_exportados(janela)
        self.assertIn('Social', registro.output[0])


@unittest.skipUnless(shutil.which('ffmpeg'), 'FFmpeg ausente')
class RealMediaTests(unittest.TestCase):
    def test_varredura_real_encontra_pico_tardio_e_duracao_no_silencio(self):
        with tempfile.TemporaryDirectory() as pasta:
            arquivo = str(Path(pasta) / 'audio.wav')
            executar_comando(['ffmpeg', '-y', '-f', 'lavfi', '-i',
                "aevalsrc=if(between(t\,100\,102)\,0.5*sin(440*2*PI*t)\,0):s=16000:d=110",
                arquivo], stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True)
            mapa = detectar_segmentos_narrativos(arquivo, ignorar_inicio_segundos=0, retornar_detalhes=True)
            self.assertAlmostEqual(mapa['duracao'], 110, delta=1)
            self.assertTrue(any(100 <= t <= 102 for t in mapa['picos']), mapa)
            self.assertFalse(any(t < 99 for t in mapa['picos']), mapa)

    def test_overlay_png_real_preserva_cor_e_duracao(self):
        with tempfile.TemporaryDirectory() as pasta:
            png = Path(pasta) / 'marca.png'
            Image.new('RGBA', (100, 100), (255, 0, 0, 255)).save(png)
            config = {**branding.MarcaConfig(posicao='manual', largura_pct=10, x_pct=0, y_pct=0).model_dump(), 'aspecto': 1}
            result = executar_comando(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'color=black:s=1080x1920:d=1',
                '-i', str(png), '-filter_complex', '[0:v]null[v_final];' + branding.filtro_marca(config),
                '-map', '[v_marca]', '-frames:v', '1', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'],
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True)
            self.assertGreater(result.stdout[0], 240)
            self.assertLess(result.stdout[1], 15)
            indice = (500 * 1080 + 500) * 3
            self.assertEqual(result.stdout[indice:indice+3], b'\x00\x00\x00')
