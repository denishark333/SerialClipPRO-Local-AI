"""O pedido de "não suspender" dura só a execução e é sempre retirado, na mesma thread."""
import threading
import unittest
from unittest.mock import MagicMock, patch

from core import energia, pipeline
from core.energia import ES_CONTINUOUS, ES_SYSTEM_REQUIRED, manter_acordado

PEDIDO = ES_CONTINUOUS | ES_SYSTEM_REQUIRED


class KernelFalso:
    """Imita SetThreadExecutionState guardando cada chamada e a thread que a fez."""

    def __init__(self, retorno=ES_CONTINUOUS):
        self.chamadas = []
        self.retorno = retorno
        self.SetThreadExecutionState = self

    def __call__(self, flags):
        self.chamadas.append((flags, threading.get_ident()))
        return self.retorno


def no_windows(kernel):
    windll = MagicMock()
    windll.kernel32 = kernel
    return patch.multiple('core.energia', sys=MagicMock(platform='win32'),
                          ctypes=MagicMock(windll=windll, c_uint32=int))


class ManterAcordadoTest(unittest.TestCase):
    def test_pede_ao_entrar_e_retira_ao_sair(self):
        kernel = KernelFalso()
        with no_windows(kernel):
            with manter_acordado() as ativo:
                self.assertTrue(ativo)
                self.assertEqual([c[0] for c in kernel.chamadas], [PEDIDO])
        self.assertEqual([c[0] for c in kernel.chamadas], [PEDIDO, ES_CONTINUOUS])

    def test_retira_mesmo_com_erro_no_meio(self):
        kernel = KernelFalso()
        with no_windows(kernel), self.assertRaises(RuntimeError):
            with manter_acordado():
                raise RuntimeError('falhou')
        self.assertEqual([c[0] for c in kernel.chamadas], [PEDIDO, ES_CONTINUOUS])

    def test_se_o_windows_recusar_nao_tenta_retirar_e_avisa(self):
        kernel = KernelFalso(retorno=0)
        with no_windows(kernel), patch.object(energia.registro, 'aviso') as aviso:
            with manter_acordado() as ativo:
                self.assertFalse(ativo)
        self.assertEqual([c[0] for c in kernel.chamadas], [PEDIDO])
        aviso.assert_called_once()

    def test_fora_do_windows_nao_faz_nada(self):
        windll = MagicMock()
        with patch.multiple('core.energia', sys=MagicMock(platform='linux'),
                            ctypes=MagicMock(windll=windll)):
            with manter_acordado() as ativo:
                self.assertFalse(ativo)
        windll.kernel32.SetThreadExecutionState.assert_not_called()


class PipelineMantemAcordadoTest(unittest.TestCase):
    def rodar(self, efeito):
        kernel = KernelFalso()
        threads_do_trabalho = []

        def trabalho(*args, **kwargs):
            threads_do_trabalho.append(threading.get_ident())
            self.assertEqual([c[0] for c in kernel.chamadas], [PEDIDO], 'o pedido vem antes do trabalho')
            return efeito(*args, **kwargs)

        with no_windows(kernel), patch.object(pipeline, '_executar_pipeline', side_effect=trabalho) as interno:
            try:
                pipeline.executar_pipeline_background('video.mp4', 3, modo_curadoria='picos')
            except RuntimeError:
                pass
        interno.assert_called_once_with('video.mp4', 3, modo_curadoria='picos')
        return kernel, threads_do_trabalho

    def test_execucao_normal_pede_e_retira_na_mesma_thread_do_trabalho(self):
        kernel, threads = self.rodar(lambda *a, **k: None)
        self.assertEqual([c[0] for c in kernel.chamadas], [PEDIDO, ES_CONTINUOUS])
        self.assertEqual({c[1] for c in kernel.chamadas}, set(threads))

    def test_execucao_que_falha_tambem_retira(self):
        def falhar(*a, **k):
            raise RuntimeError('pipeline em andamento')
        kernel, _ = self.rodar(falhar)
        self.assertEqual([c[0] for c in kernel.chamadas], [PEDIDO, ES_CONTINUOUS])


if __name__ == '__main__':
    unittest.main()
