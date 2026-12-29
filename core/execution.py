"""Controle de uma execução local, compartilhado por todas as interfaces."""
import os
import re
import subprocess
import tempfile
import threading
import time
from contextlib import contextmanager
from functools import lru_cache
from pathlib import Path
from core.textos import tr

from core.config import estado_pipeline, estado_lock, formatar_tempo
from core import registro


class PipelineCancelado(Exception):
    pass


class Execucao:
    def __init__(self):
        self.cancelamento = threading.Event()

    def verificar(self):
        if self.cancelamento.is_set():
            raise PipelineCancelado("Pipeline cancelado pelo usuário.")


_ativa = None
_manutencao = False
#: A fila de vídeos está rodando: entre dois vídeos não há execução ativa, mas o app não está livre.
_fila = False


def marcar_fila(rodando):
    global _fila
    with estado_lock:
        _fila = rodando


def operacao_em_andamento():
    with estado_lock:
        return _ativa is not None or _manutencao or _fila


def reservar_manutencao():
    global _manutencao
    with estado_lock:
        if _ativa is not None or _manutencao:
            return False
        _manutencao = True
        return True


def liberar_manutencao():
    global _manutencao
    with estado_lock:
        _manutencao = False


def reservar_execucao():
    global _ativa
    with estado_lock:
        if _ativa is not None or _manutencao:
            return None
        _ativa = Execucao()
        estado_pipeline.update(
            status=tr('status.preparando_execucao'), etapa=0, progresso_pct=0,
            videos=[], tempo_inicio=time.time(), tempo_decorrido="00:00",
            tempo_total="00:00", executando=True, cancelando=False, cancelado=False,
            relatorio_curadoria=None, resumo_curadoria=None,
            tempos_etapas={}, encoder=None, encoder_tentativa=None, cortes_com_falha=[],
        )
        return _ativa


def solicitar_cancelamento(execucao=None):
    """Cancela a execução ativa; com ``execucao``, só se a ativa for ela."""
    with estado_lock:
        if _ativa is None or (execucao is not None and _ativa is not execucao):
            return False
        _ativa.cancelamento.set()
        estado_pipeline.update(cancelando=True, status=tr('status.cancelando'))
        return True


def finalizar_execucao(execucao):
    global _ativa
    with estado_lock:
        if _ativa is execucao:
            if execucao.cancelamento.is_set():
                estado_pipeline.update(status=tr('status.cancelado'), etapa=-1, cancelado=True)
            estado_pipeline.update(executando=False, cancelando=False, encoder_tentativa=None)
            estado_pipeline["tempo_total"] = formatar_tempo(time.time() - estado_pipeline["tempo_inicio"])
            estado_pipeline["tempo_decorrido"] = estado_pipeline["tempo_total"]
            _ativa = None


#: Depois de encerrar um processo, quanto tempo (s) esperar a saída dele fechar antes de seguir sem ela.
ESPERA_APOS_ENCERRAR = 10


def encerrar_arvore(processo):
    """Encerra o processo e os que ele abriu.

    O FFmpeg instalado pelo Chocolatey (e outros gerenciadores) é um atalho: um executável pequeno que
    abre o FFmpeg verdadeiro como filho. Encerrar só o atalho deixava o FFmpeg vivo, segurando a saída;
    o vigia de travamento e o cancelamento ficavam esperando por ele.
    """
    if os.name == 'nt' and processo.poll() is None:
        try:
            subprocess.run(['taskkill', '/PID', str(processo.pid), '/T', '/F'], stdout=subprocess.DEVNULL,
                           stderr=subprocess.DEVNULL, timeout=10, creationflags=subprocess.CREATE_NO_WINDOW)
        except (OSError, subprocess.SubprocessError):
            pass  # sem o taskkill, ao menos o processo principal é encerrado abaixo
    if processo.poll() is None:
        processo.kill()


#: O Windows não abre um programa com mais de 32.767 letras de comando. Muitos zooms, efeitos e trechos por trás da pessoa passam disso.
COMANDO_MAXIMO = 30_000


@lru_cache(maxsize=4)
def _filtro_em_arquivo(ffmpeg):
    """A opção que lê o filtro de um arquivo: a de hoje existe desde o FFmpeg 7, e a antiga vai sair das versões novas."""
    versao = subprocess.run([ffmpeg, '-version'], capture_output=True, text=True, errors='replace', timeout=30,
                            creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0)).stdout
    numero = re.match(r'ffmpeg version n?(\d+)\.', versao)
    return '-filter_complex_script' if numero and int(numero[1]) < 7 else '-/filter_complex'


@contextmanager
def _que_cabe(comando):
    """O ``comando`` num tamanho que o Windows aceita: o filtro comprido demais vai num arquivo, apagado no fim."""
    if '-filter_complex' not in comando or len(subprocess.list2cmdline(map(str, comando))) < COMANDO_MAXIMO:
        yield comando
        return
    onde = comando.index('-filter_complex')
    with tempfile.TemporaryDirectory(prefix='clippro_filtro_', ignore_cleanup_errors=True) as pasta:
        arquivo = Path(pasta) / 'filtro.txt'
        arquivo.write_text(comando[onde + 1], encoding='utf-8', newline='\n')
        yield [*comando[:onde], _filtro_em_arquivo(comando[0]), str(arquivo), *comando[onde + 2:]]


