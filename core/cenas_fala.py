"""As cenas que a fala pede no Modo Livre: like e inscrição, links na descrição, valores e medidas. As que nascem do assunto
(apresentação, tempo, lista, certo e errado, comparação, subiu ou caiu, objetos) estão em core/cenas_frases.py.

É regra de palavra, sem IA: cada cena nasce de um pedido que o app conhece, em português ou inglês, e cada parte dela fica presa
à palavra que a chama. Na dúvida, não há cena: uma cena fora de hora atrapalha mais do que uma que faltou.

A cena não conta nada antes da fala. O movimento pode começar um pouco antes; a informação só aparece na palavra.
"""
import copy
from itertools import pairwise
import math
import re
import unicodedata

from core import cenas_frases, redes
from core.efeitos import mapear
from core.textos import tr

#: Quanto antes da primeira palavra a cena começa a se mexer, e quanto ela fica depois da última (s).
ANTES = {'like': .75, 'links': .45, 'valor': .45, 'medida': .45, 'redes': redes.ANTES, **cenas_frases.ANTES}
DEPOIS = {'like': 1.15, 'links': 1.7, 'valor': 1.35, 'medida': 1.35, 'redes': redes.DEPOIS, **cenas_frases.DEPOIS}
#: Quando outra vem logo em seguida: o mínimo que a primeira fica depois da última palavra dela, e o mínimo entre a segunda começar
#: e contar alguma coisa.
FICA, CHEGA = .35, .3
#: Quem ganha quando duas querem o mesmo instante.
ORDEM = ('like', 'redes', 'links', 'apresentacao', 'lista', 'comparacao', 'variacao', 'veredito', 'medida', 'valor', 'tempo', 'assunto')
#: Pedidos de like e de inscrição a menos disto um do outro (s) são a mesma cena.
JUNTOS = 5.0
#: Comentar e compartilhar só contam perto de um pedido desses: antes dele, a menos disto (s).
LOGO_ANTES = 2.5
#: Até onde o "link" procura o lugar dele ("na descrição"), em segundos.
ALCANCE_DO_LUGAR = 8.0
#: Um valor logo depois do outro ("de 100 por 50 reais") é a mesma cena, com o número mudando.
PASSO_SEGUINTE = 2.5
#: Tempo sem cena de número depois de uma: várias seguidas cansam.
DESCANSO, DE_NUMERO = 1.5, ('valor', 'medida', 'tempo', 'variacao')
#: O mínimo entre duas cenas do mesmo tipo (s).
DO_MESMO_TIPO = {'redes': redes.DESCANSO, **cenas_frases.DESCANSO}
#: Os objetos do assunto só aparecem com esta folga (s) das outras cenas: eles são enfeite, e as outras dizem alguma coisa.
RESPIRO = 1.5
#: Com o próximo item da lista a menos disto (s), ela fica na tela até ele, em vez de sair e voltar.
LISTA_ESPERA = 3.0
#: Quanto o item pode aparecer depois de anunciado ("o terceiro ..."), para a cena anterior ser lida (s).
ESPERA_DA_LISTA = 1.
MAXIMO_DE_LINKS, LETRAS_DO_LINK = 3, 22


def _simples(texto):
    """A palavra sem acento, maiúscula nem pontuação em volta."""
    sem = unicodedata.normalize('NFKD', str(texto).lower().replace('º', '').replace('ª', ''))
    return ''.join(c for c in sem if not unicodedata.combining(c)).strip(' \t\n.,!?;:"\'()[]…“”‘’«»-–—')


class _Fala:
    """As palavras com os tempos, e as regras escritas como busca no texto corrido delas."""

    def __init__(self, palavras):
        self.palavras = [p for p in palavras if _simples(p['word'])]
        self.simples = [_simples(p['word']) for p in self.palavras]
        self.texto, self.onde = '', {}
        for n, palavra in enumerate(self.simples):
            self.onde[len(self.texto)] = n
            self.texto += palavra + ' '

    def __len__(self):
        return len(self.palavras)

    def de(self, n):
        return self.palavras[n]['start']

    def ate(self, n):
        return self.palavras[n]['end']

    def crua(self, n):
        return str(self.palavras[n]['word']).strip()

    def achar(self, regra, grupo=0):
        """O índice da palavra em que cada achado da ``regra`` (ou o ``grupo`` dela) começa."""
        for achado in re.finditer(regra, self.texto):
            n = self.onde.get(achado.start(grupo))
            if n is not None:
                yield n

    def fim_da_frase(self, n):
        """A palavra ``n`` termina uma frase ou uma parte dela?"""
        return self.crua(n)[-1:] in '.,;:!?…'


# ------------------------------------------------------------------------------------------------- like e inscrição

