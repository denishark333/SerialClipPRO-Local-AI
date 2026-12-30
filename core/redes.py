"""As redes da pessoa (Marca do Canal, Perfil do canal) e o pedido para seguir, na fala do Modo Livre.

A regra é uma só: a rede dita aparece sozinha ("me segue na Twitch"); sem dizer qual, aparecem todas ("me segue nas redes"). Só entra a que a
pessoa ligou. Falar de uma rede não é um pedido ("a Twitch mudou a regra"), e o pedido por outra pessoa também não ("segue o João na Twitch").
O desenho está em core/cenas_redes.py.
"""
import re

from core import branding, nomes

#: As que o app conhece, na ordem em que aparecem quando são todas.
NOMES = {'twitch': 'Twitch', 'youtube': 'YouTube', 'kick': 'Kick', 'instagram': 'Instagram', 'tiktok': 'TikTok', 'facebook': 'Facebook'}
LETRAS = branding.LETRAS_DA_REDE
#: Quanto antes da primeira palavra a cena começa a se mexer, quanto ela fica depois da última, e o mínimo até outra igual (s).
ANTES, DEPOIS, DESCANSO = .4, 2., 6.
#: O tempo a mais para ler cada rede além da primeira (s).
MAIS_UMA = .35
#: Com outra cena logo atrás: o mínimo depois da última palavra para dar tempo de ler uma rede, e cada uma das outras (s).
_LER, _LER_MAIS_UMA = 1.2, .12

_REDE = {'twitch': r'twitch\w*|twich\w*|tuitch\w*|tuite', 'youtube': r'you ?tube|iutube|yt', 'kick': r'kick|kik|kique|quique|quick', 'instagram': r'instagram|insta|ig',
         'tiktok': r'ti[kc][ -]?to[kc]\w*|tiquetoque', 'facebook': r'facebook|feice(?:buque)?|face|fb'}
#: As que existem e o app não desenha: ditas no pedido, não são "todas".
_OUTRA = r'\b(?:twitter|x|threads|discord|telegram|whatsapp|zap|kwai|linkedin|pinterest|snapchat|snap|bluesky|reddit|spotify|steam|patreon|email|newsletter)\b'
#: O que vem antes de "me segue" quando é uma história, e não um pedido: "quem me segue sabe", "não para de me seguir".
CONTANDO = ''.join(rf'(?<!\b{antes} )' for antes in ('quem', 'ele', 'ela', 'eles', 'elas', 'que', 'ja', 'ninguem', 'alguem', 'para de', 'parar de', 'parou de', 'param de', 'deixou de',
                                                    'comecou a', 'comecar a', 'comecaram a'))
#: O que se segue sem dizer a rede: "siga o canal", "segue a minha página".
O_CANAL = {'pt': r'(?:a gente|(?:o (?:meu |nosso )?|meu |nosso )(?:canal|perfil)|(?:a (?:minha |nossa )?|minha |nossa )pagina)\b', 'en': r'(?:the|my|our) (?:channel|page|profile)\b'}
#: Antes de "segue o canal": "quem segue o canal sabe" conta uma história. "Siga" e "já segue o canal" são sempre pedidos.
PEDINDO = '(?:' + ''.join(rf'(?<!\b{antes} )' for antes in ('quem', 'quem ja', 'ele', 'ela', 'eles', 'elas', 'que', 'que ja', 'ninguem', 'alguem')) + \
    r'(?=(?:segue|acompanha)\b)|(?=sig|seguir|acompanh(?:e|ar)))'
