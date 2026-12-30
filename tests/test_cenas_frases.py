"""Modo Livre: as cenas que nascem do assunto da fala. Cada regra vale para a frase inteira; na dúvida, não há cena."""
from unittest import TestCase

from core import cenas, cenas_fala, cenas_frases
from core.cenas_pecas import ICONES


def palavras(texto, inicio=1., passo=.3):
    """Uma palavra a cada ``passo`` segundos, com uma pausa na pontuação e outra maior em cada "|"."""
    saida, t = [], inicio
    for palavra in texto.split():
        if palavra == '|':
            t += 1.
            continue
        saida.append({'word': palavra, 'start': round(t, 3), 'end': round(t + passo - .04, 3)})
        t += passo + (.25 if palavra[-1] in '.!?' else .1 if palavra[-1] == ',' else 0)
    return saida


def achar(texto, idioma='pt'):
    lista = palavras(texto)
    return cenas_fala.achar(lista, idioma, lista[-1]['end'] + 3)


def tipos(texto, idioma='pt'):
    return [cena['tipo'] for cena in achar(texto, idioma)]


class ApresentacaoTests(TestCase):
    def test_o_nome_e_o_canal(self):
        for texto, idioma, nome, canal in (
                ('Fala galera, eu sou o Denis e hoje tem vídeo.', 'pt', 'Denis', None), ('Meu nome é Ana da Silva, do canal Cozinha Fácil.', 'pt', 'Ana da Silva', 'Cozinha Fácil'),
                ('eu me chamo pedro e gosto disso', 'pt', 'Pedro', None), ('Sejam bem-vindos ao canal Cozinha Fácil.', 'pt', 'Cozinha Fácil', None),
                ('Hey guys, I\'m Denis and this is my video.', 'en', 'Denis', None), ('My name is John Smith.', 'en', 'John Smith', None)):
            with self.subTest(texto=texto):
                cena, = achar(texto, idioma)
                self.assertEqual((cena['tipo'], cena['nome'], cena['canal']), ('apresentacao', nome, canal))
                self.assertGreaterEqual(cena['nome_em'], cena['em'])

    def test_uma_conversa_nao_e_apresentacao(self):
        for texto, idioma in (('Eu sou muito fã disso.', 'pt'), ('Eu sou brasileiro com orgulho.', 'pt'), ('Bem-vindos ao canal do YouTube.', 'pt'), ('Aqui e Ali tem coisa.', 'pt'),
                              ('I\'m Brazilian by the way.', 'en'), ('I\'m going to show you.', 'en')):
            self.assertNotIn('apresentacao', tipos(texto, idioma), texto)


class TempoTests(TestCase):
    def test_duracoes_e_datas(self):
        for texto, idioma, unidade, valor, rotulo, qual in (
                ('Em 5 minutos eu explico.', 'pt', 'min', 5, 'minutos', 'relogio'), ('Levei três horas nisso.', 'pt', 'h', 3, 'horas', 'relogio'),
                ('Aconteceu há 3 anos.', 'pt', 'ano', 3, 'anos', 'calendario'), ('É dia 15 de janeiro.', 'pt', 'data', 15, 'janeiro', 'calendario'),
                ('Começa no dia 20.', 'pt', 'data', 20, 'dia', 'calendario'), ('Primeiro de abril chegou.', 'pt', 'data', 1, 'abril', 'calendario'),
                ('It took 5 minutes.', 'en', 'min', 5, 'minutes', 'relogio'), ('It is on January 15th.', 'en', 'data', 15, 'January', 'calendario')):
            with self.subTest(texto=texto):
                cena, = achar(texto, idioma)
                self.assertEqual((cena['tipo'], cena['unidade'], cena['passos'][0]['valor'], cena['passos'][0]['rotulo']), ('tempo', unidade, valor, rotulo))
                self.assertEqual(cenas.forma(cena), qual)
                self.assertNotIn({'relogio': 'calendario', 'calendario': 'relogio'}[qual], cenas.formas(cena))

    def test_a_idade_e_a_hora_ficam_de_fora(self):
        for texto in ('Eu tenho 31 anos e moro aqui.', 'Às 8 horas eu volto.', 'Um ano bom.'):
            self.assertEqual(tipos(texto), [], texto)


