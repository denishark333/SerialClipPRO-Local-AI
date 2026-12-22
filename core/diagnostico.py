"""Resumo técnico para colar numa Issue: versão, Windows, hardware, IA, disco e os últimos erros.

Tudo é lido na hora, sem rede além do Ollama local. Cada parte que falhar vira "?" e o resto
continua: o diagnóstico existe justamente para quando algo está errado.

Privacidade: o resumo vai para um lugar público. A pasta do usuário (que traz o nome dele) vira
``%USERPROFILE%`` e links longos (assinados, com tokens) saem do texto, como no ``errors.log``.
"""
import os
import platform
import re
import shutil
import sys
from collections import deque
from pathlib import Path

import httpx

from core import ia, transcricao_nuvem, whisper
from core.config import DATA_DIR, estado_pipeline, estado_lock
from core.interface import idioma
from core.registro import ARQUIVO_ERROS
from core.version import APP_VERSION

LINHAS_DO_LOG = 30
_LINK_LONGO = re.compile(r'https?://\S{60,}')
_CLASSE_VIDEO = r"SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}"


def _seguro(funcao):
    try:
        return funcao()
    except Exception:  # um item que falha não pode derrubar o diagnóstico inteiro
        return '?'


def _gb(valor):
    return f'{valor / 1024 ** 3:.1f} GB'


def windows():
    versao = platform.version()
    build = int(versao.split('.')[-1]) if versao.split('.')[-1].isdigit() else 0
    nome = 'Windows 11' if platform.release() == '10' and build >= 22000 else f'Windows {platform.release()}'
    edicao = getattr(platform, 'win32_edition', lambda: '')() or ''
    return ' '.join(p for p in (nome, edicao, versao, platform.machine()) if p)


def _registro(chave, valor):
    import winreg
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, chave) as aberta:
        return winreg.QueryValueEx(aberta, valor)[0]


def processador():
    nome = _seguro(lambda: str(_registro(r'HARDWARE\DESCRIPTION\System\CentralProcessor\0', 'ProcessorNameString')).strip())
    if nome == '?':
        nome = platform.processor() or '?'
    return f'{nome} ({os.cpu_count() or "?"} threads)'


def memoria_ram():
    import ctypes

    class Estado(ctypes.Structure):
        _fields_ = [('dwLength', ctypes.c_ulong), ('dwMemoryLoad', ctypes.c_ulong),
                    ('ullTotalPhys', ctypes.c_ulonglong), ('ullAvailPhys', ctypes.c_ulonglong),
                    ('ullTotalPageFile', ctypes.c_ulonglong), ('ullAvailPageFile', ctypes.c_ulonglong),
                    ('ullTotalVirtual', ctypes.c_ulonglong), ('ullAvailVirtual', ctypes.c_ulonglong),
                    ('ullAvailExtendedVirtual', ctypes.c_ulonglong)]
    estado = Estado()
    estado.dwLength = ctypes.sizeof(Estado)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(estado)):
        return '?'
    return _gb(estado.ullTotalPhys)


def placas_de_video():
    """Nome, memória e driver de cada placa, como o driver informa no registro do Windows."""
    import winreg
    placas = []
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, _CLASSE_VIDEO) as classe:
        indice = 0
        while True:
            try:
                nome = winreg.EnumKey(classe, indice)
            except OSError:
                break
            indice += 1
            if not nome.isdigit():
                continue
            try:
                with winreg.OpenKey(classe, nome) as placa:
                    descricao = str(winreg.QueryValueEx(placa, 'DriverDesc')[0])
                    detalhes = []
                    try:
                        detalhes.append(_gb(int(winreg.QueryValueEx(placa, 'HardwareInformation.qwMemorySize')[0])))
                    except (OSError, ValueError, TypeError):
                        pass
                    try:
                        detalhes.append('driver ' + str(winreg.QueryValueEx(placa, 'DriverVersion')[0]))
                    except OSError:
                        pass
            except OSError:
                continue
            placas.append(f'{descricao} ({", ".join(detalhes)})' if detalhes else descricao)
    return '; '.join(placas) or '?'


