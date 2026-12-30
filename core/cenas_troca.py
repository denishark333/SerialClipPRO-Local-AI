"""Trocar, corrigir e tirar as cenas de um vídeo pronto do Modo Livre.

Tudo o que uma troca precisa fica na pasta ``cenas`` da base da Revisão do vídeo (``cache_revisao/<id>/cenas``) e sai junto com ela: o
vídeo sem nenhuma cena, o recorte da pessoa, cada trecho já desenhado, as fotos escolhidas e as cenas que o app achou na fala. A troca
desenha só a cena que mudou e refaz o corte pelo mesmo caminho do Aplicar da Revisão: a legenda corrigida, o título e os efeitos ficam.
"""
import copy
import io
import json
import os
from pathlib import Path
import shutil
import uuid

from PIL import Image, ImageOps

from core import cenas, cenas_fala, efeitos, perfil, pessoa, review
from core.textos import tr
from core.transcription import salvar_json

VERSAO = 1
ARQUIVO, LIMPO = 'cenas.json', 'sem_cenas.mp4'
#: A cena tirada continua na lista, para a pessoa poder pôr de volta.
NENHUMA = 'nenhuma'
#: A foto escolhida: tamanho do arquivo, pontos que o app aceita abrir e o maior lado guardado.
MAXIMO_DA_FOTO, PONTOS_DA_FOTO, LADO_DA_FOTO = 25 * 1024 * 1024, 80_000_000, 1400


# ------------------------------------------------------------------------------------------------------- o que fica guardado

def guardar(pasta, achadas, prontas, cortes, duracao, config):
    """Guarda na ``pasta`` as cenas como o app as montou. ``achadas``: as da fala; ``prontas``: as mesmas, como foram para o vídeo."""
    lista = []
    for achada, pronta in zip(achadas, prontas, strict=True):
        cena = {**copy.deepcopy(achada), 'forma': pronta['forma'], 'formas': cenas.formas(achada), 'na_tela': [pronta['inicio'], pronta['fim']]}
        if 'regua' in cena['formas'] and pronta['forma'] != 'regua':
            cena['formas'].remove('regua')   # não há lugar para ela nesta gravação
        elif pronta.get('corta'):
            cena['regua_ate'] = pronta['fim']
        lista.append(cena)
    salvar_json(Path(pasta) / ARQUIVO, {'versao': VERSAO, 'duracao': duracao, 'cortes': list(cortes), 'config': config, 'cenas': lista})
    return lista


def _pasta(identificador):
    return review.pasta(identificador) / 'cenas'