#: Cada pedido: (o que ele aperta, a regra, o grupo com a palavra que aperta). "like" em inglês também é "tipo assim":
#: ali ele só conta como botão.
_LIKE = {
    'pt': (('gostei', r'\blikes?\b', 0),
           ('gostei', r'\bcurt(?:e|a|am|ir)(?= (?:ai|aqui|o video|esse video|este video|o corte)\b)', 0),
           # "Curte, comenta, compartilha": a lista dos pedidos, com ou sem o "e". "Quem curte comenta" é uma conversa.
           ('gostei', r'(?<!\bquem )(?<!\bgente )(?<!\bvoce )\bcurt(?:e|a|am|ir)(?= (?:e |ja )?'
                      r'(?:coment(?:a|e|am|em|ar)|compartilh(?:a|e|am|em|ar)|segu(?:e|ir)|sig(?:a|am)|(?:se )?inscrev\w+)\b)', 0),
           ('gostei', r'\b(?:clica|aperta|botao|deixa) (?:no |do |o |um )?(gostei)\b', 1),
           ('gostei', r'\b(?:deix(?:a|e|em|ar)|da|dar|mand(?:a|e|em|ar)|solt(?:a|e|em)|esmaga|aperta) (?:(?:ai|aqui|um|uma|o|a|seu|sua|no|aquel[ea]) ){0,2}(joinh?a|curtida)\b', 1),
           ('gostei', r'\b(fortalec(?:e|a|am|er)|apoi(?:a|e|em|ar)|ajud(?:a|e|em|ar))(?= (?:ai )?(?:o|n?esse|nosso|meu) (?:nosso |meu )?(?:canal|video|trabalho))', 1),
           ('gostei', r'\bfortalec(?:e|a) (?:ai|a gente|nos)\b', 0),
           ('gostei', r'\bd(?:a|e|eem) (?:aquela |uma |aquele )(forca|moral)(?= (?:ai |aqui )?(?:pro|para o|no|pra) (?:nosso |meu )?(?:canal|video|gente))', 1),
           ('inscrever', r'\binscrev(?:e|a|am|er|e-se|a-se|am-se|er-se)\b', 0),
           ('inscrever', r'\b(?:seja|fica|ficar|fique|vira|vire|virar|se torn(?:a|e|ar)) (?:mais )?(?:um |uma )?(inscrit[oa])\b', 1),
           ('inscrever', r'\bassin(?:a|e|em|ar)(?= (?:ai )?(?:o|nosso|meu|esse) (?:nosso |meu )?canal\b)', 0),
           ('inscrever', r'\b(?:vem|venha|venham|bora) (?:ser |fazer )(parte)(?= (?:do|da|desse|dessa) (?:nosso |nossa )?(?:canal|familia|comunidade))', 1),
           ('seguir', redes.CONTANDO + r'\bme (segu(?:e|ir)|siga|sigam|acompanh(?:e|em))\b', 1),
           ('seguir', r'\bme (acompanha)(?= (?:ai|aqui|la|n[oa]s? (?:canal|instagram|insta|tiktok|twitch|youtube|kick|redes)))', 1),
           ('seguir', redes.PEDINDO + rf"\b(?:segue|siga|sigam|seguir|acompanh(?:a|e|em))(?= (?:ai |aqui |la )?{redes.O_CANAL['pt']})", 0),
           ('seguir', r'\b(?:segue|siga|sigam|seguir)(?= (?:ai|aqui|la no))', 0),
           ('comentar', r'\bcoment(?:a|e|am|em|ar)\b', 0),
           ('comentar', r'\bdeix(?:a|e|em|ar) (?:\w+ ){0,2}(comentarios?)\b', 1),
           ('compartilhar', r'\bcompartilh(?:a|e|am|em|ar)\b', 0),
           ('comentar', r'\b(?:cont(?:a|e|em)|diz|diga|fal(?:a|e|em)|escrev(?:e|a|am)|respond(?:e|a|am)|coloc(?:a|que|quem)|bota) (?:\w+ ){0,3}n[oa]s? (comentarios?)\b', 1),
           ('compartilhar', r'\b(?:mand(?:a|e|em|ar)|envi(?:a|e|em|ar))(?= (?:ess[ea] video |isso )?(?:pra|para|pro|no|pros) (?:\w+ ){0,2}(?:amig|galera|grupo|colega|familia))', 0),
           ('compartilhar', r'\bmar(?:ca|que|quem)(?= (?:aqui |ai )?(?:um |uma |aquel[ea] |seu |sua |teu |tua )(?:\w+ )?(?:amig|colega|pessoa))', 0),
           ('sino', r'\bativ(?:a|e|em|ar) (?:o )?(sino)\b', 1),
           ('sino', r'\b(?:sininho|notificacoes)\b', 0)),
    'en': (('gostei', r'\b(?:leave|drop|give|smash|hit|press|tap|click)(?: \w+){0,3} (?:a|the|that|your) (likes?)\b', 1),
           ('gostei', r'\blike(?= (?:button|and (?:subscribe|share|comment|follow)))', 0),
           ('gostei', r'\blike(?= (?:subscribe|(?:share|comment|follow) (?:and )?(?:subscribe|share|comment|follow))\b)', 0),
           ('gostei', r'\b(?:please|and|to|also|then|so) (like)(?= (?:this|the) video)', 1),
           ('gostei', r'\b(?:give|leave|drop|hit)(?: \w+){0,3} (thumbs) up\b', 1),
           ('gostei', r'\bshow (?:\w+ )?(?:some )?(love)(?= (?:to |for )?(?:the |this |my )?(?:channel|video))', 1),
           ('gostei', r'\b(support)(?= (?:the|this|my) (?:channel|video)\b)', 1),
           ('inscrever', r'\bsubscribe\b', 0), ('inscrever', r'\bjoin(?= the (?:channel|family|community)\b)', 0), ('inscrever', r'\bbecome a (subscriber)\b', 1),
           ('seguir', r'(?<!\bwho )(?<!\bpeople )(?<!\bthey )\bfollow' + rf"(?= (?:me|us|{redes.O_CANAL['en']}|for more|along))", 0),
           ('comentar', r'\bcomment\b', 0),
           ('comentar', r'\b(?:tell|let) (?:me|us) (?:\w+ ){0,3}in the (comments)\b', 1),
           ('compartilhar', r'\bshare\b', 0), ('compartilhar', r'\b(?:send|tag)(?= (?:this |it )?(?:video )?(?:to )?(?:a|your) (?:\w+ )?friends?\b)', 0),
           ('sino', r'\b(?:bell|notifications)\b', 0)),
}
#: Os que sozinhos não são um pedido: "ele comenta que...", "as notificações do celular".
_JUNTO_DE_OUTRO = {'comentar', 'compartilhar', 'sino'}


