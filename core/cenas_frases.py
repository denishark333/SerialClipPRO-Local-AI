"""As cenas do Modo Livre que nascem do assunto da fala, e não de um pedido: apresentação, tempo e data, lista, certo e errado,
comparação, subiu ou caiu e os objetos do assunto.

Valem as regras de core/cenas_fala.py: palavra por palavra, sem IA, e na dúvida não há cena. Estas palavras aparecem em qualquer
conversa, então cada regra pede a frase inteira ("isso é mito", "antes e depois"), e o mesmo tipo de cena só volta depois de um
descanso.
"""
from collections import namedtuple
import re

from core.nomes import de_outro, fala_de_outro

#: Quanto antes da primeira palavra a cena começa a se mexer, e quanto ela fica depois da última (s).
ANTES = {'apresentacao': .35, 'tempo': .5, 'lista': .35, 'veredito': .3, 'comparacao': .3, 'variacao': .5, 'assunto': .3}
DEPOIS = {'apresentacao': 1.7, 'tempo': 1.35, 'lista': 1.25, 'veredito': 1.3, 'comparacao': 1.6, 'variacao': 1.6, 'assunto': 1.5}
#: O mínimo entre uma cena e outra do mesmo tipo (s).
DESCANSO = {'apresentacao': 20., 'tempo': 5., 'lista': 0., 'veredito': 5., 'comparacao': 12., 'variacao': 7., 'assunto': 12.}
LETRAS_DO_NOME, LETRAS_DO_ITEM, LETRAS_DO_CARIMBO = 24, 44, 20

_Pedaco = namedtuple('_Pedaco', 'texto primeira ultima')


def _limpa(palavra):
    return palavra.strip(' .,!?;:…"“”()')


def _e_de_ser(fala, primeira, ultima):
    """Sem o acento, "é" e "e" ficam iguais: "a verdade é" vale, "a verdade e a mentira" não."""
    return all(fala.simples[k] != 'e' or _limpa(fala.crua(k)).lower() == 'é' for k in range(primeira, ultima + 1))


def _comeca_frase(fala, n):
    """A palavra ``n`` vem depois de uma pontuação ou de uma pausa?"""
    return n == 0 or fala.fim_da_frase(n - 1) or fala.de(n) - fala.ate(n - 1) >= .3


# ------------------------------------------------------------------------------------------------------- a apresentação

#: (a regra, com a primeira palavra do nome no grupo 1; se o nome precisa vir com maiúscula; até que segundo do vídeo ela vale).
_QUEM = {'pt': ((r'\b(?:me chamo|meu nome e) (?:o |a )?(\S+)', False, None),
                (r'(?<!\bnao )(?<!\bse eu )\b(?:(?:eu )?sou|quem (?:fala|ta falando|esta falando) e|aqui (?:e|fala)|fala com voces?|aqui com voces?) [oa] (\S+)', True, None),
                (r'\b(?:(?:podem?|pode ir) me chamar|me chamam?|(?:mais )?conhecid[oa]) (?:de|como|por) (?:o |a )?(\S+)', True, None),
                (r'\b(?:e [oa]|fala|salve|ola|oi|opa|galera|pessoal|gente|turma|povo|rapaziada) (?=(\S+) (?:\S+ ){0,3}?(?:aqui|na area|falando)\b)', True, None),
                (r'\b(?:eu sou|aqui e) (\S+)', True, 15.)),
         'en': ((r'\b(?:my name is|my name[’\']s) (\S+)', False, None),
                (r'\b(?:(?:you can|just|they|people|everyone) calls? me|(?:also )?known as) (\S+)', True, None),
                (r'\b(?:it[’\']s|this is|hey|hi|hello|guys|everyone|folks) (?=(\S+) (?:\S+ ){0,3}?(?:here|speaking)\b)', True, None), (r'\b(?:i am|i[’\']m) (\S+)', True, 15.))}
#: Nas regras que terminam no "aqui", ele precisa vir colado no nome: "Fala, galera, Serial Healer aqui!".
_ANUNCIO = re.compile(r'(?:aqui|na area|falando|here|speaking)\b')
_CANAL = {'pt': r'\bcanal (?:(?:aqui )?(?:d[oa]|n[oa]) )?(\S+)', 'en': r'\bchannel (?:called )?(\S+)'}
#: Só o canal, sem o nome de ninguém: precisa ser uma apresentação ("bem-vindos ao canal ...").
_SO_O_CANAL = {'pt': r'\b(?:bem[- ]?vind\w+|aqui|voces? esta\w*|eu sou) (?:\w+ ){0,3}canal (?:(?:aqui )?(?:d[oa]|n[oa]) )?(\S+)',
               'en': r'\b(?:welcome|here) (?:\w+ ){0,4}channel (?:called )?(\S+)'}
#: "O canal do YouTube" não é o nome de um canal, e "I'm Brazilian" não é o de uma pessoa.
_NAO_E_NOME = set('youtube twitch kick tiktok instagram telegram whatsapp discord facebook deus jesus god brasil brazil flamengo corinthians palmeiras vasco brazilian '
                  'american english british irish canadian mexican indian italian spanish french german japanese chinese korean russian portuguese australian african '
                  'asian european christian catholic muslim jewish'.split())
_LIGA_NOMES = {'da', 'de', 'do', 'das', 'dos', 'e', 'of', 'the'}


def _nome(fala, n, precisa_de_maiuscula, limite=LETRAS_DO_NOME):
    """O nome próprio que começa na palavra ``n``: as palavras com maiúscula em seguida ("Ana da Silva"), até a pontuação."""
    if n >= len(fala) or fala.simples[n] in _NAO_E_NOME:
        return None
    certo = fala.palavras[n].get('nome_certo')
    if certo:   # do gabarito da Marca do Canal (core/nomes.py): vale como a pessoa escreveu
        return _Pedaco(certo[:limite], n, n + len(certo.split()) - 1)
    maiuscula = lambda k: _limpa(fala.crua(k))[:1].isupper()  # noqa: E731
    if not maiuscula(n) and (precisa_de_maiuscula or not _limpa(fala.crua(n)).isalpha() or len(fala.simples[n]) < 3):
        return None
    fim = n
    while not fala.fim_da_frase(fim) and fim + 1 < len(fala):
        k = fim + 1
        if maiuscula(k) and fala.simples[k] not in _NAO_E_NOME:
            fim = k
        elif fala.simples[k] in _LIGA_NOMES and fala.simples[k] != 'e' and k + 1 < len(fala) and maiuscula(k + 1) and not fala.fim_da_frase(k):
            fim = k + 1
        else:
            break
        if fim - n >= 4:
            break
    while fim > n and len(' '.join(_limpa(fala.crua(k)) for k in range(n, fim + 1))) > limite:
        fim -= 1
    texto = ' '.join(_limpa(fala.crua(k)) for k in range(n, fim + 1))
    return _Pedaco(texto[:1].upper() + texto[1:limite], n, fim) if len(texto) > 1 else None


