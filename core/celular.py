"""Quem pode usar o app pelo celular: o código do QR Code e os aparelhos conectados.

O QR Code leva um código de uso único, válido por 2 minutos. O celular troca o código por uma chave só dele,
num cookie que a página não consegue ler. Aqui fica guardado apenas o hash da chave: quem ler este arquivo não
consegue entrar. A porta de rede fica em core/servidor_celular.py e o que o celular alcança, em api/porta_celular.py.
"""
import hashlib
import hmac
import json
import os
import secrets
import threading
import time
import uuid

from core import registro
from core.config import DATA_DIR

CONFIG_PATH = DATA_DIR / 'config_celular.json'
#: Duração do código do QR Code, em segundos.
VALIDADE_CODIGO = 120
#: Códigos errados que um endereço pode tentar por minuto.
MAXIMO_TENTATIVAS = 10
MAXIMO_APARELHOS = 10
#: Pediu algo há menos que isto (s): está com o app aberto agora (a página consulta o PC a cada segundo).
RECENTE = 10


class CodigoRecusado(Exception):
    """O código não vale. ``motivo``: 'codigo' (errado, vencido ou já usado) ou 'tentativas'."""

    def __init__(self, motivo):
        super().__init__(motivo)
        self.motivo = motivo


def _hash(segredo):
    return hashlib.sha256(segredo.encode('utf-8', 'replace')).hexdigest()


def nome_do_aparelho(agente):
    """Nome curto a partir do que o navegador informa: "iPhone · Safari", "Android · Chrome"."""
    agente = str(agente or '')
    aparelho = next((nome for marca, nome in (('iPhone', 'iPhone'), ('iPad', 'iPad'), ('Android', 'Android'),
                                              ('Windows', 'Windows'), ('Macintosh', 'Mac'), ('Linux', 'Linux')) if marca in agente), '')
    navegador = next((nome for marca, nome in (('SamsungBrowser', 'Samsung Internet'), ('Edg', 'Edge'), ('OPR', 'Opera'),
                                               ('Firefox', 'Firefox'), ('FxiOS', 'Firefox'), ('CriOS', 'Chrome'),
                                               ('Chrome', 'Chrome'), ('Safari', 'Safari')) if marca in agente), '')
    return ' · '.join(filter(None, (aparelho, navegador)))


def _aparelho_valido(item):
    return (isinstance(item, dict) and all(isinstance(item.get(c), str) and item[c] for c in ('id', 'hash'))
            and isinstance(item.get('nome'), str) and isinstance(item.get('criado'), (int, float)))