def _likes(fala, idioma, ja_ditos=()):
    """``ja_ditos``: as palavras dos pedidos para seguir que já têm a cena das redes."""
    pedidos = sorted({(n, acao) for acao, regra, grupo in _LIKE[idioma] for n in fala.achar(regra, grupo) if acao != 'seguir' or n not in ja_ditos})
    principais = [fala.de(n) for n, acao in pedidos if acao not in _JUNTO_DE_OUTRO]
    pedidos = [(n, acao) for n, acao in pedidos if acao not in ('comentar', 'compartilhar')
               or any(-LOGO_ANTES <= fala.de(n) - em <= JUNTOS for em in principais)]
    grupos = []
    for n, acao in pedidos:
        if grupos and fala.de(n) - fala.de(grupos[-1][-1][0]) <= JUNTOS:
            grupos[-1].append((n, acao))
        else:
            grupos.append([(n, acao)])
    for grupo in grupos:
        quando = {}
        for n, acao in grupo:
            quando.setdefault(acao, n)
        if set(quando) <= _JUNTO_DE_OUTRO:
            continue
        ultimo = max(quando.values())
        # O sininho só existe depois da inscrição.
        inscricao = quando.get('inscrever', quando.get('seguir', quando.get('sino')))
        yield _cena(fala, 'like', min(quando.values()), ultimo,
                    **{acao: fala.de(quando[acao]) if acao in quando else None for acao in ('gostei', 'comentar', 'compartilhar')},
                    inscrever=fala.de(inscricao) if inscricao is not None else None,
                    sino=fala.de(quando['sino']) if 'sino' in quando else None, seguir='seguir' in quando and 'inscrever' not in quando)


# ------------------------------------------------------------------------------------------------------------- links

_LUGAR = {
    'pt': (('comentarios', r'\b(?:no|nos|primeiro) (comentarios?)\b'), ('bio', r'\b(?:na|da) (bio)\b'),
           ('descricao', r'\b(?:na|da|nessa) (descricao)\b'), ('descricao', r'\baqui (embaixo|abaixo|em baixo)\b')),
    'en': (('comentarios', r'\b(?:the|pinned|first) (comments?)\b'), ('bio', r'\b(?:my|the|in) (bio)\b'),
           ('descricao', r'\b(?:the|this|video) (description)\b'), ('descricao', r'\b(?:link|links|down|right) (below)\b')),
}
#: O que fecha o nome do link ("o link do jogo ESTÁ na descrição") e o que separa um do outro.
_FECHA = {'pt': {'esta', 'estao', 'ta', 'tao', 'fica', 'ficam', 'ficou', 'vai', 'vao', 'vou', 'aqui', 'ai', 'na', 'no', 'nos', 'nas', 'ali', 'que',
                 'pra', 'para', 'embaixo', 'abaixo', 'deixei', 'eu', 'e', 'tambem', 'gente', 'galera', 'pessoal', 'se', 'la', 'ja'},
          'en': {'is', 'are', 'will', 'in', 'down', 'below', 'here', 'that', 'and', 'if', 'i', 'right', 'on', 'at', 'as', 'guys', 'too'}}
_COMECA = {'pt': {'da', 'do', 'de', 'das', 'dos'}, 'en': {'to', 'for', 'of'}}
_PULA = {'pt': {'o', 'a', 'os', 'as', 'meu', 'minha', 'seu', 'sua', 'esse', 'essa', 'este', 'esta', 'cada', 'tudo', 'todos', 'todas'},
         'en': {'the', 'my', 'your', 'this', 'that', 'a', 'our', 'all', 'everything'}}


def _nomes_dos_links(fala, n, idioma):
    """[(nome, índice da palavra)] do que vem depois de "link": "da parte 1 e da parte 2"."""
    nomes, n = [], n + 1
    # "da parte 1 e da parte 2"; em inglês, a segunda vem sem o "to": "to part 1 and part 2".
    while n < len(fala) and len(nomes) < MAXIMO_DE_LINKS and (fala.simples[n] in _COMECA[idioma] or nomes and fala.simples[n] == fala.simples[nomes[-1][1]]):
        n += fala.simples[n] in _COMECA[idioma]
        while n < len(fala) and fala.simples[n] in _PULA[idioma]:
            n += 1
        comeco, partes = n, []
        while n < len(fala) and fala.simples[n] not in _FECHA[idioma] and fala.simples[n] not in _COMECA[idioma] | _PULA[idioma] and len(partes) < 3:
            partes.append(fala.crua(n).strip(' .,!?;:'))
            n += 1
            if fala.crua(n - 1)[-1:] in ',.!?;:':
                break
        nome = ' '.join(partes)
        if not partes or len(nome) > LETRAS_DO_LINK:
            break
        nomes.append((nome[0].upper() + nome[1:], comeco))
        if n < len(fala) and fala.simples[n] in ('e', 'and'):
            n += 1
    return nomes


