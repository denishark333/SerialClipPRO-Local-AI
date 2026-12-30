"""O que um celular conectado alcança do app. Fica na frente do servidor principal, só na porta da rede local.

A regra é negar: passa quem tem a chave de um aparelho conectado, e só o que está nas listas abaixo. O resto
(chaves de IA, contas, exclusões, atualização, janelas do Windows) responde que é feito no PC. Uma rota nova do
app não aparece para o celular até entrar aqui.
"""
import asyncio
import json
import re
import secrets
from http.cookies import CookieError, SimpleCookie

from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import HTMLResponse, JSONResponse, Response

from core.celular import CodigoRecusado
from core.fila import fila
from core.livre import TAMANHO_TAKE
from core.painel import painel, videos_citados
from core.plataformas import eh_link
from core.textos import tr

_ID = r'[0-9a-f]{32}'
_LEITURA = re.compile('|'.join((
    r'/', r'/assets/[\w.-]+', r'/(?:guia|ecossistema)/[\w.-]+', r'/[\w-]+\.(?:svg|png|ico)',
    r'/(?:videos|temp_clip_cache|exportados)/[^/\\]+',
    r'/api/(?:status|clips|studio-config|studio/frame-base|interface|novidades|publicacao|fila|painel|social|marca|marca/imagem|marca/perfil)',
    r'/api/(?:ia|ia/estado|transcricao|transcricao/estado|capcut/status|revisao/status|revisao/clips|revisao/cache)',
    r'/api/relatorios-curadoria/' + _ID + r'\.json',
    r'/api/revisao/clips/' + _ID + r'(?:/onda|/original|/pessoa/[0-9a-f]{16}/\d{1,5})?',
    r'/api/revisao/audios/[\w-]+',
    r'/api/video-local/[\w-]+(?:/copia)?',
    r'/api/livre(?:/cabe)?', r'/api/livre/(?:takes/' + _ID + r'|cenas/\d{1,3})/miniatura',
)))
_MUDANCAS = {
    'POST': re.compile('|'.join((
        r'/api/(?:iniciar-pipeline|stop-pipeline|gerar-preview|estimativa|studio-config|studio/planos-preview)',
        r'/api/(?:publicacao/sugerir|publicacao/salvar|exportar-selecionados|interface/erro|painel)',
        r'/api/fila/(?:itens|limpar|iniciar|pausar|parar)', r'/api/fila/itens/[\w-]+/(?:mover|repetir)',
        r'/api/revisao/clips/' + _ID + r'(?:/pessoa|/fala)?', r'/api/revisao/audios',
        r'/api/livre/(?:takes|fotos|montar|cancelar|voltar)', r'/api/livre/cenas/\d{1,3}(?:/amostra)?',
    ))),
    'PUT': re.compile(r'/api/marca(?:/imagem|/perfil)?|/api/fila/itens/[\w-]+|/api/livre/ordem'),
    # Os takes e a foto de perfil são cópias que a própria pessoa mandou; os originais continuam no celular.
    'DELETE': re.compile(r'/api/marca/perfil|/api/fila/itens/[\w-]+|/api/livre/takes(?:/' + _ID + r')?'),
}
#: O corpo não diz qual vídeo usar: na revisão de um corte, "entrada" é como o título temporário aparece na tela.
_SEM_VIDEO = re.compile(r'/api/revisao/clips/' + _ID)
#: Recebem o arquivo cru, não JSON.
_TAKE = ('POST', '/api/livre/takes')
_ENVIOS = {('PUT', '/api/marca/imagem'), ('PUT', '/api/marca/perfil'), ('POST', '/api/revisao/audios'), ('POST', '/api/livre/fotos'), _TAKE}
MAXIMO_ENVIO = 50 * 1024 * 1024
#: Um envio sem nada chegando por este tempo (s) acabou: o celular saiu da rede ou o navegador dele foi fechado.
ENVIO_PARADO = 60
MAXIMO_JSON = 2 * 1024 * 1024
_CABECALHOS = ((b'x-content-type-options', b'nosniff'), (b'x-frame-options', b'DENY'), (b'referrer-policy', b'no-referrer'))


class AparelhoDesconectado(OSError):
    """Alguém clicou em Desconectar (ou desligou o acesso) com um vídeo passando: a conexão é cortada."""
    ruido_esperado = True


def permitido(metodo, caminho):
    regra = _LEITURA if metodo in ('GET', 'HEAD') else _MUDANCAS.get(metodo)
    return regra is not None and regra.fullmatch(caminho) is not None


