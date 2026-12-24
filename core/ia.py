"""IA usada na curadoria, escolhida pelo usuário: um modelo local do Ollama (padrão) ou um serviço por API Key.

O padrão é o llama3.1, o mais leve. O instalador baixa os modelos marcados e
grava aqui o mais forte entre eles. Qualquer modelo já instalado no Ollama pode
ser escolhido; trocar de modelo invalida os
checkpoints de curadoria automaticamente, porque o nome do modelo faz parte
da chave do cache.
"""
import json
import os
import threading
import uuid

import httpx
import ollama
from pydantic import BaseModel, Field, field_validator

from core import chatgpt, cofre, provedores, registro
from core.config import DATA_DIR
from core.textos import tr

PADRAO = "llama3.1"
LOCAL = "ollama"
CONFIG_PATH = DATA_DIR / "config_ia.json"
URL_OLLAMA = "http://127.0.0.1:11434"
_lock = threading.Lock()


class ModeloLocal(BaseModel):
    modelo: str = Field(default=PADRAO, min_length=1, max_length=200, pattern=r"^[A-Za-z0-9._:/-]+$")


class ConfigIA(ModeloLocal):
    """``modelo`` é sempre o local: usar uma API Key não faz esquecer o modelo do Ollama."""
    provedor: str = LOCAL
    #: Modelo escolhido em cada serviço por API Key. A chave fica no cofre do Windows, nunca aqui.
    modelos: dict[str, str] = Field(default_factory=dict)
    #: O último serviço por API Key usado: com chave em mais de um, é ele que volta ao abrir a aba.
    servico_chave: str = ""
    #: Endereço do serviço "personalizado" (opção avançada), gravado só depois de passar no teste.
    endereco: str = Field(default="", max_length=300)
    #: Abre o Ollama junto com o app e fecha junto (core/motor_local).
    abrir_ollama: bool = True

    @field_validator("provedor")
    @classmethod
    def _provedor_conhecido(cls, valor):
        # Arquivo de uma versão mais nova: segue com a IA local, sem perder o modelo escolhido.
        return valor if valor in provedores.PROVEDORES else LOCAL


