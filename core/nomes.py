"""O gabarito dos nomes: como se escrevem o nome da pessoa e o do canal dela (Marca do Canal, Perfil do canal).

A transcrição erra nomes próprios: "Serial Healer" vira "Serão River". Dizer o nome a ela antes de ouvir não serve, porque ela passa a pôr esse
nome em tudo o que soa parecido, e o canal creditado no vídeo viraria o da pessoa. Aqui o nome só é corrigido, depois de transcrito, quando as duas
coisas são verdade:

* a frase é sobre o próprio canal: perto dele há "meu canal", "bem-vindos ao canal", "eu sou o ...", e nada mais perto fala do canal de outro
  ("créditos ao canal", "do meu amigo", "o canal dele");
* o que foi ouvido se parece com o gabarito.
"""
from difflib import SequenceMatcher
import re

from core import branding

#: O que diz que o canal é o da própria pessoa.
_PROPRIO = {
    'pt': r'\b(?:meu|nosso|bem[- ]?vind\w+|sou [oa]|eu sou|me cham\w+|meu nome|quem (?:fala|ta falando|esta falando)|falo (?:aqui )?(?:do|no|pelo)|falando (?:aqui )?(?:do|no)|'
          r'aqui (?:e|quem|fala|no|do|na|da|pro|pelo)|(?:estou|estamos|estao|to|tamo) (?:aqui )?no|(?:mais um|novo|nesse|neste|outro) video)\b',
    'en': r'\b(?:my|our|welcome|i am|i[’\']m|my name|this is|here (?:on|at|in)|you(?:[’\']re| are) (?:on|watching))\b'}
#: O que diz que ele é de outra pessoa: créditos, amigos, o que foi visto ou pego em outro lugar.
_DE_OUTRO = {
    'pt': r'\b(?:credit\w+|agrade\w+|obrigad\w+|valeu|parceir\w+|amig\w+|coleg\w+|conhecid\w+|convidad\w+|irma\w*|primo|prima|cara|mano|del[ea]s?|don[oa]|fas?|seguidor\w*|'
          r'inscrit\w+|membro|assist\w+|vi|vimos|vendo|viu|ach(?:ei|amos)|encontr\w+|pegu?(?:ei|amos|ado)|tir(?:ei|amos|ado)|copi\w+|baix(?:ei|ado)|origina(?:l|is)|grav\w+|'
          r'feit[oa]|fez|fizeram|post\w+|public\w+|autor\w*|fonte|clipes?|cortes?|trechos?|indic\w+|recomend\w+|visit\w+|conhec\w+|segundo|favorit\w+|preferid\w+|inspirad\w+|'
          r'concorrent\w+|riva(?:l|is)|empresta\w+|cede\w+|cedid\w+|outros|com [oa]s?|igual|tipo|entrevist\w+|la)\b',
    'en': r'\b(?:credits?|thank\w*|shout\w*|friend\w*|buddy|partner\w*|guest|brother|sister|his|her|their|owner|fans?|subscriber|subscribed|watched|watch|saw|seen|found|got|'
          r'took|taken|borrowed|original\w*|recorded|made|posted|uploaded|published|author|source|clips?|footage|recommend\w*|check|visit|favorite|inspired|rival|other|another|'
          r'with|like|called|by|from)\b'}
#: "Aqui no canal" logo depois de um "vi" ou de um "créditos" ainda é o canal do outro: a folga, em palavras.
_FOLGA = 2
#: Até onde se procura, em palavras: antes do canal, e depois do nome dele.
_ANTES, _DEPOIS = 8, 6
#: Onde o nome da pessoa (ou o do canal, que alguns usam como nome) vem logo em seguida: o que ela diz ao se apresentar.
_ME_CHAMO = {
    'pt': r'\b(?:me chamo|meu nome e|(?<!\bnao )sou|quem (?:fala|ta falando|esta falando)(?: aqui)? e|aqui (?:e|fala)|(?:podem?|pode ir) me chamar de|me chamam? de) (?:[oa] )?(\S+)',
    'en': r'\b(?:my name is|my name[’\']s|i am|i[’\']m|(?:you can|just) call me|this is) (?:the )?(\S+)'}
