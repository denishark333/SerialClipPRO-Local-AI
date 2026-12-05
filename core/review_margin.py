"""Mídia e palavras adicionais para editar os limites de cortes novos."""
import subprocess

from core.execution import executar_vigiado, executar_comando, Execucao
from core.erros import ErroFFmpeg
from core.subtitles import grupos_para_revisao
from core.textos import tr

MARGEM = 15.0


def lacunas(inicio, fim, cobertura):
    cursor = inicio
    faltantes = []
    for a, b in sorted(cobertura):
        a, b = max(inicio, a), min(fim, b)
        if a >= b or b <= cursor:
            continue
        if a > cursor:
            faltantes.append((cursor, a))
        cursor = max(cursor, b)
    if cursor < fim:
        faltantes.append((cursor, fim))
    return faltantes


def preparar(origem, destino, execucao):
    """Guarda até 15 s de cada lado, sem mudar a seleção inicial da IA."""
    execucao = execucao or Execucao()
    inicio, fim = origem['inicio'], origem['fim']
    a, b = max(0., inicio - MARGEM), min(origem['duracao'], fim + MARGEM)
    margem = min(10., a)
    cmd = ['ffmpeg', '-y', '-ss', str(a - margem), '-i', origem['video']]
    if origem['audio'] != origem['video']:
        cmd += ['-ss', str(a - margem), '-i', origem['audio'], '-map', '0:v:0', '-map', '1:a:0']
    cmd += ['-ss', str(margem), '-t', str(b-a), '-c:v', 'libx264', '-preset', 'ultrafast',
            '-crf', '18', '-c:a', 'aac', '-b:a', '192k', str(destino)]
    res = executar_vigiado(cmd, execucao=execucao, arquivo_progresso=destino.with_suffix('.progress.txt'),
                         rotulo='[Reserva de revisão]', etapa='rede.etapa_amostra',
                         stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if res.returncode:
        raise ErroFFmpeg(tr('ffmpeg.extrair_trecho'), res.stderr)
    probe = executar_comando(['ffprobe', '-v', 'error', '-show_entries', 'format=duration',
                              '-of', 'default=noprint_wrappers=1:nokey=1', str(destino)],
                             execucao=execucao, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=30)
    duracao = float(probe.stdout.strip())
    if probe.returncode or duracao < fim-a-.1:
        raise ValueError(tr('revisao.reserva_incompleta'))
    b = min(b, a+duracao)
    transcricao = origem['transcricao']
    cobertura = [(j['inicio'], j['fim']) for j in transcricao.get('amostragem', [])] or [(0., origem['duracao'])]
    # Amostras sobrepostas não devem duplicar palavras na reserva.
    palavras = []
    vistos = set()
    for p in transcricao['palavras']:
        chave = (round(p['start'], 2), round(p['end'], 2), p['word'])
        if p['end'] > a and p['start'] < b and chave not in vistos:
            vistos.add(chave)
            palavras.append(dict(start=max(0., p['start']-a), end=min(b-a, p['end']-a), word=p['word']))
    faltantes = lacunas(a, b, cobertura)
    if faltantes:
        from core.whisper import carregar_modelo
        from core.hybrid import _transcrever_amostra
        modelo = carregar_modelo()
        tempos = dict(extracao_audio_trechos=0., transcricao_trechos=0.)
        for i, (x, y) in enumerate(faltantes):
            execucao.verificar()
            extra = _transcrever_amostra(modelo, str(destino), {'inicio': x-a, 'fim': y-a},
                                          destino.parent / f'margem_{i}.wav', execucao,
                                          origem['termos'], tempos, origem['idioma'])
            palavras.extend(dict(start=x-a+p['start'], end=min(b-a, x-a+p['end']), word=p['word'])
                             for seg in extra['segmentos'] for p in seg['palavras'])
    palavras.sort(key=lambda p: (p['start'], p['end']))
    unicas = []
    for palavra in palavras:
        if unicas:
            anterior = unicas[-1]
            if palavra['word'].strip() == anterior['word'].strip() and palavra['start'] < anterior['end']:
                continue
            palavra['start'] = max(palavra['start'], anterior['end'])
        if palavra['end'] > palavra['start']:
            unicas.append(palavra)
    return dict(duracao=b-a, inicio_corte=inicio-a, fim_corte=fim-a,
                inicio_inicial=inicio-a, fim_inicial=fim-a,
                origem_inicio=a, legendas=grupos_para_revisao(unicas), versao_base=2)
