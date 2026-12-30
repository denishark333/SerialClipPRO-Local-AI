"""Mídia e palavras adicionais para editar os limites de cortes novos."""
import shutil
import subprocess

from core import nomes
from core.execution import executar_comando, Execucao
from core.subtitles import PADRAO, grupos_para_revisao, juntar_partidas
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


def preparar(origem, destino, execucao, estilo=PADRAO):
    """Guarda até 15 s de cada lado, sem mudar a seleção inicial da IA.

    O vídeo com a margem já foi baixado na extração (``origem['ampliado']``, de ``a`` a ``b`` da
    fonte): aqui ele só é movido para a base, sem rede.
    """
    execucao = execucao or Execucao()
    inicio, fim, a, b = origem['inicio'], origem['fim'], origem['a'], origem['b']
    shutil.move(origem['ampliado'], destino)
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
        modelo = carregar_modelo(execucao)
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
    # Arredondados: a subtração deixa resíduos (10.450000000000001) que o campo do início mostrava crus.
    inicio_base, fim_base = round(inicio - a, 3), round(fim - a, 3)
    return dict(duracao=b-a, inicio_corte=inicio_base, fim_corte=fim_base,
                inicio_inicial=inicio_base, fim_inicial=fim_base,
                origem_inicio=a, legendas=grupos_para_revisao(nomes.corrigir(juntar_partidas(unicas), origem.get('idioma')), estilo), versao_base=2)