#: E onde o nome do canal vem sem a palavra "canal".
_SEM_CANAL = {'pt': r'\b(?:bem[- ]?vind\w+(?: de volta)? (?:ao|a|no)|(?:falo|falando) (?:aqui )?(?:do|no)|(?:sou|aqui) d[oa]) (\S+)',
              'en': r'\bwelcome(?: back)? to (\S+)'}
#: O que se diz logo depois do próprio nome, e o que se diz antes dele, numa saudação.
_ANUNCIO = {'pt': r'\b(?:aqui|na area|falando|presente|na voz) ', 'en': r'\b(?:here|speaking) '}
_CUMPRIMENTA = {'fala', 'salve', 'ola', 'oi', 'opa', 'galera', 'pessoal', 'gente', 'turma', 'povo', 'rapaziada', 'hey', 'hi', 'hello', 'guys', 'everyone', 'folks'}
#: O quanto precisa se parecer, de 0 a 1. Um nome curto se parece com muita coisa por acaso, e sem a palavra "canal" falta uma das provas.
_PARECE, _PARECE_CURTO, _COMPRIDO = .6, .78, 8


def _letras(texto):
    from core.cenas_fala import _simples
    return re.sub(r'[\W_]', '', _simples(texto))


_SONS = (('ph', 'f'), ('sh', 'x'), ('ch', 'x'), ('th', 't'), ('ck', 'k'), ('qu', 'k'), ('ce', 'se'), ('ci', 'si'), ('ca', 'ka'), ('co', 'ko'), ('cu', 'ku'), ('y', 'i'),
         ('w', 'u'), ('ee', 'i'), ('ea', 'i'), ('oo', 'u'), ('z', 's'), ('h', ''))


def _som(letras):
    """Como a palavra soa, por alto: "Healer" e "Hiler" ficam iguais."""
    for escrita, som in _SONS:
        letras = letras.replace(escrita, som)
    return re.sub(r'(.)\1+', r'\1', letras)


def parecidos(ouvido, certo):
    """De 0 a 1, o quanto os dois nomes soam iguais."""
    a, b = _som(_letras(ouvido)), _som(_letras(certo))
    return (SequenceMatcher(None, a, b, autojunk=False).ratio() + SequenceMatcher(None, b, a, autojunk=False).ratio()) / 2 if a and b else 0.


def _perto(fala, regra, de, ate):
    """O índice de cada palavra em que um achado da ``regra`` termina, entre as palavras ``de`` e ``ate`` (sem ela)."""
    texto, fins = '', []
    for n in range(max(0, de), min(len(fala), ate)):
        texto += fala.simples[n] + ' '
        fins.append((len(texto), n))
    return [next(n for fim, n in fins if achado.end() <= fim) for achado in re.finditer(regra, texto)]


def fala_de_outro(fala, de, onde, depois, idioma):
    """Entre as palavras ``de`` e ``onde``, ou logo depois do nome (a partir da ``depois``), fala-se de outra pessoa?"""
    fim = next((n + 1 for n in range(depois - 1, min(len(fala), depois + _DEPOIS)) if fala.crua(n)[-1:] in '.!?…'), depois + _DEPOIS)
    return bool(_perto(fala, _DE_OUTRO[idioma], de, onde) or _perto(fala, _DE_OUTRO[idioma], depois, fim))


