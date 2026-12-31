"""Transcrição completa em blocos de áudio, com cache reutilizável."""
import hashlib
import json
from core.textos import tr
import math
import os
from pathlib import Path
import subprocess
import time
import uuid
import wave

from core.whisper import MAXIMO_CANTADO, carregar_modelo, dispositivo, identificador, ouvir, para_cache, passadas
from core.config import DATA_DIR, atualizar_estado
from core.execution import executar_vigiado
from core.erros import ErroFFmpeg, com_motivo

CACHE_DIR = DATA_DIR / "transcricoes"
VERSAO = 1


def identidade_entrada(entrada):
    """URL como digitada; arquivo local por caminho, tamanho e data de modificação."""
    identidade = entrada.strip()
    if os.path.isfile(identidade):
        stat = os.stat(identidade)
        identidade = [os.path.abspath(identidade), stat.st_size, stat.st_mtime_ns]
    return identidade


def chave(*partes):
    """Identificador de cache derivado de tudo que influencia o resultado."""
    return hashlib.sha256(json.dumps(list(partes), ensure_ascii=False).encode()).hexdigest()


def ler_json(caminho):
    """Conteúdo de um cache, ou None se ausente ou corrompido.

    Um cache reaproveitado tem a data renovada: o Limpar cache só remove o que não é usado há tempo.
    """
    try:
        dados = json.loads(Path(caminho).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    try:
        os.utime(caminho, None)
    except OSError:
        pass
    return dados


def chave_transcricao(entrada, termos, idioma="pt"):
    # "cpu"/"int8" é o rótulo histórico desta configuração; mantido para não
    # invalidar caches existentes. O texto não depende do dispositivo usado.
    return chave(VERSAO, identidade_entrada(entrada), para_cache(), "cpu", "int8", idioma, termos)


TENTATIVAS_TROCA = (0.05, 0.1, 0.2, 0.4, 0.8, 1.5)


def substituir(origem, destino):
    """``os.replace`` que tolera o arquivo aberto por outro programa.

    No Windows, o antivírus, o indexador ou um download do relatório podem
    segurar o destino por instantes, e a troca falha com "Acesso negado".
    Tenta de novo por até ~3 s antes de desistir.
    """
    for espera in TENTATIVAS_TROCA:
        try:
            os.replace(origem, destino)
            return
        except PermissionError:
            time.sleep(espera)
    os.replace(origem, destino)


def salvar_json(caminho, dados):
    """Grava por inteiro ou deixa o arquivo anterior como estava, mesmo se o PC desligar no meio."""
    caminho = Path(caminho)
    caminho.parent.mkdir(parents=True, exist_ok=True)
    temporario = caminho.with_name(caminho.name + "." + uuid.uuid4().hex + ".tmp")
    try:
        texto = json.dumps(dados, ensure_ascii=False, indent=2, allow_nan=False)
        with open(temporario, "w", encoding="utf-8") as arquivo:
            arquivo.write(texto)
            arquivo.flush()
            # Sem isto a troca pode chegar ao disco antes do conteúdo: num desligamento, sobra um arquivo zerado.
            os.fsync(arquivo.fileno())
        substituir(temporario, caminho)
    finally:
        if temporario.exists():
            temporario.unlink()


def _duracao_do_wav(arquivo):
    with wave.open(str(arquivo), "rb") as wav:
        return wav.getnframes() / wav.getframerate()


def transcrever_completo(fonte, entrada, pasta_temp, execucao, termos="", idioma="pt"):
    execucao.verificar()
    caminho_cache = CACHE_DIR / (chave_transcricao(entrada, termos, idioma) + ".json")
    if caminho_cache.exists():
        try:
            dados = json.loads(caminho_cache.read_text(encoding="utf-8"))
            if dados["versao"] == VERSAO and dados.get("modelo") == identificador() and isinstance(dados["segmentos"], list) and dados["duracao"] > 0 \
                    and (dados["segmentos"] or dados.get("escutado_de_novo") or dados["duracao"] > MAXIMO_CANTADO):
                atualizar_estado(tr('status.transcricao_cache'), 2, 34)
                return dados, str(caminho_cache)
        except (ValueError, KeyError, TypeError):
            pass

    atualizar_estado(tr('status.preparando_audio'), 2, 15)
    pasta_audio = Path(pasta_temp) / "audio_contexto"
    pasta_audio.mkdir()
    # O áudio da fonte inteira, pela rede quando é um link: com vigia, uma queda da CDN não trava a execução.
    resultado = executar_vigiado([
        "ffmpeg", "-y", "-i", fonte, "-map", "0:a:0", "-vn", "-ac", "1", "-ar", "16000",
        "-c:a", "pcm_s16le", "-f", "segment", "-segment_time", "600", "-reset_timestamps", "1",
        str(pasta_audio / "bloco_%05d.wav"),
    ], execucao=execucao, arquivo_progresso=Path(pasta_temp) / "progresso_audio_contexto.txt",
        rotulo="[Áudio do Contexto]", etapa='rede.etapa_contexto', stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if resultado.returncode:
        raise ErroFFmpeg(tr('ffmpeg.preparar_audio'), resultado.stderr)
    blocos = sorted(pasta_audio.glob("bloco_*.wav"))
    if not blocos:
        raise com_motivo(ValueError(tr('pipeline.sem_audio')), 'video')

    execucao.verificar()
    modelo = carregar_modelo(execucao)
    segmentos, palavras = [], []
    total = sum(_duracao_do_wav(bloco) for bloco in blocos)
    for indice, bloco, so_fala in passadas(blocos, segmentos, total):
        execucao.verificar()
        if not indice:
            offset = 0.0
        duracao = _duracao_do_wav(bloco)
        atualizar_estado(tr('status.transcrevendo_vod', atual=indice+1, total=len(blocos), dispositivo=dispositivo()), 2, 16 + int(18 * indice / len(blocos)))
        for seg in ouvir(modelo, bloco, idioma, termos, so_fala):
            execucao.verificar()
            inicio, fim = max(0.0, float(seg.start)), min(duracao, float(seg.end))
            if not all(math.isfinite(t) for t in (inicio, fim)) or fim <= inicio or not seg.text.strip():
                continue
            segmentos.append({"id": f"s{len(segmentos)+1:06d}", "start": offset+inicio, "end": offset+fim, "text": seg.text.strip()})
            for palavra in seg.words or []:
                st, et = max(inicio, float(palavra.start)), min(fim, float(palavra.end))
                if math.isfinite(st) and math.isfinite(et) and et > st and palavra.word.strip():
                    palavras.append({"start": offset+st, "end": offset+et, "word": palavra.word.strip()})
        offset += duracao
        if total > MAXIMO_CANTADO:   # um VOD longo não ocupa o disco com o áudio que já foi ouvido
            bloco.unlink()
    execucao.verificar()
    dados = {"versao": VERSAO, "modelo": identificador(), "termos": termos, "duracao": offset, "segmentos": segmentos, "palavras": palavras,
             "escutado_de_novo": not so_fala}
    salvar_json(caminho_cache, dados)
    return dados, str(caminho_cache)