def apresentacoes(fala, idioma, cena):
    ditos, canais = set(), []
    for n in fala.achar(_CANAL[idioma], 1):
        canal = _nome(fala, n, True, LETRAS_DO_NOME + 6)
        if canal:
            canais.append(canal)
    usados = set()
    for regra, maiuscula, ate in _QUEM[idioma]:
        for achado in re.finditer(regra, fala.texto):
            primeira, n = fala.onde.get(achado.start()), fala.onde.get(achado.start(1))
            if primeira is None or n is None or primeira in usados or ate is not None and fala.de(primeira) > ate:
                continue
            if not _e_de_ser(fala, primeira, n - 1):
                continue
            nome = _nome(fala, n, maiuscula)
            if not nome or nome.texto.lower() in ditos or '(?=(' in regra and not _ANUNCIO.match(' '.join(fala.simples[nome.ultima + 1:nome.ultima + 3])):
                continue
            ditos.add(nome.texto.lower())
            usados.update(range(primeira, nome.ultima + 1))
            # "Eu sou o Denis e estou com o João, do canal ...": o canal é do João.
            canal = next((c for c in canais if c.primeira > nome.ultima and fala.de(c.primeira) - fala.ate(nome.ultima) <= 4.
                          and not fala_de_outro(fala, nome.ultima + 1, c.primeira, c.ultima + 1, idioma)), None)
            usados.update([canal.primeira] if canal else [])
            if canal and canal.texto.lower() == nome.texto.lower():   # quem usa o nome do canal como nome: uma vez basta
                canal = None
            yield cena(fala, 'apresentacao', primeira, canal.ultima if canal else nome.ultima, em=fala.de(primeira), nome=nome.texto, nome_em=fala.de(n),
                       canal=canal.texto if canal else None, canal_em=fala.de(canal.primeira) if canal else None)
    for achado in re.finditer(_SO_O_CANAL[idioma], fala.texto):
        primeira, n = fala.onde.get(achado.start()), fala.onde.get(achado.start(1))
        canal = next((c for c in canais if c.primeira == n), None)
        if primeira is not None and canal and n not in usados and canal.texto.lower() not in ditos and not de_outro(fala, n, canal.ultima + 1, idioma):
            ditos.add(canal.texto.lower())
            yield cena(fala, 'apresentacao', primeira, canal.ultima, em=fala.de(primeira), nome=canal.texto, nome_em=fala.de(n), canal=None, canal_em=None)


# ------------------------------------------------------------------------------------------------------- tempo e data

_TEMPO = {'pt': {'segundo': 's', 'segundos': 's', 'minuto': 'min', 'minutos': 'min', 'hora': 'h', 'horas': 'h', 'dia': 'dia', 'dias': 'dia',
                 'semana': 'semana', 'semanas': 'semana', 'mes': 'mes', 'meses': 'mes', 'ano': 'ano', 'anos': 'ano'},
          'en': {'seconds': 's', 'minute': 'min', 'minutes': 'min', 'hour': 'h', 'hours': 'h', 'days': 'dia', 'weeks': 'semana', 'months': 'mes', 'years': 'ano'}}
#: Fala-se de tempo o tempo todo: só vale quando a frase é sobre a duração. A idade ("tenho 31 anos") e a hora ("às 8 horas") ficam de fora.
_DURACAO = {'pt': re.compile(r'\b(?:em|ha|por|durante|faz|daqui a|dentro de|depois de|antes de|so|apenas|quase|mais de|menos de|cerca de|uns|umas|'
                             r'a cada|leva|levam|levar|levou|levei|levamos|demora|demoram|demorar|demorou|demorei|dura|duram|durar|durou|foram|sao|gasta|gastou|gastei|'
                             r'passei|passou|passaram|esperei|espera|espere|aguarde|joguei|assisti|treinei|trabalhei|estudei|dormi|fiquei|ficou|falta|faltam|resta|'
                             r'restam|mais|umas boas|uns bons|'
                             r'(?:nos |nas )?(?:ultim|proxim)[oa]s) $'),
            'en': re.compile(r'\b(?:in|for|about|almost|only|just|over|under|every|after|within|another|takes?|took|lasts?|lasted|spent|spend|wait|waited|played|worked|stayed|'
                             r'(?:more|less) than|(?:the )?(?:last|past|next)) $')}
_IDADE = {'pt': r'^ (?:de idade|de vida)\b', 'en': r'^ old\b'}
#: "Uma hora dessas", "uma hora ou outra": não é uma duração.
_NAO_E_UMA = {'pt': r'^ (?:dessas?|ou outra|boa)\b', 'en': r'^ (?:of truth|or (?:two|another))\b'}
#: Meia hora dita por inteiro: (a regra, quantos minutos, a palavra).
_MEIA = {'pt': (r'\bmeia (?:hora|horinha)\b', 30, 'minutos'), 'en': (r'\bhalf an hour\b', 30, 'minutes')}
_MESES = {'pt': 'janeiro fevereiro marco abril maio junho julho agosto setembro outubro novembro dezembro'.split(),
          'en': 'january february march april may june july august september october november december'.split()}


def _passo(fala, n, fim, valor, rotulo, rotulo_em, quase=None):
    """O número no formato de core/cenas_fala (``passos``), com o rótulo revelado só quando ele é dito."""
    return {'valor': float(valor), 'casas': 0, 'antes': '', 'depois': '', 'rotulo': rotulo, 'rotulo_em': rotulo_em, 'de': fala.de(n), 'em': fala.ate(fim),
            'quase': quase and ' '.join(fala.crua(k).lower() for k in range(quase, n)), 'quase_em': fala.de(quase) if quase else None,
            'troca': False, 'mais': None, 'mais_em': None}


def tempos(fala, idioma, cena, ler_numero, antes_do_numero):
    n = 0
    while n < len(fala):
        primeiro = idioma == 'pt' and fala.simples[n] in ('primeiro', '1o')
        # Sozinho, "uma" é um artigo: ele só conta em "uma hora" e "um minuto".
        um = fala.simples[n] in ('um', 'uma', 'one', 'an') and _TEMPO[idioma].get(''.join(fala.simples[n + 1:n + 2])) in ('min', 'h')
        numero = {'valor': 1., 'casas': 0, 'moeda': None, 'sufixo': None, 'fim': n} if primeiro or um else ler_numero(fala, n, idioma)
        if not numero or numero['casas'] or numero['moeda'] or numero['sufixo'] not in (None, 'th', 'st', 'nd', 'rd'):
            n = numero['fim'] + 1 if numero else n + 1
            continue
        fim, valor = numero['fim'], numero['valor']
        seguinte = fala.simples[fim + 1] if fim + 1 < len(fala) else ''
        depois = fala.simples[fim + 2] if fim + 2 < len(fala) else ''
        antes = ''.join(f'{p} ' for p in fala.simples[max(0, n - 3):n])
        meses, passo, primeira, ultima, unidade = _MESES[idioma], None, n, fim, 'data'
        nome = lambda k: _limpa(fala.crua(k)).lower() if idioma == 'pt' else _limpa(fala.crua(k))  # noqa: E731
        if 1 <= valor <= 31 and seguinte in ('de', 'of') and depois in meses:
            passo, ultima = _passo(fala, n, fim, valor, nome(fim + 2), fala.de(fim + 2)), fim + 2
        elif idioma == 'en' and 1 <= valor <= 31 and n and fala.simples[n - 1] in meses and not (fala.simples[n - 1] == 'may' and fala.crua(n - 1)[:1] == 'm'):
            primeira, passo = n - 1, _passo(fala, n, fim, valor, nome(n - 1), fala.de(n - 1))
        elif idioma == 'pt' and 1 <= valor <= 31 and not primeiro and antes.endswith('dia ') and seguinte not in _TEMPO['pt']:
            primeira, passo = n - 1, _passo(fala, n, fim, valor, 'dia', fala.de(n - 1))
        elif (2 <= valor < 1000 or valor == 1 and _TEMPO[idioma].get(seguinte) in ('min', 'h')) and seguinte in _TEMPO[idioma] and _DURACAO[idioma].search(antes):
            onde = next(c for c, k in fala.onde.items() if k == fim + 1) + len(seguinte)
            if not re.match(_IDADE[idioma], fala.texto[onde:]) and not (valor == 1 and re.match(_NAO_E_UMA[idioma], fala.texto[onde:])):
                recuo = next((len(r) for r in antes_do_numero if tuple(fala.simples[max(0, n - len(r)):n]) == r), 0)
                primeira, ultima, unidade = n - recuo, fim + 1, _TEMPO[idioma][seguinte]
                passo = _passo(fala, n, fim, valor, nome(fim + 1), fala.de(fim + 1), n - recuo if recuo else None)
        if passo:
            yield cena(fala, 'tempo', primeira, ultima, passos=[passo], unidade=unidade)
        n = ultima + 1
    regra, minutos, nome = _MEIA[idioma]
    for achado in re.finditer(regra, fala.texto):
        n = fala.onde.get(achado.start())
        if n is not None and _DURACAO[idioma].search(''.join(f'{p} ' for p in fala.simples[max(0, n - 3):n])):
            fim = n + len(achado[0].split()) - 1
            yield cena(fala, 'tempo', n, fim, passos=[_passo(fala, n, fim, minutos, nome, fala.de(fim))], unidade='min')