def _links(fala, idioma):
    lugares = sorted({(n, nome) for nome, regra in _LUGAR[idioma] for n in fala.achar(regra, 1)})
    livre = -1
    for n in fala.achar(r'\blinks?\b'):
        if n <= livre:
            continue
        perto = [(abs(fala.de(m) - fala.de(n)), m, nome) for m, nome in lugares if abs(fala.de(m) - fala.de(n)) <= ALCANCE_DO_LUGAR and m > livre]
        if not perto:
            continue
        _, lugar, nome = min(perto)
        itens = [{'texto': texto, 'em': fala.de(k)} for texto, k in _nomes_dos_links(fala, n, idioma)]
        ultimo = max([n, lugar, *(k for _, k in _nomes_dos_links(fala, n, idioma))])
        livre = max(ultimo, *(k for k in fala.achar(r'\blinks?\b') if fala.de(k) <= fala.ate(ultimo) + 1.5), ultimo)
        yield _cena(fala, 'links', min(n, lugar), ultimo, itens=itens or [{'texto': 'Link', 'em': fala.de(n)}], lugar=nome,
                    lugar_em=fala.de(lugar))


# ----------------------------------------------------------------------------------------------------------- números

_UNIDADES = {
    'pt': dict(zip('zero um dois tres quatro cinco seis sete oito nove dez onze doze treze quatorze quinze dezesseis dezessete dezoito dezenove'.split(),
                   range(20), strict=True), uma=1, duas=2, catorze=14, vinte=20, trinta=30, quarenta=40, cinquenta=50, sessenta=60, setenta=70, oitenta=80,
               noventa=90, cem=100, cento=100, duzentos=200, duzentas=200, trezentos=300, trezentas=300, quatrocentos=400, quatrocentas=400,
               quinhentos=500, quinhentas=500, seiscentos=600, seiscentas=600, setecentos=700, setecentas=700, oitocentos=800, oitocentas=800,
               novecentos=900, novecentas=900),
    'en': dict(zip('zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen'.split(),
                   range(20), strict=True), twenty=20, thirty=30, forty=40, fifty=50, sixty=60, seventy=70, eighty=80, ninety=90),
}
_VEZES = {'pt': {'mil': 1e3, 'milhao': 1e6, 'milhoes': 1e6, 'bilhao': 1e9, 'bilhoes': 1e9},
          'en': {'hundred': 100, 'thousand': 1e3, 'million': 1e6, 'billion': 1e9}}
_LIGA = {'pt': 'e', 'en': 'and'}
#: O nome curto dos milhares na tela: (de quanto, um só, mais de um).
_CURTOS = {'pt': ((1e9, 'bilhão', 'bilhões'), (1e6, 'milhão', 'milhões'), (1e3, 'mil', 'mil')), 'en': ((1e9, 'B', 'B'), (1e6, 'M', 'M'), (1e3, 'K', 'K'))}

_DINHEIRO = {'pt': {'real': 'R$', 'reais': 'R$', 'conto': 'R$', 'contos': 'R$', 'pila': 'R$', 'pilas': 'R$', 'dolar': 'US$', 'dolares': 'US$', 'euro': '€',
                    'euros': '€'},
             'en': {'dollar': '$', 'dollars': '$', 'bucks': '$', 'euro': '€', 'euros': '€', 'reais': 'R$'}}
_MEDIDA = {'pt': {'metro': 'm', 'metros': 'm', 'm': 'm', 'centimetro': 'cm', 'centimetros': 'cm', 'cm': 'cm'},
           'en': {'meter': 'm', 'meters': 'm', 'metre': 'm', 'metres': 'm', 'centimeters': 'cm', 'cm': 'cm', 'foot': 'ft', 'feet': 'ft', 'ft': 'ft',
                  'inch': 'in', 'inches': 'in'}}
#: Unidades que viram o número com o nome dela embaixo. Tempo (horas, anos) fica de fora: fala-se o tempo todo.
_OUTRAS = {'pt': {'quilo', 'quilos', 'kg', 'grama', 'gramas', 'tonelada', 'toneladas', 'quilometro', 'quilometros', 'km', 'litro', 'litros', 'graus',
                  'polegadas'},
           'en': {'kilos', 'kg', 'grams', 'tons', 'kilometers', 'km', 'miles', 'pounds', 'liters', 'gallons', 'degrees'}}
#: O que se conta aos milhares num vídeo. Fora desta lista, "mil" costuma ser exagero ("mil vezes melhor") ou um ano.
_CONTADOS = {'pt': {'inscritos', 'inscritas', 'seguidores', 'seguidoras', 'pessoas', 'visualizacoes', 'views', 'curtidas', 'likes', 'fas', 'membros',
                    'jogadores', 'downloads', 'vendas', 'copias', 'comentarios', 'clientes', 'usuarios', 'alunos', 'unidades', 'plays', 'acessos'},
             'en': {'subscribers', 'subs', 'followers', 'people', 'views', 'likes', 'fans', 'members', 'players', 'downloads', 'sales', 'copies',
                    'comments', 'customers', 'users', 'students', 'units', 'plays'}}
_POUCO = {'pt': r'(e) (?:um )?(?:pouco|pouquinho|poucos|tal|tanto|tantos|pouquinhos|alguma coisa|la vai (?:pedrada|fumaca))\b',
          'en': r'(and) (?:change|a bit|some change|a little)\b'}
_ANTES_DO_NUMERO = {'pt': (('mais', 'de'), ('menos', 'de'), ('cerca', 'de'), ('quase',), ('ate',), ('uns',), ('umas',), ('so',)),
                    'en': (('more', 'than'), ('less', 'than'), ('almost',), ('nearly',), ('about',), ('around',), ('over',), ('up', 'to'), ('only',))}
#: "De 100 por 50": o número de antes é riscado.
_TROCA = {'pt': {'por'}, 'en': {'now', 'to'}}
_ALGARISMOS = re.compile(r'^(us\$|r\$|\$|€|£)?(\d[\d.,]*)(%|[a-z]+)?$')


