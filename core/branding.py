"""Marca persistente; cada execução recebe uma cópia estável do PNG."""
import io
import json
import shutil
import threading
from core.textos import tr
import uuid
from pathlib import Path

from PIL import Image
from typing import Literal

from pydantic import BaseModel, Field, field_validator
from core import registro
from core.composition import instante_da_troca
from core.config import DATA_DIR

BRAND_DIR = DATA_DIR / 'marca'
lock = threading.RLock()
#: Arquivos com problema já avisados no log (caminho e data): a tela lê a marca o tempo todo, e um aviso basta.
_avisados = set()
LETRAS_DA_REDE = 40


class MarcaConfig(BaseModel):
    ativo: bool = False
    largura_pct: float = Field(default=35, ge=5, le=80, allow_inf_nan=False)
    x_pct: float = Field(default=50, ge=0, le=100, allow_inf_nan=False)
    y_pct: float = Field(default=8, ge=0, le=100, allow_inf_nan=False)
    posicao: str = Field(default='divisao', pattern='^(divisao|manual|topo)$')
    # Fica com a marca porque também é identidade visual; vale mesmo com a logo desativada.
    estilo_legenda: Literal['destaque', 'classico', 'forte', 'cena'] = 'destaque'
    # Só no estilo Palavra forte: a palavra grande brilha na cor dela.
    brilho_legenda: bool = False
    # Só no estilo Fala na cena: a imagem se aproxima da pessoa em algumas palavras fortes, escolhidas pelo app.
    zoom_legenda: bool = True
    fonte_legenda: Literal['bangers', 'anton', 'oswald', 'spacegrotesk', 'orbitron', 'audiowide', 'freckleface', 'permanentmarker', 'schoolbell', 'sora', 'eduqldhand'] = 'bangers'
    cor_legenda: Literal['amarelo', 'branco', 'ciano', 'lima', 'rosa', 'laranja', 'vermelho', 'azul', 'lilas', 'dourado'] = 'amarelo'
    # 'manual': arrastada na simulação; altura_legenda é o centro da frase, em % da altura do corte.
    posicao_legenda: Literal['automatica', 'divisao', 'embaixo', 'topo', 'manual'] = 'automatica'
    altura_legenda: float = Field(default=50, ge=5, le=95, allow_inf_nan=False)
    # Abaixo de 100%, a legenda inteira encolhe: letra e largura máxima (ver filtro_legenda).
    tamanho_legenda: int = Field(default=100, ge=50, le=130)
    # Desligada, os cortes saem sem legenda queimada; a transcrição continua (a curadoria depende dela).
    mostrar_legenda: bool = True
    # Título no vídeo: uma frase fixa durante o corte inteiro, com a fonte da legenda. Começa
    # desligado; o texto é de cada corte (sugerido pela curadoria, editável na Revisão).
    mostrar_titulo: bool = False
    # "igual": a mesma fonte da legenda (o padrão); senão, uma das fontes da legenda só para o título.
    fonte_titulo: Literal['igual', 'bangers', 'anton', 'oswald', 'spacegrotesk', 'orbitron', 'audiowide', 'freckleface', 'permanentmarker', 'schoolbell', 'sora', 'eduqldhand'] = 'igual'
    estilo_titulo: Literal['simples', 'adesivo', 'caixa', 'faixa', 'tarja'] = 'simples'
    maiusculas_titulo: bool = False
    cor_titulo: Literal['amarelo', 'branco', 'ciano', 'lima', 'rosa', 'laranja', 'vermelho', 'azul', 'lilas', 'dourado'] = 'branco'
    tamanho_titulo: int = Field(default=100, ge=50, le=130)
    # Centro do título, em % da altura do corte: no padrão, logo abaixo da faixa de cima das plataformas.
    altura_titulo: float = Field(default=22, ge=5, le=95, allow_inf_nan=False)
    # A foto de perfil no círculo (core/perfil.py): 100% enche o círculo; o lugar dela e a cor de trás, à vista numa logo transparente.
    zoom_perfil: float = Field(default=100, ge=40, le=300, allow_inf_nan=False)
    x_perfil: float = Field(default=50, ge=0, le=100, allow_inf_nan=False)
    y_perfil: float = Field(default=50, ge=0, le=100, allow_inf_nan=False)
    fundo_perfil: str = Field(default='#ffffff', pattern='^#[0-9a-f]{6}$')
    # Como se escrevem os nomes que a pessoa mais fala: o gabarito de core/nomes.py.
    nome_perfil: str = Field(default='', max_length=60)
    canal_perfil: str = Field(default='', max_length=60)
    # As redes que a pessoa usa, para as cenas de "me segue" (core/redes.py): {a rede: o nome dela lá, ou vazio quando é o do canal}.
    redes: dict[Literal['twitch', 'youtube', 'kick', 'instagram', 'tiktok', 'facebook'], str] = Field(default_factory=dict)

    @field_validator('nome_perfil', 'canal_perfil')
    @classmethod
    def _numa_linha(cls, nome):
        return ' '.join(nome.split())

    @field_validator('redes')
    @classmethod
    def _uma_linha_cada(cls, redes):
        redes = {rede: ' '.join(nome.split()) for rede, nome in redes.items()}
        if any(len(nome) > LETRAS_DA_REDE for nome in redes.values()):
            raise ValueError(f'O nome numa rede tem até {LETRAS_DA_REDE} letras.')
        return redes


