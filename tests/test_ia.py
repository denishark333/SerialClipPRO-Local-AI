"""Modelo de IA configurável."""
import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx
from fastapi import FastAPI
from fastapi.testclient import TestClient

from api.ia import router
from core import curation, ia
from core.execution import Execucao

INSTALADOS = [{'nome': 'llama3.1:latest', 'tamanho_gb': 4.9, 'parametros': '8.0B', 'quantizacao': 'Q4_K_M'},
              {'nome': 'qwen:14b', 'tamanho_gb': 9.0, 'parametros': '14B', 'quantizacao': 'Q4_K_M'}]


class ConfigIATests(unittest.TestCase):
    def setUp(self):
        pasta = tempfile.TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        caminho = patch.object(ia, 'CONFIG_PATH', Path(pasta.name) / 'config_ia.json')
        caminho.start()
        self.addCleanup(caminho.stop)
        memoria = patch.object(ia, 'memoria_gpu_gb', return_value=8.0)
        memoria.start()
        self.addCleanup(memoria.stop)
        app = FastAPI()
        app.include_router(router, prefix='/api')
        self.client = TestClient(app)

    def test_padrao_e_llama31(self):
        self.assertEqual(ia.modelo(), 'llama3.1')

    def test_latest_e_o_mesmo_modelo(self):
        self.assertTrue(ia.mesmo_modelo('llama3.1', 'llama3.1:latest'))
        self.assertFalse(ia.mesmo_modelo('llama3.1', 'llama3.1:70b'))

    def test_salva_somente_modelo_instalado(self):
        with patch.object(ia, 'modelos_instalados', return_value=INSTALADOS):
            self.assertEqual(self.client.put('/api/ia', json={'modelo': 'inexistente:7b'}).status_code, 422)
            self.assertEqual(ia.modelo(), 'llama3.1')
            resposta = self.client.put('/api/ia', json={'modelo': 'qwen:14b'})
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(ia.modelo(), 'qwen:14b')
        self.assertTrue(resposta.json()['modelo_instalado'])

    def test_nome_com_caracteres_invalidos_e_recusado(self):
        self.assertEqual(self.client.put('/api/ia', json={'modelo': 'qwen; rm -rf'}).status_code, 422)

    def test_catalogo_da_nome_amigavel_e_avisa_quando_nao_cabe(self):
        with patch.object(ia, 'modelos_instalados', return_value=INSTALADOS + [
                {'nome': 'gemma4:12b', 'tamanho_gb': 8.0, 'parametros': '12B', 'quantizacao': 'Q4_K_M'}]):
            dados = self.client.get('/api/ia').json()
        por_id = {m['id']: m for m in dados['instalados']}
        self.assertEqual(dados['modelo_id'], 'llama3.1:latest')
        self.assertEqual(dados['memoria_gpu_gb'], 8.0)
        self.assertEqual((por_id['llama3.1:latest']['nome'], por_id['llama3.1:latest']['perfil']), ('Llama 3.1 8B', 'Leve'))
        self.assertTrue(por_id['llama3.1:latest']['cabe_na_gpu'])
        self.assertEqual(por_id['gemma4:12b']['perfil'], 'Recomendado')
        self.assertFalse(por_id['gemma4:12b']['cabe_na_gpu'])
        # Modelo fora do catálogo continua disponível, com o nome técnico.
        self.assertEqual(por_id['qwen:14b']['nome'], 'qwen:14b')
        self.assertIsNone(por_id['qwen:14b']['cabe_na_gpu'])

    def test_sem_gpu_nvidia_nao_opina_sobre_memoria(self):
        with patch.object(ia, 'memoria_gpu_gb', return_value=None), \
                patch.object(ia, 'modelos_instalados', return_value=INSTALADOS):
            dados = self.client.get('/api/ia').json()
        self.assertTrue(all(m['cabe_na_gpu'] is None for m in dados['instalados']))

    def test_ollama_offline(self):
        with patch.object(ia, 'modelos_instalados', side_effect=httpx.ConnectError('offline')):
            dados = self.client.get('/api/ia').json()
            self.assertEqual(self.client.put('/api/ia', json={'modelo': 'qwen:14b'}).status_code, 503)
        self.assertFalse(dados['ollama_online'])
        self.assertEqual(dados['modelo'], 'llama3.1')

    def test_estado_leve_para_o_cabecalho_e_o_painel(self):
        # Sem medir a GPU: a interface repete esta consulta a cada 15 s.
        with patch.object(ia, 'memoria_gpu_gb', side_effect=AssertionError('não mede a GPU')):
            with patch.object(ia, 'modelos_instalados', return_value=INSTALADOS) as modelos:
                self.assertEqual(self.client.get('/api/ia/estado').json(),
                                 {'ollama_online': True, 'modelo': 'llama3.1', 'nuvem': False, 'modelo_instalado': True})
            self.assertEqual(modelos.call_args.kwargs, {'timeout': 2})
            with patch.object(ia, 'modelos_instalados', return_value=[m for m in INSTALADOS if 'llama' not in m['nome']]):
                self.assertFalse(self.client.get('/api/ia/estado').json()['modelo_instalado'])
            with patch.object(ia, 'modelos_instalados', side_effect=httpx.ConnectError('offline')):
                self.assertEqual(self.client.get('/api/ia/estado').json(),
                                 {'ollama_online': False, 'modelo_instalado': False, 'modelo': 'llama3.1', 'ollama_abrindo': False})

    def test_curadoria_usa_o_modelo_configurado_e_o_inclui_no_cache(self):
        ia.salvar(ia.ConfigIA(modelo='qwen:14b'))
        segmentos = [{'id': f's{i:06d}', 'start': i * 10.0, 'end': i * 10.0 + 9, 'text': f'fala {i}'} for i in range(4)]
        conteudo = json.dumps({'momentos': []})
        with tempfile.TemporaryDirectory() as cache, \
                patch.object(curation.transcription, 'CACHE_DIR', Path(cache)), \
                patch.object(curation.ollama, 'Client') as cliente, \
                contextlib.redirect_stdout(io.StringIO()):
            cliente.return_value.chat.return_value = {'message': {'content': conteudo}}
            rel = curation.analisar_contexto({'duracao': 40, 'segmentos': segmentos}, 1, Execucao(), usar_cache=True)
            self.assertEqual(cliente.return_value.chat.call_args.kwargs['model'], 'qwen:14b')
            self.assertEqual(rel['modelo'], 'qwen:14b')
            # Trocar de modelo não reaproveita a avaliação do anterior.
            ia.salvar(ia.ConfigIA(modelo='llama3.1'))
            cliente.return_value.chat.reset_mock()
            curation.analisar_contexto({'duracao': 40, 'segmentos': segmentos}, 1, Execucao(), usar_cache=True)
            cliente.return_value.chat.assert_called()