class ListaTests(TestCase):
    def test_cada_item_e_uma_cena_com_os_de_antes(self):
        lista = achar('Primeiro, luz de frente. Segundo, celular em pé. E terceiro, frases curtas.')
        self.assertEqual([c['tipo'] for c in lista], ['lista'] * 3)
        self.assertEqual([len(c['itens']) for c in lista], [1, 2, 3])
        self.assertEqual([i['texto'] for i in lista[-1]['itens']], ['Luz de frente', 'Celular em pé', 'Frases curtas'])
        for antes, depois in zip(lista, lista[1:], strict=False):
            self.assertEqual(antes['fim'], depois['inicio'])   # a lista não sai da tela entre um item e outro
            self.assertLess(depois['inicio'], depois['em'])

    def test_longe_um_do_outro_cada_um_tem_a_sua_vez(self):
        lista = achar('Primeiro, luz de frente. | | | | | | Segundo, celular em pé.')
        self.assertLess(lista[0]['fim'], lista[1]['inicio'])

    def test_o_recheio_da_frase_nao_e_o_item(self):
        for texto, idioma, itens in (
                ('O primeiro passo que eu vou dar é comprar pão. O segundo passo que eu dei, fazer café.', 'pt', ['Comprar pão', 'Fazer café']),
                ('Primeiro, é claro, uma luz boa. Segundo, eu acho que um microfone. Terceiro, bom, paciência.', 'pt', ['Uma luz boa', 'Um microfone', 'Paciência']),
                ('O primeiro erro que todo mundo comete é não alongar. O segundo, que é o mais importante, é correr demais.', 'pt', ['Não alongar', 'Correr demais']),
                ('The first thing you need to do is drink water. The second, of course, sleep early.', 'en', ['Drink water', 'Sleep early']),
                # O mesmo começo, dizendo alguma coisa.
                ('Primeiro, bom sono. Segundo, bem comer. Terceiro que é caro.', 'pt', ['Bom sono', 'Bem comer', 'Caro'])):
            with self.subTest(texto=texto):
                self.assertEqual([i['texto'] for i in achar(texto, idioma)[-1]['itens']], itens)

    def test_a_lista_acaba_no_item_em_que_ha_o_que_dizer(self):
        lista = achar('Primeiro, luz de frente. Segundo, celular em pé. E o terceiro, pelo que parece aqui, bom, esse é o último, né?')
        self.assertEqual([[i['texto'] for i in c['itens']] for c in lista], [['Luz de frente'], ['Luz de frente', 'Celular em pé']])
        self.assertEqual({c['total'] for c in lista}, {2})
        self.assertEqual(achar('Primeiro, luz de frente. O segundo, bom, sei lá, é esse aqui.'), [])

    def test_o_item_comprido_fica_so_com_o_numero(self):
        lista = achar('A primeira coisa é ligar o PC. | A segunda, você precisa gravar um vídeo com a câmera virada pra cima e sem tremer nada mesmo.')
        self.assertEqual([i['texto'] for i in lista[-1]['itens']], ['Ligar o PC', ''])

    def test_o_proximo_item_dito_sem_pausa(self):
        for texto, idioma, itens in (
                ('Primeiro, luz de frente, segundo o celular em pé e terceiro foi as frases curtas, já é uma lista.', 'pt', ['Luz de frente', 'Celular em pé', 'Frases curtas']),
                ('Primeiro a luz e segundo o som e em terceiro lugar a câmera.', 'pt', ['Luz', 'Som', 'Câmera']),
                ('First, the light, second the sound and third the camera.', 'en', ['Light', 'Sound', 'Camera'])):
            with self.subTest(texto=texto):
                self.assertEqual([i['texto'] for i in [c for c in achar(texto, idioma) if c['tipo'] == 'lista'][-1]['itens']], itens)
        lista = achar('Primeiro a luz e segundo o som e terceiro a câmera.')
        self.assertEqual([c['frase'] for c in lista], ['Primeiro a luz', 'e segundo o som', 'e terceiro a câmera.'])
        for texto in ('O time ficou em segundo e terceiro lugar.', 'Primeiro vídeo foi ruim e o segundo foi pior.', 'Eu fiz isso e terceiro turno é assim.'):
            self.assertNotIn('lista', tipos(texto), texto)

    def test_um_primeiro_sozinho_nao_e_lista(self):
        for texto in ('Primeiro bom dia pra todo mundo.', 'Meu primeiro vídeo foi ruim, o segundo foi pior.'):
            self.assertEqual(tipos(texto), [], texto)
        self.assertEqual(len(achar('Dica número um, use fone. Dica número dois, fale alto.')), 2)


