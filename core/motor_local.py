"""Abre o Ollama junto com o app e o fecha junto, sempre com o ícone dele na bandeja do Windows.

O app só fecha o Ollama que ele mesmo abriu. O objeto do processo fica guardado até o fim: enquanto essa
referência existe, o Windows não reaproveita o número (PID) em outro programa. O Ollama que já estava aberto,
ou que alguém está usando para outra coisa, continua como está.
"""
import ctypes
import os
import shutil
import subprocess
import sys
import threading
import time
from ctypes import wintypes
from pathlib import Path

import httpx

from core import ia, registro
from core.config import DATA_DIR
from core.execution import encerrar_arvore

APLICATIVO = 'ollama app.exe'
MOTOR = 'ollama.exe'
ATUALIZADOR = 'ollamasetup.exe'
#: Os mesmos argumentos que o comando ``ollama`` usa: sem janela, e sem instalar uma atualização pendente agora.
ARGUMENTOS = ('--hide', '--fast-startup')
#: Janela invisível do ícone da bandeja; fechá-la é o mesmo que escolher "Quit Ollama" no menu.
CLASSE_DA_BANDEJA = 'OllamaClass'
WM_CLOSE = 0x0010
ESPERA_ABRIR, ESPERA_FECHAR = 30, 5

_trava = threading.Lock()
_processo = None
_vinculado = _abrindo = _encerrando = False


def localizar():
    """O programa da bandeja, ao lado do comando ``ollama`` ou na pasta padrão; None se não houver."""
    comando = shutil.which('ollama')
    pastas = [Path(comando).parent] if comando else []
    if os.environ.get('LOCALAPPDATA'):
        pastas.append(Path(os.environ['LOCALAPPDATA']) / 'Programs' / 'Ollama')
    return next((pasta / APLICATIVO for pasta in pastas if (pasta / APLICATIVO).is_file()), None)


def disponivel():
    """Se este app abre e fecha o Ollama: só na janela do Windows, com o programa da bandeja instalado."""
    return _vinculado and localizar() is not None


def abrindo():
    return _abrindo


def vincular():
    """O desktop chama ao abrir. Fora dele (servidor de desenvolvimento, testes) nada é aberto nem fechado."""
    global _vinculado
    _vinculado = os.name == 'nt'
    iniciar()


def iniciar():
    """Abre o Ollama em segundo plano, se a curadoria usa a IA local e ele está fechado."""
    global _abrindo
    config = ia.carregar()
    with _trava:
        if not _vinculado or _encerrando or _abrindo or not config.abrir_ollama or config.provedor != ia.LOCAL:
            return
        _abrindo = True
    threading.Thread(target=_abrir, name='abrir-ollama', daemon=True).start()


def _abrir():
    global _abrindo, _processo
    try:
        if _responde() or any(nome == ATUALIZADOR for _, _, nome in _processos()):
            return
        caminho = localizar()
        if caminho is None:
            return
        with _trava:
            if _encerrando:
                return
            if _processo is None or _processo.poll() is not None:
                _processo = _executar(caminho)
        limite = time.monotonic() + ESPERA_ABRIR
        while not _encerrando and time.monotonic() < limite:
            if _responde():
                registro.atividade('ia', 'Ollama aberto junto com o app.')
                return
            time.sleep(.3)
    except (OSError, subprocess.SubprocessError) as erro:
        registro.aviso('ia', f'O Ollama não foi aberto junto com o app: {erro}')
    finally:
        _abrindo = False