def ler(identificador):
    """O que ``guardar`` deixou na base, ou None num vídeo que não dá para trocar."""
    try:
        dados = json.loads((_pasta(identificador) / ARQUIVO).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return None
    for cena in dados.get('cenas') or ():
        if cena['tipo'] == 'like':
            cena['formas'] = cenas.formas(cena)   # um vídeo montado antes também aceita os modelos novos
    return dados if dados.get('versao') == VERSAO and (_pasta(identificador) / LIMPO).is_file() else None


def para_a_tela(cena):
    """O que a tela precisa saber da cena. ``volta``: a forma que ela tinha antes de sair."""
    return {**{campo: cena[campo] for campo in ('tipo', 'falou', 'frase', 'forma', 'formas')}, 'inicio': cena['na_tela'][0], 'fim': cena['na_tela'][1],
            'volta': cena.get('volta'), 'campos': cenas_fala.campos(cena), 'foto': cena.get('foto')}


# ------------------------------------------------------------------------------------------------------------------ a troca

def com_a_escolha(identificador, cena, forma, textos=None, foto=None):
    """A ``cena`` como a pessoa escolheu. ValueError com a frase para a tela se a escolha não servir."""
    if forma not in (*cena['formas'], NENHUMA):
        raise ValueError(tr('livre.cena_forma'))
    nova = cenas_fala.corrigir(cena, textos or {})
    if forma == NENHUMA:
        if cena['forma'] != NENHUMA:
            nova['volta'] = cena['forma']
    elif forma == 'foto':
        nova['foto'] = foto or nova.get('foto')
        nova['medidas'] = _medidas(identificador, nova['foto'])
    nova['forma'] = forma
    return nova


def com_a_nova(lista, numero, nova):
    """As cenas do vídeo com a ``nova`` no lugar da cena ``numero``. Um item de lista continua na tela nos itens seguintes: corrigido numa cena, ele fica
    corrigido em todas."""
    lista = [*lista[:numero], nova, *lista[numero + 1:]]
    if nova['tipo'] == 'lista':
        textos = {item['em']: item['texto'] for item in nova['itens']}
        lista = [cena if cena['tipo'] != 'lista' else {**cena, 'itens': [{**item, 'texto': textos.get(item['em'], item['texto'])} for item in cena['itens']]}
                 for cena in lista]
    return lista


def _medidas(identificador, nome):
    if nome and Path(nome).name == nome:
        try:
            with Image.open(_pasta(identificador) / nome) as foto:
                return list(foto.size)
        except OSError:
            pass
    raise ValueError(tr('livre.sem_foto'))


def _para_o_motor(identificador, cena):
    """A cena como core/cenas.py espera, com o endereço da foto inteiro."""
    nova = {campo: valor for campo, valor in cena.items() if campo not in ('formas', 'na_tela', 'volta', 'regua_ate')}
    if nova['forma'] == 'foto':
        nova['foto'] = str(_pasta(identificador) / nova['foto'])
    else:
        nova.pop('foto', None)
        nova.pop('medidas', None)
    return nova


def guardar_foto(identificador, conteudo):
    """Guarda a foto escolhida, de pé e num tamanho que serve ao vídeo; devolve o nome dela."""
    pasta = _pasta(identificador)
    try:
        if not 0 < len(conteudo) <= MAXIMO_DA_FOTO:
            raise ValueError
        with Image.open(io.BytesIO(conteudo), formats=('JPEG', 'PNG', 'WEBP')) as foto:
            if foto.width * foto.height > PONTOS_DA_FOTO or min(foto.size) < 16 or max(foto.size) > 8 * min(foto.size):
                raise ValueError
            foto.draft('RGB', (LADO_DA_FOTO, LADO_DA_FOTO))
            foto = ImageOps.exif_transpose(foto).convert('RGBA')
        foto.thumbnail((LADO_DA_FOTO, LADO_DA_FOTO), Image.LANCZOS)
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError) as erro:
        raise ValueError(tr('livre.foto_invalida')) from erro
    # Uma imagem com transparência fica sobre branco, como o cartão em volta dela.
    inteira = Image.new('RGB', foto.size, 'white')
    inteira.paste(foto, (0, 0), foto)
    nome = f'foto_{uuid.uuid4().hex}.jpg'
    inteira.save(pasta / 'foto.parcial', format='JPEG', quality=92)
    os.replace(pasta / 'foto.parcial', pasta / nome)
    return nome


def amostra(identificador, cena):
    """Um quadro do vídeo com a cena, em JPEG, para a pessoa ver antes de trocar."""
    guardado, pasta, saida = ler(identificador), _pasta(identificador), io.BytesIO()
    nova = _para_o_motor(identificador, cena)
    if nova['forma'] == 'regua' and cena.get('regua_ate'):
        nova['fim'] = cena['regua_ate']
    quadro = cenas.amostra(pasta / LIMPO, nova, guardado['duracao'], pasta, guardado['config'], guardado['cortes'], perfil.redonda())
    quadro.resize((360, 640), Image.LANCZOS).save(saida, format='JPEG', quality=86)
    return saida.getvalue()


