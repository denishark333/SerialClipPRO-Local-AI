import time

import httpx
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, SecretStr

from core import chatgpt, cofre, ia, motor_local, provedores, registro
from core.config import estado_lock, estado_pipeline
from core.curation import testar_servico
from core.erros import ErroEsperado
from core.provedores import PROVEDORES, ErroProvedor
from core.textos import tr

router = APIRouter(prefix='/ia')
ORDEM_PERFIL = {'Recomendado': 0, 'Leve': 1, 'Intermediário': 2, 'Experimental': 3}
#: Serviço lotado no teste de conexão: espera (s) antes da única nova tentativa.
ESPERA_NOVO_TESTE = 2
#: O login do ChatGPT em andamento, ou o último que terminou.
_login = {'entrada': None}


class EscolhaServico(BaseModel):
    """Sem ``chave``, vale a que já está guardada. SecretStr: um erro de validação não devolve a chave.

    ``endereco`` só no personalizado; nele o modelo é o nome que o serviço usa, digitado ou escolhido da lista.
    """
    provedor: str
    modelo: str
    chave: SecretStr | None = None
    endereco: str | None = None


class EnderecoProprio(BaseModel):
    endereco: str
    chave: SecretStr | None = None


class EscolhaProvedor(BaseModel):
    provedor: str


class AbrirOllama(BaseModel):
    ligado: bool


class EscolhaModelo(BaseModel):
    modelo: str


def recusar_durante_geracao(frase='ia.geracao_em_andamento'):
    """A IA de uma geração não muda no meio dela: o texto poderia sair do PC sem a pessoa esperar."""
    with estado_lock:
        if estado_pipeline.get('executando'):
            raise HTTPException(409, tr(frase))


@router.get('')
def obter():
    """IA em uso, modelos instalados no Ollama local e os serviços por API Key."""
    config = ia.carregar()
    atual = config.modelo
    try:
        instalados, online = ia.modelos_instalados(), True
    except (httpx.HTTPError, ValueError):
        instalados, online = [], False
    memoria = ia.memoria_gpu_gb()
    correspondente = next((m['nome'] for m in instalados if ia.mesmo_modelo(m['nome'], atual)), None)
    return {'modelo': atual, 'modelo_id': correspondente or atual, 'padrao': ia.PADRAO, 'ollama_online': online,
            'memoria_gpu_gb': memoria,
            'instalados': sorted((ia.descrever(m, memoria) for m in instalados),
                                 key=lambda m: (ORDEM_PERFIL.get(m['perfil_id'], len(ORDEM_PERFIL)), m['nome'])),
            'modelo_instalado': correspondente is not None,
            # None: este app não abre o Ollama (fora do Windows, sem ele instalado), e a opção não aparece.
            'abrir_ollama': config.abrir_ollama if motor_local.disponivel() else None,
            'provedor': config.provedor, 'servicos': ia.descrever_servicos(), 'servico_chave': config.servico_chave,
            'chatgpt': {**ia.descrever_chatgpt(), 'entrando': situacao_do_login()['situacao'] == 'esperando'}}


@router.get('/estado')
def estado():
    """Se a curadoria tem como rodar: o Ollama responde com o modelo escolhido, ou o serviço tem chave ou conta guardada.

    Consulta leve (só a lista de modelos, sem medir a GPU), para a interface repetir de tempos em tempos.
    O serviço não é chamado aqui: gastaria a cota da pessoa a cada consulta.
    """
    config = ia.carregar()
    if config.provedor != ia.LOCAL:
        return {'servico': ia.servico(), 'modelo': ia.modelo(), 'conta': ia.por_conta(config.provedor),
                'pronto': ia.pronto(config.provedor)}
    atual = config.modelo
    try:
        instalados = ia.modelos_instalados(timeout=2)
    except (httpx.HTTPError, ValueError):
        return {'ollama_online': False, 'modelo_instalado': False, 'modelo': atual,
                'ollama_abrindo': motor_local.abrindo()}
    return {'ollama_online': True, 'modelo': atual, 'nuvem': ia.em_nuvem(atual),
            'modelo_instalado': any(ia.mesmo_modelo(m['nome'], atual) for m in instalados)}