def usa_arquivo_do_pc(pedido, listas=False):
    """O pedido cita um arquivo que ninguém escolheu no PC? Pelo celular valem os links e os arquivos que já estão
    nos controles ou na fila, escolhidos na janela do PC; outro caminho abriria qualquer arquivo do computador."""
    arquivos = {video for video in videos_citados(pedido, listas) if video.strip() and not eh_link(video)}
    return bool(arquivos) and not arquivos <= painel.videos() | set(videos_citados(fila.status()['itens']))


class PortaDoCelular:
    def __init__(self, app, celular, endereco):
        """``endereco``: "ip:porta" desta porta, o único Host aceito (sem isso, um site poderia usar DNS rebinding)."""
        self.app, self.celular, self.endereco = app, celular, endereco
        self.aberta = True

    async def __call__(self, scope, receive, send):
        if scope['type'] != 'http':
            return
        pedido = Request(scope, receive)
        aparelho = None

        async def enviar(mensagem):
            if not self.aberta or (aparelho and not self.celular.conectado(aparelho)):
                raise AparelhoDesconectado('Aparelho desconectado')
            if mensagem['type'] == 'http.response.start':
                mensagem = {**mensagem, 'headers': [*mensagem.get('headers', ()), *_CABECALHOS]}
            await send(mensagem)

        if pedido.headers.get('host') != self.endereco:
            return await Response(status_code=421)(scope, receive, enviar)
        metodo, caminho = scope['method'], scope['path']
        # Um POST de outra página aberta no celular traria a origem dela.
        if metodo not in ('GET', 'HEAD') and pedido.headers.get('origin') != f'http://{self.endereco}':
            return await self._recusar(403, 'celular.origem')(scope, receive, enviar)
        if caminho == '/conectar':
            resposta = await self._conectar(pedido) if metodo == 'POST' else pagina_de_conexao()
            return await resposta(scope, receive, enviar)
        chave = _cookie(pedido, self.celular.cookie)
        # Com a tela bloqueada, a página ainda pede por um tempo, mas a pessoa não está mais no app.
        em_uso = 'x-fora-da-tela' not in pedido.headers
        aparelho = await run_in_threadpool(self.celular.aparelho_da_chave, chave, em_uso) if chave else None
        if aparelho is None:
            resposta = (pagina_de_conexao(401) if metodo == 'GET' and not caminho.startswith('/api/')
                        else self._recusar(401, 'celular.desconectado'))
            return await resposta(scope, receive, enviar)
        if not permitido(metodo, caminho):
            return await self._recusar(403, 'celular.so_no_pc')(scope, receive, enviar)
        if metodo in ('POST', 'PUT'):
            envio = (metodo, caminho) in _ENVIOS
            recusa, receive = await self._conferir_corpo(pedido, envio, receive)
            if recusa:
                return await recusa(scope, receive, enviar)
            if envio:
                receive = self._enquanto_conectado(receive, aparelho)
        # Para o app, o pedido chega como os da própria janela; o endereço de quem pediu (client) continua o do
        # celular, então as ações exclusivas do PC seguem recusadas também lá dentro.
        fora = {b'host', b'origin', b'referer', b'cookie'}
        cabecalhos = [(n, v) for n, v in scope['headers'] if n.lower() not in fora] + [(b'host', b'127.0.0.1')]
        await self.app({**scope, 'headers': cabecalhos}, receive, enviar)

    def _enquanto_conectado(self, receive, aparelho):
        """O ``receive`` de um arquivo chegando: acaba se alguém desconectar o celular, ou se ele parar de mandar."""
        async def receber():
            chegada = asyncio.ensure_future(receive())
            try:
                for _ in range(ENVIO_PARADO):
                    pronto, _ = await asyncio.wait({chegada}, timeout=1)
                    if not self.aberta or not self.celular.conectado(aparelho):
                        break
                    if pronto:
                        return chegada.result()
                return {'type': 'http.disconnect'}
            finally:
                chegada.cancel()
        return receber

    @staticmethod
    def _recusar(status, frase):
        return JSONResponse({'detail': tr(frase)}, status_code=status, headers={'Cache-Control': 'no-store'})

    async def _conectar(self, pedido):
        corpo = await _ler(pedido, 1024)
        try:
            lido = json.loads(corpo or b'')
            codigo, conhecido = lido['codigo'], lido.get('aparelho')
        except (ValueError, KeyError, TypeError):
            codigo, conhecido = '', None
        origem = pedido.client.host if pedido.client else ''
        try:
            chave = await run_in_threadpool(self.celular.conectar, codigo, origem, pedido.headers.get('user-agent'),
                                            _cookie(pedido, self.celular.cookie), conhecido)
        except CodigoRecusado as erro:
            return self._recusar(429 if erro.motivo == 'tentativas' else 403, f'celular.recusado_{erro.motivo}')
        resposta = JSONResponse({'aparelho': self.celular.aparelho_da_chave(chave)}, headers={'Cache-Control': 'no-store'})
        resposta.set_cookie(self.celular.cookie, chave, max_age=180 * 24 * 3600, httponly=True, samesite='strict')
        return resposta

    async def _conferir_corpo(self, pedido, envio, receive):
        """(recusa ou None, receive para o app). O corpo JSON é lido aqui e entregue de novo, igual."""
        if envio:
            tamanho = pedido.headers.get('content-length', '')
            if not tamanho.isdigit() or int(tamanho) > (TAMANHO_TAKE if (pedido.method, pedido.url.path) == _TAKE else MAXIMO_ENVIO):
                return self._recusar(413, 'celular.grande'), receive
            return None, receive
        corpo = await _ler(pedido, MAXIMO_JSON)
        if corpo is None:
            return self._recusar(413, 'celular.grande'), receive
        if corpo:
            try:
                conteudo = json.loads(corpo)
            except (ValueError, RecursionError):
                return self._recusar(400, 'celular.pedido_invalido'), receive
            caminho = pedido.url.path
            if not _SEM_VIDEO.fullmatch(caminho) and await run_in_threadpool(usa_arquivo_do_pc, conteudo, caminho == '/api/painel'):
                return self._recusar(403, 'celular.so_link'), receive
        entregue = False

        async def de_novo():
            nonlocal entregue
            if entregue:
                return await receive()
            entregue = True
            return {'type': 'http.request', 'body': corpo, 'more_body': False}
        return None, de_novo


