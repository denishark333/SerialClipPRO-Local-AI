"""Conta do ChatGPT na curadoria: login no navegador e pedidos que usam o plano da própria pessoa, sem API Key.

Segue o fluxo da OpenAI para apps de código aberto (developers.openai.com/siwc/token-sharing-open-source): o
navegador abre a página dela, a pessoa entra e autoriza, e a resposta volta para um endereço deste PC. A senha nunca
passa pelo app. O que renova o acesso fica num arquivo cifrado pelo Windows; o acesso em si, que dura uma hora, só
na memória. Nenhum dos dois vai para log, relatório ou tela.
"""
import base64
import hashlib
import json
import os
import re
import secrets
import threading
import time
import uuid
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlencode, urlsplit

import httpx

from core import cofre, registro
from core.config import DATA_DIR
from core.provedores import ErroProvedor
from core.textos import tr

NOME = 'ChatGPT'
ID = 'chatgpt'
ARQUIVO = DATA_DIR / 'conta_chatgpt.bin'
EMISSOR = 'https://auth.openai.com'
URL_API = 'https://api.openai.com/v1'
PERMISSAO = 'chatgpt.tokens.use.direct'
ESCOPOS = f'openid profile email offline_access resource.invoke {PERMISSAO}'
#: Porta preferida do retorno; ocupada, vale outra livre (a OpenAI só deixa mudar a porta).
PORTA = 1455
ESPERA_LOGIN = 600
#: Renova o acesso quando falta menos que isto (s) para vencer.
FOLGA_ACESSO = 300

_trava = threading.RLock()
_acesso = {'token': '', 'vence': 0.0}
#: Modelos que recusaram o schema no modo rígido: os pedidos seguintes já vão no flexível.
_sem_modo_rigido = set()


def _http(timeout=60):
    return httpx.Client(timeout=timeout, follow_redirects=False)


# ---------------------------------------------------------------- o que fica guardado
def _ler():
    try:
        return json.loads(cofre.decifrar(ARQUIVO.read_bytes()))
    except FileNotFoundError:
        return {}
    except (OSError, ValueError, cofre.ErroCofre) as erro:
        registro.aviso('ia', f'{NOME}: não foi possível abrir a conta guardada ({type(erro).__name__}).')
        return {}


def _guardar(dados):
    ARQUIVO.parent.mkdir(parents=True, exist_ok=True)
    temporario = ARQUIVO.with_name(f'{ARQUIVO.name}.{uuid.uuid4().hex}.tmp')
    try:
        temporario.write_bytes(cofre.cifrar(json.dumps(dados).encode('utf-8')))
        os.replace(temporario, ARQUIVO)
    finally:
        temporario.unlink(missing_ok=True)


def conectado():
    return bool(_ler().get('renovacao'))


def modelos():
    """Os modelos que a conta oferece, na ordem da OpenAI: [{'id', 'nome'}]."""
    return _ler().get('modelos') or []


# ---------------------------------------------------------------- erros
def _detalhes(resposta):
    """(código, texto) de um erro, nos formatos que a OpenAI documenta."""
    try:
        dados = json.loads(resposta.text)
    except ValueError:
        return '', resposta.text
    if not isinstance(dados, dict):
        return '', ''
    erro = dados.get('error')
    if isinstance(erro, dict):
        return str(erro.get('code') or erro.get('type') or ''), f"{erro.get('message') or ''} {erro.get('param') or ''}".strip()
    return str(erro or ''), str(dados.get('error_description') or dados.get('detail') or '')


def _tipo(status, codigo):
    if codigo == 'subscription_sharing_usage_limit_exceeded':
        return 'limite_plano'
    if status == 401 or codigo == 'subscription_sharing_invalid_user':
        return 'login'
    if status >= 500 or codigo in ('subscription_sharing_usage_unavailable', 'subscription_sharing_user_unavailable', 'server_error'):
        return 'lotado'
    if status == 403 or codigo == 'subscription_sharing_user_not_eligible':
        return 'sem_plano'
    if status == 429 or codigo == 'rate_limit_exceeded':
        return 'limite'
    return 'modelo' if status == 404 or codigo == 'model_not_found' else 'recusou'


