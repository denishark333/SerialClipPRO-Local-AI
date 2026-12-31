"""Carrega o Whisper na GPU quando ela realmente funciona; senão, na CPU.

Três detalhes evitam falhas que só apareceriam no meio de uma VOD longa:

- As bibliotecas CUDA instaladas por pip (nvidia-cublas-cu12,
  nvidia-cudnn-cu12) ficam em site-packages/nvidia/*/bin, fora do caminho
  de busca de DLLs do Windows. Elas são registradas antes de carregar o modelo.
- A precisão vem do que o CTranslate2 diz que a placa suporta, não de um
  palpite pelo modelo da GPU.
- Carregar o modelo na GPU não prova que ela funciona: a falta de cuDNN só
  aparece na primeira inferência. Por isso o modelo transcreve 1 s de silêncio
  antes de ser aceito.

Qualquer falha na GPU volta para CPU/int8. A escolha vale para a sessão.

Adaptado de autoclip/cuda.py e autoclip/system.py (AutoClip, MIT, Jad Ghazi).
Veja THIRD_PARTY_LICENSES.md.
"""
import os
import sys
import threading
from pathlib import Path
from core import registro

MODELO = "small"
#: Vídeo só cantado: até esta duração (s), se o detector não achou fala nenhuma, o app escuta de novo sem ele.
MAXIMO_CANTADO = 900
#: Sem o detector, a frase com confiança média abaixo disto é inventada. Medido: música cantada, -0,50; só instrumental, -1,31.
CONFIANCA_CANTADA = -1.0
_PRECISOES_GPU = ("float16", "int8_float16", "int8")

_lock = threading.Lock()
_escolha = None  # (device, compute_type) depois da primeira carga
_dlls_registradas = False
_diretorios_dll = []  # mantém os registros de DLL vivos durante a sessão


def dispositivo():
    """Rótulo curto para mensagens de status: 'GPU', 'CPU' ou o nome do serviço na nuvem."""
    from core import transcricao_nuvem
    return transcricao_nuvem.servico() or ("GPU" if _escolha and _escolha[0] == "cuda" else "CPU")


def identificador():
    """Quem transcreve: o mesmo áudio em outro modelo é outra transcrição."""
    from core import transcricao_nuvem
    return transcricao_nuvem.identificador() or MODELO


def para_cache():
    """``identificador`` na chave do que é guardado depois de transcrever. Na nuvem leva a versão do tratamento."""
    from core import transcricao_nuvem
    nuvem = transcricao_nuvem.identificador()
    return f'{nuvem}#{transcricao_nuvem.TRATAMENTO}' if nuvem else MODELO


def carregar_modelo(execucao=None):
    """O modelo em uso, com o ``transcribe`` do faster-whisper: o do PC ou, se a pessoa escolheu, o da nuvem.

    ``execucao`` deixa a nuvem atender o cancelamento no meio de um pedido.
    """
    from core import transcricao_nuvem
    return transcricao_nuvem.abrir(execucao) or carregar_local()


def ouvir(modelo, arquivo, idioma, termos='', so_fala=True):
    """As frases do áudio, como o faster-whisper entrega.

    ``so_fala``: só o que o detector de fala reconhece, para o Whisper não inventar frases no silêncio. Esse detector joga
    fora a voz cantada com música: num vídeo só cantado não sobra nada, e quem chama escuta de novo com ``so_fala=False``.
    """
    from core.idiomas import para_whisper
    frases, _ = modelo.transcribe(str(arquivo), language=para_whisper(idioma), word_timestamps=True, beam_size=5,
                                  vad_filter=so_fala, hotwords=termos or None)
    for frase in frases:
        if so_fala or (getattr(frase, 'avg_logprob', None) or 0) > CONFIANCA_CANTADA:
            yield frase


def passadas(partes, achados, duracao):
    """(índice, parte, so_fala) de cada parte do áudio. Se a lista ``achados`` terminar vazia num vídeo curto, todas de novo
    sem o detector de fala: pode ser um vídeo só cantado."""
    yield from ((indice, parte, True) for indice, parte in enumerate(partes))
    if not achados and duracao <= MAXIMO_CANTADO:
        yield from ((indice, parte, False) for indice, parte in enumerate(partes))