def de_outro(fala, onde, depois, idioma, desde=0):
    """O canal dito na palavra ``onde`` é de outra pessoa? ``depois``: a palavra seguinte ao nome dele. ``desde``: antes daí, não se olha.

    Vale o que está mais perto: em "eu sou fã do canal", o "fã"; em "valeu, gente, aqui no meu canal", o "meu"."""
    if fala_de_outro(fala, onde, onde, depois, idioma):
        return True
    antes = _perto(fala, _DE_OUTRO[idioma], max(desde, onde - _ANTES), onde)
    if not antes:
        return False
    proprio = _proprio(fala, onde, idioma, desde)
    if proprio is None or antes[-1] >= proprio:
        return True
    # O "aqui" não basta quando o "vi" está colado nele, na mesma frase.
    return proprio - antes[-1] <= _FOLGA and not any(fala.crua(n)[-1:] in '.!?…' for n in range(antes[-1], proprio))


def _proprio(fala, onde, idioma, desde=0):
    """A palavra mais perto, antes da ``onde``, que diz que o canal é o da pessoa; None sem nenhuma."""
    achadas = _perto(fala, _PROPRIO[idioma], max(desde, onde - _ANTES), onde)
    return achadas[-1] if achadas else None


def _melhor(fala, comecos, certo, minimo):
    """O trecho que mais se parece com o nome ``certo``: (nota, primeira, última), ou None abaixo do ``minimo``."""
    achado = None
    for de in comecos:
        for ate in range(de, min(len(fala), de + len(certo.split()) + 2)):
            nota = parecidos(' '.join(fala.crua(k) for k in range(de, ate + 1)), certo)
            if nota >= minimo and (achado is None or nota > achado[0] + .001):
                achado = nota, de, ate
            if fala.crua(ate)[-1:] in '.!?…':
                break
    return achado


def _colado(fala, n, certo, minimo):
    """Como ``_melhor``, mas o nome precisa começar na palavra ``n``: em "eu sou fã do Serial Dealer", ele começa depois do "fã", e não é a pessoa."""
    achado = _melhor(fala, range(n, min(len(fala), n + 4)), certo, minimo)
    return achado if achado and achado[1] == n else None


def _se_anuncia(fala, idioma):
    """[(primeira, última)] do que é dito sozinho antes de "aqui" ou "na área": "Fala, galera, Serial Healer aqui!"."""
    from core.cenas_frases import _comeca_frase
    for achado in re.finditer(_ANUNCIO[idioma], fala.texto):
        n, fim = fala.onde.get(achado.start()), fala.onde.get(achado.end(), len(fala))
        if n and (fim >= len(fala) or _comeca_frase(fala, fim) or fala.simples[fim] in ('e', 'com', 'and', 'with')):
            de = next((k for k in range(n - 1, max(-1, n - 5), -1) if _comeca_frase(fala, k) or fala.simples[k - 1] in _CUMPRIMENTA), None)
            if de is not None:
                yield de, n - 1


