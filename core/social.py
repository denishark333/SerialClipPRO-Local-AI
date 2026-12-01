"""Atalhos oficiais; não autentica nem publica em nome do usuário."""
import json
import threading
import uuid
from core.textos import tr
from typing import Literal
from pydantic import BaseModel, Field
from core.config import DATA_DIR

PORTAIS = {
    'instagram': ('Instagram', 'https://www.instagram.com/'),
    'tiktok': ('TikTok', 'https://www.tiktok.com/tiktokstudio/upload'),
    'youtube': ('YouTube / Shorts', 'https://studio.youtube.com/'),
    'twitch': ('Twitch', 'https://dashboard.twitch.tv/'),
    'kick': ('Kick', 'https://dashboard.kick.com/'),
}
CONFIG_PATH = DATA_DIR / 'social_canais.json'
# Cookie que cada site grava só com conta logada (conferido no perfil do app e, na Kick, também numa visita
# sem login, que não grava session_token). Indica sessão salva, não garante que o site ainda a aceite.
COOKIES_DE_SESSAO = {
    'youtube': ('https://www.youtube.com', {'LOGIN_INFO', 'SAPISID'}),
    'tiktok': ('https://www.tiktok.com', {'sessionid'}),
    'instagram': ('https://www.instagram.com', {'sessionid'}),
    'twitch': ('https://www.twitch.tv', {'auth-token'}),
    'kick': ('https://kick.com', {'session_token'}),
}
lock = threading.RLock()


class Canal(BaseModel):
    plataforma: Literal['instagram', 'tiktok', 'youtube', 'twitch', 'kick']
    nome: str = Field(default='', max_length=100)