# --------------------------------------------------------------------------------------------------------------- a lista

_ORDINAIS = {'pt': (('primeiro', 'primeira'), ('segundo', 'segunda'), ('terceiro', 'terceira'), ('quarto', 'quarta'), ('quinto', 'quinta')),
             'en': (('first', 'firstly'), ('second', 'secondly'), ('third', 'thirdly'), ('fourth',), ('fifth',))}
_NUMERADOS = {'pt': (r'\b(?:numero|dica|passo|regra|motivo|etapa|erro|ponto|item|razao|segredo|truque|macete|opcao|exercicio|sinal|licao) (?:numero )?({})\b', (('um', '1'), ('dois', '2'), ('tres', '3'), ('quatro', '4'), ('cinco', '5'))),
              'en': (r'\b(?:number|tip|step|rule|reason|mistake|point|item|secret|trick|hack|option|sign|lesson|key) (?:number )?({})\b', (('one', '1'), ('two', '2'), ('three', '3'), ('four', '4'), ('five', '5')))}
#: O último item, seja qual for o número dele. "Ele chegou por último" não começa uma frase, e fica de fora.
_ULTIMO = {'pt': r'\b(?:por (?:ultimo|fim)(?: mas nao menos importante)?|(?:a|o) ultim[oa] (?:dica|coisa|passo|ponto|motivo|regra|etapa|item))\b',
           'en': r'\b(?:last but not least|finally|lastly|(?:and )?the last (?:one|tip|thing|step|rule|reason|point|item))\b'}
#: Os itens contados só com um número ou com "uma... outra...": cada um precisa vir separado por uma pontuação ("Um: luz. Dois: som.").
_CONTADOS = {'pt': (('um', 'uma', '1'), ('dois', 'duas', 'outro', 'outra', '2'), ('tres', '3'), ('quatro', '4'), ('cinco', '5')),
             'en': (('one', '1'), ('two', 'another', '2'), ('three', '3'), ('four', '4'), ('five', '5'))}
#: O item que vem depois do que estiver na tela ("outra, ..."), e o que fecha a lista.
_O_PROXIMO, _FIM_DA_LISTA = -2, -1
#: Entre um item e o próximo (s).
_ALCANCE_DA_LISTA = 75.
#: O que vem entre o "primeiro" e o item: "a primeira coisa é ...", "em segundo lugar, você tem que ...".
_ANTES_DO_ITEM = {'pt': {'lugar', 'coisa', 'dica', 'passo', 'ponto', 'motivo', 'regra', 'erro', 'etapa', 'de', 'tudo', 'e', 'que', 'voce', 'voces', 'a', 'o', 'tem', 'precisa',
                         'vai', 'eh', 'seria', 'gente', 'entao', 'ai', 'numero', 'foi', 'sao', 'os', 'as',
                         'item', 'razao', 'segredo', 'truque', 'macete', 'opcao', 'exercicio', 'licao'},
                  'en': {'of', 'all', 'thing', 'tip', 'step', 'rule', 'reason', 'is', 'you', 'the', 'a', 'to', 'need', 'have', 'should', 'then', 'so', 'number', 'was', 'are',
                         'one', 'point', 'item', 'secret', 'trick', 'hack', 'option', 'lesson'}}
#: "O primeiro passo que eu vou dar é ...": o que se conta, o que começa uma explicação dele, e o verbo depois do qual vem o item.
_CONTAVEIS = {'pt': {'coisa', 'dica', 'passo', 'ponto', 'motivo', 'regra', 'erro', 'etapa', 'item', 'razao', 'segredo', 'truque', 'macete', 'opcao', 'exercicio', 'licao', 'sinal'},
              'en': {'thing', 'tip', 'step', 'rule', 'reason', 'mistake', 'point', 'item', 'secret', 'trick', 'hack', 'option', 'lesson', 'sign'}}
_EXPLICA = {'pt': {'que'}, 'en': {'that', 'you', 'i', 'we', 'they', 'people', 'everyone', 'to'}}
_SER = {'pt': {'e', 'eh', 'foi', 'era', 'seria', 'sao', 'sera'}, 'en': {'is', 'was', 'are'}}
#: "O segundo, que é o mais importante, ...": ainda não é o item.
_APOSTO = {'pt': re.compile(r'(?:o|a) (?:mais|melhor|pior|principal|meu|minha)\b'), 'en': re.compile(r'(?:the|my) (?:most|best|worst|main|biggest|favorite)\b')}
#: O que se diz enquanto pensa, antes do item. O primeiro grupo vale sempre; o segundo, só com uma vírgula ou uma pausa depois ("bom, ...").
_ENROLA = {
    'pt': (re.compile(r'(?:pelo que (?:parece|eu vi|eu sei)(?: aqui)?|pelo visto|(?:eu )?acho que|(?:eu )?diria que|(?:vamos|podemos|posso|da pra) dizer(?: assim)?(?: que)?|'
                      r'digamos(?: assim)?(?: que)?|deixa eu (?:ver|pensar)(?: aqui)?|se (?:eu )?nao me engano|como eu (?:falei|disse|ja falei|ja disse)|tipo assim|sei la) '),
           re.compile(r'(?:(?:e |eh )?(?:claro|obvio|logico)|obviamente|bom|bem|ne|ta|certo|ok|olha(?: so)?|veja(?: bem)?|cara|mano|galera|pessoal|tipo|assim|entao|ai|ah|eh|hum|uh|enfim|'
                      r'basicamente|aqui|no caso|na (?:verdade|real|minha opiniao)|por exemplo|vamos la|sim|nossa|poxa|com certeza|sem duvidas?|de fato|esse aqui) ')),
    'en': (re.compile(r'(?:it (?:looks|seems) like|(?:i )?(?:think|guess|believe|would say)(?: that)?|let me (?:see|think)|let[’\']s say|if i[’\']m not mistaken|as i said|i don[’\']t know) '),
           re.compile(r'(?:of course|obviously|well|you know|like|basically|actually|apparently|um+|uh+|okay|ok|so|right|look|listen|yeah|yes|guys|man|honestly|for example|in my opinion|'
                      r'this one) '))}