def _valor(texto, idioma):
    """(valor, casas) de um número escrito com algarismos: "1.500", "1,80", "2.5"."""
    texto, milhar, decimal = texto.strip('.,'), *('.,' if idioma == 'pt' else ',.')
    if re.fullmatch(rf'\d{{1,3}}(?:\{milhar}\d{{3}})+(?:\{decimal}\d+)?', texto):
        texto = texto.replace(milhar, '')
    inteiro, _, casas = re.sub('[.,]', ' ', texto, count=0).partition(' ')
    if not inteiro.isdigit() or (casas and not casas.isdigit()):
        return None
    return float(f'{inteiro}.{casas or 0}'), len(casas)


def _por_extenso(fala, n, idioma):
    """(valor, quantas palavras) de um número escrito por extenso a partir da palavra ``n``: "cento e cinquenta"."""
    unidades, vezes, liga = _UNIDADES[idioma], _VEZES[idioma], _LIGA[idioma]
    total, atual, usadas, k = 0., None, 0, n
    if idioma == 'en' and fala.simples[n] == 'a' and n + 1 < len(fala) and fala.simples[n + 1] in vezes:
        atual, k = 1., n + 1
    while k < len(fala):
        partes = [p for p in fala.simples[k].split('-') if p]
        if all(p in unidades for p in partes) and partes:
            valor = sum(unidades[p] for p in partes)
            # "vinte dois" soma; "dois três" são dois números.
            if atual is not None and (atual == 0 or valor >= (100 if atual % 1000 >= 100 else 10 if atual % 100 >= 20 else 0)):
                break
            atual = (atual or 0) + valor
        elif fala.simples[k] in vezes:
            fator = vezes[fala.simples[k]]
            if fator == 100:
                atual = (atual or 1) * 100
            else:
                total, atual = total + (1 if atual is None else atual) * fator, None
        elif fala.simples[k] == liga and usadas and k + 1 < len(fala) and (fala.simples[k + 1] in unidades or fala.simples[k + 1] in vezes):
            k += 1
            continue
        else:
            break
        k += 1
        usadas = k - n
    return (total + (atual or 0), usadas) if usadas else None


def _numero(fala, n, idioma):
    """O número que começa na palavra ``n``: {'valor', 'casas', 'moeda', 'sufixo', 'fim' (a última palavra dele)}, ou None."""
    achado, moeda, fim = _ALGARISMOS.match(fala.simples[n]), None, n
    if fala.simples[n] in ('r$', 'us$', '$', '€') and n + 1 < len(fala):
        moeda, achado, fim = fala.simples[n], _ALGARISMOS.match(fala.simples[n + 1]), n + 1
        if not achado:
            return None
    # A pontuação em volta já saiu: sobra ver o "%" e o "R$" colados.
    if achado:
        medido = _valor(achado[2], idioma)
        if not medido:
            return None
        valor, casas = medido
        moeda, sufixo = moeda or achado[1], achado[3]
        if sufixo == 'k':
            valor, sufixo = valor * 1000, None
        elif idioma == 'pt' and sufixo == 'mil':
            valor, sufixo = valor * 1000, None
        k = fim + 1
        while k < len(fala) and sufixo is None and _VEZES[idioma].get(fala.simples[k], 0) >= 1000:
            valor, casas, fim, k = valor * _VEZES[idioma][fala.simples[k]], 0, k, k + 1
    else:
        extenso = _por_extenso(fala, n, idioma)
        if not extenso:
            return None
        valor, casas, sufixo, fim = extenso[0], 0, None, n + extenso[1] - 1
    if not math.isfinite(valor) or not 0 < valor < 1e12:
        return None
    return {'valor': valor, 'casas': min(casas, 2), 'moeda': {'r$': 'R$', 'us$': 'US$'}.get(moeda, moeda), 'sufixo': sufixo, 'fim': fim}


def _com_a_unidade(fala, numero, idioma):
    """Junta ao número a unidade dita em seguida: (tipo, antes, depois, rótulo); None sem unidade que valha uma cena."""
    fim = numero['fim']
    seguinte = fala.simples[fim + 1] if fim + 1 < len(fala) else ''
    depois = fala.simples[fim + 2] if fim + 2 < len(fala) else ''
    if seguinte == 'de' and depois in _DINHEIRO[idioma]:   # "2 milhões de reais"
        seguinte, fim = depois, fim + 1

    def partes(vezes):
        """"um metro e oitenta", "5 reais e 50": o que vem depois da unidade, em centésimos."""
        k = numero['fim'] + 1
        if k + 2 < len(fala) and fala.simples[k + 1] == _LIGA[idioma]:
            if fala.simples[k + 2] in ('meio', 'meia'):
                numero.update(valor=numero['valor'] + .5, casas=1, fim=k + 2)
                return
            resto = _numero(fala, k + 2, idioma)
            if resto and not resto['casas'] and resto['valor'] < 100 and resto['moeda'] is None and numero['casas'] == 0:
                centesimos = resto['valor'] * (10 if vezes == 'm' and resto['valor'] < 10 and resto['fim'] == k + 2 and idioma == 'pt' else 1)
                numero.update(valor=numero['valor'] + centesimos / 100, casas=2, fim=resto['fim'])
                if resto['fim'] + 1 < len(fala) and fala.simples[resto['fim'] + 1] in ('centimetros', 'centavos'):
                    numero['fim'] += 1
    if numero['sufixo'] in _MEDIDA[idioma] or seguinte in _MEDIDA[idioma]:
        unidade = _MEDIDA[idioma].get(numero['sufixo']) or _MEDIDA[idioma][seguinte]
        if numero['sufixo'] is None:
            if unidade == 'm':
                antes = numero['fim']
                partes('m')
                if numero['fim'] != antes:
                    return 'medida', '', ' m', None
            numero['fim'] = fim + 1
        return 'medida', '', {'in': '″', 'ft': ' ft'}.get(unidade, f' {unidade}'), None
    if numero['moeda'] or seguinte in _DINHEIRO[idioma]:
        moeda = numero['moeda'] or _DINHEIRO[idioma][seguinte]
        if seguinte in _DINHEIRO[idioma]:
            antes = numero['fim']
            partes('reais')
            if numero['fim'] == antes:
                numero['fim'] = fim + 1
        return 'valor', f'{moeda} ' if moeda in ('R$', 'US$') else moeda, '', None
    if numero['sufixo'] == '%' or seguinte in ('%', 'percent') or (seguinte, depois) == ('por', 'cento'):
        numero['fim'] += {'%': 0}.get(numero['sufixo'], 2 if seguinte == 'por' else 1)
        return 'valor', '', '%', None
    if numero['sufixo'] in _OUTRAS[idioma]:
        return 'valor', '', f" {numero['sufixo']}", None
    if seguinte in _OUTRAS[idioma] or (seguinte in _CONTADOS[idioma] and numero['valor'] >= 1000):
        numero['fim'] += 1
        return 'valor', '', '', fala.crua(numero['fim']).strip(' .,!?;:').lower()
    return None


