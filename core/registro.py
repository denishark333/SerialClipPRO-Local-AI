"""Registro do app: o que ajuda a diagnosticar, separado da atividade normal.

Dois arquivos em ``<dados>/logs``, os dois com rotação:

- ``errors.log``: só avisos e erros, do app ou de bibliotecas, com data, versão e responsabilidade.
  É o arquivo que o usuário anexa num Issue: o Limpar cache não o apaga.
- ``desktop.log``: a atividade da execução (os ``print`` e o registro do app). Entra no Limpar cache.

Ruído conhecido não entra em nenhum dos dois. O player fechando a conexão de um vídeo gerava
milhares de avisos do asyncio por dia sem nada de errado (91% do errors.log antigo). Bibliotecas
falantes (httpx, faster_whisper) só registram avisos: uma linha por pedido ao Ollama não ajuda
ninguém. Uma falha que elas reportam só como informação (o Ollama respondendo 500) é registrada
pelo próprio app, com contexto, por isso o filtro é pelo significado e não pelo nível da biblioteca.
"""
import logging
import logging.handlers
import re
import sys
import threading

RAIZ = 'clippro'
#: Responsabilidade de cada registro: diz de onde veio o problema (o Ollama, o link, o disco...).
CATEGORIAS = frozenset({'ia', 'transcricao', 'fonte', 'ffmpeg', 'rostos', 'arquivos', 'player', 'pipeline', 'app',
                        'interface', 'celular'})
#: Bibliotecas que registram cada pedido ou trecho como informação: só os avisos delas interessam.
FALANTES = ('httpx', 'httpx2', 'httpcore', 'httpcore2', 'faster_whisper', 'huggingface_hub', 'urllib3')
ARQUIVO_ERROS = 'errors.log'
ARQUIVO_ATIVIDADE = 'desktop.log'
TAMANHO_ERROS, COPIAS_ERROS = 1_000_000, 2
TAMANHO_ATIVIDADE, COPIAS_ATIVIDADE = 2_000_000, 2
NIVEIS = {'DEBUG': 'DEBUG', 'INFO': 'INFO', 'WARNING': 'AVISO', 'ERROR': 'ERRO', 'CRITICAL': 'CRITICO'}
_LINK_ASSINADO = re.compile(r'https?://\S{60,}')

# Sem configurar (testes, scripts), o registro do app não vai para o stderr: fica mudo.
logging.getLogger(RAIZ).addHandler(logging.NullHandler())


def _logger(categoria):
    if categoria not in CATEGORIAS:
        raise ValueError(f'Categoria de registro desconhecida: {categoria}')
    return logging.getLogger(f'{RAIZ}.{categoria}')


def atividade(categoria, mensagem):
    """Andamento normal ou comportamento esperado (um link privado, um corte apagado no player)."""
    _logger(categoria).info(mensagem)


def aviso(categoria, mensagem):
    """Algo falhou e o app contornou (nova tentativa, CPU no lugar da GPU). Vai para o errors.log."""
    _logger(categoria).warning(mensagem)


def erro(categoria, mensagem, excecao=None):
    """Falha que interrompeu uma tarefa. Com ``excecao``, o traceback vai junto."""
    exc_info = (type(excecao), excecao, excecao.__traceback__) if excecao is not None else None
    _logger(categoria).error(mensagem, exc_info=exc_info)


def categoria_de(excecao, padrao='pipeline'):
    """Responsabilidade de uma falha pelo tipo da exceção, sem importar as bibliotecas."""
    from core.erros import ErroFFmpeg
    from core.execution import ConexaoTravada, SemAvanco
    modulo = type(excecao).__module__ or ''
    # Erros que já dizem a própria responsabilidade (ErroEsperado).
    if getattr(excecao, 'categoria', None) in CATEGORIAS:
        return excecao.categoria
    if isinstance(excecao, ConexaoTravada):
        return 'fonte'
    if isinstance(excecao, (ErroFFmpeg, SemAvanco)):
        return 'ffmpeg'
    if modulo.startswith('yt_dlp'):
        return 'fonte'
    if modulo.startswith(('ollama', 'httpx')):
        return 'ia'
    if isinstance(excecao, (FileNotFoundError, PermissionError, IsADirectoryError)):
        return 'arquivos'
    return padrao


def ruido(registro):
    """True para o que é sabidamente inofensivo: não vai para nenhum arquivo."""
    excecao = registro.exc_info[1] if registro.exc_info else None
    # Exceções que o próprio app marca como esperadas (o player pedindo um corte apagado).
    if getattr(excecao, 'ruido_esperado', False):
        return True
    if registro.name == 'asyncio':
        # O player fecha a conexão de um vídeo ao trocar de corte ou de aba: o Windows avisa a cada envio.
        if registro.getMessage().startswith('socket.send() raised exception'):
            return True
        if isinstance(excecao, (ConnectionResetError, ConnectionAbortedError, BrokenPipeError)):
            return True
    return False