def avisar(arquivo, frase, erro):
    try:
        versao = (str(arquivo), arquivo.stat().st_mtime_ns)
    except OSError:
        versao = (str(arquivo), None)
    if versao not in _avisados:
        _avisados.add(versao)
        registro.aviso('arquivos', f'[Marca] {frase}: {erro}')


def carregar(pasta=None):
    """A marca salva, ou a cópia guardada em ``pasta`` (ver ``copiar``).

    Um arquivo que não serve (zerado numa queda de energia, de uma versão mais nova) vale como o padrão, e não
    trava a geração nem a Revisão. Ele fica como está até a pessoa salvar a marca de novo.
    """
    with lock:
        pasta = Path(pasta or BRAND_DIR)
        arquivo = pasta / 'config.json'
        try:
            config = MarcaConfig.model_validate_json(arquivo.read_text(encoding='utf-8'))
        except FileNotFoundError:
            config = MarcaConfig()
        except (OSError, ValueError) as erro:
            avisar(arquivo, 'Configuração salva ignorada; usando o padrão até salvar de novo na Marca do Canal', erro)
            config = MarcaConfig()
        return {**config.model_dump(), 'tem_imagem': (pasta / 'logo.png').is_file(), 'tem_perfil': (pasta / 'perfil.png').is_file()}


def estilo_legenda():
    return carregar()['estilo_legenda']


def copiar(destino):
    """Guarda em ``destino`` a marca e a legenda como estão agora: a fila usa a mesma em todos os vídeos."""
    destino = Path(destino)
    with lock:
        destino.mkdir(parents=True, exist_ok=True)
        for nome in ('config.json', 'logo.png'):
            if (BRAND_DIR / nome).is_file():
                shutil.copyfile(BRAND_DIR / nome, destino / nome)
            else:
                (destino / nome).unlink(missing_ok=True)


def config_legenda(origem=None):
    """Cópia das escolhas da legenda e do título, mesmo com a marca desativada."""
    return {k: v for k, v in carregar(origem).items() if k.endswith(('_legenda', '_titulo'))}


def salvar(config):
    with lock:
        BRAND_DIR.mkdir(parents=True, exist_ok=True)
        temp = BRAND_DIR / (uuid.uuid4().hex + '.tmp')
        try:
            temp.write_text(json.dumps(config.model_dump()), encoding='utf-8')
            temp.replace(BRAND_DIR / 'config.json')
        finally:
            temp.unlink(missing_ok=True)
    return carregar()


