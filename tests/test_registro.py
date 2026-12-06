import logging
import sys
import tempfile
import threading
import unittest
from pathlib import Path

from core import registro
from core.erros import ErroFFmpeg
from core.execution import SemAvanco


def gravar(nome, nivel, mensagem, excecao=None):
    logger = logging.getLogger(nome)
    exc_info = (type(excecao), excecao, None) if excecao else None
    logger.log(nivel, mensagem, exc_info=exc_info)


class RegistroTests(unittest.TestCase):
    """Os dois arquivos do app: errors.log só com o que ajuda a diagnosticar, desktop.log com a atividade."""

    def setUp(self):
        self.pasta = Path(tempfile.mkdtemp())
        raiz = logging.getLogger()
        self.antes = (list(raiz.handlers), raiz.level, sys.stdout, sys.stderr, sys.excepthook,
                      threading.excepthook, logging.raiseExceptions,
                      {n: logging.getLogger(n).level for n in registro.FALANTES})
        self.addCleanup(self.restaurar)

    def restaurar(self):
        raiz = logging.getLogger()
        handlers, nivel, sys.stdout, sys.stderr, sys.excepthook, threading.excepthook, \
            logging.raiseExceptions, falantes = self.antes
        for destino in list(raiz.handlers):
            if destino not in handlers:
                raiz.removeHandler(destino)
                destino.close()
        raiz.setLevel(nivel)
        for nome, nivel_falante in falantes.items():
            logging.getLogger(nome).setLevel(nivel_falante)

    def configurar(self, **opcoes):
        saida_original = sys.stdout, sys.stderr
        registro.configurar(self.pasta, '9.9.9', **opcoes)
        return saida_original

    def ler(self, nome):
        for destino in logging.getLogger().handlers:
            destino.flush()
        caminho = self.pasta / nome
        return caminho.read_text(encoding='utf-8') if caminho.exists() else ''

    def test_errors_log_tem_data_versao_nivel_e_responsabilidade(self):
        self.configurar()
        registro.aviso('ia', 'Curadoria: bloco 7/40 não avaliado (falha_ollama): 500')
        linha = self.ler('errors.log').strip()
        self.assertRegex(linha, r'^\d{4}-\d\d-\d\d \d\d:\d\d:\d\d \| 9\.9\.9 \| AVISO \| ia \| Curadoria: bloco 7/40')

    def test_links_assinados_nao_vao_para_o_arquivo(self):
        self.configurar()
        assinado = 'https://d1m7jfoe9zdc1j.cloudfront.net/' + 'a1b2c3' * 15 + '/chunked/index-dvr.m3u8?token=segredo'
        registro.aviso('ffmpeg', f'[in#0] Error opening input {assinado}: Server returned 403 Forbidden')
        registro.aviso('ia', 'POST http://127.0.0.1:11434/api/chat 500')
        texto = self.ler('errors.log')
        self.assertNotIn('segredo', texto)
        self.assertIn('Error opening input <link omitido> Server returned 403', texto)
        self.assertIn('http://127.0.0.1:11434/api/chat', texto)

    def test_atividade_e_bibliotecas_falantes_nao_entram_no_errors_log(self):
        self.configurar(redirecionar_saida=True)
        registro.atividade('player', 'Vídeo removido durante a reprodução')
        gravar('httpx', logging.INFO, 'HTTP Request: POST http://127.0.0.1:11434/api/chat "HTTP/1.1 200 OK"')
        gravar('faster_whisper', logging.INFO, 'Processing audio with duration 01:00.011')
        self.assertEqual(self.ler('errors.log'), '')
        atividade = self.ler('desktop.log')
        self.assertIn('Vídeo removido', atividade)
        # Uma linha por pedido ao Ollama não ajuda a diagnosticar nada.
        self.assertNotIn('HTTP Request', atividade)
        self.assertNotIn('Processing audio', atividade)

    def test_ruido_do_player_nao_entra_em_nenhum_arquivo(self):
        self.configurar(redirecionar_saida=True)
        gravar('asyncio', logging.WARNING, 'socket.send() raised exception.')
        gravar('asyncio', logging.ERROR, 'Exception in callback _ProactorBasePipeTransport._call_connection_lost(None)',
               ConnectionResetError(10054, 'Foi forçado o cancelamento de uma conexão existente'))

        class Esperada(OSError):
            ruido_esperado = True
        gravar('uvicorn.error', logging.ERROR, 'Exception in ASGI application', Esperada('corte apagado'))
        self.assertEqual(self.ler('errors.log'), '')
        self.assertEqual(self.ler('desktop.log'), '')

    def test_erro_real_de_biblioteca_continua_no_errors_log(self):
        self.configurar()
        # Outros testes podem aplicar a configuração padrão do uvicorn (propagate=False); o app usa log_config=None.
        uvicorn_log = logging.getLogger('uvicorn')
        propagava = uvicorn_log.propagate
        uvicorn_log.propagate = True
        self.addCleanup(setattr, uvicorn_log, 'propagate', propagava)
        gravar('uvicorn.error', logging.ERROR, 'Exception in ASGI application', KeyError('campo'))
        gravar('asyncio', logging.ERROR, 'Task exception was never retrieved', RuntimeError('falhou'))
        texto = self.ler('errors.log')
        self.assertIn('ERRO | uvicorn.error | Exception in ASGI application', texto)
        self.assertIn('KeyError', texto)
        self.assertIn('Task exception was never retrieved', texto)

    def test_print_do_app_sem_console_vira_atividade_com_data(self):
        self.configurar(redirecionar_saida=True)
        print('[Extração 1/3] Iniciando trecho 10.00s–40.00s.')
        sys.stdout.write('Baixando: 10%\rBaixando: 55%\rBaixando: 100%\n')
        atividade = self.ler('desktop.log')
        self.assertRegex(atividade, r'\| 9\.9\.9 \| INFO \| saida \| \[Extração 1/3\] Iniciando trecho')
        # Barra de progresso: só o último estado da linha, como no terminal.
        self.assertIn('Baixando: 100%', atividade)
        self.assertNotIn('Baixando: 55%', atividade)
        self.assertEqual(self.ler('errors.log'), '')

    def test_configurar_de_novo_nao_duplica_linhas(self):
        self.configurar()
        self.configurar()
        registro.aviso('app', 'uma vez')
        self.assertEqual(self.ler('errors.log').count('uma vez'), 1)

    def test_rotacao_mantem_o_errors_log_e_guarda_os_anteriores(self):
        self.configurar()
        (self.pasta / 'errors.log').write_text('antigo\n' * 10, encoding='utf-8')
        destino = next(h for h in logging.getLogger().handlers if getattr(h, '_clippro', False))
        destino.maxBytes = 200
        for numero in range(20):
            registro.aviso('app', f'aviso {numero}')
        self.assertTrue((self.pasta / 'errors.log').exists())
        self.assertTrue((self.pasta / 'errors.log.1').exists())
        self.assertFalse((self.pasta / f'errors.log.{registro.COPIAS_ERROS + 1}').exists())

    def test_excecao_nao_tratada_numa_thread_vai_para_o_errors_log(self):
        self.configurar()

        def falhar():
            raise RuntimeError('quebrou na thread')
        tarefa = threading.Thread(target=falhar, name='tarefa-teste')
        tarefa.start()
        tarefa.join()
        texto = self.ler('errors.log')
        self.assertIn('ERRO | app | Exceção não tratada na thread tarefa-teste', texto)
        self.assertIn('RuntimeError: quebrou na thread', texto)

    def test_ctrl_c_e_encerramento_normal_e_nao_vai_para_o_errors_log(self):
        self.configurar(redirecionar_saida=True)
        try:
            raise KeyboardInterrupt
        except KeyboardInterrupt:
            sys.excepthook(*sys.exc_info())
        self.assertEqual(self.ler('errors.log'), '')
        self.assertIn('INFO | app | Encerrado pelo Ctrl+C.', self.ler('desktop.log'))

    def test_excecao_nao_tratada_no_app_continua_critica(self):
        self.configurar()
        try:
            raise RuntimeError('quebrou no app')
        except RuntimeError:
            sys.excepthook(*sys.exc_info())
        texto = self.ler('errors.log')
        self.assertIn('CRITICO | app | Exceção não tratada', texto)
        self.assertIn('RuntimeError: quebrou no app', texto)

    def test_categoria_pela_excecao(self):
        class DownloadError(Exception):
            pass
        DownloadError.__module__ = 'yt_dlp.utils'

        class ResponseError(Exception):
            pass
        ResponseError.__module__ = 'ollama._types'
        self.assertEqual(registro.categoria_de(ErroFFmpeg('x', 'stderr')), 'ffmpeg')
        self.assertEqual(registro.categoria_de(SemAvanco('x')), 'ffmpeg')
        self.assertEqual(registro.categoria_de(DownloadError('privado')), 'fonte')
        self.assertEqual(registro.categoria_de(ResponseError('500')), 'ia')
        self.assertEqual(registro.categoria_de(FileNotFoundError('x')), 'arquivos')
        self.assertEqual(registro.categoria_de(RuntimeError('x')), 'pipeline')
        self.assertEqual(registro.categoria_de(RuntimeError('x'), 'app'), 'app')

    def test_categoria_desconhecida_e_recusada(self):
        with self.assertRaises(ValueError):
            registro.aviso('outra', 'x')


class MidiaRemovidaTests(unittest.TestCase):
    def test_corte_apagado_durante_a_reproducao_e_ruido_esperado(self):
        from api.media import MidiaRemovida
        erro = MidiaRemovida('corte apagado')
        self.assertIsInstance(erro, OSError)
        registro_log = logging.LogRecord('uvicorn.error', logging.ERROR, __file__, 1, 'Exception in ASGI application',
                                         None, (MidiaRemovida, erro, None))
        self.assertTrue(registro.ruido(registro_log))


if __name__ == '__main__':
    unittest.main()