def canais():
    with lock:
        try:
            return json.loads(CONFIG_PATH.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            return {}


def salvar(canal):
    with lock:
        dados = canais()
        dados[canal.plataforma] = canal.nome.strip()
        CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
        temp = CONFIG_PATH.with_suffix('.' + uuid.uuid4().hex + '.tmp')
        try:
            temp.write_text(json.dumps(dados, ensure_ascii=False), encoding='utf-8')
            temp.replace(CONFIG_PATH)
        finally:
            temp.unlink(missing_ok=True)
        return dados


class DesktopSocial:
    def __init__(self):
        self._windows = {}
        self._lock = threading.Lock()

    def selecionar_video(self):
        import webview
        selected = webview.windows[0].create_file_dialog(
            webview.FileDialog.OPEN, allow_multiple=False,
            file_types=(f"{tr('seletor.videos')} (*.mp4;*.mkv;*.mov;*.avi;*.webm;*.m4v;*.ts;*.flv)", f"{tr('seletor.todos')} (*.*)"),
        )
        return {'caminho': selected[0] if selected else ''}

    def abrir_doacao(self, metodo):
        import webbrowser
        links = {
            'pix': 'https://livepix.gg/serialhealer',
            'paypal': 'https://www.paypal.com/donate/?business=6KXEQHVYHLLQ8&no_recurring=0&item_name=Host%2FVPS&currency_code=BRL',
        }
        if metodo not in links:
            raise ValueError(tr('social.metodo'))
        return webbrowser.open(links[metodo])

    def abrir_releases(self, url=''):
        """Página de Releases no navegador; só aceita páginas do próprio repositório."""
        import webbrowser
        from core.atualizacao import URL_RELEASES
        return webbrowser.open(url if str(url).startswith(URL_RELEASES + '/') else URL_RELEASES)

    def salvar_corte(self, nome):
        from pathlib import Path
        import shutil
        import webview
        from core.config import PASTA_DESTINO
        if not isinstance(nome, str) or Path(nome).name != nome or any(c in nome for c in '/\\:') or not nome.lower().endswith('.mp4'):
            raise ValueError(tr('galeria.nome_invalido'))
        raiz = Path(PASTA_DESTINO).resolve()
        origem = (raiz / nome).resolve()
        if origem.parent != raiz or not origem.is_file():
            raise ValueError(tr('galeria.nao_encontrado'))
        destino = webview.windows[0].create_file_dialog(webview.FileDialog.SAVE,
            save_filename=nome, file_types=('Video MP4 (*.mp4)',))
        if not destino:
            return {'cancelado': True}
        caminho = Path(destino if isinstance(destino, str) else destino[0])
        if caminho.resolve() != origem:
            shutil.copy2(origem, caminho)
        return {'cancelado': False, 'caminho': str(caminho)}

    def abrir_rede(self, plataforma, externo=False):
        if plataforma not in PORTAIS:
            raise ValueError(tr('social.plataforma'))
        nome, url = PORTAIS[plataforma]
        if externo:
            import webbrowser
            webbrowser.open(url)
            return True
        import webview
        with self._lock:
            window = self._windows.get(plataforma)
            if window and window in webview.windows:
                window.show()
                window.restore()
            else:
                # Sites terceiros não recebem a ponte Python do aplicativo.
                window = webview.create_window(nome + ' — site oficial', url, width=1100, height=800, min_size=(800, 600))
                window.events.loaded += lambda: seletor_em_exportados(window)
                self._windows[plataforma] = window
        return True


    def sessoes(self):
        """Plataformas com conta logada no perfil do app. Lê só os nomes dos cookies, nunca os valores."""
        import webview
        return {plataforma: bool(nomes & _nomes_de_cookies(webview.windows[0], site))
                for plataforma, (site, nomes) in COOKIES_DE_SESSAO.items()}


def _nomes_de_cookies(window, site):
    """Nomes dos cookies de um site no perfil compartilhado do WebView2 (vazio se não der para ler)."""
    from threading import Semaphore
    try:
        from System import Action
        from System.Collections.Generic import List
        from System.Threading.Tasks import Task
        from Microsoft.Web.WebView2.Core import CoreWebView2Cookie
        browser = window.native.browser
        nomes, pronto = set(), Semaphore(0)

        def recebido(tarefa):
            try:
                nomes.update(c.Name for c in tarefa.Result)
            finally:
                pronto.release()

        def pedir():
            browser.webview.CoreWebView2.CookieManager.GetCookiesAsync(site).ContinueWith(
                Action[Task[List[CoreWebView2Cookie]]](recebido), browser.syncContextTaskScheduler)
        window.native.Invoke(Action(pedir))
        pronto.acquire(timeout=5)
        return nomes
    except Exception:  # noqa: BLE001 - fora do app desktop (ou sem WebView2), nenhum selo
        return set()


def _na_interface(window, funcao):
    """Chamadas ao WebView2 precisam rodar no thread da janela."""
    from System import Action
    window.native.Invoke(Action(funcao))


def seletor_em_exportados(window):
    """Quando o site pede um arquivo (o envio do YouTube, por exemplo), abre o seletor do app em Cortes_Exportados.

    Usa o protocolo de depuração do WebView2: intercepta o seletor da página e devolve o arquivo escolhido. Se algo
    aqui falhar, a interceptação não é ligada e o site abre o seletor normal do Windows, como antes.
    """
    def ligar():
        core = window.native.browser.webview.CoreWebView2
        if not getattr(window, '_seletor_ligado', False):
            def pedido(_, args):
                dados = json.loads(args.ParameterObjectAsJson)
                # O diálogo bloqueia: abre fora do thread da interface.
                threading.Thread(target=_entregar_arquivo, args=(window, core, dados), daemon=True).start()
            core.GetDevToolsProtocolEventReceiver('Page.fileChooserOpened').DevToolsProtocolEventReceived += pedido
            window._seletor_ligado = True
        core.CallDevToolsProtocolMethodAsync('Page.enable', '{}')
        core.CallDevToolsProtocolMethodAsync('Page.setInterceptFileChooserDialog', json.dumps({'enabled': True}))
    try:
        _na_interface(window, ligar)
    except Exception as erro:  # noqa: BLE001 - sem interceptação, vale o seletor do Windows
        from core import registro
        registro.aviso('app', f'Social: seletor em Exportados indisponível: {erro}')


def _entregar_arquivo(window, core, dados):
    import webview
    from pathlib import Path
    from core.config import PASTA_EXPORTADOS
    try:
        Path(PASTA_EXPORTADOS).mkdir(parents=True, exist_ok=True)
        escolhidos = window.create_file_dialog(
            webview.FileDialog.OPEN, directory=PASTA_EXPORTADOS, allow_multiple=dados.get('mode') == 'selectMultiple',
            file_types=(f"{tr('seletor.videos')} (*.mp4;*.mov;*.webm;*.m4v)", f"{tr('seletor.todos')} (*.*)"))
        if not escolhidos:
            return
        corpo = json.dumps({'files': [str(c) for c in escolhidos], 'backendNodeId': dados['backendNodeId']})
        _na_interface(window, lambda: core.CallDevToolsProtocolMethodAsync('DOM.setFileInputFiles', corpo))
    except Exception as erro:  # noqa: BLE001
        from core import registro
        registro.aviso('app', f'Social: não foi possível entregar o arquivo ao site: {erro}')