def _erro(tipo, modelo='', status=0, codigo='', texto='', esperar=None):
    detalhe = ' '.join(f'{codigo} {texto}'.split())
    if _acesso['token']:
        detalhe = detalhe.replace(_acesso['token'], '***')
    registro.atividade('ia', f'{NOME}: {tipo} (HTTP {status}, modelo {modelo or "-"}). {detalhe[:300]}')
    return ErroProvedor(tipo, NOME, modelo, status, detalhe[:300], esperar)


# ---------------------------------------------------------------- acesso
def _pedir_tokens(**campos):
    try:
        with _http() as http:
            return http.post(f'{EMISSOR}/api/accounts/oauth/token', data={'resource': URL_API, **campos})
    except httpx.TransportError as erro:
        raise _erro('conexao', texto=type(erro).__name__) from erro


def _lembrar_acesso(tokens):
    _acesso.update(token=tokens['access_token'], vence=time.time() + float(tokens.get('expires_in') or 0))


def acesso(renovar=False):
    """O token de acesso, renovado quando preciso. Uma renovação por vez: cada uma troca o token que renova."""
    with _trava:
        if not renovar and _acesso['token'] and _acesso['vence'] - time.time() > FOLGA_ACESSO:
            return _acesso['token']
        conta = _ler()
        if not conta.get('renovacao'):
            raise _erro('login')
        resposta = _pedir_tokens(grant_type='refresh_token', client_id=conta['cliente_id'], refresh_token=conta['renovacao'])
        if resposta.status_code != 200:
            codigo, texto = _detalhes(resposta)
            if resposta.status_code >= 500 or resposta.status_code == 429:
                raise _erro('lotado', status=resposta.status_code, codigo=codigo, texto=texto)
            # O token que renova não serve mais (30 dias sem uso, ou a pessoa desconectou): só um novo login resolve.
            _esquecer_tokens(conta)
            raise _erro('login', status=resposta.status_code, codigo=codigo, texto=texto)
        tokens = resposta.json()
        _guardar({**conta, 'renovacao': tokens.get('refresh_token') or conta['renovacao']})
        _lembrar_acesso(tokens)
        return _acesso['token']


def _esquecer_tokens(conta):
    """Sai da conta neste PC; o registro do app na OpenAI continua valendo para o próximo login."""
    _acesso.update(token='', vence=0.0)
    _guardar({k: conta[k] for k in ('maquina', 'cliente_id') if conta.get(k)})


def sair():
    """Cancela a autorização na OpenAI, se der, e apaga a conta deste PC."""
    with _trava:
        conta = _ler()
        if conta.get('renovacao'):
            try:
                with _http(15) as http:
                    http.post(f'{EMISSOR}/api/accounts/oauth/revoke', data={
                        'token': conta['renovacao'], 'token_type_hint': 'refresh_token', 'client_id': conta['cliente_id']})
            except httpx.TransportError as erro:
                registro.aviso('ia', f'{NOME}: conta apagada do PC, mas sem confirmar na OpenAI ({type(erro).__name__}).')
        if conta:
            _esquecer_tokens(conta)


# ---------------------------------------------------------------- modelos da conta
def _buscar_modelos(token):
    try:
        with _http() as http:
            resposta = http.get(f'{URL_API}/models', headers={'Authorization': f'Bearer {token}'})
    except httpx.TransportError as erro:
        raise _erro('conexao', texto=type(erro).__name__) from erro
    if resposta.status_code != 200:
        codigo, texto = _detalhes(resposta)
        raise _erro(_tipo(resposta.status_code, codigo), status=resposta.status_code, codigo=codigo, texto=texto)
    lista = [{'id': m['slug'], 'nome': m.get('display_name') or m['slug']}
             for m in resposta.json().get('models', []) if m.get('visibility') == 'list' and m.get('slug')]
    if not lista:
        raise _erro('sem_plano', texto='a conta não oferece nenhum modelo')
    return lista