#: E o que só fala da própria lista: "esse é o último, né?".
_SO_DA_LISTA = {'pt': re.compile(r'(?:e )?(?:(?:esse|este|essa|esta|isso|isto)(?: (?:aqui|ai))?(?: (?:e|eh|seria|foi|vai ser) (?:o |a )?(?:ultim|primeir|segund|terceir|quart|quint)\w*)?|(?:o |a )?ultim[oa]) $'),
                'en': re.compile(r'(?:and )?(?:that[’\']s (?:it|all)|(?:this|that|it)(?: one)?(?:[’\']s| is)?(?: (?:the )?(?:last|first|second|third|fourth|fifth|final)(?: one)?)?|(?:the )?last one) $')}
#: O item precisa vir a menos disto da palavra que o anuncia (s).
_ATE_O_ITEM = 7.
#: O que liga um item ao próximo quando eles são ditos sem pausa.
_LIGA_OS_ITENS = {'e', 'em', 'o', 'a', 'and', 'in', 'the'}


def _para(fala, k):
    """Depois da palavra ``k`` há uma pontuação ou uma pausa?"""
    return fala.fim_da_frase(k) or k + 1 < len(fala) and fala.de(k + 1) - fala.ate(k) >= .4


def _depois_da_explicacao(fala, n, idioma, ate):
    """Em "o primeiro passo que eu vou dar é comprar pão" e "o segundo passo que eu dei, comprei pão", o item vem depois do verbo ou da vírgula.
    ``n``: a palavra depois do "primeiro"; ela mesma, se não há explicação."""
    que = n + (fala.simples[n] in _CONTAVEIS[idioma]) if n < ate else n
    if que + 1 >= ate or fala.simples[que] not in _EXPLICA[idioma]:
        return n
    aposto = _APOSTO[idioma].match(' '.join(fala.simples[que + 2:que + 4])) and fala.simples[que + 1] in _SER[idioma]
    if que == n and not aposto:   # "primeiro que você não tem tempo": o item já é isso
        return n
    for k in range(que + 1, min(ate, que + 10)):
        if fala.simples[k] in _SER[idioma] and _e_de_ser(fala, k, k) and not aposto:
            return k + 1
        if _para(fala, k):
            return k + 1 if fala.simples[que] != 'to' else n
    return n


def _depois_da_enrolacao(fala, n, idioma, ate):
    """A palavra depois do "é claro," ou do "acho que" que começa em ``n``; ela mesma, se não há nada disso."""
    adiante = ' '.join(fala.simples[n:min(ate, n + 7)]) + ' '
    for sempre, regra in zip((True, False), _ENROLA[idioma], strict=True):
        achado = regra.match(adiante)
        depois = n + len(achado[0].split()) if achado else n
        if achado and (sempre or _para(fala, depois - 1)):
            return depois
    return n


def _item(fala, n, idioma, ate):
    """O que a pessoa diz do item, a partir da palavra ``n``: até a pontuação ou uma pausa. None se for comprido demais para um cartão, e {} se ela
    só enrolou, sem dizer nada dele."""
    while ate < len(fala) and ate > n and fala.simples[ate - 1] in _LIGA_OS_ITENS:   # "... em pé e | terceiro": a ligação não é do item
        ate -= 1
    comeco = _depois_da_explicacao(fala, n, idioma, ate)
    enrolou = comeco > n
    while True:
        limite, depois = min(ate, comeco + 6), _depois_da_enrolacao(fala, comeco, idioma, ate)
        while depois == comeco < limite and fala.simples[comeco] in _ANTES_DO_ITEM[idioma]:
            comeco += 1
            depois = _depois_da_enrolacao(fala, comeco, idioma, ate)
        if depois == comeco:
            break
        enrolou, comeco = True, depois
    ate_a_pausa = next((k for k in range(comeco, ate) if _para(fala, k)), ate - 1)
    if enrolou and comeco >= ate or comeco < ate and _SO_DA_LISTA[idioma].match(' '.join(fala.simples[comeco:ate_a_pausa + 1]) + ' '):
        return {}
    if enrolou and fala.de(comeco) - fala.ate(n - 1) > _ATE_O_ITEM:
        return {}
    fim, letras = comeco, 0
    while fim < ate:
        letras += len(fala.crua(fim)) + 1
        if letras - 1 > LETRAS_DO_ITEM + 1:
            return None
        if _para(fala, fim):
            break
        fim += 1
    if comeco >= ate or fala.fim_da_frase(comeco) and len(fala.simples[comeco]) < 3:
        return None
    fim = min(fim, ate - 1)
    palavras = [_limpa(fala.crua(k)) if k == fim else fala.crua(k) for k in range(comeco, fim + 1)]
    texto = ' '.join(palavras)
    return {'texto': texto[:1].upper() + texto[1:], 'quando': [fala.de(k) for k in range(comeco, fim + 1)], 'ultima': fim}


def _marcas_da_lista(fala, idioma):
    """[(palavra, posição na lista, onde a marca começa)] do que pode ser o começo de um item: em "e por último, ...", a palavra é o "último"."""
    marcas = set()
    for k, nomes in enumerate(_ORDINAIS[idioma]):
        for n in fala.achar(rf'\b(?:{"|".join(nomes)})\b'):
            antes = next((m for m in range(n, max(-1, n - 3), -1) if _comeca_frase(fala, m)), None)
            # "Primeiro, ...", "a segunda coisa ...", "e em terceiro lugar": perto do começo da frase, e nunca "meu primeiro vídeo".
            if antes is not None and all(p in ('e', 'em', 'a', 'o', 'the', 'and', 'my', 'minha') for p in fala.simples[antes:n]):
                marcas.add((n, k, n))
        # Dito sem pausa, "... e terceiro ..." só conta como o item seguinte de uma lista que já começou (em ``listas``). Com o artigo,
        # "o primeiro foi ruim e o segundo foi pior" ainda não é uma lista: ela precisa ter dois itens.
        if k:
            liga = r'(?:e|and)(?: em| in)?' if k == 1 else r'(?:e|and)(?: em| in)?(?: o| a| the)?'
            for n in fala.achar(rf'\b{liga} ({"|".join(nomes)})\b', 1):
                if fala.simples[n + 1:n + 2] not in (['lugar'], ['place']) or fala.simples[n - 1] in ('em', 'in'):
                    marcas.add((n, k, n))
    regra, numeros = _NUMERADOS[idioma]
    for k, nomes in enumerate(numeros):
        marcas.update((n, k, n) for n in fala.achar(regra.format('|'.join(nomes)), 1))
    for achado in re.finditer(_ULTIMO[idioma], fala.texto):
        n = fala.onde.get(achado.start())
        if n is not None and (_comeca_frase(fala, n) or fala.simples[n - 1] in ('e', 'and')):
            marcas.add((n + len(achado[0].split()) - 1, _FIM_DA_LISTA, n))
    return sorted(marcas)


def _marcas_contadas(fala, idioma):
    marcas = []
    for n, palavra in enumerate(fala.simples):
        k = next((k for k, nomes in enumerate(_CONTADOS[idioma]) if palavra in nomes), None)
        if k is not None and fala.crua(n)[-1:] in ',:.' and _comeca_frase(fala, n):
            marcas.append((n, _O_PROXIMO if palavra in ('outro', 'outra', 'another') else k, n))
    return marcas