if __name__ == '__main__':
    unittest.main()


class _RegistroFalso:
    """winreg mínimo: {subchave: {valor: dado}} sob a classe de vídeo."""
    HKEY_LOCAL_MACHINE = object()

    def __init__(self, placas):
        self.placas = placas

    @contextlib.contextmanager
    def OpenKey(self, base, nome):
        yield nome if base is self.HKEY_LOCAL_MACHINE else self.placas[nome]

    def EnumKey(self, chave, indice):
        nomes = list(self.placas)
        if indice >= len(nomes):
            raise OSError('fim')
        return nomes[indice]

    def QueryValueEx(self, placa, valor):
        if valor not in placa:
            raise OSError(valor)
        return placa[valor], 0


class MemoriaGPUTests(unittest.TestCase):
    def medir(self, placas):
        with patch.dict('sys.modules', {'winreg': _RegistroFalso(placas)}), \
                patch.object(ia, '_memoria_nvidia_smi', return_value=None):
            return ia.memoria_gpu_gb()

    def test_amd_sem_nvidia_smi_usa_o_registro(self):
        self.assertEqual(self.medir({
            '0000': {'ProviderName': 'Advanced Micro Devices, Inc.', 'HardwareInformation.qwMemorySize': 16 * 1024 ** 3},
        }), 16.0)

    def test_fica_com_a_maior_placa_e_ignora_intel_e_chaves_sem_memoria(self):
        self.assertEqual(self.medir({
            '0000': {'ProviderName': 'Advanced Micro Devices, Inc.', 'HardwareInformation.qwMemorySize': 512 * 1024 ** 2},
            '0001': {'ProviderName': 'NVIDIA', 'HardwareInformation.qwMemorySize': 12 * 1024 ** 3},
            '0002': {'ProviderName': 'Intel Corporation', 'HardwareInformation.qwMemorySize': 16 * 1024 ** 3},
            '0003': {'ProviderName': 'Microsoft'},
            'Properties': {},
        }), 12.0)

    def test_sem_placa_compativel_nao_opina(self):
        self.assertIsNone(self.medir({'0000': {'ProviderName': 'Intel Corporation',
                                               'HardwareInformation.qwMemorySize': 8 * 1024 ** 3}}))