def carregar():
    with _lock:
        try:
            return ConfigIA.model_validate_json(CONFIG_PATH.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return ConfigIA()


def _modelo_do_servico(config, provedor):
    """O modelo escolhido no serviço, ou o primeiro que ele oferece ("" na conta ainda sem login)."""
    if personalizado(provedor):
        return config.modelos.get(provedor, "")
    if not por_conta(provedor):
        return config.modelos.get(provedor) or next(iter(provedores.PROVEDORES[provedor]["modelos"]))
    oferecidos = [m["id"] for m in chatgpt.modelos()]
    escolhido = config.modelos.get(provedor)
    return escolhido if escolhido in oferecidos else next(iter(oferecidos), "")


def _modelo_de(config):
    return config.modelo if config.provedor == LOCAL else _modelo_do_servico(config, config.provedor)


def modelo():
    """Nome do modelo em uso, local ou do serviço escolhido."""
    return _modelo_de(carregar())


def servico():
    """Nome do serviço em uso, por API Key ou conta ("Gemini", "ChatGPT"), ou None com a IA local."""
    config = carregar()
    return nome_do_servico(config.provedor, config)


def nome_do_servico(provedor, config=None):
    """O nome nas mensagens; no endereço personalizado, o servidor e a porta dele."""
    if personalizado(provedor):
        return provedores.nome_do_endereco((config or carregar()).endereco)
    return provedores.PROVEDORES.get(provedor, {}).get("nome")


def personalizado(provedor):
    """Se é o endereço informado pela própria pessoa (opção avançada), com chave opcional."""
    return bool(provedores.PROVEDORES.get(provedor, {}).get("personalizado"))


def por_conta(provedor):
    """Se o serviço usa o login da pessoa (ChatGPT) no lugar de uma API Key."""
    return bool(provedores.PROVEDORES.get(provedor, {}).get("conta"))


def pronto(provedor):
    """Se há chave guardada ou conta conectada neste PC. Não chama o serviço.

    No endereço personalizado a chave é opcional: basta o endereço que passou no teste.
    """
    if personalizado(provedor):
        config = carregar()
        return bool(config.endereco and config.modelos.get(provedor))
    return chatgpt.conectado() if por_conta(provedor) else bool(final_da_chave(provedor))


def final_da_chave(provedor):
    """Os 4 últimos caracteres da chave guardada, só para a pessoa reconhecê-la; None sem chave."""
    try:
        chave = cofre.ler(provedor)
    except cofre.ErroCofre as erro:
        registro.aviso("ia", str(erro))
        return None
    return chave[-4:] if chave else None


def usar_provedor(config, provedor, **mudancas):
    """``config`` com este provedor em uso, lembrando o último serviço por API Key."""
    if provedor != LOCAL and not por_conta(provedor):
        mudancas["servico_chave"] = provedor
    return config.model_copy(update={"provedor": provedor, **mudancas})


def descrever_servicos():
    """Os serviços por API Key para a tela: modelos, o escolhido em cada um e o final da chave."""
    config = carregar()
    return [{"id": id_servico, "nome": nome_do_servico(id_servico, config), "chave_final": final_da_chave(id_servico),
             "modelo": _modelo_do_servico(config, id_servico),
             **({"personalizado": True, "endereco": config.endereco} if personalizado(id_servico) else {}),
             "modelos": [{"id": id_modelo, "nome": nome, "perfil": tr(f"modelo.perfil.{perfil}"),
                          "descricao": tr(f"modelo.{id_modelo}")}
                         for id_modelo, (nome, perfil) in dados["modelos"].items()]}
            for id_servico, dados in provedores.PROVEDORES.items() if not por_conta(id_servico)]


def descrever_chatgpt():
    """A conta do ChatGPT para a tela: se está conectada, os modelos dela e o escolhido."""
    return {"id": chatgpt.ID, "nome": chatgpt.NOME, "conectado": chatgpt.conectado(), "modelos": chatgpt.modelos(),
            "modelo": _modelo_do_servico(carregar(), chatgpt.ID)}


def em_nuvem(nome):
    """Se o Ollama roda este modelo na nuvem dele, e não no PC ("nemotron-3-ultra:cloud", "gemma4:31b-cloud")."""
    return nome.lower().endswith((":cloud", "-cloud"))


def identificador():
    """O modelo em uso para a chave do cache: o mesmo nome em outro serviço é outra avaliação."""
    config = carregar()
    nome = _modelo_de(config)
    return nome if config.provedor == LOCAL else f"{config.provedor}:{nome}"


#: Quanto esperar (s) pela avaliação de um bloco. No PC o limite é maior: sem placa de vídeo, um bloco
#: longo levou cerca de 2 minutos num processador rápido, e um mais antigo demora bem mais.
LIMITE_DO_BLOCO_LOCAL, LIMITE_DO_BLOCO_SERVICO = 540, 180


def limite_do_bloco():
    no_pc = carregar().provedor == LOCAL and not em_nuvem(modelo())
    return LIMITE_DO_BLOCO_LOCAL if no_pc else LIMITE_DO_BLOCO_SERVICO


def cliente(timeout, **opcoes_ollama):
    """Cliente da IA em uso: o do Ollama ou o do serviço por API Key, com o mesmo ``chat``."""
    provedor = carregar().provedor
    if provedor == LOCAL:
        classe = provedores.ClienteNuvemOllama if em_nuvem(modelo()) else ollama.Client
        return classe(timeout=timeout, **opcoes_ollama)
    return cliente_do_servico(provedor, None if por_conta(provedor) else cofre.ler(provedor), timeout)


def cliente_do_servico(provedor, chave, timeout, endereco=None):
    """``endereco`` só vale no personalizado, para testar um endereço ainda não gravado."""
    if por_conta(provedor):
        return chatgpt.Cliente(timeout)
    dados = provedores.PROVEDORES[provedor]
    if personalizado(provedor):
        endereco = endereco or carregar().endereco
        if not endereco:
            raise provedores.ErroProvedor("sem_endereco", nome_do_servico(provedor))
        return provedores.ClienteCompativel(provedores.nome_do_endereco(endereco), endereco, chave, timeout, proprio=True)
    if not chave:
        raise provedores.ErroProvedor("sem_chave", dados["nome"])
    return provedores.ClienteCompativel(dados["nome"], dados["endereco"], chave, timeout, extra=dados.get("extra"),
                                        por_minuto=dados.get("por_minuto"))


def salvar(config):
    with _lock:
        CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
        temporario = CONFIG_PATH.with_name(CONFIG_PATH.name + "." + uuid.uuid4().hex + ".tmp")
        try:
            temporario.write_text(json.dumps(config.model_dump()), encoding="utf-8")
            os.replace(temporario, CONFIG_PATH)
        finally:
            temporario.unlink(missing_ok=True)
    return config


def mesmo_modelo(a, b):
    """'llama3.1' e 'llama3.1:latest' são o mesmo modelo no Ollama."""
    def base(nome):
        return nome if ":" in nome else nome + ":latest"
    return base(a) == base(b)


#: Modelos avaliados na curadoria (VOD real de 15 h, 40 amostras do Híbrido).
#: memoria_gb é a memória de vídeo medida com contexto de 8192 tokens.
CATALOGO = {
    "gemma4:12b": {"nome": "Gemma 4 12B", "perfil": "Recomendado",
                   "descricao": "Melhor curadoria nos testes: descreve os momentos com precisão e cita falas reais.",
                   "memoria_gb": 9.2},
    "llama3.1:latest": {"nome": "Llama 3.1 8B", "perfil": "Leve",
                        "descricao": "Funciona na maioria das placas. Encontra mais momentos, com descrições menos precisas.",
                        "memoria_gb": 5.8},
    "qwen3.5:9b": {"nome": "Qwen 3.5 9B", "perfil": "Intermediário",
                   "descricao": "Boas descrições, mas pode juntar ou alterar as falas citadas.",
                   "memoria_gb": 6.6},
    "qwen3:14b": {"nome": "Qwen 3 14B", "perfil": "Experimental",
                  "descricao": "Muito seletivo: encontrou poucos momentos nos testes.",
                  "memoria_gb": 10.3},
}


def _normalizar_nome(nome):
    return nome if ":" in nome else nome + ":latest"


#: Classe "Display adapters" do Windows: cada subchave NNNN é uma placa de vídeo.
_CLASSE_VIDEO = r"SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}"
#: Fabricantes cujas placas o Ollama usa no Windows. Intel e placas virtuais ficam de fora.
_FABRICANTES_OLLAMA = ("nvidia", "advanced micro devices", "amd")


def memoria_gpu_gb(timeout=5):
    """Memória da maior GPU NVIDIA ou AMD em GB, ou None se não houver ou não der para medir."""
    return _memoria_nvidia_smi(timeout) or _memoria_registro()


def _memoria_nvidia_smi(timeout):
    import shutil
    import subprocess
    if not shutil.which("nvidia-smi"):
        return None
    try:
        saida = subprocess.run(["nvidia-smi", "--query-gpu=memory.total", "--format=csv,noheader,nounits"],
                               capture_output=True, text=True, timeout=timeout,
                               creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return round(max(float(linha) for linha in saida.stdout.split() if linha.strip()) / 1024, 1)
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


def _memoria_registro():
    """Memória dedicada informada pelo driver no registro do Windows (vale para AMD sem nvidia-smi).

    O valor de 64 bits (qwMemorySize) é o confiável: o de 32 bits e o AdapterRAM
    do WMI param em 4 GB.
    """
    try:
        import winreg
    except ImportError:  # Linux/Colab: lá vale só o nvidia-smi.
        return None
    maior = 0
    try:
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
                        fabricante = str(winreg.QueryValueEx(placa, "ProviderName")[0]).lower()
                        memoria = int(winreg.QueryValueEx(placa, "HardwareInformation.qwMemorySize")[0])
                except (OSError, ValueError, TypeError):
                    continue
                if fabricante.startswith(_FABRICANTES_OLLAMA):
                    maior = max(maior, memoria)
    except OSError:
        return None
    return round(maior / 1024 ** 3, 1) if maior else None


def descrever(modelo, memoria_gpu=None):
    """Acrescenta nome amigável, perfil e se cabe na GPU a um item de modelos_instalados()."""
    info = CATALOGO.get(_normalizar_nome(modelo["nome"]))
    if info:
        # perfil_id fica fixo (ordenação); perfil e descricao saem no idioma da interface.
        item = {**modelo, **info, "perfil_id": info["perfil"], "perfil": tr(f"modelo.perfil.{info['perfil']}"),
                "descricao": tr(f"modelo.{_normalizar_nome(modelo['nome'])}")}
    else:
        item = {**modelo, "nome": modelo["nome"], "perfil": "", "perfil_id": "", "memoria_gb": None,
                "descricao": tr("modelo.nuvem" if modelo.get("nuvem") else "modelo.nao_avaliado")}
    item["id"] = modelo["nome"]
    # Margem de ~1 GB para o sistema e o Whisper; sem GPU detectada, não opina.
    item["cabe_na_gpu"] = (None if memoria_gpu is None or item["memoria_gb"] is None
                           else item["memoria_gb"] <= memoria_gpu - 1)
    return item


def modelos_instalados(timeout=3):
    """Modelos do Ollama local, com tamanho e parâmetros. Levanta httpx.HTTPError se offline."""
    resposta = httpx.get(f"{URL_OLLAMA}/api/tags", timeout=timeout, trust_env=False)
    resposta.raise_for_status()
    modelos = []
    for item in resposta.json().get("models", []):
        detalhes = item.get("details") or {}
        modelos.append({
            "nome": item.get("name", ""),
            "tamanho_gb": round((item.get("size") or 0) / 1e9, 1),
            "parametros": detalhes.get("parameter_size") or "",
            "quantizacao": detalhes.get("quantization_level") or "",
            "nuvem": bool(item.get("remote_host")) or em_nuvem(item.get("name", "")),
        })
    return sorted(modelos, key=lambda m: m["nome"])