def listas(fala, idioma, cena):
    """Cada item da lista é uma cena: ela mostra os que já foram, marcados, e o que está sendo dito."""
    certas = [*_lista(fala, idioma, cena, _marcas_da_lista(fala, idioma))]
    yield from certas
    if not certas:   # contar de um a três só é uma lista quando há o que dizer de cada um
        contadas = [*_lista(fala, idioma, cena, _marcas_contadas(fala, idioma))]
        if all(item['texto'] for lista in contadas for item in lista['itens']):
            yield from contadas


def _lista(fala, idioma, cena, marcas):
    usada, comecam = -1, {n: inicio for n, _, inicio in marcas}
    for comeco, (n, k, _) in enumerate(marcas):
        if k or n <= usada:
            continue
        seguidas = [n]
        for m, outra, _ in marcas[comeco + 1:]:
            if fala.de(m) - fala.de(seguidas[-1]) > _ALCANCE_DA_LISTA or outra == 0:
                break
            if outra in (len(seguidas), _O_PROXIMO, _FIM_DA_LISTA):
                seguidas.append(m)
            if outra == _FIM_DA_LISTA:
                break
        if len(seguidas) < 2:   # "primeiro, bom dia": sem o segundo, não é uma lista
            continue
        usada, itens, desde = seguidas[-1], [], 0
        achados = [_item(fala, m + 1, idioma, comecam[seguidas[k + 1]] if k + 1 < len(seguidas) else len(fala)) for k, m in enumerate(seguidas)]
        if {} in achados:   # "e o terceiro, bom, pelo que parece esse é o último": a lista acaba no item em que há o que dizer
            seguidas = seguidas[:achados.index({})]
            if len(seguidas) < 2:
                continue
        for m, achado in zip(seguidas, achados, strict=False):
            itens.append({'texto': achado['texto'] if achado else '', 'em': fala.de(m), 'quando': achado['quando'] if achado else []})
            ultima = achado['ultima'] if achado else m
            yield cena(fala, 'lista', m, ultima, em=fala.de(m), itens=[dict(i) for i in itens], total=len(seguidas), desde=desde)
            desde = ultima + 1   # sem pausa entre os itens, a frase deste não leva a do anterior


# ------------------------------------------------------------------------------------------------------ certo e errado

#: (certo?, a regra, a palavra que bate o carimbo, o que ele diz).
_VEREDITOS = {
    'pt': ((False, r'\b(?:isso|isto|tudo|esta|ta|e|eh) (?:ai )?(?:e |eh |ta |esta )?(?:tudo |um |uma |so |pura |puro )?(mito|mentira|errado|falso|furada)\b', 1, None),
           (False, r'\b(?:isso|isto) (?:ai )?(?:e|eh) (?:tudo |um |uma |so |pura |puro )?(balela|lorota|lenda|golpe|cilada|roubada|bobagem|besteira|fake|invencao|'
                   r'enganacao|ilusao)\b', 1, None),
           (False, r'\b(?:e|eh) (?:tudo |so |pura |puro )?(papo) furado\b', 1, 'papo furado'), (False, r'\b(?:e|eh) (?:tudo |so |pura )?(conversa) fiada\b', 1, 'conversa fiada'),
           (False, r'\bnao fac(?:a|am) (isso|isto)\b', 1, 'não faça isso'), (False, r'\b(?:nunca|jamais) fac(?:a|am) (isso|isto)\b', 1, 'nunca faça isso'),
           (False, r'\bpar(?:a|e|em) de fazer (isso|isto)\b', 1, 'pare de fazer isso'), (False, r'\bevit(?:a|e|em) (?:fazer )?(isso|isto)\b', 1, 'evite isso'),
           (False, r'\bnao cai(?:a|am)? (nessa|nisso)\b', 1, 'não caia nessa'), (False, r'\bisso nao (?:e|eh) (verdade)\b', 1, 'não é verdade'),
           (False, r'\bisso nao (?:e|eh|ta|esta) (certo|correto)\b', 1, 'errado'), (False, r'\bisso nao da (certo)\b', 1, 'não dá certo'),
           (False, r'\bisso nao (?:vai )?(funciona|funcionar)\b', 1, 'não funciona'), (False, r'\bo erro (?:e|eh|ta|esta)\b', 0, 'erro'),
           (True, r'\bisso (?:ai )?(?:e|eh) (?:a (?:mais )?pura |a )?(verdade|fato|real)\b', 1, None), (True, r'\ba (verdade) (?:e|eh)\b', 1, None),
           (True, r'\bisso (?:ai )?(?:e|eh|ta|esta) (certo|correto|certinho|certissimo)\b', 1, None), (True, r'\bisso da (certo)\b', 1, 'dá certo'),
           (True, r'\bo (certo|correto|ideal) (?:e|eh|seria)\b', 1, None), (True, r'\b(?:jeito|forma|maneira) (cert[oa]|corret[oa])\b', 1, None),
           (True, r'\bisso (?:realmente |sim )?(funciona)\b', 1, None), (True, r'\bfac(?:a|am) (isso|assim)\b', 1, 'faça assim')),
    'en': ((False, r'\b(?:it|that|this)(?:[’\']s| is) (?:just |all |totally |completely )?(?:a |an )?(?:total |complete )?(myth|lie|false|wrong|scam|fake|nonsense|hoax|trap)\b', 1,
            None),
           (False, r'\b(?:don[’\']t|do not) do (this|that)\b', 1, 'don\'t do this'), (False, r'\bnever do (this|that)\b', 1, 'never do this'),
           (False, r'\bstop doing (this|that)\b', 1, 'stop doing this'), (False, r'\bavoid (this|that) at all costs?\b', 1, 'avoid this'),
           (False, r'\b(?:don[’\']t|do not) fall for (it|this|that)\b', 1, 'don\'t fall for it'),
           (False, r'\b(?:it|that|this)(?:[’\']s not| is not| isn[’\']t) (true|right|correct)\b', 1, 'not true'),
           (False, r'\b(?:this|that|it) (?:doesn[’\']t|does not|won[’\']t|will not) (work)\b', 1, 'doesn\'t work'),
           (True, r'\bthe (truth) is\b', 1, None), (True, r'\b(?:it|that|this)(?:[’\']s| is) (?:actually |totally |absolutely )?(?:a )?(true|correct|fact|real)\b', 1, None),
           (True, r'\bthe (right|correct) way\b', 1, None), (True, r'\b(?:this|that) (?:actually |really )?(works)\b', 1, None), (True, r'\bdo (this) instead\b', 1, 'do this')),
}
_NEGA = {'pt': re.compile(r'\b(?:nao|nem|sera que|se|como) (?:isso |isto |e |eh |ta |esta )?$'), 'en': re.compile(r'\b(?:not|if|how|isn[’\']t) $')}


def vereditos(fala, idioma, cena):
    vistos = set()
    for certo, regra, grupo, texto in _VEREDITOS[idioma]:
        for achado in re.finditer(regra, fala.texto):
            primeira, n = fala.onde.get(achado.start()), fala.onde.get(achado.start(grupo))
            if primeira is None or n is None or n in vistos:
                continue
            ultima = primeira + len(achado[0].split()) - 1
            seguinte = fala.simples[ultima + 1] if ultima + 1 < len(fala) else ''
            # "Não é mito", "mito ou verdade?": quem fala ainda não disse nem que sim, nem que não.
            if not _e_de_ser(fala, primeira, ultima):
                continue
            nega = _NEGA[idioma].search(fala.texto[max(0, achado.start() - 24):achado.start()]) and not achado[0].startswith(('nao', 'don', 'do not'))
            if nega or seguinte in ('ou', 'or') or fala.crua(ultima).endswith('?'):
                continue
            vistos.add(n)
            escrito = (texto or _limpa(fala.crua(n))).upper()
            yield cena(fala, 'veredito', primeira, ultima, em=fala.de(n), certo=certo, texto=escrito[:LETRAS_DO_CARIMBO])