def _trocas(fala, idioma, nome, canal):
    """[(primeira palavra, última, o nome certo)] do que precisa ser corrigido."""
    minimo = {certo: _PARECE if len(_letras(certo)) >= _COMPRIDO else _PARECE_CURTO for certo in (nome, canal)}
    trocas = []
    if canal:
        for onde in fala.achar(r'\b(?:canal|channel)\b'):
            comecos = [k for k in range(onde + 1, min(len(fala), onde + 5)) if not any(fala.crua(j)[-1:] in '.!?…' for j in range(onde, k))]
            achado = _melhor(fala, comecos, canal, minimo[canal])
            # As mesmas letras são o mesmo nome, seja de quem for a frase; parecidas, só quando ela é sobre o canal da pessoa.
            if achado and (_letras(' '.join(fala.crua(k) for k in range(achado[1], achado[2] + 1))) == _letras(canal)
                           or _proprio(fala, onde, idioma) is not None and not de_outro(fala, onde, achado[2] + 1, idioma)
                           and not fala_de_outro(fala, onde + 1, achado[1], achado[2] + 1, idioma)):
                trocas.append((*achado[1:], canal))
        for n in fala.achar(_SEM_CANAL[idioma], 1):
            if fala.simples[n] in ('canal', 'channel'):
                continue
            achado = _colado(fala, n, canal, _PARECE_CURTO)
            if achado and not de_outro(fala, n, achado[2] + 1, idioma, n - 4):
                trocas.append((*achado[1:], canal))
    for achado in re.finditer(_ME_CHAMO[idioma], fala.texto):
        primeira, n = fala.onde.get(achado.start()), fala.onde.get(achado.start(1))
        if primeira is None or n is None or fala.simples[n] in ('canal', 'channel') or any(fala.simples[k] == 'e' and 'é' not in fala.crua(k).lower() for k in range(primeira, n)):
            continue   # "eu aqui e o Denis" não é uma apresentação
        opcoes = [(o, certo) for certo in (nome, canal) if certo and (o := _colado(fala, n, certo, minimo[certo]))]
        if opcoes:
            (_, de, ate), certo = max(opcoes, key=lambda o: o[0][0])   # soando igual, vale o nome: o do canal pode ser um @
            trocas.append((de, ate, certo))
    for de, ate in _se_anuncia(fala, idioma):
        # Sem uma saudação antes, "aqui" é uma palavra qualquer: "esse cálice aqui" soa um pouco como "Serial Healer".
        saudou = de and fala.simples[de - 1] in _CUMPRIMENTA
        for certo in dict.fromkeys(n for n in (nome, canal) if n):
            achado = _colado(fala, de, certo, minimo[certo] if saudou else _PARECE_CURTO)
            if achado and achado[2] == ate:
                trocas.append((de, ate, certo))
    return trocas


def _escrever(palavras, certo):
    """O nome ``certo`` no lugar das ``palavras``, com o tempo delas, o espaço do começo e a pontuação do fim."""
    novas, de, ate = certo.split(), palavras[0]['start'], palavras[-1]['end']
    if len(novas) == len(palavras):
        tempos = [(p['start'], p['end']) for p in palavras]
    else:
        passo = (ate - de) / len(novas)
        tempos = [(de + k * passo, ate if k == len(novas) - 1 else de + (k + 1) * passo) for k in range(len(novas))]
    espaco = ' ' if str(palavras[0]['word'])[:1].isspace() else ''
    fim = re.search(r'[.,;:!?…"”)]*$', str(palavras[-1]['word']).rstrip())[0]
    # ``nome_certo`` diz às cenas que ali há um nome, mesmo escrito todo em minúsculas ("serialhealer_").
    return [{**palavras[min(k, len(palavras) - 1)], 'nome_certo': certo, 'word': espaco + palavra + (fim if k == len(novas) - 1 else ''), 'start': a, 'end': b}
            for k, (palavra, (a, b)) in enumerate(zip(novas, tempos, strict=True))]


def corrigir(palavras, idioma, marca=None):
    """As ``palavras`` ([{'word', 'start', 'end'}]) com o nome da pessoa e o do canal escritos como no gabarito, onde é deles que se fala.

    ``idioma``: o da fala. Fora de português e inglês, valem as regras dos dois: elas pedem palavras que as outras línguas não têm."""
    marca = marca or branding.carregar()
    nome, canal = marca['nome_perfil'], marca['canal_perfil']
    if not palavras or not (nome or canal):
        return palavras
    from core.cenas_fala import _Fala
    idioma = str(idioma or '').lower()[:2]
    for qual in ([idioma] if idioma in _PROPRIO else list(_PROPRIO)):
        fala = _Fala(palavras)
        lugar, ultima, novas, copiadas = {id(p): n for n, p in enumerate(palavras)}, -1, [], 0
        for de, ate, certo in sorted(_trocas(fala, qual, nome, canal), key=lambda t: (t[0], -t[1])):
            if de <= ultima:
                continue
            a, b = lugar[id(fala.palavras[de])], lugar[id(fala.palavras[ate])]
            novas += [*palavras[copiadas:a], *_escrever(fala.palavras[de:ate + 1], certo)]
            ultima, copiadas = ate, b + 1
        palavras = [*novas, *palavras[copiadas:]]
    return palavras