class VereditoTests(TestCase):
    def test_o_certo_e_o_errado(self):
        for texto, idioma, certo, carimbo in (
                ('Isso é mito.', 'pt', False, 'MITO'), ('Não faça isso em casa.', 'pt', False, 'NÃO FAÇA ISSO'), ('O certo é gravar em pé.', 'pt', True, 'CERTO'),
                ('A verdade é que dá.', 'pt', True, 'VERDADE'), ('That\'s a myth.', 'en', False, 'MYTH'), ('The truth is it works.', 'en', True, 'TRUTH')):
            with self.subTest(texto=texto):
                cena, = achar(texto, idioma)
                self.assertEqual((cena['tipo'], cena['certo'], cena['texto']), ('veredito', certo, carimbo))

    def test_o_mito_e_a_verdade_logo_depois(self):
        mito, verdade = achar('Isso é mito. A verdade é que funciona.')
        self.assertEqual([mito['certo'], verdade['certo']], [False, True])
        self.assertLessEqual(mito['fim'], verdade['inicio'])

    def test_a_pergunta_a_negacao_e_o_e_sem_acento(self):
        for texto in ('Isso não é mito.', 'Será que isso é mito ou verdade?', 'A verdade e a mentira andam juntas.', 'O certo e o errado disso.', 'Como isso funciona na prática.'):
            self.assertEqual(tipos(texto), [], texto)


class ComparacaoTests(TestCase):
    def test_antes_e_depois(self):
        for texto, idioma, nomes, lados in (
                ('Olha o antes e depois dessa reforma.', 'pt', ['ANTES', 'DEPOIS'], False), ('Antes eu gravava no escuro, agora eu gravo com luz.', 'pt', ['ANTES', 'AGORA'], False),
                ('De um lado o PC, do outro o console.', 'pt', ['DE UM LADO', 'DO OUTRO'], True), ('Before and after the makeover.', 'en', ['BEFORE', 'AFTER'], False)):
            with self.subTest(texto=texto):
                cena, = achar(texto, idioma)
                self.assertEqual((cena['tipo'], [i['texto'] for i in cena['itens']], cena['lados']), ('comparacao', nomes, lados))
                self.assertGreater(cena['outro_em'], cena['em'])
        self.assertEqual(tipos('Antes de começar deixa eu falar.'), [])


class VariacaoTests(TestCase):
    def test_para_que_lado_e_quanto(self):
        for texto, idioma, sobe, quanto in (
                ('O preço caiu 30% hoje.', 'pt', False, '-30%'), ('O canal dobrou de tamanho.', 'pt', True, '2x'), ('As vendas cresceram mais de 3 vezes.', 'pt', True, '3x'),
                ('Aumentou 50 por cento.', 'pt', True, '+50%'), ('A audiência despencou depois.', 'pt', False, None), ('Sales dropped 30% this week.', 'en', False, '-30%')):
            with self.subTest(texto=texto):
                cena, = achar(texto, idioma)
                self.assertEqual((cena['tipo'], cena['sobe'], [cenas_fala.escrever(p, idioma=idioma) for p in cena['passos']]), ('variacao', sobe, [quanto] if quanto else []))
                self.assertEqual('numero' in cenas.formas(cena), bool(quanto))

    def test_so_quando_se_fala_de_um_numero(self):
        for texto in ('Ele subiu no palco e caiu.', 'Dobrou a esquina e sumiu.', 'Caiu a ficha agora.'):
            self.assertEqual(tipos(texto), [], texto)