# ---------------------------------------------------------------------------------------------------------- a comparação

_SUJEITO = {'pt': r'(?:eu|era|eram|a gente|voce|voces|ele|ela|eles|elas|tinha|isso|as pessoas|todo mundo)', 'en': r'(?:i|it|we|you|they|he|she|people|everyone)'}
_NAO_E_LADO = r'(?!(?:um|uma|dois|duas|tres|one|two|three|\d\S*|time|team|dias?|horas?|anos?|days?|hours?|years?) )'
#: (a regra do primeiro lado, a do segundo, até quantos segundos depois, se ela só vale começando a frase, o que se escreve em cada lado,
#: se são dois lados da imagem em vez de um antes e um depois). Sem nada escrito, valem as palavras ditas.
_COMPARA = {
    'pt': ((r'\b(antes) e(?: o)? depois\b', r'\bantes e(?: o)? (depois)\b', 2., False, None, False),
           (r'\bcomo (era|estava|tava)\b', r'\bcomo (ficou|ficaram|esta|ta|e|eh)\b', 5., False, ('COMO ERA', 'COMO FICOU'), False),
           (r'\b(antes|antigamente) ' + _SUJEITO['pt'] + r'\b', r'\b(agora|hoje|depois)(?: em dia)? (?:' + _SUJEITO['pt'] + r'|e|eh|tem|ta|esta|ja|nao)\b', 9., True, None, False),
           (r'\b(?:era|estava|tava) (assim)\b', r'\b(?:ficou|esta|ta) (assim|desse jeito)\b', 6., False, ('ANTES', 'DEPOIS'), False),
           (r'\beu (costumava)\b', r'\b(agora|hoje)(?: em dia)? (?:' + _SUJEITO['pt'] + r'|ja|nao)\b', 9., False, ('ANTES', 'AGORA'), False),
           (r'\bde (um lado)\b', r'\bd[oe] (outro)(?: lado)?\b', 9., False, ('DE UM LADO', 'DO OUTRO'), True),
           (r'\bpor (um lado)\b', r'\bpor (outro)(?: lado)?\b', 9., False, ('POR UM LADO', 'POR OUTRO'), True),
           (r'\b' + _NAO_E_LADO + r'(\S+) (?:versus|vs)\b', r'\b(?:versus|vs) (?:o |a )?' + _NAO_E_LADO + r'(\S+)', 3., False, None, True)),
    'en': ((r'\b(before) and after\b', r'\bbefore and (after)\b', 2., False, None, False),
           (r'\bhow it (started)\b', r'\bhow it(?:[’\']s| is) (going)\b', 5., False, ('HOW IT STARTED', 'HOW IT\'S GOING'), False),
           (r'\bhow it (was|looked)\b', r'\bhow it (is|looks|turned out)\b', 5., False, ('BEFORE', 'AFTER'), False),
           (r'\b(before) ' + _SUJEITO['en'] + r'\b', r'\b(now|today|after that) ' + _SUJEITO['en'] + r'\b', 9., True, None, False),
           (r'\b' + _SUJEITO['en'] + r' (used) to\b', r'\b(now|today|these days) ' + _SUJEITO['en'] + r'\b', 9., False, ('BEFORE', 'NOW'), False),
           (r'\bon (one side)\b', r'\bon the (other)(?: side)?\b', 9., False, ('ONE SIDE', 'THE OTHER'), True),
           (r'\bon (?:the )?(one hand)\b', r'\bon the (other)(?: hand)?\b', 9., False, ('ONE HAND', 'THE OTHER'), True),
           (r'\b' + _NAO_E_LADO + r'(\S+) (?:versus|vs)\b', r'\b(?:versus|vs) (?:the |a )?' + _NAO_E_LADO + r'(\S+)', 3., False, None, True)),
}


def comparacoes(fala, idioma, cena):
    livre = -1
    for um, outro, alcance, no_comeco, escritos, lados in _COMPARA[idioma]:
        for achado in re.finditer(um, fala.texto):
            n = fala.onde.get(achado.start(1))
            if n is None or n <= livre or no_comeco and not _comeca_frase(fala, n) and not (n and fala.simples[n - 1] in ('mas', 'e', 'so', 'but', 'and')):
                continue
            par = next((m for m in fala.achar(outro, 1) if m > n and fala.de(m) - fala.de(n) <= alcance), None)
            if par is None:
                continue
            if not _e_de_ser(fala, par, par):
                continue
            nomes = escritos or (_limpa(fala.crua(n)).upper(), _limpa(fala.crua(par)).upper())
            livre = par
            yield cena(fala, 'comparacao', n, par, em=fala.de(n), outro_em=fala.de(par), itens=[{'texto': nome[:LETRAS_DO_CARIMBO]} for nome in nomes],
                       lados=lados)


# -------------------------------------------------------------------------------------------------------- subiu ou caiu

_VERBOS = {
    'pt': ((True, r'\b(?:subi(?:u|ram)|sub(?:e|indo)|aument(?:ou|aram|a|ando)|cresc(?:eu|eram|e|endo)|dispar(?:ou|aram)|explodi(?:u|ram)|decol(?:ou|aram)|'
                  r'valoriz(?:ou|aram)|(?:foi|foram|ta|esta) (?:la )?(?:pro alto|pras alturas|nas alturas|la em cima|la pra cima)|bat(?:eu|eram) recorde)\b'),
           (False, r'\b(?:cai(?:u|ram|ndo)?|diminui(?:u|ram|ndo)?|despenc(?:ou|aram|ando)|baix(?:ou|aram|ando)|reduzi(?:u|ram)|reduzindo|desab(?:ou|aram|ando)|'
                   r'afund(?:ou|aram|ando)|encolh(?:eu|eram)|recu(?:ou|aram)|desvaloriz(?:ou|aram)|derret(?:eu|eram)|'
                   r'(?:foi|foram|ta|esta) (?:la )?(?:embaixo|em baixo|pro chao|pro buraco|pro fundo do poco|ladeira abaixo))\b')),
    'en': ((True, r'\b(?:went up|goes up|going up|grew|grows|growing|rose|rises|rising|increased|increases|increasing|jumped|skyrocketed|soared|exploded|took off|'
                  r'surged|climbed|blew up|went through the roof)\b'),
           (False, r'\b(?:went down|goes down|going down|dropped|drops|dropping|fell|falls|falling|decreased|decreases|crashed|plummeted|plunged|tanked|sank|shrank|'
                   r'declined|collapsed)\b')),
}
#: Estes só contam com a porcentagem dita junto: "perdeu 30%", "chegou a cair 40%", "is down 30%".
_SO_COM_NUMERO = {'pt': ((False, r'\b(?:perd(?:eu|eram|i|er|endo)|cort(?:ou|aram|ei|ar)|economiz(?:ou|aram|ei|ar)|cair|cairam|caem|cairia|diminuir|despencar|baixar|reduzir|desabar|'
                                 r'encolher|recuar|desvalorizar)\b'),
                         (True, r'\b(?:rend(?:eu|eram|er)|salt(?:ou|aram|ar)|subir|subiria|aumentar|crescer|disparar|valorizar)\b')),
                  'en': ((True, r'\b(?:(?:is|are|was|were|go|gone) up|rise|risen|increase|grow|grown|climb|surge|jump)\b'),
                         (False, r'\b(?:(?:is|are|was|were|go|gone) down|lost|lose|cut|drop|fall|fallen|decrease|decline|shrink|sink)\b'))}