def _numeros(fala, idioma):
    n, anterior = 0, None
    while n < len(fala):
        numero = _numero(fala, n, idioma)
        unidade = _com_a_unidade(fala, numero, idioma) if numero else None
        if not unidade:
            n = numero['fim'] + 1 if numero else n + 1
            continue
        tipo, antes, depois, rotulo = unidade
        mais = next((k for k in fala.achar(_POUCO[idioma], 1) if k == numero['fim'] + 1), None)
        fim_do_mais = None
        if mais is not None:
            achado = re.compile(_POUCO[idioma]).match(fala.texto, next(c for c, k in fala.onde.items() if k == mais))
            fim_do_mais = mais + len(achado[0].split()) - 1
        recuo = next((len(r) for r in _ANTES_DO_NUMERO[idioma] if tuple(fala.simples[max(0, n - len(r)):n]) == r), 0)
        passo = {'valor': round(numero['valor'], 2), 'casas': numero['casas'], 'antes': antes, 'depois': depois, 'rotulo': rotulo,
                 'de': fala.de(n), 'em': fala.ate(numero['fim']),
                 'quase': ' '.join(fala.crua(k).lower() for k in range(n - recuo, n)) if recuo else None,
                 'quase_em': fala.de(n - recuo) if recuo else None,
                 'troca': n > 0 and fala.simples[n - 1] in _TROCA[idioma],
                 'mais': ' '.join(fala.crua(k).strip(' .,!?;:') for k in range(mais, fim_do_mais + 1)) if mais is not None else None,
                 'mais_em': fala.de(mais) if mais is not None else None}
        ultimo = fim_do_mais if mais is not None else numero['fim']
        if (tipo == 'valor' and anterior and anterior['tipo'] == 'valor' and passo['de'] - anterior['passos'][-1]['em'] <= PASSO_SEGUINTE
                and (antes, depois, rotulo) == tuple(anterior['passos'][-1][c] for c in ('antes', 'depois', 'rotulo')) and len(anterior['passos']) < 3):
            anterior['passos'].append(passo)
            _esticar(anterior, fala, ultimo)
        else:
            if anterior:
                yield anterior
            anterior = _cena(fala, tipo, n - recuo, ultimo, passos=[passo])
        n = ultimo + 1
    if anterior:
        yield anterior


def _com_casas(quanto, casas, idioma):
    texto = f'{quanto:,.{casas}f}'
    return texto.translate(str.maketrans(',.', '.,')) if idioma == 'pt' else texto


def escrever(passo, valor=None, idioma='pt'):
    """O número como aparece na tela: "R$ 1.500", "1,80 m", "2 mil". ``valor``: outro, no meio da contagem; arredondado para baixo, ele
    nunca mostra o número final antes da hora."""
    final, contando = passo['valor'], valor is not None
    valor = valor if contando else final

    def numero(quanto, casas):
        return _com_casas(math.floor(quanto * 10 ** casas) / 10 ** casas if contando else quanto, casas, idioma)
    for tamanho, um, varios in _CURTOS[idioma]:
        # "2 mil", "1,5 milhão"; um número quebrado (1.550) sai inteiro.
        if final >= tamanho and round(final / tamanho * 10, 6) % 1 == 0 and not (tamanho == 1e3 and passo['antes'] and final < 1e4):
            parte = valor / tamanho
            casas = 0 if round(final / tamanho, 6) % 1 == 0 and not (contando and final / tamanho < 20) else 1
            nome = um if final / tamanho < 2 else varios
            return f"{passo['antes']}{numero(parte, casas)}{' ' if idioma == 'pt' else ''}{nome}{passo['depois']}"
    # Uma medida em metros sobe de centímetro em centímetro.
    casas = 2 if contando and passo['depois'] == ' m' and final < 100 else passo['casas']
    return f"{passo['antes']}{numero(valor, casas)}{passo['depois']}"


# ----------------------------------------------------------------------------------------------- o que a pessoa corrige

