"""Seletor nativo para o servidor local no Windows, sem copiar o vídeo.

Usado quando o app roda no navegador (no app instalado, a janela do pywebview abre o seu próprio
seletor). O seletor abre preso a uma janela invisível que fica por cima de tudo: sem dono, ele podia
nascer atrás do navegador e parecer que o botão não fazia nada. Se ele já estiver aberto, um novo
pedido (outro clique, a página recarregada) traz a janela para a frente e recebe o mesmo vídeo
escolhido, em vez de dar erro.
"""
import json
import os
import subprocess
import threading

from core.textos import tr

_lock = threading.Lock()
#: Seletor aberto agora: {'processo', 'pronto' (Event), 'caminho', 'erro'}, ou None.
_aberto = None

_SCRIPT = r'''
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
# Dono invisível e sempre por cima: o seletor abre na frente do navegador.
$dono = New-Object System.Windows.Forms.Form
$dono.TopMost = $true
$dono.ShowInTaskbar = $false
$dono.FormBorderStyle = 'None'
$dono.Opacity = 0
$dono.StartPosition = 'CenterScreen'
$dono.Size = New-Object System.Drawing.Size(1, 1)
$dialog = New-Object System.Windows.Forms.OpenFileDialog
$dialog.Title = '__TITULO__'
$dialog.Filter = '__VIDEOS__|*.mp4;*.mkv;*.mov;*.avi;*.webm;*.m4v;*.ts;*.flv|__TODOS__|*.*'
$dialog.Multiselect = $false
try {
    $dono.Show()
    $dono.Activate()
    $path = ''
    if ($dialog.ShowDialog($dono) -eq [System.Windows.Forms.DialogResult]::OK) { $path = $dialog.FileName }
    [Console]::OutputEncoding = New-Object System.Text.UTF8Encoding
    ConvertTo-Json -InputObject $path -Compress
} finally { $dialog.Dispose(); $dono.Dispose() }
'''


def _script():
    script = _SCRIPT
    # Aspas simples do PowerShell: ' vira ''.
    for marcador, chave in (('__TITULO__', 'seletor.titulo'), ('__VIDEOS__', 'seletor.videos'), ('__TODOS__', 'seletor.todos')):
        script = script.replace(marcador, tr(chave).replace("'", "''"))
    return script


def trazer_para_frente(pid):
    """Pede ao Windows para ativar a janela do seletor já aberto (pelo processo dele)."""
    subprocess.run(['powershell.exe', '-NoProfile', '-Command',
                    f'$null = (New-Object -ComObject WScript.Shell).AppActivate({int(pid)})'],
                   capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW, timeout=15)


def selecionar_video():
    """Caminho do vídeo escolhido, ou '' se a pessoa desistiu."""
    global _aberto
    if os.name != 'nt':
        raise RuntimeError(tr('seletor.windows'))
    with _lock:
        atual, abriu = _aberto, False
        if atual is None:
            processo = subprocess.Popen(['powershell.exe', '-NoProfile', '-STA', '-Command', _script()],
                                        stdout=subprocess.PIPE, stderr=subprocess.PIPE, encoding='utf-8',
                                        creationflags=subprocess.CREATE_NO_WINDOW)
            atual = _aberto = {'processo': processo, 'pronto': threading.Event(), 'caminho': '', 'erro': None}
            abriu = True
    if not abriu:
        try:
            trazer_para_frente(atual['processo'].pid)
        except (OSError, subprocess.SubprocessError):
            pass  # não trouxe para a frente: o seletor continua aberto, e o pedido espera por ele igual
        atual['pronto'].wait()
        if atual['erro']:
            raise atual['erro']
        return atual['caminho']
    try:
        saida, erros = atual['processo'].communicate()
        if atual['processo'].returncode:
            raise subprocess.CalledProcessError(atual['processo'].returncode, 'powershell.exe', saida, erros)
        atual['caminho'] = json.loads(saida.strip().lstrip('﻿'))
        return atual['caminho']
    except Exception as erro:
        atual['erro'] = erro
        raise
    finally:
        with _lock:
            _aberto = None
        atual['pronto'].set()
