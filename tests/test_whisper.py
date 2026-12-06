import contextlib
import io
import logging
import unittest
from unittest.mock import MagicMock, patch

from core import whisper


class Coletor(logging.Handler):
    """Guarda as mensagens de um logger."""
    def __init__(self):
        super().__init__()
        self.linhas = []

    def emit(self, registro):
        self.linhas.append(registro.getMessage())


class CarregarModeloTests(unittest.TestCase):
    def setUp(self):
        whisper.redefinir()
        self.addCleanup(whisper.redefinir)

    def carregar(self, gpus=1, precisoes=('float16', 'int8'), gpu_falha=False):
        def criar(modelo, device, compute_type, local_files_only=False):
            instancia = MagicMock(device=device, compute_type=compute_type)
            if device == 'cuda' and gpu_falha:
                instancia.transcribe.side_effect = RuntimeError('Library cudnn_ops64_9.dll is not found')
            else:
                instancia.transcribe.return_value = (iter([]), None)
            return instancia

        with patch('faster_whisper.WhisperModel', side_effect=criar) as classe, \
                patch('ctranslate2.get_cuda_device_count', return_value=gpus), \
                patch('ctranslate2.get_supported_compute_types', return_value=set(precisoes)), \
                contextlib.redirect_stdout(io.StringIO()) as saida:
            # Avisos (GPU recusada) e a escolha feita saem pelo registro do app, não pelo print.
            avisos = Coletor()
            logger = logging.getLogger('clippro.transcricao')
            nivel = logger.level
            logger.setLevel(logging.INFO)
            logger.addHandler(avisos)
            try:
                primeiro = whisper.carregar_modelo()
                segundo = whisper.carregar_modelo()
            finally:
                logger.removeHandler(avisos)
                logger.setLevel(nivel)
        return primeiro, segundo, classe, saida.getvalue() + '\n'.join(avisos.linhas)

    def test_usa_gpu_testada_com_a_melhor_precisao(self):
        primeiro, segundo, classe, saida = self.carregar()
        self.assertEqual((primeiro.device, primeiro.compute_type), ('cuda', 'float16'))
        self.assertEqual((segundo.device, segundo.compute_type), ('cuda', 'float16'))
        # Só o primeiro modelo passa pelo teste de inferência.
        primeiro.transcribe.assert_called_once()
        segundo.transcribe.assert_not_called()
        self.assertEqual(whisper.dispositivo(), 'GPU')
        self.assertIn('CUDA/float16', saida)

    def test_sem_float16_usa_proxima_precisao_suportada(self):
        primeiro, _, _, _ = self.carregar(precisoes=('int8_float16', 'int8'))
        self.assertEqual(primeiro.compute_type, 'int8_float16')

    def test_falha_na_primeira_inferencia_volta_para_cpu(self):
        primeiro, segundo, _, saida = self.carregar(gpu_falha=True)
        self.assertEqual((primeiro.device, primeiro.compute_type), ('cpu', 'int8'))
        self.assertEqual(segundo.device, 'cpu')
        self.assertEqual(whisper.dispositivo(), 'CPU')
        self.assertIn('GPU indisponível', saida)

    def test_sem_gpu_usa_cpu_sem_tentar_cuda(self):
        primeiro, _, classe, _ = self.carregar(gpus=0)
        self.assertEqual(primeiro.device, 'cpu')
        self.assertTrue(all(c.kwargs['device'] == 'cpu' for c in classe.call_args_list))