def refazer(identificador, lista, execucao, avisar=lambda parte, salvando: None):
    """Refaz o vídeo com as cenas da ``lista`` e a guarda. ``avisar``: quanto (0 a 1) das cenas já foi e se o vídeo já está sendo salvo.

    PipelineCancelado enquanto as cenas são desenhadas; depois disso, a troca vai até o fim."""
    guardado, pasta, lista = ler(identificador), _pasta(identificador), copy.deepcopy(lista)
    if guardado is None:
        raise ValueError(tr('livre.cena_sem_base'))
    ficam, novo = [cena for cena in lista if cena['forma'] != NENHUMA], pasta / 'com_cenas.mp4'
    try:
        if ficam:
            prontas = cenas.colocar(pasta / LIMPO, novo, [_para_o_motor(identificador, c) for c in ficam], guardado['duracao'], pasta, guardado['config'],
                                    execucao, guardado['cortes'], lambda _, parte: avisar(parte, False), perfil.redonda())
        else:
            prontas = []
            shutil.copyfile(pasta / LIMPO, novo)
        execucao.verificar()
        avisar(1., True)
        dados = review.carregar(identificador)
        _aproveitar_o_recorte(identificador, dados, novo, prontas, guardado)
        review.aplicar(identificador, dados['legendas'], dados['revisao'], com_cenas=(novo, prontas))
    finally:
        novo.unlink(missing_ok=True)
    for cena, pronta in zip(ficam, prontas, strict=True):
        cena.update(forma=pronta['forma'], na_tela=[pronta['inicio'], pronta['fim']])
        cena.pop('volta', None)
    salvar_json(pasta / ARQUIVO, {**guardado, 'cenas': lista})
    return lista


def _aproveitar_o_recorte(identificador, dados, novo, prontas, guardado):
    """A legenda Fala na cena precisa da pessoa recortada: fora das cenas que mudaram, ela é a mesma do vídeo de antes, e onde não há mais
    cena, a do vídeo limpo."""
    base, pasta = review.pasta(identificador), _pasta(identificador)
    chave = lambda cena: json.dumps(cena, sort_keys=True)  # noqa: E731
    antes, agora = ({chave(c): (c['inicio'], c['fim']) for c in lista} for lista in (dados.get('cenas') or (), json.loads(json.dumps(prontas))))
    mudou = [trecho for deles, outros in ((antes, agora), (agora, antes)) for quem, trecho in deles.items() if quem not in outros]
    pessoa.aproveitar(pessoa.fonte_do_original(base, dados, original=novo),
                      [(pessoa.fonte_do_original(base, dados), mudou),
                       (cenas.fonte_do_video(pasta / LIMPO, guardado['duracao'], pasta, guardado['config']), list(agora.values()))])


# --------------------------------------------------------------------------------------------- o vídeo depois da Revisão

def como_esta(identificador):
    """{'versao', 'duracao', 'partes', 'trocavel', 'formas'} do vídeo como ele está agora: a Revisão e a Edição também mudam a duração dele e o
    lugar das cenas. ``formas``: as que cada cena aceita."""
    dados = review.carregar(identificador)
    inicio, fim = review.limites(dados)
    partes = efeitos.pedacos(efeitos.validar(efeitos.ajustar(efeitos.normalizar(dados.get('efeitos', []), dados['duracao']), inicio, fim), inicio, fim),
                             inicio, fim)
    guardado = ler(identificador)
    return {'versao': dados['revisao'], 'duracao': efeitos.duracao_final(partes), 'partes': partes, 'trocavel': guardado is not None,
            'formas': [cena['formas'] for cena in guardado['cenas']] if guardado else []}


def no_video(cena, partes):
    """A cena da tela com os tempos do vídeo como ele está agora; uma que foi cortada fora na Edição fica com ``fora``."""
    tempos = {campo: efeitos.mapear(cena[campo], partes, lado) for campo, lado in (('inicio', 'inicio'), ('falou', 'fim'), ('fim', 'fim'))}
    if tempos['inicio'] is None or tempos['fim'] is None or tempos['fim'] - tempos['inicio'] < .1:
        return {**cena, 'fora': True}
    return {**cena, **{campo: valor if valor is not None else tempos['inicio'] for campo, valor in tempos.items()}}