@router.put('')
def salvar(config: ia.ModeloLocal):
    """Usa um modelo do Ollama. As chaves dos serviços continuam guardadas."""
    recusar_durante_geracao()
    try:
        instalados = ia.modelos_instalados()
    except (httpx.HTTPError, ValueError) as erro:
        raise HTTPException(503, tr('ollama.offline_escolha')) from erro
    if not any(ia.mesmo_modelo(m['nome'], config.modelo) for m in instalados):
        raise HTTPException(422, tr('ollama.nao_instalado', modelo=config.modelo))
    ia.salvar(ia.carregar().model_copy(update={'modelo': config.modelo, 'provedor': ia.LOCAL}))
    return obter()


@router.put('/provedor')
def alternar(escolha: EscolhaProvedor):
    """Alterna entre a IA local e um serviço com chave guardada, cada um com o modelo que já tinha.

    Sem testar nada: a chave só foi guardada porque funcionou, e a geração confere a IA antes de começar.
    """
    recusar_durante_geracao()
    if escolha.provedor != ia.LOCAL:
        if escolha.provedor not in PROVEDORES:
            raise HTTPException(422, tr('provedor.desconhecido'))
        if not ia.pronto(escolha.provedor):
            falta = ('provedor.login' if ia.por_conta(escolha.provedor) else 'provedor.sem_endereco'
                     if ia.personalizado(escolha.provedor) else 'provedor.sem_chave')
            raise HTTPException(422, tr(falta, nome=PROVEDORES[escolha.provedor]['nome']))
    ia.salvar(ia.usar_provedor(ia.carregar(), escolha.provedor))
    motor_local.iniciar()  # só age com a IA local em uso e o Ollama fechado
    return obter()


@router.put('/ollama')
def abrir_ollama_junto(escolha: AbrirOllama):
    """Liga ou desliga abrir e fechar o Ollama junto com o app."""
    ia.salvar(ia.carregar().model_copy(update={'abrir_ollama': escolha.ligado}))
    motor_local.iniciar()
    return obter()


def _testar(provedor, modelo, chave=None, endereco=None):
    try:
        testar_servico(provedor, modelo, chave, endereco)
    except ErroProvedor as erro:
        if erro.tipo != 'lotado':
            raise
        time.sleep(ESPERA_NOVO_TESTE)
        testar_servico(provedor, modelo, chave, endereco)


def chave_digitada(chave):
    try:
        return cofre.limpar(chave.get_secret_value()) if chave else None
    except ValueError as erro:
        raise HTTPException(422, tr('provedor.chave_formato')) from erro


def _endereco(texto):
    try:
        return provedores.normalizar_endereco(texto)
    except ErroEsperado as erro:
        raise HTTPException(422, str(erro)) from erro


@router.put('/servico')
def usar_servico(escolha: EscolhaServico):
    """Testa a chave com o modelo escolhido; só o que funcionou é guardado e passa a valer."""
    recusar_durante_geracao()
    if ia.personalizado(escolha.provedor):
        return _usar_endereco_proprio(escolha)
    if escolha.modelo not in PROVEDORES.get(escolha.provedor, {}).get('modelos', ()):
        raise HTTPException(422, tr('provedor.desconhecido'))
    nova = chave_digitada(escolha.chave)
    try:
        _testar(escolha.provedor, escolha.modelo, nova or cofre.ler(escolha.provedor))
        if nova:
            cofre.guardar(escolha.provedor, nova)
    except ErroProvedor as erro:
        raise HTTPException(503 if erro.passageira else 422, str(erro)) from erro
    except cofre.ErroCofre as erro:
        registro.aviso('ia', str(erro))
        raise HTTPException(500, tr('provedor.cofre')) from erro
    return _ativar(escolha.provedor, escolha.modelo)


def _usar_endereco_proprio(escolha):
    """Testa o endereço, o modelo e a chave (opcional) juntos; só o que respondeu fica guardado.

    Sem chave digitada, vale a guardada, se houver. A chave antiga só é usada no mesmo endereço:
    nunca vai para um servidor novo sem a pessoa colar de novo.
    """
    modelo = escolha.modelo.strip()
    if not modelo or len(modelo) > 200 or any(c.isspace() for c in modelo):
        raise HTTPException(422, tr('provedor.modelo_invalido'))
    endereco = _endereco(escolha.endereco)
    nova = chave_digitada(escolha.chave)
    try:
        mesmo_endereco = endereco == ia.carregar().endereco
        chave = nova or (cofre.ler(escolha.provedor) if mesmo_endereco else None)
        _testar(escolha.provedor, modelo, chave, endereco)
        if nova:
            cofre.guardar(escolha.provedor, nova)
        elif not mesmo_endereco:
            cofre.apagar(escolha.provedor)
    except ErroProvedor as erro:
        raise HTTPException(503 if erro.passageira else 422, str(erro)) from erro
    except cofre.ErroCofre as erro:
        registro.aviso('ia', str(erro))
        raise HTTPException(500, tr('provedor.cofre')) from erro
    return _ativar(escolha.provedor, modelo, endereco=endereco)