class Celular:
    def __init__(self, caminho=CONFIG_PATH):
        self.caminho = caminho
        self._lock = threading.RLock()
        self._codigo = None  # (hash, quando vence)
        self._tentativas = {}
        self._vistos = {}
        self._dados = self._ler()

    # --- O que fica guardado ---
    def _ler(self):
        try:
            lido = json.loads(self.caminho.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            lido = {}
        lido = lido if isinstance(lido, dict) else {}
        identificador = lido.get('id')
        aparelhos = lido.get('aparelhos')
        return {'id': identificador if isinstance(identificador, str) and identificador.isalnum() else secrets.token_hex(4),
                'ligado': lido.get('ligado') is True,
                'endereco': lido['endereco'] if isinstance(lido.get('endereco'), str) else None,
                'porta': lido['porta'] if type(lido.get('porta')) is int else None,
                'aparelhos': [a for a in aparelhos if _aparelho_valido(a)] if isinstance(aparelhos, list) else []}

    def _salvar(self):
        self.caminho.parent.mkdir(parents=True, exist_ok=True)
        temporario = self.caminho.with_name(f'{self.caminho.name}.{uuid.uuid4().hex}.tmp')
        try:
            temporario.write_text(json.dumps(self._dados, ensure_ascii=False), encoding='utf-8')
            os.replace(temporario, self.caminho)
        finally:
            temporario.unlink(missing_ok=True)

    def _mudar(self, **campos):
        with self._lock:
            if any(self._dados[campo] != valor for campo, valor in campos.items()):
                anterior, self._dados = self._dados, {**self._dados, **campos}
                try:
                    self._salvar()
                except OSError:
                    self._dados = anterior
                    raise

    @property
    def ligado(self):
        return self._dados['ligado']

    @property
    def endereco(self):
        """O endereço que a pessoa escolheu; None: o da conexão em uso."""
        return self._dados['endereco']

    @property
    def porta(self):
        return self._dados['porta']

    @property
    def cookie(self):
        # O nome leva o identificador deste app: o cookie vale para o endereço inteiro, em qualquer porta, e dois
        # apps no mesmo PC (o instalado e o de desenvolvimento) não podem apagar o do outro.
        return f"clippro_{self._dados['id']}"

    def ligar(self, ligado):
        self._mudar(ligado=bool(ligado))
        if not ligado:
            self.cancelar_codigo()

    def preferir(self, endereco):
        self._mudar(endereco=endereco)

    def lembrar_porta(self, porta):
        self._mudar(porta=porta)

    # --- Código do QR Code ---
    def novo_codigo(self):
        """Código novo; o anterior deixa de valer."""
        codigo = secrets.token_urlsafe(16)
        with self._lock:
            self._codigo = (_hash(codigo), time.monotonic() + VALIDADE_CODIGO)
        return codigo

    def cancelar_codigo(self):
        with self._lock:
            self._codigo = None

    def segundos_do_codigo(self):
        """Quanto o código ainda vale; 0: não há código, ele venceu ou já foi usado."""
        with self._lock:
            return max(0, round(self._codigo[1] - time.monotonic())) if self._codigo else 0

    def _contar_tentativa(self, origem):
        agora = time.monotonic()
        self._tentativas = {o: recentes for o, quando in self._tentativas.items()
                            if (recentes := [q for q in quando if agora - q < 60])}
        if len(self._tentativas.get(origem, ())) >= MAXIMO_TENTATIVAS:
            raise CodigoRecusado('tentativas')
        self._tentativas.setdefault(origem, []).append(agora)

    def conectar(self, codigo, origem='', agente='', chave_atual=None, conhecido=None):
        """Troca o código do QR Code pela chave do aparelho. A chave só aparece aqui, uma vez.

        ``chave_atual``: a que o celular já tinha. Se ainda vale, continua a mesma, e ele não aparece duas vezes na lista.
        ``conhecido``: o identificador que a página dele lembra, para quando o navegador não manda a chave (o Safari, ao
        abrir o link pela câmera): a chave nova entra no lugar da anterior.
        """
        with self._lock:
            self._contar_tentativa(origem)
            esperado, vence = self._codigo or ('', 0)
            if not hmac.compare_digest(_hash(str(codigo or '')), esperado) or time.monotonic() > vence:
                raise CodigoRecusado('codigo')
            self._tentativas.pop(origem, None)
            if self.aparelho_da_chave(chave_atual):
                self._codigo = None
                return chave_atual
            chave = secrets.token_urlsafe(32)
            anterior = next((a for a in self._dados['aparelhos'] if a['id'] == conhecido), None)
            aparelho = {'id': anterior['id'] if anterior else uuid.uuid4().hex, 'nome': nome_do_aparelho(agente),
                        'hash': _hash(chave), 'criado': time.time()}
            # A lista guarda a ordem de chegada. Cheio, sai o que está há mais tempo sem usar; na mesma hora, o que chegou antes.
            outros = [a for a in self._dados['aparelhos'] if a is not anterior]
            while len(outros) >= MAXIMO_APARELHOS:
                outros.remove(min(outros, key=self._uso))
            self._mudar(aparelhos=[*outros, aparelho])
            self._codigo = None
            self._vistos[aparelho['id']] = time.time()
        registro.atividade('celular', f"Aparelho conectado: {aparelho['nome'] or 'sem nome'}")
        return chave

    # --- Aparelhos ---
    def _uso(self, aparelho):
        return self._vistos.get(aparelho['id'], aparelho.get('visto', aparelho['criado']))

    def aparelho_da_chave(self, chave, em_uso=True):
        """Identificador do aparelho dono da chave, ou None. ``em_uso``: anota que ele está com o app aberto agora."""
        if not chave:
            return None
        procurado = _hash(chave)
        with self._lock:
            dono = next((a for a in self._dados['aparelhos'] if hmac.compare_digest(a['hash'], procurado)), None)
            if dono is None:
                return None
            if not em_uso:
                return dono['id']
            agora = time.time()
            self._vistos[dono['id']] = agora
            # No arquivo, uma vez por hora basta: é só a data mostrada na lista depois de reabrir o app.
            if agora - dono.get('visto', 0) > 3600:
                dono['visto'] = agora
                try:
                    self._salvar()
                except OSError as erro:
                    registro.aviso('arquivos', f'Celular: último uso não salvo: {erro}')
            return dono['id']

    def conectado(self, identificador):
        return any(a['id'] == identificador for a in self._dados['aparelhos'])

    def desconectar(self, identificador):
        """A chave deixa de valer na hora. Devolve se o aparelho existia."""
        with self._lock:
            restantes = [a for a in self._dados['aparelhos'] if a['id'] != identificador]
            existia = len(restantes) < len(self._dados['aparelhos'])
            self._mudar(aparelhos=restantes)
            self._vistos.pop(identificador, None)
            return existia

    def aparelhos(self):
        with self._lock:
            agora = time.time()
            return [{'id': a['id'], 'nome': a['nome'], 'criado': a['criado'], 'visto': self._uso(a),
                     'agora': agora - self._vistos.get(a['id'], 0) < RECENTE} for a in self._dados['aparelhos']]


celular = Celular()