async def _ler(pedido, maximo):
    """O corpo do pedido, ou None se passar do máximo."""
    corpo = bytearray()
    async for parte in pedido.stream():
        corpo.extend(parte)
        if len(corpo) > maximo:
            return None
    return bytes(corpo)


def _cookie(pedido, nome):
    try:
        valor = SimpleCookie(pedido.headers.get('cookie', '')).get(nome)
    except CookieError:
        return None
    return valor.value if valor else None


def pagina_de_conexao(status=200):
    """A página que o QR Code abre: troca o código pela chave e entra no app. Sem código, diz como conectar.

    O código vem depois do "#", que o navegador não envia no endereço nem guarda em log.
    """
    textos = {nome: tr(f'celular.pagina.{nome}') for nome in ('titulo', 'conectando', 'como', 'falhou')}
    marca = secrets.token_urlsafe(16)
    pagina = _PAGINA.replace('{{MARCA}}', marca).replace('{{TITULO}}', textos['titulo'])
    pagina = pagina.replace('{{TEXTOS}}', json.dumps(textos).replace('<', '\\u003c'))
    politica = (f"default-src 'none'; script-src 'nonce-{marca}'; style-src 'nonce-{marca}'; connect-src 'self'; "
                "base-uri 'none'; form-action 'none'; frame-ancestors 'none'")
    return HTMLResponse(pagina, status_code=status, headers={'Cache-Control': 'no-store', 'Content-Security-Policy': politica})


_PAGINA = """<!doctype html>
<html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Serial ClipPRO</title>
<style nonce="{{MARCA}}">
body{margin:0;min-height:100vh;display:grid;place-items:center;background:#0b0b12;color:#e2e8f0;font:16px/1.5 system-ui,sans-serif}
main{max-width:22rem;padding:2rem;text-align:center}
b{display:block;font-size:1.4rem;font-weight:900;background:linear-gradient(90deg,#b3ff33,#9333ea,#00ffff);-webkit-background-clip:text;background-clip:text;color:transparent}
h1{font-size:1.15rem;margin:1.5rem 0 .5rem}p{margin:0;color:#94a3b8}
</style></head>
<body><main><b>Serial ClipPRO</b><h1>{{TITULO}}</h1><p id="texto" role="status"></p></main>
<script nonce="{{MARCA}}">
const textos = {{TEXTOS}}, texto = document.getElementById('texto');
const codigo = location.pathname === '/conectar' ? location.hash.slice(1) : '';
history.replaceState(null, '', location.pathname);
// Só o identificador, que não abre nada: evita repetir este celular na lista do PC.
const LEMBRADO = 'clippro_aparelho';
let aparelho = null;
try { aparelho = localStorage.getItem(LEMBRADO); } catch { /* aba privada */ }
texto.textContent = codigo ? textos.conectando : textos.como;
if (codigo) fetch('/conectar', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ codigo, aparelho }) })
  .then(async resposta => {
    const dados = await resposta.json();
    if (!resposta.ok) { texto.textContent = dados.detail; return; }
    try { localStorage.setItem(LEMBRADO, dados.aparelho); } catch { /* aba privada */ }
    location.replace('/');
  })
  .catch(() => { texto.textContent = textos.falhou; });
</script></body></html>"""