@router.post('/personalizado/modelos')
def modelos_do_endereco(pedido: EnderecoProprio):
    """Os modelos que o endereço lista, para a pessoa escolher sem digitar. Não muda nada no app."""
    endereco = _endereco(pedido.endereco)
    chave = chave_digitada(pedido.chave)
    try:
        if not chave and endereco == ia.carregar().endereco:
            chave = cofre.ler('personalizado')
        with ia.cliente_do_servico('personalizado', chave, timeout=15, endereco=endereco) as cliente:
            return {'modelos': cliente.modelos()}
    except ErroProvedor as erro:
        raise HTTPException(503 if erro.passageira else 422, str(erro)) from erro
    except cofre.ErroCofre as erro:
        registro.aviso('ia', str(erro))
        raise HTTPException(500, tr('provedor.cofre')) from erro


def _ativar(provedor, modelo, **mudancas):
    config = ia.carregar()
    ia.salvar(ia.usar_provedor(config, provedor, modelos={**config.modelos, provedor: modelo}, **mudancas))
    return obter()


def _voltar_para_local(provedor):
    """Se o serviço que saiu estava em uso, a curadoria volta para a IA local."""
    config = ia.carregar()
    if config.provedor == provedor:
        ia.salvar(config.model_copy(update={'provedor': ia.LOCAL}))
    return obter()


@router.post('/chatgpt/login')
def entrar_no_chatgpt():
    """Abre a página da OpenAI no navegador; a tela acompanha pelo GET. Um login novo cancela o anterior."""
    recusar_durante_geracao()
    cancelar_login()
    _login['entrada'] = chatgpt.Entrada().iniciar()
    return situacao_do_login()


@router.get('/chatgpt/login')
def situacao_do_login():
    entrada = _login['entrada']
    return {'situacao': entrada.situacao if entrada else 'parado', 'mensagem': entrada.mensagem if entrada else ''}


@router.delete('/chatgpt/login')
def cancelar_login():
    if _login['entrada']:
        _login['entrada'].cancelar()
        _login['entrada'] = None
    return situacao_do_login()


@router.put('/chatgpt')
def usar_chatgpt(escolha: EscolhaModelo):
    """Testa um modelo da conta com o formato da curadoria; só o que funcionou passa a valer."""
    recusar_durante_geracao()
    try:
        if escolha.modelo not in [m['id'] for m in chatgpt.atualizar_modelos()]:
            raise HTTPException(422, tr('provedor.modelo', nome=chatgpt.NOME, modelo=escolha.modelo))
        _testar(chatgpt.ID, escolha.modelo)
    except ErroProvedor as erro:
        raise HTTPException(503 if erro.passageira else 422, str(erro)) from erro
    return _ativar(chatgpt.ID, escolha.modelo)


@router.delete('/chatgpt')
def sair_do_chatgpt():
    """Sai da conta neste PC."""
    recusar_durante_geracao()
    cancelar_login()
    chatgpt.sair()
    return _voltar_para_local(chatgpt.ID)


@router.delete('/servico/{provedor}')
def remover_chave(provedor: str):
    """Apaga a chave do cofre. Se o serviço estava em uso, a curadoria volta para a IA local."""
    recusar_durante_geracao()
    if provedor not in PROVEDORES or ia.por_conta(provedor):
        raise HTTPException(422, tr('provedor.desconhecido'))
    try:
        cofre.apagar(provedor)
    except cofre.ErroCofre as erro:
        registro.aviso('ia', str(erro))
        raise HTTPException(500, tr('provedor.cofre')) from erro
    if ia.personalizado(provedor):
        # No personalizado, remover esquece tudo: endereço, modelo e chave.
        config = ia.carregar()
        modelos = {k: v for k, v in config.modelos.items() if k != provedor}
        ia.salvar(config.model_copy(update={'endereco': '', 'modelos': modelos}))
    return _voltar_para_local(provedor)