#: "Follow my advice" não é sobre o canal.
_NAO_E_O_CANAL = r'(?! (?:advice|lead|steps?|instructions?|example|tips?|guide|tutorial|recipe|rules?|logic|method)\b)'
#: O pedido: (a regra, com o verbo no grupo 1; se ele vale sem dizer onde).
_PEDE = {
    'pt': ((CONTANDO + r'\bme (segu(?:e|ir|em)|siga|sigam)\b', True),
           (CONTANDO + r'\bme (acompanh(?:a|e|em|ar)|ach(?:a|e|em|ar)|encontr(?:a|e|em|ar)|procur(?:a|e|em|ar)|adicion(?:a|e|em|ar)|add)\b', False),
           (PEDINDO + rf"\b(segue|siga|sigam|seguir|acompanh(?:a|e|em|ar))(?= (?:ai |aqui |la )?{O_CANAL['pt']})", True),
           (r'\b(segue|siga|sigam|seguir|acompanh(?:a|e|em|ar)|confer(?:e|ir)|confiram?|conhec(?:e|er)|conhecam?|visit(?:a|e|em|ar)|(?:da|de|deem) uma olhada n)\w* '
            r'(?:(?:todos|todas|tambem|ai|la) )*(?:[oa]s )?(?:meus|minhas|nossos|nossas) (?:outr[oa]s )?(?:canais|redes|perfis|paginas)\b', True),
           (r'\b(col(?:a|e|em)|pass(?:a|e|em)|corr(?:e|am)|corram|aparec(?:e|am)|vem|venham|entra|entrem) (?:la |aqui |ai |tambem )*(?=n[oa] )', False)),
    'en': ((r'(?<!\bwho )(?<!\bpeople )(?<!\bto )(?<!\bthey )\b(follow)(?= (?:me\b|us\b|(?:my|our)\b' + _NAO_E_O_CANAL + rf"|{O_CANAL['en']}))", True),
           (r'\b(find|add|catch|join)(?= (?:me|us)\b)', False),
           (r'\b(check)(?: out)? (?:all )?(?:my|our) (?:other )?(?:channels|socials|pages|profiles|social media)\b', True),
           (r'\b(come)(?: \w+){0,2} (?=(?:on|to) my )', False))}
#: O que quer dizer "todas".
_TODAS = {'pt': r'\b(?:redes(?: sociais)?|canais|perfis|paginas|tod[oa]s? (?:os lugares|elas|eles|lugar|canto))\b',
          'en': r'\b(?:socials?(?: media)?|channels|pages|profiles|everywhere|all platforms)\b'}
#: O que vem antes do nome da rede num pedido, e o que mostra que a fala já mudou de assunto.
_ANTES_DA_REDE = {'pt': set('no na nos nas do da o a meu minha nosso nossa pelo pela e ou'.split()), 'en': set('on my our the and or to at also'.split())}
_OUTRO_ASSUNTO = {'pt': set('que porque pois quando se hoje amanha ontem mas jogo jogos video videos live lives noticia vou vai vamos'.split()),
                  'en': set('because when if today tomorrow yesterday but game games video videos news that'.split())}
#: Depois da rede: "na Twitch do João" é de outra pessoa; "no YouTube do canal", não.
_DE_QUEM = {'pt': (set('do da dos das de dele dela deles delas'.split()), set('meu minha nosso nossa canal gente projeto'.split())), 'en': ({'of'}, {'mine', 'my', 'our'})}
#: Até onde (palavras) se procura a rede depois do pedido ou da rede anterior, antes dele, e o "nas redes".
_PERTO, _ANTES, _ATE_TODAS = 6, 4, 8


def da_pessoa(marca=None):
    """{'apelido', 'itens': [(rede, o nome nela)]} das redes ligadas na Marca do Canal, ou None sem nenhuma.

    Uma rede sem nome próprio usa o do canal. O ``apelido`` é o nome da pessoa quando ele e o do canal são o mesmo, escritos de dois jeitos
    ("Serial Healer" e "serialhealer_"); senão, é o do canal, que é o que se procura numa rede."""
    marca = marca or branding.carregar()
    canal = marca['canal_perfil'] or marca['nome_perfil']
    itens = [(rede, marca['redes'][rede] or canal) for rede in NOMES if rede in marca['redes'] and (marca['redes'][rede] or canal)]
    if not itens:
        return None
    nome = marca['nome_perfil']
    return {'apelido': nome if nome and nomes.parecidos(nome, canal) >= .8 else canal or itens[0][1], 'itens': itens}


def _ditas(fala, idioma):
    """([(primeira palavra, última, rede)] de cada rede dita como lugar: "na Twitch", "no Insta e TikTok"; as palavras das que são de outra pessoa)."""
    achadas = []
    for rede, regra in _REDE.items():
        for achado in re.finditer(rf'\b(?:{regra})\b', fala.texto):
            n = fala.onde.get(achado.start())
            if n is not None:
                achadas.append((n, n + len(achado[0].split()) - 1, rede))
    ficam, dos_outros = [], []
    for n, ate, rede in sorted(achadas):
        em_lista = ficam and n == ficam[-1][1] + 1
        liga, minhas = _DE_QUEM[idioma]
        de_outro = ate + 2 < len(fala) and not fala.fim_da_frase(ate) and fala.simples[ate + 1] in liga and fala.simples[ate + 2] not in minhas or \
            ate + 1 < len(fala) and fala.simples[ate + 1] in ('dele', 'dela', 'deles', 'delas')
        if de_outro:
            dos_outros.append(n)
        elif n and fala.simples[n - 1] in _ANTES_DA_REDE[idioma] or em_lista:
            ficam.append((n, ate, rede))
    return ficam, dos_outros