def executar_comando(comando, execucao=None, timeout=None, check=False, monitor=None, intervalo_monitor=15, **kwargs):
    """Drena pipes enquanto aguarda e encerra somente o subprocesso desta operação."""
    if execucao:
        execucao.verificar()
    if os.name == "nt":
        kwargs.setdefault("creationflags", subprocess.CREATE_NO_WINDOW)
    if kwargs.get("text"):
        kwargs.setdefault("errors", "replace")
    inicio = time.monotonic()
    proximo_monitor = inicio + intervalo_monitor
    with _que_cabe(comando) as cabe, subprocess.Popen(cabe, **kwargs) as processo:
        try:
            while True:
                if execucao:
                    execucao.verificar()
                if timeout is not None and time.monotonic() - inicio >= timeout:
                    raise subprocess.TimeoutExpired(comando, timeout)
                try:
                    stdout, stderr = processo.communicate(timeout=0.2)
                    break
                except subprocess.TimeoutExpired:
                    agora = time.monotonic()
                    if monitor and agora >= proximo_monitor:
                        monitor(agora - inicio)
                        proximo_monitor = agora + intervalo_monitor
                    continue
        except BaseException:
            encerrar_arvore(processo)
            try:
                processo.communicate(timeout=ESPERA_APOS_ENCERRAR)
            except subprocess.TimeoutExpired:
                pass  # um processo que sobrou ainda segura a saída: segue sem ela, em vez de esperar
            raise
        if execucao:
            execucao.verificar()
        resultado = subprocess.CompletedProcess(comando, processo.returncode, stdout, stderr)
        if check:
            resultado.check_returncode()
        return resultado


#: Trabalhos que o app refaz quando a pessoa pede de novo: a prévia do estúdio e a cópia do player.
_dispensaveis = set()
_dispensaveis_mudou = threading.Condition()


@contextmanager
def dispensavel():
    """Execução de um trabalho que ninguém perde: não segura o fechar do app, que o encerra junto."""
    execucao = Execucao()
    with _dispensaveis_mudou:
        _dispensaveis.add(execucao)
    try:
        yield execucao
    finally:
        with _dispensaveis_mudou:
            _dispensaveis.discard(execucao)
            _dispensaveis_mudou.notify_all()


def encerrar_dispensaveis():
    with _dispensaveis_mudou:
        for execucao in _dispensaveis:
            execucao.cancelamento.set()


def esperar_dispensaveis(prazo=ESPERA_APOS_ENCERRAR):
    """True se todos terminaram (processo encerrado e arquivos provisórios apagados) dentro do ``prazo`` (s)."""
    with _dispensaveis_mudou:
        return _dispensaveis_mudou.wait_for(lambda: not _dispensaveis, prazo)


#: De quanto em quanto tempo (s) uma espera confere se a pessoa cancelou.
INTERVALO_CANCELAMENTO = 0.5


def aguardar(funcao, execucao, ao_cancelar=None):
    """Roda ``funcao`` à parte e confere o cancelamento enquanto ela não termina.

    A resposta de uma IA pode levar minutos; o cancelamento vale na hora, e o que ainda chegar é descartado.
    ``ao_cancelar`` interrompe o que ficou rodando (fechar a conexão, por exemplo).
    """
    resultado = {}

    def rodar():
        try:
            resultado['valor'] = funcao()
        except BaseException as erro:  # noqa: BLE001 - devolvida para quem esperava
            resultado['erro'] = erro
    tarefa = threading.Thread(target=rodar, name='espera-cancelavel', daemon=True)
    tarefa.start()
    while tarefa.is_alive():
        try:
            execucao.verificar()
        except PipelineCancelado:
            if ao_cancelar:
                ao_cancelar()
            raise
        tarefa.join(INTERVALO_CANCELAMENTO)
    if 'erro' in resultado:
        raise resultado['erro']
    return resultado['valor']


class SemAvanco(Exception):
    """O FFmpeg ficou sem gravar progresso além do limite."""