def atualizar_modelos():
    """Consulta a lista da conta, que muda com o tempo e com o plano. Não gasta o limite de uso."""
    lista = _buscar_modelos(acesso())
    with _trava:
        _guardar({**_ler(), 'modelos': lista})
    return lista


# ---------------------------------------------------------------- login
def _b64(dados):
    return base64.urlsafe_b64encode(dados).rstrip(b'=').decode('ascii')


def _de_b64(texto):
    return base64.urlsafe_b64decode(texto + '=' * (-len(texto) % 4))


#: Começo fixo de um resumo SHA-256 numa assinatura RS256 (RFC 8017).
_PREFIXO_SHA256 = bytes.fromhex('3031300d060960864801650304020105000420')


def conferir_identidade(token, cliente_id, nonce):
    """Confere a assinatura e os dados do token de identidade; devolve o identificador da conta."""
    try:
        cabeca, corpo, assinatura = token.split('.')
        topo, dados = json.loads(_de_b64(cabeca)), json.loads(_de_b64(corpo))
        with _http(30) as http:
            chaves = http.get(f'{EMISSOR}/.well-known/jwks.json').json()['keys']
        chave = next(k for k in chaves if k.get('kid') == topo['kid'])
        n, e = (int.from_bytes(_de_b64(chave[campo]), 'big') for campo in 'ne')
        tamanho = (n.bit_length() + 7) // 8
        resumo = _PREFIXO_SHA256 + hashlib.sha256(f'{cabeca}.{corpo}'.encode('ascii')).digest()
        esperado = b'\x00\x01' + b'\xff' * (tamanho - len(resumo) - 3) + b'\x00' + resumo
        publico = dados['aud'] if isinstance(dados['aud'], list) else [dados['aud']]
        certo = (topo['alg'] == 'RS256'
                 and pow(int.from_bytes(_de_b64(assinatura), 'big'), e, n).to_bytes(tamanho, 'big') == esperado
                 and dados['iss'] == EMISSOR and cliente_id in publico and dados['exp'] > time.time()
                 and secrets.compare_digest(str(dados['nonce']).encode(), nonce.encode()))
        conta = dados['sub']
    except httpx.TransportError as erro:
        raise _erro('conexao', texto=type(erro).__name__) from erro
    except (ValueError, KeyError, TypeError, StopIteration, OverflowError) as erro:
        raise _erro('entrada', texto=f'identidade ilegível ({type(erro).__name__})') from erro
    if not certo:
        raise _erro('entrada', texto='a identidade devolvida não confere')
    return conta


class _Servidor(ThreadingHTTPServer):
    # No Windows, reaproveitar o endereço deixaria dividir a porta com outro programa, que receberia a volta do login.
    allow_reuse_address = False
    daemon_threads = True
    estado, volta = '', None


class _Retorno(BaseHTTPRequestHandler):
    """Recebe a volta do navegador. Só vale a que traz o ``state`` deste login."""

    timeout = 5  # o navegador abre conexões de reserva, que não mandam nada

    def do_GET(self):
        partes = urlsplit(self.path)
        dados = {k: v[0] for k, v in parse_qs(partes.query).items()}
        certo = partes.path == '/auth/callback' and secrets.compare_digest(
            dados.get('state', '').encode(), self.server.estado.encode())
        texto = tr('chatgpt.pagina_pronta' if certo and 'code' in dados else 'chatgpt.pagina_falhou')
        pagina = ('<!doctype html><meta charset="utf-8"><title>Serial ClipPRO</title>'
                  '<body style="background:#0a0712;color:#e2e8f0;font:18px system-ui;display:grid;place-items:center;height:90vh">'
                  f'<p>{texto}</p>').encode()
        self.send_response(200 if certo else 404)
        self.send_header('Content-Type', 'text/html; charset=utf-8')
        self.send_header('Content-Length', str(len(pagina)))
        self.end_headers()
        self.wfile.write(pagina)
        if certo:
            self.server.volta = dados

    def log_message(self, *_):
        """O endereço de retorno leva o código do login: não vai para log nenhum."""


