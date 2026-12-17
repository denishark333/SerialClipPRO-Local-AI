import time

import httpx
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, SecretStr

from core import chatgpt, cofre, ia, registro
from core.config import estado_lock, estado_pipeline
from core.curation import testar_servico
from core.provedores import PROVEDORES, ErroProvedor
from core.textos import tr

router = APIRouter(prefix='/ia')
ORDEM_PERFIL = {'Recomendado': 0, 'Leve': 1, 'Intermediário': 2, 'Experimental': 3}
#: Serviço lotado no teste de conexão: espera (s) antes da única nova tentativa.
ESPERA_NOVO_TESTE = 2
#: O login do ChatGPT em andamento, ou o último que terminou.
_login = {'entrada': None}


class EscolhaServico(BaseModel):
    """Sem ``chave``, vale a que já está guardada. SecretStr: um erro de validação não devolve a chave."""
    provedor: str
    modelo: str
    chave: SecretStr | None = None


class EscolhaProvedor(BaseModel):
    provedor: str


class EscolhaModelo(BaseModel):
    modelo: str


def _recusar_durante_geracao():
    """A IA de uma geração não muda no meio dela: o texto poderia sair do PC sem a pessoa esperar."""
    with estado_lock:
        if estado_pipeline.get('executando'):
            raise HTTPException(409, tr('ia.geracao_em_andamento'))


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
        return {'ollama_online': False, 'modelo_instalado': False, 'modelo': atual}
    return {'ollama_online': True, 'modelo': atual, 'nuvem': ia.em_nuvem(atual),
            'modelo_instalado': any(ia.mesmo_modelo(m['nome'], atual) for m in instalados)}


@router.put('')
def salvar(config: ia.ModeloLocal):
    """Usa um modelo do Ollama. As chaves dos serviços continuam guardadas."""
    _recusar_durante_geracao()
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
    _recusar_durante_geracao()
    if escolha.provedor != ia.LOCAL:
        if escolha.provedor not in PROVEDORES:
            raise HTTPException(422, tr('provedor.desconhecido'))
        if not ia.pronto(escolha.provedor):
            falta = 'provedor.login' if ia.por_conta(escolha.provedor) else 'provedor.sem_chave'
            raise HTTPException(422, tr(falta, nome=PROVEDORES[escolha.provedor]['nome']))
    ia.salvar(ia.usar_provedor(ia.carregar(), escolha.provedor))
    return obter()


def _testar(provedor, modelo, chave=None):
    try:
        testar_servico(provedor, modelo, chave)
    except ErroProvedor as erro:
        if erro.tipo != 'lotado':
            raise
        time.sleep(ESPERA_NOVO_TESTE)
        testar_servico(provedor, modelo, chave)


@router.put('/servico')
def usar_servico(escolha: EscolhaServico):
    """Testa a chave com o modelo escolhido; só o que funcionou é guardado e passa a valer."""
    _recusar_durante_geracao()
    if escolha.modelo not in PROVEDORES.get(escolha.provedor, {}).get('modelos', ()):
        raise HTTPException(422, tr('provedor.desconhecido'))
    try:
        nova = cofre.limpar(escolha.chave.get_secret_value()) if escolha.chave else None
    except ValueError as erro:
        raise HTTPException(422, tr('provedor.chave_formato')) from erro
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


def _ativar(provedor, modelo):
    config = ia.carregar()
    ia.salvar(ia.usar_provedor(config, provedor, modelos={**config.modelos, provedor: modelo}))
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
    _recusar_durante_geracao()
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
    _recusar_durante_geracao()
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
    _recusar_durante_geracao()
    cancelar_login()
    chatgpt.sair()
    return _voltar_para_local(chatgpt.ID)


@router.delete('/servico/{provedor}')
def remover_chave(provedor: str):
    """Apaga a chave do cofre. Se o serviço estava em uso, a curadoria volta para a IA local."""
    _recusar_durante_geracao()
    if provedor not in PROVEDORES or ia.por_conta(provedor):
        raise HTTPException(422, tr('provedor.desconhecido'))
    try:
        cofre.apagar(provedor)
    except cofre.ErroCofre as erro:
        registro.aviso('ia', str(erro))
        raise HTTPException(500, tr('provedor.cofre')) from erro
    return _voltar_para_local(provedor)