def _executar(caminho):
    """Abre sem as pastas que este app acrescentou ao próprio ambiente: o Ollama traz as bibliotecas dele."""
    proprias = [str(pasta).lower() for pasta in (DATA_DIR, getattr(sys, '_MEIPASS', None)) if pasta]
    ambiente = dict(os.environ)
    ambiente['PATH'] = os.pathsep.join(p for p in ambiente.get('PATH', '').split(os.pathsep)
                                       if not p.lower().startswith(tuple(proprias)))
    empacotado = getattr(sys, 'frozen', False)
    if empacotado:  # o executável empacotado passa a pasta de DLLs dele aos programas que abre
        ctypes.windll.kernel32.SetDllDirectoryW(None)
    try:
        return subprocess.Popen([str(caminho), *ARGUMENTOS], cwd=str(caminho.parent), env=ambiente, close_fds=True,
                                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    finally:
        if empacotado:
            ctypes.windll.kernel32.SetDllDirectoryW(sys._MEIPASS)


def _responde():
    try:
        return httpx.get(ia.URL_OLLAMA + '/api/version', timeout=1).is_success
    except httpx.HTTPError:
        return False


def fechar():
    """Fecha o Ollama aberto por este app. Nunca impede o app de fechar."""
    global _encerrando, _processo
    with _trava:
        _encerrando = True
        processo, _processo = _processo, None
    # Sem processo, ou já encerrado: não fomos nós, a pessoa o fechou, ou havia outro aberto.
    if processo is None or processo.poll() is not None or not ia.carregar().abrir_ollama:
        return
    try:
        uso = _em_uso(processo.pid)
        if uso:
            registro.atividade('ia', f'O Ollama continua aberto: {uso}.')
            return
        for janela, classe, _ in _janelas(processo.pid):
            if classe == CLASSE_DA_BANDEJA:
                ctypes.windll.user32.PostMessageW(wintypes.HWND(janela), WM_CLOSE, 0, 0)
        try:
            processo.wait(ESPERA_FECHAR)
        except subprocess.TimeoutExpired:
            encerrar_arvore(processo)
        _encerrar_restos(processo.pid)
        registro.atividade('ia', 'Ollama fechado junto com o app.')
    except (OSError, subprocess.SubprocessError) as erro:
        registro.aviso('ia', f'O Ollama não foi fechado junto com o app: {erro}')


def _encerrar_restos(pid):
    """O motor sai logo depois do ícone. Se ficar, é encerrado: sozinho, ele não teria como ser fechado."""
    limite = time.monotonic() + ESPERA_FECHAR
    while restos := [filho for filho, pai, _ in _processos() if pai == pid]:
        if time.monotonic() > limite:
            for filho in restos:
                subprocess.run(['taskkill', '/PID', str(filho), '/T', '/F'], stdout=subprocess.DEVNULL,
                               stderr=subprocess.DEVNULL, timeout=10, creationflags=subprocess.CREATE_NO_WINDOW)
            return
        time.sleep(.1)


def _em_uso(pid):
    """Por que não fechar: a janela do Ollama aberta, um ``ollama`` num terminal ou outro programa conectado."""
    if any(visivel for _, _, visivel in _janelas(pid)):
        return 'a janela dele está aberta'
    processos = _processos()
    familia = {pid}
    while novos := {filho for filho, pai, _ in processos if pai in familia and filho not in familia}:
        familia |= novos
    if any(nome == MOTOR and numero not in familia for numero, _, nome in processos):
        return 'está em uso num terminal'
    if _conectados() - familia - {os.getpid()}:
        return 'outro programa está usando'
    return None


def _conectados():
    """Os programas com conexão aberta no Ollama agora."""
    porta = ':' + ia.URL_OLLAMA.rsplit(':', 1)[1]
    saida = subprocess.run(['netstat', '-ano', '-p', 'TCP'], capture_output=True, text=True, errors='replace',
                           timeout=10, creationflags=subprocess.CREATE_NO_WINDOW).stdout
    linhas = [linha.split() for linha in saida.splitlines()]
    return {int(c[4]) for c in linhas if len(c) == 5 and c[2].endswith(porta) and c[3] == 'ESTABLISHED' and c[4] != '0'}


class _Entrada(ctypes.Structure):
    _fields_ = [('dwSize', wintypes.DWORD), ('cntUsage', wintypes.DWORD), ('th32ProcessID', wintypes.DWORD),
                ('th32DefaultHeapID', ctypes.c_size_t), ('th32ModuleID', wintypes.DWORD), ('cntThreads', wintypes.DWORD),
                ('th32ParentProcessID', wintypes.DWORD), ('pcPriClassBase', wintypes.LONG), ('dwFlags', wintypes.DWORD),
                ('szExeFile', wintypes.WCHAR * 260)]


def _processos():
    """(pid, pid de quem abriu, nome em minúsculas) de cada programa aberto."""
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    foto = wintypes.HANDLE(kernel.CreateToolhelp32Snapshot(2, 0))
    entrada = _Entrada(dwSize=ctypes.sizeof(_Entrada))
    lista = []
    try:
        achou = kernel.Process32FirstW(foto, ctypes.byref(entrada))
        while achou:
            lista.append((entrada.th32ProcessID, entrada.th32ParentProcessID, entrada.szExeFile.lower()))
            achou = kernel.Process32NextW(foto, ctypes.byref(entrada))
    finally:
        kernel.CloseHandle(foto)
    return lista


def _janelas(pid):
    """(janela, classe, visível) de cada janela do programa."""
    usuario = ctypes.WinDLL('user32', use_last_error=True)
    lista = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def anotar(janela, _):
        dono = wintypes.DWORD()
        usuario.GetWindowThreadProcessId(wintypes.HWND(janela), ctypes.byref(dono))
        if dono.value == pid:
            classe = ctypes.create_unicode_buffer(256)
            usuario.GetClassNameW(wintypes.HWND(janela), classe, 256)
            lista.append((janela, classe.value, bool(usuario.IsWindowVisible(wintypes.HWND(janela)))))
        return True

    usuario.EnumWindows(anotar, 0)
    return lista