class _SemRuido(logging.Filter):
    def filter(self, registro):
        return not ruido(registro)


class _Formato(logging.Formatter):
    def __init__(self, versao):
        super().__init__(f'%(asctime)s | {versao} | %(nivel)s | %(categoria)s | %(message)s', '%Y-%m-%d %H:%M:%S')

    def format(self, registro):
        registro.nivel = NIVEIS.get(registro.levelname, registro.levelname)
        nome = registro.name
        registro.categoria = nome[len(RAIZ) + 1:] if nome.startswith(RAIZ + '.') else nome
        # O errors.log vai anexado em Issues públicos: links assinados (CDN da Twitch, googlevideo) levam
        # tokens de acesso. Endereços longos assim saem do texto; os curtos (127.0.0.1, sites) ficam.
        return _LINK_ASSINADO.sub('<link omitido>', super().format(registro))


class _SaidaParaRegistro:
    """``sys.stdout``/``sys.stderr`` do app sem console: cada linha escrita vira atividade.

    Barras de progresso (``\\r``) valem só pelo último estado da linha, como num terminal.
    """
    encoding = 'utf-8'
    errors = 'replace'

    def __init__(self, nome):
        self._log = logging.getLogger(f'{RAIZ}.{nome}')
        self._resto = ''
        self._lock = threading.Lock()
        self._dentro = threading.local()

    def write(self, texto):
        # Um erro dentro do próprio registro escreve no stderr: não entra de novo (evita laço).
        if getattr(self._dentro, 'ativo', False):
            return len(texto)
        with self._lock:
            *linhas, self._resto = (self._resto + texto).split('\n')
            self._resto = self._resto[-4000:]
        self._dentro.ativo = True
        try:
            for linha in linhas:
                linha = linha.rsplit('\r', 1)[-1].rstrip()
                if linha:
                    self._log.info(linha)
        finally:
            self._dentro.ativo = False
        return len(texto)

    def flush(self):
        pass

    def isatty(self):
        return False


def _registrar_excecoes():
    """Exceções não tratadas (no app ou numa thread) vão para o errors.log, com traceback."""
    log = logging.getLogger(f'{RAIZ}.app')

    def no_app(tipo, valor, rastro):
        # Ctrl+C no terminal (servidor de desenvolvimento) é encerramento normal, não falha do app.
        if issubclass(tipo, KeyboardInterrupt):
            log.info('Encerrado pelo Ctrl+C.')
            return
        log.critical('Exceção não tratada', exc_info=(tipo, valor, rastro))

    def na_thread(args):
        if args.exc_type is SystemExit:
            return
        log.error(f'Exceção não tratada na thread {getattr(args.thread, "name", "?")}',
                  exc_info=(args.exc_type, args.exc_value, args.exc_traceback))
    sys.excepthook = no_app
    threading.excepthook = na_thread


def configurar(pasta, versao, *, console=False, redirecionar_saida=False):
    """Liga os dois arquivos com rotação. Pode ser chamado de novo: troca os destinos anteriores."""
    pasta.mkdir(parents=True, exist_ok=True)
    raiz = logging.getLogger()
    for destino in [h for h in raiz.handlers if getattr(h, '_clippro', False)]:
        raiz.removeHandler(destino)
        destino.close()
    formato, sem_ruido = _Formato(versao), _SemRuido()
    erros = logging.handlers.RotatingFileHandler(pasta / ARQUIVO_ERROS, maxBytes=TAMANHO_ERROS,
                                                 backupCount=COPIAS_ERROS, encoding='utf-8', delay=True)
    erros.setLevel(logging.WARNING)
    destinos = [erros]
    if redirecionar_saida:
        atividade_ = logging.handlers.RotatingFileHandler(pasta / ARQUIVO_ATIVIDADE, maxBytes=TAMANHO_ATIVIDADE,
                                                          backupCount=COPIAS_ATIVIDADE, encoding='utf-8', delay=True)
        atividade_.setLevel(logging.INFO)
        destinos.append(atividade_)
    if console:
        tela = logging.StreamHandler(sys.__stderr__ or sys.stderr)
        tela.setLevel(logging.INFO)
        destinos.append(tela)
    for destino in destinos:
        destino.setFormatter(formato)
        destino.addFilter(sem_ruido)
        destino._clippro = True
        raiz.addHandler(destino)
    raiz.setLevel(logging.INFO)
    for nome in FALANTES:
        logging.getLogger(nome).setLevel(logging.WARNING)
    # Uma falha ao gravar (disco cheio, rotação recusada) não pode derrubar o app nem gerar laço.
    logging.raiseExceptions = False
    if redirecionar_saida:
        sys.stdout = _SaidaParaRegistro('saida')
        sys.stderr = _SaidaParaRegistro('saida')
    _registrar_excecoes()