class ModeloDoDiscoTests(unittest.TestCase):
    """O modelo vem do disco quando já foi baixado: nenhuma consulta ao Hugging Face a cada carga."""

    def test_modelo_no_disco_nao_consulta_a_internet(self):
        classe = MagicMock()
        whisper._abrir(classe, device='cpu', compute_type='int8')
        classe.assert_called_once_with(whisper.MODELO, local_files_only=True, device='cpu', compute_type='int8')

    def test_primeira_vez_baixa_o_modelo(self):
        from huggingface_hub.errors import LocalEntryNotFoundError
        classe = MagicMock(side_effect=[LocalEntryNotFoundError('sem cópia no disco'), 'modelo baixado'])
        self.assertEqual(whisper._abrir(classe, device='cpu', compute_type='int8'), 'modelo baixado')
        self.assertEqual(classe.call_args_list[1].kwargs, {'device': 'cpu', 'compute_type': 'int8'})

    def test_outra_falha_nao_vai_a_internet(self):
        # Uma falha de CUDA não tem nada a ver com o modelo no disco: sobe sem uma consulta inútil.
        classe = MagicMock(side_effect=RuntimeError('CUDA failed with error 999'))
        with self.assertRaises(RuntimeError):
            whisper._abrir(classe, device='cuda', compute_type='float16')
        self.assertEqual(classe.call_count, 1)


class DllsCudaTests(unittest.TestCase):
    def setUp(self):
        whisper._dlls_registradas = False
        self.addCleanup(setattr, whisper, '_dlls_registradas', False)

    def registrar(self, pasta_dados, com_cublas, app_instalado=None):
        import tempfile
        from pathlib import Path
        cuda = Path(pasta_dados) / 'tools' / 'cuda'
        if com_cublas:
            cuda.mkdir(parents=True)
            (cuda / 'cublas64_12.dll').write_bytes(b'')
        with patch.object(whisper, 'pasta_cuda_instalada', return_value=cuda), \
                patch.object(whisper, 'pasta_cuda_do_app_instalado', return_value=app_instalado), \
                patch.object(whisper.sys, 'platform', 'win32'),                 patch.object(whisper.sys, 'path', [tempfile.gettempdir() + '/sem-nvidia']),                 patch.object(whisper.os, 'add_dll_directory', create=True) as registrar,                 patch.dict(whisper.os.environ, {'PATH': 'C:/sistema'}):
            whisper._registrar_dlls_cuda()
            return [c.args[0] for c in registrar.call_args_list], whisper.os.environ['PATH'], cuda

    def test_app_instalado_usa_o_cublas_da_pasta_de_dados(self):
        import tempfile
        with tempfile.TemporaryDirectory() as pasta:
            registradas, caminho, cuda = self.registrar(pasta, True)
            self.assertEqual(registradas, [str(cuda)])
            self.assertTrue(caminho.startswith(str(cuda)))

    def test_dev_usa_o_cublas_do_app_instalado_na_maquina(self):
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as pasta:
            do_app = Path(pasta) / 'app' / 'tools' / 'cuda'
            do_app.mkdir(parents=True)
            (do_app / 'cublas64_12.dll').write_bytes(b'')
            registradas, caminho, _ = self.registrar(Path(pasta) / 'repo', False, app_instalado=do_app)
            self.assertEqual(registradas, [str(do_app)])
            self.assertTrue(caminho.startswith(str(do_app)))

    def test_pasta_de_dados_tem_prioridade_sobre_o_app_instalado(self):
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as pasta:
            do_app = Path(pasta) / 'app' / 'tools' / 'cuda'
            do_app.mkdir(parents=True)
            (do_app / 'cublas64_12.dll').write_bytes(b'')
            registradas, _, cuda = self.registrar(Path(pasta) / 'repo', True, app_instalado=do_app)
            self.assertEqual(registradas, [str(cuda)])

    def test_app_compilado_nao_procura_fora_da_propria_pasta(self):
        with patch.object(whisper.sys, 'frozen', True, create=True):
            self.assertIsNone(whisper.pasta_cuda_do_app_instalado())

    def test_sem_aceleracao_instalada_nada_e_registrado(self):
        import tempfile
        with tempfile.TemporaryDirectory() as pasta:
            registradas, _, _ = self.registrar(pasta, False)
            self.assertEqual(registradas, [])


if __name__ == '__main__':
    unittest.main()