class AssuntoTests(TestCase):
    def test_os_objetos_ditos_em_seguida_dividem_a_cena(self):
        cena, = achar('Um vídeo sobre jogo, música e viagem.')
        self.assertEqual([o['icone'] for o in cena['objetos']], ['controle', 'fone', 'local'])
        self.assertEqual(sorted(o['em'] for o in cena['objetos']), [o['em'] for o in cena['objetos']])

    def test_cada_objeto_aparece_uma_vez_e_da_lugar_as_outras_cenas(self):
        self.assertEqual(len(achar('Ganhei um troféu hoje. ' + '| ' * 20 + 'Esse troféu é lindo.')), 1)
        self.assertEqual(tipos('O jogo custa 50 reais.'), ['valor'])

    def test_todo_icone_existe(self):
        for nome in (*cenas_frases.OBJETOS, *cenas_frases.BRILHAM, 'estrela'):
            self.assertTrue((ICONES / f'{nome}.png').is_file(), nome)
        self.assertLessEqual(set(cenas_frases.BRILHAM), set(cenas_frases.OBJETOS))


class VocabularioTests(TestCase):
    """A mesma ideia dita de outros jeitos dá a mesma cena; as palavras parecidas com outro sentido, nenhuma."""

    def conferir(self, idioma, casos):
        for texto, tipo, mostra in casos:
            with self.subTest(texto=texto):
                cena = achar(texto, idioma)[-1]
                visto = {'apresentacao': lambda: cena['nome'], 'veredito': lambda: cena['texto'], 'lista': lambda: [i['texto'] for i in cena['itens']],
                         'comparacao': lambda: [i['texto'] for i in cena['itens']], 'assunto': lambda: [o['icone'] for o in cena['objetos']],
                         'variacao': lambda: ('+' if cena['sobe'] else '-') + ''.join(cenas_fala.escrever(p, idioma=idioma) for p in cena['passos']),
                         'tempo': lambda: f"{cena['passos'][0]['valor']:.0f} {cena['passos'][0]['rotulo']}",
                         'like': lambda: [p for p in ('gostei', 'comentar', 'compartilhar', 'inscrever', 'sino') if cena[p] is not None]}[tipo]()
                self.assertEqual((cena['tipo'], visto), (tipo, mostra))

    def test_portugues(self):
        self.conferir('pt', (
            ('Sou o Denis e hoje tem vídeo.', 'apresentacao', 'Denis'), ('Podem me chamar de Tonho.', 'apresentacao', 'Tonho'), ('É o Denis aqui.', 'apresentacao', 'Denis'),
            ('Daqui a uma hora eu volto.', 'tempo', '1 hora'), ('Levei meia hora nisso.', 'tempo', '30 minutos'), ('Faltam 10 minutos.', 'tempo', '10 minutos'),
            ('Uma, luz de frente. Outra, celular em pé.', 'lista', ['Luz de frente', 'Celular em pé']),
            ('Um: luz. Dois: som. Três: câmera.', 'lista', ['Luz', 'Som', 'Câmera']),
            ('Primeiro ligar o PC, segundo abrir o app e por fim montar o vídeo.', 'lista', ['Ligar o PC', 'Abrir o app', 'Montar o vídeo']),
            ('Isso é balela.', 'veredito', 'BALELA'), ('Isso é papo furado.', 'veredito', 'PAPO FURADO'), ('Não caia nessa.', 'veredito', 'NÃO CAIA NESSA'),
            ('Isso não é verdade.', 'veredito', 'NÃO É VERDADE'), ('Isso é fato.', 'veredito', 'FATO'), ('Isso dá certo.', 'veredito', 'DÁ CERTO'),
            ('Olha como era e como ficou.', 'comparacao', ['COMO ERA', 'COMO FICOU']), ('Era assim e ficou assim.', 'comparacao', ['ANTES', 'DEPOIS']),
            ('Antigamente era tudo manual, hoje é automático.', 'comparacao', ['ANTIGAMENTE', 'HOJE']), ('PC versus console.', 'comparacao', ['PC', 'CONSOLE']),
            ('O preço foi lá embaixo.', 'variacao', '-'), ('O preço ficou 30% mais barato.', 'variacao', '--30%'), ('O dólar caiu pela metade.', 'variacao', '--50%'),
            ('O canal perdeu 40% dos inscritos.', 'variacao', '--40%'), ('Custa o dobro.', 'variacao', '+2x'),
            ('Ganhei uma taça hoje.', 'assunto', ['trofeu']), ('Ganhei um prêmio hoje.', 'assunto', ['trofeu']),
            ('Deixa o joinha.', 'like', ['gostei']), ('Fortalece o canal.', 'like', ['gostei']), ('Dá aquela força pro canal.', 'like', ['gostei']),
            ('Assina o canal e ativa o sino.', 'like', ['inscrever', 'sino']), ('Curte aí e manda pra galera.', 'like', ['gostei', 'compartilhar'])))

    def test_ingles(self):
        self.conferir('en', (
            ('You can call me Denis.', 'apresentacao', 'Denis'), ('It took half an hour.', 'tempo', '30 minutes'), ('See you in an hour.', 'tempo', '1 hour'),
            ('First, turn it on. Second, open the app. And last but not least, record.', 'lista', ['Turn it on', 'Open the app', 'Record']),
            ('That\'s a total lie.', 'veredito', 'LIE'), ('Don\'t fall for it.', 'veredito', 'DON\'T FALL FOR IT'), ('This actually works.', 'veredito', 'WORKS'),
            ('How it started, how it\'s going.', 'comparacao', ['HOW IT STARTED', 'HOW IT\'S GOING']), ('I used to edit by hand, now I use the app.', 'comparacao', ['BEFORE', 'NOW']),
            ('Sales are down 30%.', 'variacao', '--30%'), ('It got 20% cheaper.', 'variacao', '--20%'), ('We won an award.', 'assunto', ['trofeu']),
            ('Give this video a thumbs up.', 'like', ['gostei'])))

    def test_o_lado_da_mudanca_so_aparece_quando_e_dito(self):
        cena, = achar('O preço ficou 30% mais barato.')
        barato = next(p['start'] for p in palavras('O preço ficou 30% mais barato.') if p['word'] == 'barato.')
        self.assertEqual((cena['em'], cena['passos'][0]['de']), (barato, barato))

    def test_qualquer_porcentagem(self):
        for dito, escrito in (('1%', '-1%'), ('12,5%', '-12,5%'), ('99%', '-99%'), ('250%', '-250%'), ('trinta por cento', '-30%'), ('vinte e cinco por cento', '-25%')):
            cena, = achar(f'O preço caiu {dito}.')
            self.assertEqual((cena['tipo'], cenas_fala.escrever(cena['passos'][0], idioma='pt')), ('variacao', escrito))
        for texto, idioma, quanto in (('O preço chegou a cair 40%.', 'pt', '-40%'), ('O preço pode subir 8%.', 'pt', '+8%'), ('Prices will drop 15%.', 'en', '-15%')):
            cena, = achar(texto, idioma)
            self.assertEqual((cena['tipo'], cenas_fala.escrever(cena['passos'][0], idioma=idioma)), ('variacao', quanto))

    def test_duas_mudancas_seguidas_sao_um_grafico_so(self):
        cena, = achar('O preço caiu 30% e hoje o preço chegou a cair 40% e depois subiu 5%.')
        self.assertEqual([cenas_fala.escrever(p, idioma='pt') for p in cena['passos']], ['-30%', '-40%', '+5%'])
        self.assertEqual([sobe for _, sobe in cena['viradas']], [False, False, True])
        self.assertEqual([c['id'] for c in cenas_fala.campos(cena)], ['numero0', 'numero1', 'numero2'])

    def test_mudancas_longe_uma_da_outra_sao_dois_graficos(self):
        ditas, depois = palavras('O preço caiu 30%.'), palavras('O preço chegou a cair 40%.')
        for espera, quantas in ((2.6, 1), (4., 2), (5., 2)):
            passa = ditas[-1]['end'] + espera - depois[4]['start']
            juntas = [*ditas, *({**p, 'start': p['start'] + passa, 'end': p['end'] + passa} for p in depois)]
            self.assertEqual([c['tipo'] for c in cenas_fala.achar(juntas, 'pt', 60.)], ['variacao'] * quantas, espera)

    def test_o_que_se_parece_e_nao_e(self):
        for texto, idioma in (
                ('Não sou o Batman.', 'pt'), ('É o cara aqui.', 'pt'), ('Uma hora dessas eu volto.', 'pt'), ('Um, dois, três, gravando.', 'pt'), ('Uma, duas, três vezes.', 'pt'),
                ('Ele chegou por último.', 'pt'), ('Isso não é balela.', 'pt'), ('Taca o dedo aí.', 'pt'), ('Uma taça de vinho.', 'pt'), ('Foi lá embaixo buscar água.', 'pt'),
                ('Um versus um agora.', 'pt'), ('Dois dias vs Tamir.', 'pt'), ('Dobro a aposta.', 'pt'), ('Eu vou cair na água.', 'pt'), ('Subir três vezes a escada.', 'pt'), ('A gente ajuda o próximo.', 'pt'), ('Ele me acompanha no trabalho.', 'pt'),
                ('I lost my keys.', 'en'), ('Jump 3 times.', 'en'), ('He cut the rope.', 'en'), ('I support my family.', 'en'), ('One of the best days.', 'en'), ('Is that true or false?', 'en')):
            self.assertEqual(tipos(texto, idioma), [], texto)