#: Com a mudança seguinte a menos disto (s), as duas são um gráfico só: o número anda do primeiro para o segundo.
_MESMO_GRAFICO = 3.6
#: O número vem antes do lado: "ficou 30% mais barato", "20% more expensive".
_MAIS_OU_MENOS = {'pt': ((False, r'^(?:mais (barat|baix|lent)\w*|(menor|menores|menos)\b|a (menos)\b)'), (True, r'^(?:mais (car[oa]|alt|rapid)\w*|(maior|maiores)\b|a (mais)\b)')),
                  'en': ((False, r'^(cheaper|lower|smaller|less|slower|fewer)\b'), (True, r'^(?:more (expensive)|(higher|bigger|larger|faster|more))\b'))}
_VEZES = {'pt': {'dobrou': 2, 'dobraram': 2, 'dobrar': 2, 'dobro': 2, 'triplicou': 3, 'triplicaram': 3, 'triplicar': 3, 'triplo': 3, 'quadruplicou': 4, 'quadruplicaram': 4},
          'en': {'doubled': 2, 'tripled': 3, 'quadrupled': 4}}
_METADE = {'pt': r'^(?:pela|na) (metade)\b', 'en': r'^(?:by|in) (half)\b'}
#: "Dobrou a esquina" não é um crescimento.
_NAO_CRESCE = {'esquina', 'joelho', 'joelhos', 'roupa', 'papel', 'lencol', 'braco', 'folha', 'rua', 'corner', 'aposta', 'jump', 'salto'}
#: Do que se fala quando algo sobe ou cai. "Ele subiu no palco" e "caiu a ficha" ficam de fora.
_SOBE_E_DESCE = {'pt': {'preco', 'precos', 'valor', 'venda', 'vendas', 'audiencia', 'faturamento', 'receita', 'lucro', 'engajamento', 'alcance', 'dolar', 'salario',
                        'inscritos', 'seguidores', 'visualizacoes', 'views', 'curtidas', 'numero', 'numeros', 'inflacao', 'custo', 'custos', 'procura', 'ranking', 'canal',
                        'gasolina', 'aluguel', 'juros', 'renda', 'ganhos', 'lucros', 'bitcoin', 'euro', 'acoes', 'fps', 'desempenho', 'temperatura', 'trafego', 'acessos',
                        'cliques', 'retencao', 'monetizacao', 'demanda', 'ibope', 'inscricoes', 'membros', 'downloads', 'produtividade', 'nota', 'notas'},
                 'en': {'price', 'prices', 'value', 'sales', 'revenue', 'profit', 'engagement', 'reach', 'salary', 'subscribers', 'followers', 'views', 'likes', 'numbers',
                        'number', 'inflation', 'cost', 'costs', 'demand', 'ranking', 'channel', 'rent', 'gas', 'income', 'earnings', 'stock', 'stocks', 'bitcoin', 'dollar',
                        'fps', 'performance', 'temperature', 'traffic', 'clicks', 'retention', 'ratings', 'downloads', 'members', 'productivity'}}


def _quanto(fala, n, ultima, sobe, idioma, ler_numero):
    """O tamanho da mudança dito junto do verbo: "caiu 30%", "cresceu mais de 3 vezes"; None se não houver."""
    for k in range(ultima + 1, min(len(fala), ultima + 5)):
        if not sobe and re.match(_METADE[idioma], ' '.join(fala.simples[k:k + 2])):   # "caiu pela metade"
            return {**_passo(fala, k + 1, k + 1, 50, None, None), 'antes': '-', 'depois': '%'}, k + 1
        numero = ler_numero(fala, k, idioma)
        if numero is None:
            continue
        fim, seguinte = numero['fim'], ' '.join(fala.simples[numero['fim'] + 1:numero['fim'] + 3])
        if numero['sufixo'] == '%':
            depois = '%'
        elif seguinte.startswith(('por cento', 'percent', '%')):
            depois, fim = '%', fim + (2 if seguinte.startswith('por') else 1)
        elif seguinte.startswith(('vezes', 'times')) and sobe:
            depois, fim = 'x', fim + 1
        else:
            return None
        passo = _passo(fala, k, fim, 1, None, None)
        return {**passo, 'valor': round(numero['valor'], 2), 'casas': numero['casas'], 'antes': '' if depois == 'x' else '+' if sobe else '-', 'depois': depois}, fim
    return None


def _mais_ou_menos(fala, idioma, cena, ler_numero):
    """"Ficou 30% mais barato": só no "barato" se sabe para que lado foi, e é ali que o número aparece."""
    for n in range(len(fala)):
        numero = ler_numero(fala, n, idioma)
        if numero is None or numero['moeda']:
            continue
        fim = numero['fim']
        if numero['sufixo'] != '%':
            seguinte = ' '.join(fala.simples[fim + 1:fim + 3])
            if not seguinte.startswith(('por cento', 'percent', '%')):
                continue
            fim += 2 if seguinte.startswith('por') else 1
        for sobe, regra in _MAIS_OU_MENOS[idioma]:
            achado = re.match(regra, ' '.join(fala.simples[fim + 1:fim + 4]))
            if achado:
                ultima = fim + len(achado[0].split())
                passo = {**_passo(fala, ultima, ultima, 1, None, None), 'valor': round(numero['valor'], 2), 'casas': numero['casas'], 'antes': '+' if sobe else '-', 'depois': '%'}
                yield cena(fala, 'variacao', n, ultima, em=fala.de(ultima), sobe=sobe, passos=[passo])
                break


def variacoes(fala, idioma, cena, ler_numero):
    """As mudanças ditas. "Caiu 30% e chegou a cair 40%" é um gráfico só, com um número depois do outro."""
    juntas = []
    for nova in sorted(_variacoes(fala, idioma, cena, ler_numero), key=lambda c: (c['primeira'], -c['ultima'])):
        antes = juntas[-1] if juntas else None
        if antes and antes['passos'] and nova['passos'] and 0 <= fala.de(nova['primeira']) - antes['falou'] <= _MESMO_GRAFICO and nova['primeira'] > antes['ultima']:
            antes.update(viradas=[*antes['viradas'], (nova['em'], nova['sobe'])], passos=[*antes['passos'], *nova['passos']],
                         **{campo: nova[campo] for campo in ('ultima', 'falou', 'fim')})
        else:
            juntas.append({**nova, 'viradas': [(nova['em'], nova['sobe'])]})
    yield from juntas