def _para(fala, de, ate, idioma):
    """Entre as palavras ``de`` e ``ate`` (sem ela), a fala muda de assunto?"""
    meio = range(de, ate)
    return any(fala.simples[k] in _OUTRO_ASSUNTO[idioma] for k in meio) or any(
        fala.crua(k)[-1:] in '.!?…' and fala.simples[k + 1] not in ('e', 'no', 'na', 'tambem', 'and', 'on', 'also') for k in range(max(0, de - 1), ate) if k + 1 < len(fala))


def pedidos(fala, idioma, da_pessoa, cena):
    """As cenas dos pedidos para seguir. ``da_pessoa``: o que a função de mesmo nome devolve. Cada uma traz em ``pedidos`` as palavras do pedido,
    para o like não mostrar o mesmo "me segue" outra vez."""
    if not da_pessoa:
        return
    tem, (ditas, dos_outros), livre = dict(da_pessoa['itens']), _ditas(fala, idioma), -1
    achados = sorted({(fala.onde[a.start(1)], fala.onde.get(a.start(), fala.onde[a.start(1)]), sozinho) for regra, sozinho in _PEDE[idioma]
                      for a in re.finditer(regra, fala.texto) if a.start(1) in fala.onde})
    for n, primeira, sozinho in achados:
        if n <= livre:
            continue
        ultima, lugares = n, []
        for a, b, rede in ditas:
            if a <= ultima:
                continue
            if a - ultima - 1 > _PERTO or _para(fala, ultima + 1, a, idioma):
                break
            lugares.append((a, rede))
            ultima = b
        if not lugares:   # "lá na Twitch, me segue"
            antes = [(a, b, rede) for a, b, rede in ditas if livre < a and b < n and n - b <= _ANTES and not _para(fala, b + 1, n, idioma)]
            if antes:
                primeira, lugares = min(primeira, antes[0][0]), [(a, rede) for a, _, rede in antes]
        todas = not lugares
        if todas:
            palavra = next((k for k in fala.achar(_TODAS[idioma]) if n <= k <= n + _ATE_TODAS and not _para(fala, n + 1, k, idioma)), None)
            outra = any(n < k <= n + _PERTO and fala.simples[k - 1] in _ANTES_DA_REDE[idioma] for k in (*fala.achar(_OUTRA), *dos_outros))
            if palavra is None and (outra or not sozinho):
                continue
            em = fala.de(n)   # já no "me segue": nenhuma foi dita, então não há o que contar antes da hora
            ultima = max(ultima, palavra or n)
            itens = [{'rede': rede, 'texto': texto, 'em': em} for rede, texto in da_pessoa['itens']]
        else:
            quando = {}
            for a, rede in lugares:
                quando.setdefault(rede, fala.de(a))
            itens = [{'rede': rede, 'texto': tem[rede], 'em': em} for rede, em in quando.items() if rede in tem]
            if not itens:
                continue   # a pessoa pediu numa rede que ela não ligou
            em = min(item['em'] for item in itens)
        livre = ultima
        feita = cena(fala, 'redes', min(primeira, n), ultima, em=em, todas=todas, apelido=da_pessoa['apelido'], itens=itens,
                     pedidos=[k for k, _, _ in achados if n <= k <= ultima])
        feita['fim'] += MAIS_UMA * (len(itens) - 1 + todas)
        yield feita


def tempo_de_ler(cena):
    return _LER + _LER_MAIS_UMA * (len(cena['itens']) - 1)


def mostra_outra(cena, vista):
    """Esta cena tem uma rede que não estava na que já apareceu?"""
    return bool({item['rede'] for item in cena['itens']} - {item['rede'] for item in vista['itens']})


def campos(cena):
    """[(id, o texto, o máximo de letras)] do que a pessoa pode corrigir."""
    return [*([('apelido', cena['apelido'], LETRAS)] if len(cena['itens']) > 1 else []), *((item['rede'], item['texto'], LETRAS) for item in cena['itens'])]


def corrigir(cena, campo, texto):
    if campo == 'apelido':
        cena['apelido'] = texto[:LETRAS]
    for item in cena['itens']:
        if item['rede'] == campo:
            item['texto'] = texto[:LETRAS]