def _escrito(campo, texto, maximo=LETRAS_DO_LINK):
    return {'id': campo, 'tipo': 'texto', 'antes': '', 'texto': texto, 'depois': '', 'maximo': maximo}


def campos(cena):
    """O que está escrito na cena e a pessoa pode corrigir: [{'id', 'tipo': 'numero' ou 'texto', 'antes', 'texto', 'depois', 'maximo' (de letras)}]."""
    if cena['tipo'] == 'links':
        return [_escrito(f'link{n}', item['texto']) for n, item in enumerate(cena['itens'])]
    if cena['tipo'] == 'redes':
        return [_escrito(*campo) for campo in redes.campos(cena)]
    saida = [_escrito(*campo) for campo in cenas_frases.campos(cena)]
    for n, passo in enumerate(cena.get('passos', ())):
        saida.append({'id': f'numero{n}', 'tipo': 'numero', 'antes': passo['antes'].strip(), 'depois': passo['depois'].strip(),
                      'texto': _com_casas(passo['valor'], passo['casas'], cena['idioma']), 'maximo': LETRAS_DO_LINK})
        if passo['rotulo']:
            saida.append(_escrito(f'nome{n}', passo['rotulo']))
    return saida


def corrigir(cena, textos):
    """A ``cena`` com os ``textos`` ({id do campo: o que a pessoa escreveu}). ValueError num número que não se entende ou num nome vazio."""
    cena = copy.deepcopy(cena)
    for campo in campos(cena):
        texto = ' '.join(str(textos.get(campo['id'], campo['texto'])).split())
        if texto == campo['texto']:
            continue
        if not texto and campo['tipo'] == 'texto' and not cenas_frases.PODE_FALTAR.fullmatch(campo['id']):
            raise ValueError(tr('livre.nome_vazio'))
        if campo['tipo'] == 'texto' and cena['tipo'] in cenas_frases.COM_CAMPOS:
            cenas_frases.corrigir(cena, campo['id'], texto)
            continue
        if cena['tipo'] == 'redes':
            redes.corrigir(cena, campo['id'], texto)
            continue
        n = int(re.sub(r'\D', '', campo['id']))
        if campo['tipo'] == 'numero':
            medido = _valor(texto, cena['idioma']) if re.fullmatch(r'[\d.,]+', texto) else None
            if not medido or not 0 < medido[0] < 1e12:
                raise ValueError(tr('livre.numero_invalido'))
            cena['passos'][n].update(valor=round(medido[0], 2), casas=min(medido[1], 2))
        elif cena['tipo'] == 'links':
            cena['itens'][n]['texto'] = texto[:LETRAS_DO_LINK]
        else:
            cena['passos'][n]['rotulo'] = texto[:LETRAS_DO_LINK]
    return cena


# --------------------------------------------------------------------------------------------------------- a escolha

def _cena(fala, tipo, primeira, ultima, **resto):
    cena = {'tipo': tipo, 'primeira': primeira, 'inicio': fala.de(primeira) - ANTES[tipo], **resto}
    return _esticar(cena, fala, ultima)


def _esticar(cena, fala, ultima):
    cena.update(ultima=ultima, falou=fala.ate(ultima), fim=fala.ate(ultima) + DEPOIS[cena['tipo']])
    return cena


def informa(cena):
    """O instante em que a cena mostra a primeira coisa: antes dele, só há movimento."""
    if cena['tipo'] == 'like':
        return min(cena[c] for c in ('gostei', 'comentar', 'compartilhar', 'inscrever', 'sino') if cena.get(c) is not None)
    if cena['tipo'] == 'redes':
        return cena['em']
    if cena['tipo'] in cenas_frases.ANTES:
        return cenas_frases.informa(cena)
    return min(i['em'] for i in cena['itens']) if cena['tipo'] == 'links' else cena['passos'][0]['de']


def _emenda(antes, depois):
    """A ``depois`` continua a ``antes``, sem nada no meio: o item seguinte da lista, ou a verdade logo depois do mito."""
    if antes['tipo'] != depois['tipo']:
        return False
    if antes['tipo'] == 'lista':
        return depois['itens'][:len(antes['itens'])] == antes['itens'] and len(depois['itens']) > len(antes['itens'])
    return antes['tipo'] == 'veredito' and antes['certo'] != depois['certo']


def _cabem(antes, depois):
    """A cena ``depois`` ainda pode começar com a ``antes`` já dita?"""
    if _emenda(antes, depois):
        return informa(antes) + FICA + CHEGA <= informa(depois) and antes['falou'] <= informa(depois) + .01
    return antes['falou'] + FICA <= _mais_tarde(antes, depois)


def _mais_tarde(antes, depois):
    """Até quando a cena ``depois`` pode começar: um pouco antes de contar alguma coisa. Atrás das redes, a lista espera mais, porque o que já foi
    dito aparece junto com ela."""
    ate = informa(depois) - CHEGA
    if antes['tipo'] == 'redes' and depois['tipo'] == 'lista' and depois['em'] >= antes['falou']:
        ate = max(ate, min(depois['em'] + ESPERA_DA_LISTA, depois['falou'] - CHEGA))
    return ate


def _da_a_vez(antes, depois):
    """Quando a cena ``antes`` sai para a ``depois`` começar: as redes ficam até dar tempo de ler, se a outra puder esperar."""
    logo = antes['falou'] + FICA
    return max(logo, min(antes['falou'] + redes.tempo_de_ler(antes), _mais_tarde(antes, depois))) if antes['tipo'] == 'redes' else logo


