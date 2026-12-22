"""Codificação final compartilhada pelo pipeline e pela revisão.

Os encoders de hardware são tentados em ordem. Quando um deles falha e o
seguinte funciona com o mesmo comando, a falha é atribuída ao encoder e ele é
pulado nos próximos cortes desta sessão. Se todos falham, o problema está no
comando (filtros, entrada) e nenhum encoder é marcado.
"""
import json
import math
import subprocess
import tempfile
import threading
from pathlib import Path
from core import registro
from core.execution import SemAvanco, vigiar_avanco

ENCODERS = (
    ('NVIDIA NVENC', ['-c:v', 'h264_nvenc', '-preset', 'p5', '-cq', '20']),
    ('AMD AMF', ['-c:v', 'h264_amf', '-quality', 'balanced', '-rc', 'cqp', '-qp_i', '20', '-qp_p', '20']),
    ('Intel QuickSync', ['-c:v', 'h264_qsv', '-preset', 'medium', '-global_quality', '20']),
    ('CPU libx264', ['-c:v', 'libx264', '-preset', 'ultrafast', '-crf', '23']),
)

#: -14 LUFS integrado e -1,5 dBTP: o alvo para o qual as plataformas normalizam.
#: Entregar o corte já nesse nível evita que elas alterem o volume.
ALVO_VOLUME, PICO_MAXIMO = -14.0, -1.5
LOUDNORM = f'loudnorm=I={ALVO_VOLUME:g}:TP={PICO_MAXIMO:g}:LRA=11'

#: Campos da medição do loudnorm usados na segunda passada.
_MEDIDAS = (('measured_I', 'input_i'), ('measured_TP', 'input_tp'), ('measured_LRA', 'input_lra'),
            ('measured_thresh', 'input_thresh'), ('offset', 'target_offset'))


def args_audio(medida=None):
    """Argumentos de áudio da renderização.

    Com a medição da primeira passada, o loudnorm aplica um ganho único
    (linear) que acerta o alvo. Sem ela, ajusta o volume de forma dinâmica,
    o que fica só perto do alvo em trechos curtos.
    """
    filtro = LOUDNORM
    if medida:
        filtro += ''.join(f':{chave}={medida[chave]:.2f}' for chave, _ in _MEDIDAS) + ':linear=true'
    return ['-af', filtro, '-c:a', 'aac', '-b:a', '192k', '-ar', '48000']


ARGS_AUDIO = args_audio()


def ganho_do_volume(medida):
    """O fator de volume que leva o áudio medido ao alvo sem passar do pico máximo; 1 sem medição."""
    if not medida:
        return 1.0
    ganho = min(ALVO_VOLUME - medida['measured_I'], PICO_MAXIMO - medida['measured_TP'])
    return 10 ** (ganho / 20)


def medir_volume(arquivo, executar, trecho=None):
    """Primeira passada do loudnorm, no arquivo inteiro ou só no ``trecho`` (início, fim) em segundos.
    Retorna as medidas ou None se não der para medir."""
    corte = ['-ss', str(trecho[0]), '-t', str(trecho[1] - trecho[0])] if trecho else []
    resultado = executar(['ffmpeg', '-hide_banner', '-nostats', *corte, '-i', str(arquivo), '-vn',
                          '-af', LOUDNORM + ':print_format=json', '-f', 'null', '-'])
    if resultado.returncode != 0:
        return None
    texto = _texto(resultado.stderr)
    inicio, fim = texto.rfind('{'), texto.rfind('}')
    try:
        dados = json.loads(texto[inicio:fim + 1])
        medida = {chave: float(dados[campo]) for chave, campo in _MEDIDAS}
    except (ValueError, KeyError, TypeError):
        return None
    # Silêncio total mede -inf: não há ganho a calcular.
    return medida if all(math.isfinite(v) for v in medida.values()) else None

_lock = threading.Lock()
_indisponiveis = set()


#: Sem nenhum quadro novo por este tempo (s), o encoder é dado como travado (o driver da placa parou de
#: responder) e o seguinte é tentado. Folgado de propósito: um render só lento continua avançando.
LIMITE_SEM_AVANCO = 120
INTERVALO_MONITOR = 5


def codecs_renderizacao():
    """Encoders na ordem de preferência, sem os que já falharam nesta sessão."""
    with _lock:
        return tuple((nome, codec) for nome, codec in ENCODERS if nome not in _indisponiveis)


def redefinir():
    """Esquece as falhas registradas. Usado pelos testes."""
    with _lock:
        _indisponiveis.clear()


def renderizar(montar, executar, rotulo, ao_tentar=None):
    """Tenta cada encoder disponível até um funcionar.

    montar(codec_args) devolve o comando completo; executar(comando, monitor=, intervalo_monitor=)
    repassa tudo ao ``executar_comando`` e devolve um CompletedProcess. Um encoder que para de
    avançar é encerrado e conta como falha, em vez de prender o render para sempre. Retorna (nome_do_encoder, resultado), com nome None quando
    todos falharam.
    """
    falharam = []
    resultado = None
    for nome, codec in codecs_renderizacao():
        if ao_tentar:
            ao_tentar(nome)
        registro.atividade('ffmpeg', f'{rotulo}: tentando {nome}...')
        resultado = _executar_vigiado(montar(codec), executar, rotulo)
        if resultado.returncode == 0:
            if falharam:
                with _lock:
                    _indisponiveis.update(falharam)
                registro.atividade('ffmpeg', f'{rotulo}: {", ".join(falharam)} indisponível nesta máquina; '
                      'será pulado nos próximos cortes.')
            registro.atividade('ffmpeg', f'{rotulo}: codificado com {nome}.')
            return nome, resultado
        falharam.append(nome)
        registro.aviso('ffmpeg', f'{rotulo}: {nome} falhou: {_texto(resultado.stderr)[-500:]}')
    return None, resultado


def _executar_vigiado(comando, executar, rotulo):
    with tempfile.TemporaryDirectory(prefix='clippro_render_', ignore_cleanup_errors=True) as pasta:
        progresso = Path(pasta) / 'progresso.txt'
        comando = [comando[0], '-nostats', '-progress', str(progresso), *comando[1:]]
        try:
            return executar(comando, monitor=vigiar_avanco(progresso, LIMITE_SEM_AVANCO, rotulo, relatar_apos=15),
                            intervalo_monitor=min(INTERVALO_MONITOR, LIMITE_SEM_AVANCO))
        except SemAvanco as parada:
            return subprocess.CompletedProcess(comando, 1, '', str(parada))


def _texto(saida):
    if isinstance(saida, bytes):
        return saida.decode(errors='replace')
    return saida or ''