def upload(conteudo):
    if not conteudo or len(conteudo) > 5 * 1024 * 1024:
        raise ValueError(tr('marca.png'))
    try:
        with Image.open(io.BytesIO(conteudo)) as img:
            if img.format != 'PNG' or max(img.size) > 4096 or min(img.size) < 1:
                raise ValueError(tr('marca.dimensao'))
            img.load()
            rgba = img.convert('RGBA')
    except (OSError, Image.DecompressionBombError) as erro:
        # Não é imagem, está corrompida ou é gigante: a frase do que enviar, não o texto do Pillow.
        # Erros de gravação (abaixo) seguem como estão: não são culpa da imagem.
        raise ValueError(tr('marca.png')) from erro
    with lock:
        BRAND_DIR.mkdir(parents=True, exist_ok=True)
        temp = BRAND_DIR / (uuid.uuid4().hex + '.png')
        try:
            rgba.save(temp, format='PNG')
            temp.replace(BRAND_DIR / 'logo.png')
        finally:
            temp.unlink(missing_ok=True)
        config = MarcaConfig(**carregar())
        config.ativo = True
        salvar(config)
    return carregar()


def versao_da_imagem():
    """Muda quando a imagem é trocada; 0 sem imagem."""
    try:
        return (BRAND_DIR / 'logo.png').stat().st_mtime_ns
    except OSError:
        return 0


def remover():
    with lock:
        config = MarcaConfig(**carregar())
        config.ativo = False
        salvar(config)
        (BRAND_DIR / 'logo.png').unlink(missing_ok=True)


def snapshot(pasta, origem=None):
    """Cópia da marca para uma execução; ``origem`` é uma cópia feita antes (``copiar``) no lugar da salva."""
    with lock:
        config = carregar(origem)
        if not config['ativo'] or not config['tem_imagem']:
            return None
        logo = Path(origem or BRAND_DIR) / 'logo.png'
        try:
            with Image.open(logo) as img:
                img.load()   # o cabeçalho pode abrir num arquivo cortado no meio; o FFmpeg só falharia no fim
                config['aspecto'] = img.width / img.height
        except (OSError, SyntaxError, ValueError) as erro:
            avisar(logo, 'A imagem não abre; os cortes saem sem a marca até enviar outra na Marca do Canal', erro)
            return None
        caminho = Path(pasta) / 'marca.png'
        shutil.copyfile(logo, caminho)
        return {**config, 'arquivo': str(caminho)}


#: Distância (px) da marca até o topo, na posição Topo e no Podcast.
MARGEM_TOPO_PODCAST = 48


def caixa_da_marca(marca, altura_webcam=0, topo=False):
    """(largura, altura, x, y) em px da marca no corte 1080x1920."""
    largura = round(1080 * marca['largura_pct'] / 100)
    altura = min(1920, max(1, round(largura / marca['aspecto'])))
    largura = min(largura, max(1, round(altura * marca['aspecto'])))
    x = round((1080 - largura) * marca['x_pct'] / 100)
    if topo or marca['posicao'] == 'topo':
        y = MARGEM_TOPO_PODCAST
    else:
        y = (round(altura_webcam - altura / 2) if marca['posicao'] == 'divisao' and altura_webcam
             else round((1920 - altura) * marca['y_pct'] / 100))
    return largura, altura, x, max(0, min(1920 - altura, y))


def filtro_marca(marca, altura_webcam=0, topo=False, sem_divisao=()):
    """Sobreposição da marca no corte 1080x1920.

    ``topo``: no Podcast a legenda fica no meio (tela dividida) ou embaixo (close), e a marca vai
    sempre para cima, em qualquer enquadramento, mantendo a posição horizontal escolhida.
    ``sem_divisao``: trechos [(início, fim)] em que a Webcam + Conteúdo troca para uma cena sem a
    divisão (só conteúdo ou close). Com a marca em Divisão, nesses trechos ela sobe para o topo,
    como no Podcast; nas cenas com webcam, volta para a divisão.
    """
    largura, altura, x, y = caixa_da_marca(marca, altura_webcam, topo)
    if marca['posicao'] == 'divisao' and altura_webcam and not topo and sem_divisao:
        # O overlay avalia y a cada quadro (t = segundos do corte).
        condicao = '+'.join(f'gte(t,{instante_da_troca(inicio)})'
                            + (f'*lt(t,{instante_da_troca(fim)})' if fim != float('inf') else '')
                            for inicio, fim in sem_divisao)
        y = f"'if({condicao},{max(0, min(1920 - altura, MARGEM_TOPO_PODCAST))},{y})'"
    return f'[1:v]format=rgba,scale={largura}:{altura}[marca];[v_final][marca]overlay={x}:{y}:eof_action=repeat[v_marca]'