def _cansa(cena, ficam):
    """Já há uma parecida perto demais desta?"""
    tipo = cena['tipo']
    for outra in ficam:
        antes, depois = sorted((outra, cena), key=informa)
        passou = informa(depois) - antes['falou']
        if tipo in DE_NUMERO and outra['tipo'] in DE_NUMERO and depois['inicio'] < antes['fim'] + DESCANSO:
            return True
        # O "mito" e a "verdade" que vem logo depois são a mesma ideia; uma mudança com outro número conta outra coisa.
        # E uma rede que ainda não apareceu não é repetição.
        if tipo == outra['tipo'] and not (tipo == 'variacao' and depois['passos'] or tipo == 'redes' and redes.mostra_outra(depois, antes)) and passou < DO_MESMO_TIPO.get(tipo, 0.) and cena.get('certo') == outra.get('certo'):
            return True
        if 'assunto' in (tipo, outra['tipo']) and passou < DEPOIS[antes['tipo']] + RESPIRO:
            return True
    return False


def _frase(fala, primeira, ultima, desde=0):
    """O que a pessoa disse ali, para a lista de cenas: da pausa ou da vírgula anterior até a última palavra da cena."""
    de = primeira
    while de > desde and primeira - de < 5 and not fala.fim_da_frase(de - 1) and fala.de(de) - fala.ate(de - 1) < .6:
        de -= 1
    return ' '.join(fala.crua(k) for k in range(de, ultima + 1)).strip(' ,;:')


def _seguir(fala, idioma, da_pessoa):
    """(as cenas das redes, as do like). Um "me segue" colado no like ou na inscrição, sem tempo para as duas cenas, fica com a do like."""
    das_redes = list(redes.pedidos(fala, idioma, da_pessoa, _cena))
    while True:
        likes = list(_likes(fala, idioma, {n for cena in das_redes for n in cena['pedidos']}))
        ficam = [cena for cena in das_redes if all(_cabem(like, cena) or _cabem(cena, like) for like in likes)]
        if len(ficam) == len(das_redes):
            for cena in ficam:
                del cena['pedidos']
            return ficam, likes
        das_redes = ficam


def achar(palavras, idioma, duracao, da_pessoa=None):
    """As cenas do vídeo, em ordem e sem se cruzarem: [{'tipo', 'inicio', 'fim', 'frase', ...}], nos segundos dele.

    ``palavras``: [{'word', 'start', 'end'}]. ``idioma``: o da fala; fora de português e inglês, não há cenas. ``da_pessoa``: as redes dela
    (redes.da_pessoa); sem elas, "me segue" é um pedido como o do like."""
    idioma = str(idioma or '').lower()[:2]
    if idioma not in _LIKE:
        return []
    fala = _Fala(palavras)
    das_redes, likes = _seguir(fala, idioma, da_pessoa)
    achadas = [*likes, *das_redes, *_links(fala, idioma), *_numeros(fala, idioma),
               *cenas_frases.achar(fala, idioma, _cena, _numero, _ANTES_DO_NUMERO[idioma])]
    ficam = []
    for cena in sorted(achadas, key=lambda c: (ORDEM.index(c['tipo']), c['inicio'])):
        if all(_cabem(f, cena) or _cabem(cena, f) for f in ficam) and not _cansa(cena, ficam) and cena['falou'] - .05 <= duracao:
            ficam.append(cena)
    ficam.sort(key=informa)
    for antes, depois in pairwise(ficam):
        if _emenda(antes, depois) and informa(depois) - antes['falou'] <= LISTA_ESPERA:
            depois['inicio'] = max(depois['inicio'], min(antes['falou'] + FICA, informa(depois) - .1))
            if antes['tipo'] == 'lista':
                antes['fim'] = depois['inicio']
        else:
            depois['inicio'] = max(depois['inicio'], _da_a_vez(antes, depois))
    for n, cena in enumerate(ficam):
        limite = min(duracao, ficam[n + 1]['inicio']) if n + 1 < len(ficam) else duracao
        cena.update(inicio=round(max(0., cena['inicio']), 3), idioma=idioma, frase=_frase(fala, cena.pop('primeira'), cena.pop('ultima'), cena.pop('desde', 0)),
                    fim=round(min(cena['fim'], limite), 3))
    return ficam


# ------------------------------------------------------------------------------------------- a legenda durante a cena

#: Uma frase que começa até isto antes da cena (s) entra nela: já vai para o lugar da cena.
_ANTES_DA_CENA = .5


def janelas(cenas, partes, com_lugar=True):
    """[(início, fim, meio da legenda de 0 a 1, ou None)] das cenas que aparecem no corte, no tempo dele.

    ``partes``: os pedaços do corte (efeitos.pedacos). ``com_lugar`` falso: a pessoa escolheu a altura da legenda deste corte, e ela vale
    também nas cenas."""
    trechos = []
    for cena in cenas or ():
        a, b = mapear(cena['inicio'], partes, 'inicio'), mapear(cena['fim'], partes, 'fim')
        if a is not None and b is not None and b - a > .1:
            trechos.append((a, b, cena.get('legenda') if com_lugar else None))
    return trechos


def lugar_da_legenda(lugar, trechos):
    """O ``lugar`` da legenda (composition.posicao_da_legenda) com as cenas: numa que tem lugar próprio para ela, vale o dela."""
    trechos = [(a - _ANTES_DA_CENA, b, meio) for a, b, meio in trechos if meio is not None]
    if not trechos:
        return lugar

    def no_instante(t):
        meio = next((meio for a, b, meio in trechos if a <= t < b - .1), None)
        return meio if meio is not None else lugar(t) if callable(lugar) else lugar
    return no_instante