def modelo_de_ia():
    modelo = ia.modelo()
    if ia.servico():
        # A chave nunca entra no diagnóstico, nem o final dela.
        provedor = ia.carregar().provedor
        if ia.personalizado(provedor):
            # O endereço fica de fora: o diagnóstico costuma ir para uma Issue pública.
            return f'{modelo or "?"} (custom endpoint, {"saved" if ia.pronto(provedor) else "NOT saved"})'
        if ia.por_conta(provedor):
            return f'{modelo or "?"} ({ia.servico()} account, {"connected" if ia.pronto(provedor) else "NOT connected"})'
        return f'{modelo} ({ia.servico()} API key, {"saved" if ia.pronto(provedor) else "NOT saved"})'
    try:
        instalados = ia.modelos_instalados()
    except (httpx.HTTPError, ValueError):
        return f'{modelo} (Ollama not responding)'
    estado = 'installed' if any(ia.mesmo_modelo(m['nome'], modelo) for m in instalados) else 'NOT installed'
    return f'{modelo} ({estado}; {len(instalados)} model(s) in Ollama)'


def transcricao():
    config = transcricao_nuvem.carregar()
    if config.provedor == transcricao_nuvem.LOCAL:
        escolha = whisper.escolha()
        return f'{whisper.MODELO} on this PC ({"/".join(escolha) if escolha else "not used yet in this session"})'
    guardada = 'saved' if transcricao_nuvem.chave_final(config.provedor) else 'NOT saved'
    return f'{transcricao_nuvem.modelo_do_servico(config.provedor, config)} ({transcricao_nuvem.servico()} API key, {guardada})'


def encoder():
    with estado_lock:
        return estado_pipeline.get('encoder') or 'not used yet in this session'


def ultimas_linhas(caminho, quantidade=LINHAS_DO_LOG):
    try:
        with open(caminho, encoding='utf-8', errors='replace') as arquivo:
            linhas = deque((linha.rstrip('\n')[:500] for linha in arquivo), maxlen=quantidade)
    except FileNotFoundError:
        return ['(no errors.log yet)']
    return list(linhas) or ['(errors.log is empty)']


def sem_dados_pessoais(texto, pasta_usuario=None):
    """Troca a pasta do usuário por %USERPROFILE% e tira links longos (assinados)."""
    pasta_usuario = pasta_usuario if pasta_usuario is not None else str(Path.home())
    texto = _LINK_LONGO.sub('<link omitido>', texto)
    if pasta_usuario and len(pasta_usuario) > 3:
        for forma in {pasta_usuario, pasta_usuario.replace('\\', '/'), pasta_usuario.replace('\\', '\\\\')}:
            texto = re.sub(re.escape(forma), '%USERPROFILE%', texto, flags=re.IGNORECASE)
    return texto


def gerar():
    """O texto pronto para colar numa Issue (já com o bloco de código do GitHub)."""
    tipo = 'installed' if getattr(sys, 'frozen', False) else 'from source'
    livre = _seguro(lambda: _gb(shutil.disk_usage(DATA_DIR).free))
    linhas = [
        f'Serial ClipPRO {APP_VERSION} ({tipo})',
        f'Windows: {_seguro(windows)}',
        f'CPU: {_seguro(processador)}',
        f'RAM: {_seguro(memoria_ram)}',
        f'GPU: {_seguro(placas_de_video)}',
        f'Encoder: {_seguro(encoder)}',
        f'AI model: {_seguro(modelo_de_ia)}',
        f'Transcription: {_seguro(transcricao)}',
        f'Interface: {_seguro(idioma)}',
        f'Free disk (app data): {livre}',
        '',
        f'--- {ARQUIVO_ERROS} (last {LINHAS_DO_LOG} lines) ---',
        *ultimas_linhas(DATA_DIR / 'logs' / ARQUIVO_ERROS),
    ]
    return '```text\n' + sem_dados_pessoais('\n'.join(linhas)) + '\n```\n'
