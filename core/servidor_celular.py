"""A porta de rede por onde o celular entra: um segundo servidor, só ligado quando a pessoa ativa.

O servidor principal continua atendendo só em 127.0.0.1. Este escuta apenas no endereço da rede local escolhido,
e roda no mesmo laço de eventos do principal: uma geração iniciada pelo celular é a mesma do PC, e desligar o
acesso pelo celular não a interrompe.
"""
import asyncio
import contextlib
import socket

import uvicorn

from core import rede, registro
from core.celular import celular

PORTAS = range(8770, 8780)
#: De quanto em quanto tempo (s) conferir se o endereço do PC mudou (cabo trocado por Wi-Fi, roteador reiniciado).
INTERVALO = 10


class _Uvicorn(uvicorn.Server):
    def capture_signals(self):
        # Ctrl+C e o fechar do Windows são do servidor principal, que encerra este também.
        return contextlib.nullcontext()


def _reservar(ip, preferida):
    """Socket já preso à porta: a preferida, se livre, para o endereço salvo no celular continuar valendo."""
    for porta in dict.fromkeys(p for p in (preferida, *PORTAS) if p in PORTAS):
        sock = socket.socket()
        try:
            if hasattr(socket, 'SO_EXCLUSIVEADDRUSE'):
                sock.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
            sock.bind((ip, porta))
            return sock
        except OSError:
            sock.close()
    return None


class ServidorCelular:
    def __init__(self, dono=celular, enderecos=rede.enderecos):
        self.celular, self._enderecos = dono, enderecos
        self._app = None
        self._trava = asyncio.Lock()
        self._servidor = self._tarefa = self._porta_asgi = self._vigia = None
        #: Servidores já fechados que ainda terminam uma geração iniciada por eles.
        self._terminando = set()
        self.endereco = None
        self.erro = None
        self.enderecos = []

    @property
    def no_ar(self):
        return self._tarefa is not None and not self._tarefa.done()

    async def iniciar(self, app):
        """Com o app: se o acesso ficou ligado da última vez, volta ligado."""
        self._app, self._trava = app, asyncio.Lock()
        await self.ajustar()

    async def ligar(self, ligado):
        await asyncio.to_thread(self.celular.ligar, ligado)
        await self.ajustar()

    async def ajustar(self):
        """Deixa o servidor como deve estar agora: ligado ou não, e no endereço certo."""
        async with self._trava:
            self.enderecos = await asyncio.to_thread(self._enderecos)
            if not self.celular.ligado:
                self.erro = None
                self._parar()
                if self._vigia:
                    self._vigia.cancel()
                    self._vigia = None
                return
            ips = [e['ip'] for e in self.enderecos]
            alvo = self.celular.endereco if self.celular.endereco in ips else next(iter(ips), None)
            if not self.no_ar or self.endereco[0] != alvo:
                self._parar()
                self.erro = 'sem_rede' if alvo is None else await self._abrir(alvo)
            if self._vigia is None:
                self._vigia = asyncio.create_task(self._vigiar())

    async def _vigiar(self):
        while True:
            await asyncio.sleep(INTERVALO)
            try:
                await self.ajustar()
            except Exception as erro:  # noqa: BLE001 - a conferência seguinte tenta de novo
                registro.erro('celular', 'Falha ao conferir a rede do acesso pelo celular.', erro)

    async def _abrir(self, ip):
        from api.porta_celular import PortaDoCelular
        sock = _reservar(ip, self.celular.porta)
        if sock is None:
            return 'sem_porta'
        porta = sock.getsockname()[1]
        self._porta_asgi = PortaDoCelular(self._app, self.celular, f'{ip}:{porta}')
        self._servidor = _Uvicorn(uvicorn.Config(self._porta_asgi, lifespan='off', ws='none', log_level='warning', log_config=None,
                                                 access_log=False, proxy_headers=False, server_header=False, limit_concurrency=100))
        self._tarefa = asyncio.create_task(self._servidor.serve(sockets=[sock]))
        while not self._servidor.started and not self._tarefa.done():
            await asyncio.sleep(.01)
        if self._tarefa.done():
            registro.erro('celular', 'O acesso pelo celular não iniciou.', self._tarefa.exception())
            sock.close()
            return 'sem_porta'
        self.endereco = (ip, porta)
        await asyncio.to_thread(self.celular.lembrar_porta, porta)
        registro.atividade('celular', 'Acesso pelo celular ligado')
        return None

    def _parar(self):
        """Fecha a porta e corta quem está conectado, sem esperar uma geração que começou por aqui."""
        if self._servidor is None:
            return
        self._porta_asgi.aberta = False
        self._servidor.should_exit = True
        # A porta fecha já; o servidor só notaria no próximo passo do laço dele.
        for servidor in getattr(self._servidor, 'servers', []):
            servidor.close()
        self._terminando.add(self._tarefa)
        self._tarefa.add_done_callback(self._terminando.discard)
        self._servidor = self._tarefa = self._porta_asgi = self.endereco = None
        self.celular.cancelar_codigo()
        registro.atividade('celular', 'Acesso pelo celular desligado')

    async def encerrar(self):
        """O app está fechando: fecha a porta e espera o que começou por ela (o principal já pediu para parar)."""
        if self._vigia:
            self._vigia.cancel()
            self._vigia = None
        self._parar()
        if self._terminando:
            await asyncio.wait(self._terminando)


servidor = ServidorCelular()
