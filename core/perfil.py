"""A foto de perfil do canal: a bolinha que aparece nas cenas do Modo Livre que falam dele, no lugar do rosto da pessoa.

É outra imagem, separada da logo que vai no corte (core/branding.py): a logo costuma ser larga ou transparente, e aqui o recorte é
sempre redondo. A foto enviada fica inteira; o tamanho e o lugar dela no círculo são ajustes da Marca do Canal (os campos ``_perfil``).
"""
import io
import uuid

import numpy as np
from PIL import Image, ImageOps

from core import branding
from core.textos import tr

ARQUIVO = 'perfil.png'
#: O tamanho do arquivo aceito, os pontos que o app aceita abrir e o maior lado guardado.
MAXIMO, PONTOS, LADO = 15 * 1024 * 1024, 80_000_000, 1024
#: O fundo de uma logo transparente, quando ela é clara e quando é escura.
_ESCURO, _CLARO = (16, 14, 26), (255, 255, 255)


def _caminho():
    return branding.BRAND_DIR / ARQUIVO


def _abrir(conteudo):
    """A imagem enviada, de pé e no tamanho guardado. ValueError com a frase para a tela se ela não servir."""
    try:
        if not 0 < len(conteudo) <= MAXIMO:
            raise ValueError
        with Image.open(io.BytesIO(conteudo), formats=('JPEG', 'PNG', 'WEBP')) as foto:
            if foto.width * foto.height > PONTOS or min(foto.size) < 16 or max(foto.size) > 8 * min(foto.size):
                raise ValueError
            foto.draft('RGB', (LADO, LADO))
            foto = ImageOps.exif_transpose(foto).convert('RGBA')
        foto.thumbnail((LADO, LADO), Image.LANCZOS)
        return foto
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError) as erro:
        raise ValueError(tr('marca.perfil_invalida')) from erro


def _encaixe(foto):
    """(a imagem sem a sobra transparente, o tamanho dela no círculo em %, a cor do fundo). Uma foto enche o círculo; uma logo
    transparente cabe inteira nele, sem as pontas cortadas."""
    alfa = np.asarray(foto.getchannel('A'))
    if alfa.min() > 250 or alfa.max() < 32:
        pontos = np.asarray(foto.convert('RGB'))
        borda = np.concatenate([pontos[0], pontos[-1], pontos[:, 0], pontos[:, -1]])
        return foto.convert('RGB'), 100., tuple(int(v) for v in np.median(borda, 0))
    foto = foto.crop(Image.fromarray(np.uint8(alfa > 16) * 255).getbbox())
    pontos = np.asarray(foto)
    y, x = np.nonzero(pontos[:, :, 3] > 16)
    longe = np.hypot(x + .5 - foto.width / 2, y + .5 - foto.height / 2).max()
    luz = np.average(pontos[y, x, :3] @ np.array([.299, .587, .114]), weights=pontos[y, x, 3])
    cabe = 94 * min(foto.size) / 2 / max(1., longe)
    return foto, round(min(100., max(40., cabe)), 1), _ESCURO if luz > 140 else _CLARO


def enviar(conteudo):
    foto, tamanho, fundo = _encaixe(_abrir(conteudo))
    with branding.lock:
        branding.BRAND_DIR.mkdir(parents=True, exist_ok=True)
        temporario = branding.BRAND_DIR / (uuid.uuid4().hex + '.png')
        try:
            foto.save(temporario, format='PNG')
            temporario.replace(_caminho())
        finally:
            temporario.unlink(missing_ok=True)
        atual = branding.carregar()
        atual.update(zoom_perfil=tamanho, x_perfil=50, y_perfil=50, fundo_perfil='#%02x%02x%02x' % fundo)
        return branding.salvar(branding.MarcaConfig(**atual))


def remover():
    with branding.lock:
        _caminho().unlink(missing_ok=True)
        return branding.carregar()


def ler():
    """O arquivo guardado, para a tela; None sem foto."""
    with branding.lock:
        return _caminho().read_bytes() if _caminho().is_file() else None


def versao():
    """Muda quando a foto é trocada; 0 sem foto."""
    try:
        return _caminho().stat().st_mtime_ns
    except OSError:
        return 0


def redonda(lado=320):
    """A foto como ela aparece nas cenas, num círculo de ``lado`` px; None sem foto ou com o arquivo danificado."""
    with branding.lock:
        ajustes = branding.carregar()
        try:
            with Image.open(_caminho()) as arquivo:
                foto = arquivo.convert('RGBA')
        except FileNotFoundError:
            return None
        except (OSError, SyntaxError, ValueError) as erro:
            branding.avisar(_caminho(), 'A foto de perfil não abre; as cenas mostram o rosto da pessoa até enviar outra na Marca do Canal', erro)
            return None
    escala = ajustes['zoom_perfil'] / 100 * lado / min(foto.size)
    largura, altura = (max(1, round(v * escala)) for v in foto.size)
    # O pedaço que aparece, já no tamanho final: ampliar a imagem inteira gastaria memória à toa.
    x, y = (lado - largura) * ajustes['x_perfil'] / 100, (lado - altura) * ajustes['y_perfil'] / 100
    circulo = Image.new('RGBA', (lado, lado), ajustes['fundo_perfil'])
    caixa = max(0., x), max(0., y), min(lado, x + largura), min(lado, y + altura)
    de = tuple((v - folga) / escala for v, folga in zip(caixa, (x, y, x, y), strict=True))
    destino = [round(v) for v in caixa]
    parte = foto.resize((max(1, destino[2] - destino[0]), max(1, destino[3] - destino[1])), Image.LANCZOS,
                        box=(max(0., de[0]), max(0., de[1]), min(foto.width, de[2]), min(foto.height, de[3])))
    circulo.alpha_composite(parte, (destino[0], destino[1]))
    centro = np.hypot(*(np.mgrid[0:lado, 0:lado] + .5 - lado / 2))
    circulo.putalpha(Image.fromarray(np.uint8(255 * np.clip(lado / 2 - centro + .5, 0, 1))))
    return circulo