class Entrada:
    """Um login em andamento, à parte. ``situacao``: esperando, pronto ou erro (com a frase em ``mensagem``)."""

    def __init__(self):
        self.situacao, self.mensagem = 'esperando', ''
        self._cancelada = threading.Event()
        self._tarefa = threading.Thread(target=self._rodar, name='login-chatgpt', daemon=True)

    def iniciar(self):
        self._tarefa.start()
        return self

    def cancelar(self):
        self._cancelada.set()

    def _rodar(self):
        try:
            self._entrar()
            if not self._cancelada.is_set():
                self.situacao = 'pronto'
        except ErroProvedor as erro:
            self.mensagem, self.situacao = str(erro), 'erro'
        except Exception as erro:
            registro.aviso('ia', f'{NOME}: o login falhou ({type(erro).__name__}).')
            self.mensagem, self.situacao = tr('provedor.entrada', nome=NOME), 'erro'

    def _entrar(self, repetindo=False):
        conta = _ler()
        conta.setdefault('maquina', f'urn:uuid:{uuid.uuid4()}')
        estado, nonce, verificador = (secrets.token_urlsafe(48) for _ in range(3))
        conhecido = conta.get('cliente_id')
        volta, endereco = self._abrir_navegador(conta['maquina'], conhecido, estado, nonce, verificador)
        if volta is None:
            return
        if 'code' not in volta:
            raise _erro('nao_autorizado', codigo=volta.get('error', ''))
        cliente_id = volta.get('client_id') or conhecido
        if not cliente_id or (conhecido and cliente_id != conhecido):
            raise _erro('entrada', texto='registro do app ausente ou diferente do pedido')
        # O registro vale mesmo se a troca falhar: a OpenAI manda reaproveitá-lo no login seguinte.
        with _trava:
            _guardar({**_ler(), 'maquina': conta['maquina'], 'cliente_id': cliente_id})
        resposta = _pedir_tokens(grant_type='authorization_code', client_id=cliente_id, code=volta['code'],
                                 code_verifier=verificador, redirect_uri=endereco)
        if resposta.status_code != 200:
            codigo, texto = _detalhes(resposta)
            if codigo == 'invalid_grant' and not repetindo:
                registro.aviso('ia', f'{NOME}: a OpenAI recusou o código do login; abrindo a página mais uma vez.')
                self._entrar(repetindo=True)
                return
            raise _erro('entrada', status=resposta.status_code, codigo=codigo, texto=texto)
        tokens = resposta.json()
        identidade = conferir_identidade(tokens['id_token'], cliente_id, nonce)
        if PERMISSAO not in str(tokens.get('scope') or '').split():
            raise _erro('sem_plano', texto='login sem a permissão de usar o plano')
        oferecidos = _buscar_modelos(tokens['access_token'])
        with _trava:
            if self._cancelada.is_set():
                return
            _guardar({'maquina': conta['maquina'], 'cliente_id': cliente_id, 'conta': identidade,
                      'renovacao': tokens['refresh_token'], 'modelos': oferecidos})
            _lembrar_acesso(tokens)

    def _abrir_navegador(self, maquina, conhecido, estado, nonce, verificador):
        """Abre a página da OpenAI e espera a volta: (dados, endereço), ou (None, '') se a pessoa cancelou no app."""
        try:
            servidor = _Servidor(('127.0.0.1', PORTA), _Retorno)
        except OSError:
            servidor = _Servidor(('127.0.0.1', 0), _Retorno)
        with servidor:
            servidor.estado, servidor.timeout = estado, 0.5
            endereco = f'http://127.0.0.1:{servidor.server_port}/auth/callback'
            pedido = {'client_id': conhecido or 'dynamic_agent_client', 'ext_agent_host_id': maquina,
                      'response_type': 'code', 'redirect_uri': endereco, 'scope': ESCOPOS, 'resource': URL_API,
                      'state': estado, 'nonce': nonce, 'code_challenge_method': 'S256',
                      'code_challenge': _b64(hashlib.sha256(verificador.encode('ascii')).digest())}
            if not conhecido:
                pedido['agent_name_hint'] = 'Serial ClipPRO'
            if not webbrowser.open(f'{EMISSOR}/api/accounts/authorize?{urlencode(pedido)}'):
                raise _erro('navegador')
            limite = time.monotonic() + ESPERA_LOGIN
            while servidor.volta is None:
                if self._cancelada.is_set():
                    return None, ''
                if time.monotonic() > limite:
                    raise _erro('demorou')
                servidor.handle_request()
            return servidor.volta, endereco