def vigiar_avanco(arquivo_progresso, limite, rotulo, relatar_apos=0):
    """Monitor para ``executar_comando`` de um FFmpeg rodando com ``-progress arquivo_progresso``.

    Uma queda de conexão com a CDN (anti-cheat de jogo, troca de rede) deixa o FFmpeg esperando
    para sempre um dado que não vem, sem erro. Sem quadro nem tempo novos por ``limite`` segundos,
    levanta ``SemAvanco`` e ``executar_comando`` encerra o processo. Crie um por tentativa.

    ``relatar_apos``: só escreve a linha de andamento depois de tantos segundos parado (etapas
    longas com monitor frequente, como a varredura de horas de áudio, não enchem o log).
    """
    arquivo_progresso = Path(arquivo_progresso)
    ultimo = [None, time.monotonic()]

    def monitorar(decorrido):
        dados = {}
        try:
            with arquivo_progresso.open('rb') as arquivo:
                arquivo.seek(0, 2)
                arquivo.seek(max(0, arquivo.tell() - 8192))
                linhas = arquivo.read().decode('utf-8', errors='replace').splitlines()
            for linha in linhas:
                chave, separador, valor = linha.partition('=')
                if separador:
                    dados[chave] = valor
        except OSError:
            pass
        sinal = (dados.get('frame'), dados.get('out_time_us'))
        if sinal != ultimo[0] and sinal != (None, None):
            ultimo[:] = [sinal, time.monotonic()]
        sem_avanco = time.monotonic() - ultimo[1]
        detalhe = (f"vídeo processado {dados.get('out_time', '?')}; velocidade {dados.get('speed', '?')}"
                   if dados else 'aguardando o primeiro progresso do FFmpeg')
        if sem_avanco >= relatar_apos:
            registro.atividade('ffmpeg', f"{rotulo} {decorrido:.0f}s decorridos; {detalhe}; "
                  f"{sem_avanco:.0f}s sem novo avanço observado.")
        if sem_avanco >= limite:
            raise SemAvanco(f"Sem avanço por {limite}s; FFmpeg encerrado")
    return monitorar


#: Etapas que leem a fonte pela rede (varredura de áudio, amostras, áudio do Contexto): sem nenhum
#: avanço por este tempo (s), a conexão é dada como travada. Igual ao do preview, que também abre a fonte.
LIMITE_SEM_AVANCO_REDE = 90
#: Tentativas de cada etapa de rede. A varredura recomeça do zero (pode ser uma VOD de horas):
#: uma nova tentativa cobre uma queda passageira; travar de novo indica um problema que persiste.
TENTATIVAS_REDE = 2
ESPERA_NOVA_TENTATIVA_REDE = 3


class ConexaoTravada(RuntimeError):
    """A fonte parou de mandar dados em todas as tentativas; a mensagem é a frase para a tela."""


INTERVALO_MONITOR_REDE = 5


def executar_vigiado(comando, *, execucao, arquivo_progresso, rotulo, etapa, monitor_extra=None,
                     intervalo_monitor=None, limite=None, tentativas=None, **kwargs):
    """``executar_comando`` de um FFmpeg que lê da rede, com vigia de travamento e nova tentativa.

    Acrescenta ``-nostats -progress`` ao comando. Sem avanço por ``limite`` segundos, o FFmpeg é
    encerrado, o aviso vai para o errors.log e a etapa recomeça; travou em todas as tentativas,
    levanta ``ConexaoTravada`` com uma frase clara (``etapa`` é a chave de texto do que travou).
    ``monitor_extra(decorrido)`` roda junto com o vigia (a barra de progresso da varredura).
    """
    # Lidos na hora da chamada: os testes simulam uma queda com limites de poucos segundos.
    limite = LIMITE_SEM_AVANCO_REDE if limite is None else limite
    tentativas = TENTATIVAS_REDE if tentativas is None else tentativas
    intervalo_monitor = min(INTERVALO_MONITOR_REDE if intervalo_monitor is None else intervalo_monitor, limite)
    arquivo_progresso = Path(arquivo_progresso)
    comando = [comando[0], '-nostats', '-progress', str(arquivo_progresso)] + list(comando[1:])
    for tentativa in range(1, tentativas + 1):
        arquivo_progresso.unlink(missing_ok=True)
        vigia = vigiar_avanco(arquivo_progresso, limite, rotulo, relatar_apos=15)

        def monitor(decorrido, vigia=vigia):
            if monitor_extra:
                monitor_extra(decorrido)
            vigia(decorrido)
        try:
            return executar_comando(comando, execucao=execucao, monitor=monitor,
                                    intervalo_monitor=intervalo_monitor, **kwargs)
        except SemAvanco as parada:
            registro.aviso('fonte', f'{rotulo} {parada} (tentativa {tentativa}/{tentativas}).')
            if tentativa == tentativas:
                raise ConexaoTravada(tr('rede.travou', etapa=tr(etapa), segundos=limite,
                                        tentativas=tentativas)) from parada
            if execucao:
                execucao.verificar()
            time.sleep(ESPERA_NOVA_TENTATIVA_REDE)
            if execucao:
                execucao.verificar()
        finally:
            arquivo_progresso.unlink(missing_ok=True)


def tem_trilha(caminho, tipo, execucao=None):
    """False só se o ffprobe leu o arquivo e não achou trilha do tipo ('v' vídeo, 'a' áudio);
    sem conseguir medir, True (o erro real, se houver, aparece depois)."""
    resultado = executar_comando(["ffprobe", "-v", "error", "-select_streams", tipo, "-show_entries", "stream=index",
                                  "-of", "csv=p=0", str(caminho)], execucao=execucao, stdout=subprocess.PIPE,
                                 stderr=subprocess.PIPE, text=True, timeout=15)
    return resultado.returncode != 0 or bool(resultado.stdout.strip())