def carregar_local():
    """Devolve um WhisperModel pronto, na GPU quando possível."""
    global _escolha
    from faster_whisper import WhisperModel

    with _lock:
        if _escolha is None:
            modelo, escolha = _primeira_carga(WhisperModel)
            _escolha = escolha
            registro.atividade('transcricao', f"[Whisper] {MODELO.capitalize()} em {escolha[0].upper()}/{escolha[1]}.")
            return modelo
        device, precisao = _escolha
    return _abrir(WhisperModel, device=device, compute_type=precisao)


def _abrir(WhisperModel, **opcoes):
    """O modelo do disco quando já foi baixado: sem consultar a internet a cada carga.

    Sem local_files_only, o faster-whisper pergunta ao Hugging Face pela versão do modelo toda vez que
    carrega, mesmo com ele no disco: atrasa sem internet e contradiz o app que só sai para a internet
    para verificar atualizações. Só a primeira vez (ou um modelo incompleto no disco) baixa. Outras
    falhas (CUDA, por exemplo) sobem como antes, sem uma consulta inútil.
    """
    try:
        return WhisperModel(MODELO, local_files_only=True, **opcoes)
    except FileNotFoundError:  # huggingface_hub.errors.LocalEntryNotFoundError e arquivos faltando
        return WhisperModel(MODELO, **opcoes)


def escolha():
    """(dispositivo, precisão) da primeira carga, ou None antes dela."""
    return _escolha


def redefinir():
    """Esquece a escolha feita. Usado pelos testes."""
    global _escolha
    with _lock:
        _escolha = None


def _primeira_carga(WhisperModel):
    precisao = _precisao_gpu()
    if precisao:
        try:
            import numpy as np
            modelo = _abrir(WhisperModel, device="cuda", compute_type=precisao)
            segmentos, _ = modelo.transcribe(np.zeros(16000, dtype=np.float32), language="pt")
            list(segmentos)
            return modelo, ("cuda", precisao)
        except Exception as erro:
            registro.aviso('transcricao', f"Whisper: GPU indisponível ({erro}). Usando CPU.")
    return _abrir(WhisperModel, device="cpu", compute_type="int8"), ("cpu", "int8")


def _precisao_gpu():
    try:
        import ctranslate2
        if ctranslate2.get_cuda_device_count() < 1:
            return None
        _registrar_dlls_cuda()
        suportadas = ctranslate2.get_supported_compute_types("cuda")
    except Exception:
        return None
    return next((p for p in _PRECISOES_GPU if p in suportadas), None)


def pasta_cuda_instalada():
    """Onde o instalador coloca o cuBLAS quando a aceleração NVIDIA é escolhida.

    O pacote do CTranslate2 já traz o cuDNN; do CUDA, o Whisper só precisa de
    cublas64_12.dll e cublasLt64_12.dll, que não vão no app para manter o
    instalador leve.
    """
    from core.config import DATA_DIR
    return DATA_DIR / "tools" / "cuda"


def pasta_cuda_do_app_instalado():
    """No desenvolvimento, o cuBLAS que o instalador do app já colocou nesta máquina, se houver.

    Os dados do dev ficam na raiz do repositório e o build-env (montado pelo lock) não traz o
    nvidia-cublas: sem isso, o Whisper do dev caía na CPU a menos que se mexesse no PATH.
    """
    if getattr(sys, "frozen", False):
        return None
    from core.config import PASTA_APP_INSTALADO
    return PASTA_APP_INSTALADO / "tools" / "cuda"


def _registrar_pasta(pasta):
    try:
        _diretorios_dll.append(os.add_dll_directory(str(pasta)))
    except OSError:
        return
    if str(pasta) not in os.environ.get("PATH", ""):
        os.environ["PATH"] = str(pasta) + os.pathsep + os.environ.get("PATH", "")


def _registrar_dlls_cuda():
    """Torna carregáveis as DLLs da NVIDIA (pip no desenvolvimento, pasta de dados no app instalado)."""
    global _dlls_registradas
    if _dlls_registradas or sys.platform != "win32":
        return
    _dlls_registradas = True
    raizes = [Path(p) / "nvidia" for p in sys.path if p]
    if getattr(sys, "frozen", False):
        raizes.append(Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent)) / "nvidia")
    for raiz in raizes:
        if not raiz.is_dir():
            continue
        for pasta in sorted(raiz.glob("*/bin")):
            _registrar_pasta(pasta)
        break
    for instalada in (pasta_cuda_instalada(), pasta_cuda_do_app_instalado()):
        if instalada and (instalada / "cublas64_12.dll").is_file():
            _registrar_pasta(instalada)
            break