# ---------------------------------------------------------------- pedidos
class Cliente:
    """Pedidos à Responses API com o plano da pessoa, com a interface que o app usa do Ollama."""

    def __init__(self, timeout=180, transporte=None):
        self._http = httpx.Client(timeout=timeout, transport=transporte, follow_redirects=False)

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.fechar()

    def fechar(self):
        self._http.close()

    def chat(self, model, messages, format=None, options=None, think=None):  # noqa: A002 - nomes do cliente do Ollama
        """Como ``ollama.Client.chat``. Este caminho da OpenAI não aceita temperatura nem limite de resposta."""
        corpo = {'model': model, 'store': False, 'stream': True,
                 'input': [{'role': m['role'], 'content': m['content']} for m in messages if m['role'] != 'system']}
        instrucoes = '\n\n'.join(m['content'] for m in messages if m['role'] == 'system')
        if instrucoes:
            corpo['instructions'] = instrucoes
        if format:
            corpo['text'] = self._formato(format, model not in _sem_modo_rigido)
        token, renovou = acesso(), False
        while True:
            try:
                status, conteudo = self._enviar(corpo, model, token)
            except httpx.TransportError as erro:
                raise _erro('conexao', model, texto=type(erro).__name__) from erro
            if status == 200:
                if not conteudo:
                    raise _erro('sem_resposta', model, 200)
                return {'message': {'content': conteudo}}
            if status == 401 and not renovou:
                token, renovou = acesso(renovar=True), True
            elif status == 400 and corpo.get('text', {}).get('format', {}).get('strict'):
                # O modo rígido não aceita todo schema. No flexível, a validação do app continua a mesma.
                _sem_modo_rigido.add(model)
                corpo['text'] = self._formato(format, False)
            else:
                codigo, texto, esperar = conteudo
                raise _erro(_tipo(status, codigo), model, status, codigo, texto, esperar)

    @staticmethod
    def _formato(schema, rigido):
        return {'format': {'type': 'json_schema', 'name': 'resposta', 'strict': rigido,
                           'schema': {**schema, 'additionalProperties': False} if rigido else schema}}

    def _enviar(self, corpo, modelo, token):
        """(200, texto) ou (status, (código, texto, espera)). Só vale a resposta que termina com response.completed."""
        texto = []
        with self._http.stream('POST', f'{URL_API}/responses', json=corpo,
                               headers={'Authorization': f'Bearer {token}'}) as resposta:
            if resposta.status_code != 200:
                resposta.read()
                espera = resposta.headers.get('retry-after', '')
                return resposta.status_code, (*_detalhes(resposta),
                                              float(espera) if re.fullmatch(r'\d+(\.\d+)?', espera) else None)
            for linha in resposta.iter_lines():
                if not linha.startswith('data:'):
                    continue
                try:
                    evento = json.loads(linha[5:])
                except ValueError:
                    continue
                tipo = evento.get('type')
                if tipo == 'response.output_text.delta':
                    texto.append(evento.get('delta') or '')
                elif tipo == 'response.completed':
                    return 200, ''.join(texto)
                elif tipo == 'response.incomplete':
                    motivo = (evento.get('response') or {}).get('incomplete_details') or {}
                    raise _erro('sem_resposta', modelo, 200, tipo, str(motivo.get('reason') or ''))
                elif tipo in ('response.failed', 'error'):
                    erro = (evento.get('response') or {}).get('error') or evento
                    codigo = str(erro.get('code') or '')
                    raise _erro(_tipo(200, codigo), modelo, 200, codigo, str(erro.get('message') or ''))
        raise _erro('conexao', modelo, 200, texto='a resposta terminou sem confirmação')