class CamposTests(TestCase):
    def campos(self, cena):
        return {campo['id']: campo['texto'] for campo in cenas_fala.campos(cena)}

    def test_o_que_a_pessoa_pode_corrigir(self):
        quem, = achar('Eu sou o Denis e hoje tem vídeo.')
        self.assertEqual(self.campos(quem), {'nome': 'Denis', 'canal': ''})   # o canal pode ser acrescentado
        self.assertEqual(self.campos(cenas_fala.corrigir(quem, {'canal': 'Serial Healer'})), {'nome': 'Denis', 'canal': 'Serial Healer'})
        mito, = achar('Isso é mito.')
        self.assertEqual(cenas_fala.corrigir(mito, {'texto': 'lenda'})['texto'], 'LENDA')
        item = achar('Primeiro, luz de frente. Segundo, celular em pé.')[-1]
        self.assertEqual(self.campos(cenas_fala.corrigir(item, {'item0': '', 'item1': 'x' * 90})), {'item0': '', 'item1': 'x' * cenas_frases.LETRAS_DO_ITEM})
        hora, = achar('Em 5 minutos eu explico.')
        self.assertEqual(self.campos(cenas_fala.corrigir(hora, {'numero0': '10'})), {'numero0': '10', 'nome0': 'minutos'})
        for cena, campo in ((quem, 'nome'), (mito, 'texto'), (hora, 'nome0')):
            with self.assertRaises(ValueError):
                cenas_fala.corrigir(cena, {campo: '  '})

    def test_cada_campo_diz_o_maximo_de_letras(self):
        for texto in ('Eu sou o Denis.', 'Isso é mito.', 'Em 5 minutos eu explico.', 'O link do jogo está na descrição', 'O preço caiu 30% hoje.'):
            for campo in cenas_fala.campos(achar(texto)[0]):
                self.assertGreaterEqual(campo['maximo'], len(campo['texto']))


class RitmoTests(TestCase):
    def test_a_mesma_cena_descansa_antes_de_voltar(self):
        self.assertEqual(len(achar('Em 5 minutos eu explico. Em 8 minutos eu volto.')), 1)
        self.assertEqual(len(achar('Em 5 minutos eu explico. ' + '| ' * 12 + 'Em 8 minutos eu volto.')), 2)

    def test_as_cenas_nunca_se_cruzam(self):
        lista = achar('Eu sou o Denis. Primeiro, luz de frente. Segundo, celular em pé. Isso é mito. A verdade é que custa 50 reais e caiu 30% em 5 minutos. Deixa o like.')
        self.assertGreater(len(lista), 4)
        for antes, depois in zip(lista, lista[1:], strict=False):
            self.assertLessEqual(antes['fim'], depois['inicio'])
            self.assertLessEqual(antes['falou'], antes['fim'] + .01)