def _variacoes(fala, idioma, cena, ler_numero):
    yield from _mais_ou_menos(fala, idioma, cena, ler_numero)
    for n, palavra in enumerate(fala.simples):
        vezes = _VEZES[idioma].get(palavra)
        if vezes and not _NAO_CRESCE & set(fala.simples[n + 1:n + 4]):
            yield cena(fala, 'variacao', n, n, em=fala.de(n), sobe=True, passos=[{**_passo(fala, n, n, vezes, None, None), 'depois': 'x'}])
    for sobe, regra, sozinho in (*((*r, True) for r in _VERBOS[idioma]), *((*r, False) for r in _SO_COM_NUMERO[idioma])):
        for achado in re.finditer(regra, fala.texto):
            n = fala.onde.get(achado.start())
            if n is None:
                continue
            ultima = n + len(achado[0].split()) - 1
            quanto = _quanto(fala, n, ultima, sobe, idioma, ler_numero)
            if quanto and (sozinho or quanto[0]['depois'] == '%'):   # "subir três vezes" não diz o tamanho de nada
                yield cena(fala, 'variacao', n, quanto[1], em=fala.de(n), sobe=sobe, passos=[quanto[0]])
            elif sozinho and _SOBE_E_DESCE[idioma] & {*fala.simples[max(0, n - 4):n], *fala.simples[ultima + 1:ultima + 3]}:
                yield cena(fala, 'variacao', n, ultima, em=fala.de(n), sobe=sobe, passos=[])


# ------------------------------------------------------------------------------------------------- os objetos do assunto

#: O ícone (assets/cenas) e as palavras que o chamam, todas com um sentido só.
OBJETOS = {
    'trofeu': {'pt': 'trofeu trofeus campeonato campeonatos campeao campea campeoes torneio torneios taca tacas premio premios premiacao vencedor vencedora vencedores',
               'en': 'trophy trophies championship champion champions tournament tournaments award awards prize prizes winner winners'},
    'medalha': {'pt': 'medalha medalhas podio', 'en': 'medal medals podium'},
    'coroa': {'pt': 'rei rainha principe princesa imperador imperatriz realeza majestade', 'en': 'crown king queen prince princess emperor empress royalty kingdom'},
    'joia': {'pt': 'diamante diamantes joia joias tesouro tesouros esmeralda esmeraldas rubi rubis', 'en': 'diamond diamonds jewel jewels treasure treasures emerald ruby gems'},
    'mapa': {'pt': 'mapa mapas mapinha minimapa', 'en': 'map maps minimap'},
    'bussola': {'pt': 'bussola aventura aventuras expedicao', 'en': 'compass adventure adventures expedition'},
    'local': {'pt': 'viagem viagens viajar viajei viajando viajamos ferias turismo turista turistas passeio passeios', 'en': 'trip trips travel traveling destination vacation tourist tourists tourism'},
    'barco': {'pt': 'barco barcos barquinho veleiro velejar jangada', 'en': 'boat boats sailboat sailing yacht'},
    'navio': {'pt': 'navio navios transatlantico', 'en': 'cruise battleship ships'},
    'caveira': {'pt': 'caveira caveiras esqueleto esqueletos cranio cranios', 'en': 'skull skulls skeleton skeletons'},
    'nuvem': {'pt': 'nuvem nuvens nublado', 'en': 'cloud clouds cloudy'},
    'filme': {'pt': 'filme filmes filminho cinema cineasta', 'en': 'movie movies films cinema'},
    'controle': {'pt': 'jogo jogos joguinho joguinhos game games gamer gamers videogame videogames gameplay jogatina joystick console consoles',
                 'en': 'game games gamer gamers videogame videogames gameplay gaming joystick console consoles gamepad'},
    'fone': {'pt': 'musica musicas cancao cancoes podcast podcasts playlist playlists', 'en': 'music podcast podcasts playlist playlists song songs headphones'},
    'tv': {'pt': 'televisao televisoes tv tvs novela novelas', 'en': 'television televisions tv tvs'},
}
#: Sem o acento, "taça" é igual a "taca"; e a de vinho não é um troféu.
_ESCRITA_ASSIM = {'taca': re.compile(r'^taça\b(?! de)', re.I), 'tacas': re.compile(r'^taças\b(?! de)', re.I)}
#: Os que ganham luz e estrelas em volta.
BRILHAM = ('trofeu', 'medalha', 'coroa', 'joia')
#: Palavras a menos disto uma da outra (s) dividem a cena, até três.
_SEGUIDAS, _DE_UMA_VEZ = 2.2, 3
_DE_QUEM = {lingua: {palavra: nome for nome, palavras in OBJETOS.items() for palavra in palavras[lingua].split()} for lingua in ('pt', 'en')}


def assuntos(fala, idioma, cena):
    """Cada objeto aparece uma vez no vídeo, na primeira em que a palavra dele é dita."""
    vistos, grupos = set(), []
    for n, palavra in enumerate(fala.simples):
        nome = _DE_QUEM[idioma].get(palavra)
        if not nome or nome in vistos:
            continue
        if palavra in _ESCRITA_ASSIM and not _ESCRITA_ASSIM[palavra].match(' '.join(fala.crua(k) for k in range(n, min(n + 2, len(fala))))):
            continue
        vistos.add(nome)
        if grupos and len(grupos[-1]) < _DE_UMA_VEZ and fala.de(n) - fala.de(grupos[-1][-1][0]) <= _SEGUIDAS:
            grupos[-1].append((n, nome))
        else:
            grupos.append([(n, nome)])
    for grupo in grupos:
        yield cena(fala, 'assunto', grupo[0][0], grupo[-1][0], em=fala.de(grupo[0][0]), objetos=[{'icone': nome, 'em': fala.de(n)} for n, nome in grupo])


# -------------------------------------------------------------------------------------------------- tudo junto e a troca

def achar(fala, idioma, cena, ler_numero, antes_do_numero):
    """Todas as cenas deste módulo. ``cena``: quem monta uma (core/cenas_fala._cena); ``ler_numero``: quem lê um número da fala."""
    return [*apresentacoes(fala, idioma, cena), *listas(fala, idioma, cena), *comparacoes(fala, idioma, cena), *variacoes(fala, idioma, cena, ler_numero),
            *tempos(fala, idioma, cena, ler_numero, antes_do_numero), *vereditos(fala, idioma, cena), *assuntos(fala, idioma, cena)]


def informa(cena):
    """O instante em que a cena mostra a primeira coisa."""
    return min(cena['em'], cena['passos'][0]['de']) if cena.get('passos') and 'em' in cena else cena['em'] if 'em' in cena else cena['passos'][0]['de']


#: As que têm textos próprios para corrigir (``campos``).
COM_CAMPOS = ('apresentacao', 'veredito', 'lista', 'comparacao')
#: Os campos que podem ficar vazios: o canal que ninguém disse e o item que o app não entendeu, que fica só com o número.
PODE_FALTAR = re.compile(r'canal|item\d')


def campos(cena):
    """[(id, o texto, o máximo de letras)] do que a pessoa pode corrigir, fora os números."""
    if cena['tipo'] == 'apresentacao':
        return [('nome', cena['nome'], LETRAS_DO_NOME), ('canal', cena['canal'] or '', LETRAS_DO_NOME + 6)]
    if cena['tipo'] == 'veredito':
        return [('texto', cena['texto'], LETRAS_DO_CARIMBO)]
    if cena['tipo'] in ('lista', 'comparacao'):
        return [(f'item{n}', item['texto'], LETRAS_DO_ITEM if cena['tipo'] == 'lista' else LETRAS_DO_CARIMBO) for n, item in enumerate(cena['itens'])]
    return []


def corrigir(cena, campo, texto):
    """Muda na ``cena`` o que está escrito no ``campo`` (um id de ``campos``)."""
    texto = texto[:next(maximo for nome, _, maximo in campos(cena) if nome == campo)]
    if campo.startswith('item'):
        cena['itens'][int(campo[4:])]['texto'] = texto
    else:
        cena[campo] = texto.upper() if campo == 'texto' else texto or None
