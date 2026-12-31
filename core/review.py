"""Bases de revisão independentes dos temporários de cada pipeline."""
import json
import math
import os
import re
import shutil
from core.textos import tr
import subprocess
import tempfile
import threading
import uuid
from pathlib import Path

from core.config import DATA_DIR, PASTA_DESTINO, PASTA_EXPORTADOS, PASTA_TEMP
from core.clip_order import chave_corte
from core.transcription import salvar_json, substituir
from core.sobreposicoes import titulo_nos_trechos
from core.subtitles import FONTES, PADRAO, _tempo as _tempo_ass, filtro_desenhado, grupos_para_revisao, palavras_da_frase, escrever_ass, filtro_legenda, linha_titulo, texto_titulo
from core.composition import compor_video, opcoes_no_template, posicao_da_legenda, modo_podcast, trechos_sem_divisao
from core.planos import segmentos_do_corte
from core import cenas_fala, efeitos as efeitos_corte, fala_na_cena, interface, legenda_forte, pessoa, texto_animado
from core.branding import filtro_marca, config_legenda
from core.execution import executar_comando, PipelineCancelado
from core.encoders import renderizar, medir_volume, args_audio
from core.erros import ErroEsperado, ErroFFmpeg, com_motivo
from core import registro
from core.registro import ARQUIVO_ATIVIDADE

ROOT = DATA_DIR / 'cache_revisao'


def pasta(identificador):
    if not re.fullmatch(r'[0-9a-f]{32}', identificador):
        raise ValueError(tr('revisao.id_invalido'))
    destino = (ROOT / identificador).resolve()
    if destino.parent != ROOT.resolve():
        raise ValueError(tr('revisao.fora_cache'))
    return destino


def guardar(corte, nome, config, marca, largura, altura, sessao, execucao=None, estilo=PADRAO):
    ROOT.mkdir(parents=True, exist_ok=True)
    tamanho = Path(corte['trecho_path']).stat().st_size
    if shutil.disk_usage(ROOT).free < tamanho + 64 * 1024 * 1024:
        raise com_motivo(OSError(tr('revisao.sem_espaco')), 'disco')
    identificador = uuid.uuid4().hex
    with tempfile.TemporaryDirectory(prefix='pendente_', dir=ROOT) as temporario:
        base = Path(temporario)
        shutil.copyfile(corte['trecho_path'], base / 'original.mp4')
        marca_salva = dict(marca) if marca else None
        if marca:
            shutil.copyfile(marca['arquivo'], base / 'marca.png')
            marca_salva.pop('arquivo', None)
        # O tempo de cada palavra fica guardado para a legenda animada na revisão.
        grupos = grupos_para_revisao(corte['palavras'], estilo)
        salvar_json(base / 'dados.json', dict(id=identificador, sessao=sessao, nome=nome,
            duracao=corte['duracao'], config=config, marca=marca_salva, largura=largura,
            altura=altura, legendas=grupos, revisao=0,
            titulo=texto_titulo((corte.get('curadoria') or {}).get('titulo')),
            # Montagem (Juntar os trechos): onde um pedaço encontra o outro, para a aba ③ marcar.
            **({'emendas': corte['emendas']} if corte.get('emendas') else {}),
            # As cenas do Modo Livre, que já estão na imagem: onde a legenda fica durante cada uma.
            **({'cenas': corte['cenas']} if corte.get('cenas') else {})))
        if corte.get('pasta_cenas'):
            try:
                shutil.move(corte['pasta_cenas'], base / 'cenas')   # o que trocar uma delas precisa (core/cenas_troca.py)
                if corte.get('recorte_da_pessoa'):   # já recortada para a legenda: a primeira troca não recorta tudo de novo
                    pessoa.aproveitar(pessoa.fonte_do_original(base, dict(duracao=corte['duracao'], config=config, largura=largura, altura=altura)),
                                      [(corte['recorte_da_pessoa'], [])])
            except OSError as erro:   # um arquivo preso por outro programa: o vídeo sai igual, só não aceita trocas
                registro.aviso('arquivos', f'[Modo Livre] {nome} fica sem a troca de cenas: {erro}')
                shutil.rmtree(base / 'cenas', ignore_errors=True)
        if corte.get('reserva_origem'):
            from core.review_margin import preparar
            from core.config import atualizar_estado, estado_pipeline, estado_lock
            with estado_lock:
                progresso = estado_pipeline['progresso_pct']
            atualizar_estado(tr('status.reserva_revisao'), 3, progresso)
            reserva = base / 'reserva.mp4'
            try:
                adicionais = preparar(corte['reserva_origem'], reserva, execucao, estilo)
            except PipelineCancelado:
                raise
            except Exception as erro:  # noqa: BLE001 - a margem é opcional; o corte já está pronto
                # Arquivo da margem ausente, curto ou ilegível: o corte fica sem a margem de ajuste, como os
                # antigos, em vez de perder o vídeo já renderizado e parar a execução.
                registro.aviso(registro.categoria_de(erro, 'fonte'),
                               f'Revisão: corte {nome} guardado sem a margem de ajuste ({erro}).')
                adicionais = None
            finally:
                reserva.with_suffix('.progress.txt').unlink(missing_ok=True)
            if adicionais is None:
                reserva.unlink(missing_ok=True)
            else:
                reserva.replace(base / 'original.mp4')
                dados = json.loads((base / 'dados.json').read_text(encoding='utf-8'))
                dados.update(adicionais)
                salvar_json(base / 'dados.json', dados)
        # Publicação atômica: somente bases completas se tornam visíveis.
        destino = pasta(identificador)
        base.replace(destino)
    return identificador


def carregar(identificador):
    base = pasta(identificador)
    dados = json.loads((base / 'dados.json').read_text(encoding='utf-8'))
    if not (base / 'original.mp4').is_file():
        raise FileNotFoundError(tr('revisao.original_removido'))
    if Path(dados['nome']).name != dados['nome'] or '/' in dados['nome'] or '\\' in dados['nome']:
        raise ValueError(tr('galeria.nome_invalido'))
    return dados


def listar():
    bases = {}
    for arquivo in ROOT.glob('*/dados.json'):
        try:
            dados = carregar(arquivo.parent.name)
            # Quantos efeitos o corte tem (o selo nos cards da Revisão e da Edição).
            bases[dados['nome']] = (dados['id'], len(dados.get('efeitos') or []))
        except (OSError, ValueError, KeyError):
            continue
    videos = {}
    for origem, diretorio in [('salvo', PASTA_DESTINO), ('exportado', PASTA_EXPORTADOS)]:
        for arquivo in Path(diretorio).glob('*.mp4'):
            identificador, efeitos = bases.get(arquivo.name, (None, 0))
            item = videos.setdefault(arquivo.name, dict(nome=arquivo.name, id=identificador, efeitos=efeitos, origens=[]))
            item['origens'].append(origem)
    return sorted(videos.values(), key=lambda item: chave_corte(item['nome']))


def base_do_corte(nome):
    """O identificador da base de Revisão do corte com este nome de arquivo; None se ele não tiver."""
    return next((item['id'] for item in listar() if item['nome'] == nome and item['id']), None)


def _tamanho(caminho):
    if caminho.is_file():
        return caminho.stat().st_size
    return sum(p.stat().st_size for p in caminho.rglob('*') if p.is_file())


def _pasta_dedicada(pasta, nome):
    # Só as pastas próprias do app: nunca transcrições, finais ou exportados.
    pasta = Path(pasta)
    if pasta.resolve() != (DATA_DIR.resolve() / nome) or pasta.is_symlink():
        raise ValueError(tr('revisao.cache_invalido'))
    return pasta


#: A cópia leve do player (api/video_local.py) e o que sobra de uma que foi interrompida.
COPIA_PLAYER = re.compile(r'(player_[0-9a-f]{24})(?:\.gerando\.mp4|\.progresso\.txt|\.mp4)')


def descartaveis(manter_preview=None, previews_ativos=(), copias=()):
    """O que Limpar cache remove: dados do app que nenhum corte usa mais.

    Fica a base de cada corte que ainda está em Prontos ou Exportados, o preview que
    está sendo gerado, o preview do vídeo aberto no estúdio (``manter_preview``) e as
    cópias do player em uso (``copias``, os nomes sem extensão).
    Dos registros, só as cópias antigas da atividade: o desktop.log atual está aberto pelo
    app, e o errors.log (com as cópias) é o que o usuário anexa num Issue; nunca sai.
    """
    raiz = _pasta_dedicada(ROOT, 'cache_revisao')
    temp = _pasta_dedicada(PASTA_TEMP, 'temp_clip_cache')
    vivos = {p.name for d in (PASTA_DESTINO, PASTA_EXPORTADOS) for p in Path(d).glob('*.mp4')}
    bases, mantidas, temporarios, audios = [], 0, [], set()
    for item in (raiz.iterdir() if raiz.is_dir() else ()):
        if not item.is_dir():
            continue
        try:
            dados = carregar(item.name)
            if dados['nome'] in vivos:
                mantidas += 1
                audios |= {efeito.get('audio') for efeito in dados.get('efeitos') or []}
                continue
        except (OSError, ValueError, KeyError):
            pass  # base quebrada, incompleta ou sem dados: também é descartável
        bases.append(item)
    for item in (temp.iterdir() if temp.is_dir() else ()):
        nome = item.name
        if item.is_dir():
            # Sobras de execuções interrompidas; o preview em andamento usa preview_job_.
            if nome.startswith('pipeline_') or (nome.startswith('preview_job_') and not previews_ativos):
                temporarios.append(item)
            continue
        copia = COPIA_PLAYER.fullmatch(nome)
        preview = nome.removesuffix('.duracao.json')   # a duração medida acompanha o preview dela
        if copia:
            if copia[1] not in copias:
                temporarios.append(item)
        elif (preview.startswith('preview_') and preview.endswith('.mp4')
              and preview != manter_preview and preview not in previews_ativos):
            temporarios.append(item)
    logs = DATA_DIR / 'logs'
    copia_antiga = re.compile(re.escape(ARQUIVO_ATIVIDADE) + r'\.\d+')
    registros = [item for item in (logs.iterdir() if logs.is_dir() and not logs.is_symlink() else ())
                 if item.is_file() and copia_antiga.fullmatch(item.name)]
    return dict(bases=bases, mantidas=mantidas, temporarios=temporarios, registros=registros,
                antigos=_sem_uso_recente() + _audios_sem_uso(audios))


#: Transcrições, relatórios e áudios sem uso há mais que isso (dias) entram no Limpar cache.
DIAS_SEM_USO = 30


def _sem_uso_recente():
    """Transcrições (cache para refazer um vídeo rápido) e relatórios de curadoria sem uso há DIAS_SEM_USO.

    Uma transcrição reaproveitada renova a data (transcription.ler_json). O relatório da última execução,
    aberto pelo link do Monitoramento, fica sempre.
    """
    import time
    from core.config import estado_pipeline
    limite = time.time() - DIAS_SEM_USO * 86400
    atual = os.path.basename(estado_pipeline.get('relatorio_curadoria') or '')
    preservar = {atual, atual[:-5] + '_amostras.json'} if atual.endswith('.json') else set()
    antigos = []
    for nome in ('transcricoes', 'relatorios_curadoria'):
        pasta = DATA_DIR / nome
        if not pasta.is_dir() or pasta.is_symlink():
            continue
        pasta = _pasta_dedicada(pasta, nome)
        # Só os caches do app (.json): qualquer outro arquivo deixado ali (um .gitkeep) não é dele.
        for arquivo in pasta.rglob('*.json'):
            try:
                if (arquivo.is_file() and not arquivo.is_symlink() and arquivo.name not in preservar
                        and arquivo.stat().st_mtime < limite):
                    antigos.append(arquivo)
            except OSError:
                continue
    return antigos


def _audios_sem_uso(em_uso):
    """Áudios do To Be Continued parados há DIAS_SEM_USO que nenhum corte mantido usa (``em_uso``).

    Usar um áudio renova a data (efeitos.renovar_uso). O último usado fica sempre: é o que a tela oferece
    no próximo To Be Continued.
    """
    import time
    pasta = DATA_DIR / 'audios_efeitos'
    if not pasta.is_dir() or pasta.is_symlink():
        return []
    datas = {}
    for arquivo in _pasta_dedicada(pasta, 'audios_efeitos').iterdir():
        try:
            # O .parcial é o que sobra de um áudio interrompido no meio da gravação.
            do_app = re.match(efeitos_corte.AUDIO_VALIDO, arquivo.name) or re.fullmatch(r'[0-9a-f]{16}\.parcial', arquivo.name)
            if do_app and arquivo.is_file() and not arquivo.is_symlink():
                datas[arquivo] = arquivo.stat().st_mtime
        except OSError:
            continue
    ultimo = max((arquivo for arquivo in datas if arquivo.suffix != '.parcial'), key=datas.get, default=None)
    limite = time.time() - DIAS_SEM_USO * 86400
    return [arquivo for arquivo, data in datas.items()
            if data < limite and arquivo != ultimo and arquivo.name not in em_uso]


def estatisticas(manter_preview=None, previews_ativos=(), copias=()):
    itens = descartaveis(manter_preview, previews_ativos, copias)
    return dict(bases=len(itens['bases']), mantidas=itens['mantidas'],
                bytes_bases=sum(map(_tamanho, itens['bases'])),
                bytes_temporarios=sum(map(_tamanho, itens['temporarios'])),
                bytes_registros=sum(map(_tamanho, itens['registros'])),
                bytes_antigos=sum(map(_tamanho, itens['antigos'])))


def limpar(manter_preview=None, previews_ativos=(), copias=()):
    """Remove o que ``descartaveis`` lista; um arquivo em uso fica para a próxima limpeza."""
    itens = descartaveis(manter_preview, previews_ativos, copias)
    liberados = 0
    for item in itens['bases'] + itens['temporarios'] + itens['registros'] + itens['antigos']:
        tamanho = _tamanho(item)
        try:
            if item.is_dir():
                shutil.rmtree(item)
            else:
                item.unlink()
            liberados += tamanho
        except OSError:
            liberados += tamanho - (_tamanho(item) if item.exists() else 0)
    return liberados


def limites(dados, inicio=None, fim=None):
    inicio = dados.get('inicio_corte', 0.) if inicio is None else inicio
    fim = dados.get('fim_corte', dados['duracao']) if fim is None else fim
    if not all(isinstance(t, (int, float)) and math.isfinite(t) for t in (inicio, fim)) or not 0 <= inicio < fim <= dados['duracao'] + .001:
        raise ValueError(tr('revisao.limites_invalidos'))
    return inicio, min(fim, dados['duracao'])


def conferir_tempos(legendas, duracao):
    """As legendas em ordem, sem sobreposição e dentro do corte. O erro diz qual legenda corrigir.

    A tela mostra centésimos. O que ela mostra igual (15,719999 e 15,72) não é sobreposição: a legenda começa onde a
    anterior termina.
    """
    def tempo(segundos):
        return f'{segundos:.2f}' if interface.idioma() == 'en' else f'{segundos:.2f}'.replace('.', ',')

    certas = []
    for numero, legenda in enumerate(legendas, 1):
        inicio, fim, anterior = legenda['start'], legenda['end'], certas[-1]['end'] if certas else 0
        if round(inicio, 2) < round(anterior, 2):
            raise ValueError(tr('revisao.legenda_sobreposta', numero=numero, inicio=tempo(inicio), anterior=numero - 1, fim=tempo(anterior)))
        inicio = max(inicio, anterior)
        if fim <= inicio:
            raise ValueError(tr('revisao.legenda_invertida', numero=numero, inicio=tempo(inicio), fim=tempo(fim)))
        if fim > duracao + .1:
            raise ValueError(tr('revisao.legenda_fora', numero=numero, fim=tempo(fim), duracao=tempo(duracao)))
        certas.append({**legenda, 'start': inicio})
    return certas


def palavras_no_intervalo(grupos, inicio, fim):
    return [[{**p, 'start': max(0., p['start']-inicio), 'end': min(fim-inicio, p['end']-inicio)}
             for p in g['palavras'] if p['end'] > inicio and p['start'] < fim] for g in grupos]


def plano_da_fala(identificador, legendas, inicio=None, fim=None, altura_legenda=None, enquadramento=None):
    """A legenda Fala na cena como o Aplicar vai desenhar, para a prévia da tela, com os tempos do original
    (fala_na_cena.na_previa). As cenas que o app troca sozinho ao gerar ficam de fora, como no resto da prévia."""
    dados = carregar(identificador)
    inicio, fim = limites(dados, inicio, fim)
    config = config_da_edicao(dados, enquadramento)
    opcoes = opcoes_no_template(config, config_legenda(), dados['largura'], dados['altura'])
    if altura_legenda is not None:
        opcoes = {**opcoes, 'posicao_legenda': 'manual', 'altura_legenda': altura_legenda}
    frases = [{**g, 'palavras': palavras_da_frase(g, dados['legendas'])} for g in legendas]
    palavras = palavras_no_intervalo([{**g, 'palavras': fala_na_cena.marcar(g)} for g in frases], inicio, fim)
    fonte = pessoa.fonte_do_original(pasta(identificador), dados, config)
    camera = [(e['inicio'] - inicio, e['fim'] - inicio) for e in dados.get('efeitos', []) if e['tipo'] == 'zoom']
    cenas = cenas_fala.janelas(dados.get('cenas'), [(inicio, fim, 1.)], altura_legenda is None)
    return fala_na_cena.na_previa(fonte, inicio, palavras, opcoes, config, dados, fim - inicio, camera, cenas)


def config_da_edicao(dados, enquadramento=None):
    """O enquadramento em uso na Revisão: o que a pessoa mudou nela, ou o da execução."""
    return {**enquadramento, 'enquadramento_feito': True} if enquadramento else dados['config']


def onda(identificador):
    """Picos do áudio do original da base (core/efeitos.picos_do_audio), guardados na própria base."""
    base = pasta(identificador)
    original = base/'original.mp4'
    marca = [original.stat().st_size, original.stat().st_mtime_ns]
    arquivo = base/'onda.json'
    try:
        salvo = json.loads(arquivo.read_text(encoding='utf-8'))
        if salvo.get('marca') == marca:
            return salvo
    except (OSError, ValueError, AttributeError):
        pass
    resultado = {'marca': marca, 'por_segundo': efeitos_corte.PICOS_POR_SEGUNDO,
                 'picos': efeitos_corte.picos_do_audio(original, executar_comando)}
    if resultado['picos']:
        salvar_json(arquivo, resultado)
    return resultado


#: A versão leve do original: o lado menor com até 720 px, 30 quadros por segundo e um quadro completo a cada meio segundo.
_LEVE = ("scale='if(gte(iw,ih),-2,min(720,iw))':'if(gte(iw,ih),min(720,ih),-2)',fps='min(source_fps,30)'")
_preparando_leve = threading.Lock()


def leve(identificador):
    """O vídeo que o celular abre na Revisão e na Edição, preparado na primeira vez e guardado na base.

    O original tem o tamanho da live e poucos quadros completos: cada salto na linha do tempo fazia o celular baixar e
    decodificar até 8 s de vídeo. O Aplicar continua saindo do original; se a versão leve falhar, vale ele mesmo.
    """
    base = pasta(identificador)
    original, arquivo, parcial = base/'original.mp4', base/'leve.mp4', base/'leve.parcial.mp4'

    def pronto():
        return arquivo.is_file() and arquivo.stat().st_mtime_ns >= original.stat().st_mtime_ns

    if pronto():
        return arquivo
    with _preparando_leve:
        if pronto():
            return arquivo
        try:
            resultado = executar_comando(
                ['ffmpeg', '-v', 'error', '-y', '-i', str(original), '-map', '0:v:0', '-map', '0:a:0?', '-vf', _LEVE,
                 '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '25', '-force_key_frames', 'expr:gte(t,n_forced*0.5)',
                 '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '128k', '-movflags', '+faststart', str(parcial)],
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=45)
            if resultado.returncode:
                raise OSError((resultado.stderr or '').strip()[-300:])
            parcial.replace(arquivo)
            return arquivo
        except (OSError, subprocess.SubprocessError) as erro:
            parcial.unlink(missing_ok=True)
            registro.aviso('ffmpeg', f'Revisão: sem a versão leve do vídeo para o celular ({erro}).')
            return original


def aplicar(identificador, legendas, revisao, enquadramento=None, inicio=None, fim=None, titulo=None,
            altura_legenda=..., efeitos=..., destaque_titulo=..., com_cenas=None):
    """Refaz o corte com as legendas revisadas.

    ``enquadramento`` (mesmo formato do studio-config) vale só para este corte:
    substitui o da execução e fica salvo na base depois de um render válido.
    ``titulo``: o título deste corte (vazio = sem título); ausente mantém o salvo na base.
    ``altura_legenda``: altura (%) da legenda só neste corte, no lugar da posição da Marca do Canal;
    None volta ao padrão da Marca e ausente (``...``) mantém o salvo na base.
    ``efeitos``: a lista da aba ③ (core/efeitos.py), com os tempos do original; ausente mantém a salva.
    ``destaque_titulo``: a palavra do título em destaque na tarja preta (índice); None deixa o app
    escolher (a mais longa) e ausente mantém a salva.
    ``com_cenas``: (vídeo, cenas) quando a pessoa troca uma cena do Modo Livre; com o corte pronto, esse vídeo
    vira o original da base.
    """
    from core.pipeline import validar_video
    dados = carregar(identificador)
    inicio, fim = limites(dados, inicio, fim)
    # Guardados inteiros (core/efeitos.normalizar); no render, só os que cabem no intervalo atual.
    salvos = efeitos_corte.normalizar(dados.get('efeitos', []) if efeitos is ... else efeitos, dados['duracao'])
    lista = efeitos_corte.validar(efeitos_corte.ajustar(salvos, inicio, fim), inicio, fim)
    partes = efeitos_corte.pedacos(lista, inicio, fim)
    duracao = efeitos_corte.duracao_final(partes)
    opcoes_legenda = config_legenda()
    config = config_da_edicao(dados, enquadramento)
    # Template do corte vertical: título na faixa de cima e legenda automática na de baixo.
    opcoes_legenda = opcoes_no_template(config, opcoes_legenda, dados['largura'], dados['altura'])
    if dados['revisao'] != revisao:
        raise ValueError(tr('revisao.legenda_mudou'))
    legendas = conferir_tempos(legendas, dados['duracao'])
    titulo = texto_titulo(dados.get('titulo') if titulo is None else titulo)
    if altura_legenda is ...:
        altura_legenda = dados.get('altura_legenda')
    if destaque_titulo is ...:
        destaque_titulo = dados.get('destaque_titulo')
    posicao, altura = (('manual', altura_legenda) if altura_legenda is not None
                       else (opcoes_legenda['posicao_legenda'], opcoes_legenda.get('altura_legenda', 50)))
    base = pasta(identificador)
    original = Path(com_cenas[0]) if com_cenas else base/'original.mp4'
    if com_cenas:
        dados['cenas'] = com_cenas[1]
    with tempfile.TemporaryDirectory(prefix='render_', dir=base) as temporario:
        tmp = Path(temporario)
        # Frases sem alteração mantêm o tempo real de cada palavra; as editadas são estimadas.
        legendas = [{**g, 'palavras': palavras_da_frase(g, dados['legendas'])} for g in legendas]
        legenda = tmp / 'legenda.ass'
        fonte = original
        if efeitos_corte.tem_tempo(lista):
            fonte = tmp/'selecao.mp4'
            efeitos_corte.recortar(original, fonte, partes, executar_comando)
            # To Be Continued com um áudio escolhido: a música entra misturada, com o ápice no congelamento.
            if efeitos_corte.misturar_musica(fonte, tmp/'com_musica.mp4', lista, partes, executar_comando):
                fonte = tmp/'com_musica.mp4'
        elif inicio > 0 or fim < dados['duracao']:
            fonte = tmp/'selecao.mp4'
            recorte = executar_comando(['ffmpeg', '-y', '-ss', str(inicio), '-i', str(original),
                                         '-t', str(fim-inicio), '-c:v', 'libx264', '-preset', 'ultrafast',
                                         '-crf', '18', '-c:a', 'aac', '-b:a', '192k', str(fonte)],
                                        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=300)
            if recorte.returncode:
                raise ErroFFmpeg(tr('ffmpeg.revisao'), recorte.stderr)
        segmentos = segmentos_do_corte(config, fonte, duracao,
            lambda comando, binario=False: executar_comando(comando, stdout=subprocess.PIPE,
                                                            stderr=subprocess.PIPE, text=not binario),
            dados['largura'], dados['altura'])
        com_legenda = bool(legendas) and opcoes_legenda.get('mostrar_legenda', True)
        # Os desenhos dos efeitos (rabiscos da Raiva, seta, círculo, título temporário, To Be Continued) vão no
        # arquivo da legenda, junto com o título, por cima da imagem.
        do_corte = titulo_nos_trechos(linha_titulo(titulo, duracao, opcoes_legenda, destaque_titulo),
                                      efeitos_corte.trechos_do_titulo(lista, partes, duracao), _tempo_ass)
        linha = do_corte + efeitos_corte.desenhos_ass(lista, partes, _tempo_ass, opcoes_legenda, linha_titulo,
                                                      FONTES['schoolbell'][0])
        # Os estilos Palavra forte e Fala na cena têm arquivos só deles, embaixo do título e dos desenhos.
        forte, cena = (com_legenda and opcoes_legenda['estilo_legenda'] == estilo for estilo in ('forte', 'cena'))
        frases = [{**g, 'palavras': fala_na_cena.marcar(g)} for g in legendas] if forte or cena else legendas
        palavras = (efeitos_corte.remapear_palavras(frases, partes) if efeitos_corte.tem_tempo(lista)
                    else palavras_no_intervalo(frases, inicio, fim))
        cenas = cenas_fala.janelas(dados.get('cenas'), partes, altura_legenda is None)
        lugar = cenas_fala.lugar_da_legenda(posicao_da_legenda(config, segmentos, posicao, altura), cenas)
        da_legenda = (legenda_forte.filtro(tmp, palavras, opcoes_legenda, lugar, duracao, efeitos_corte.inseridos(partes))
                      if forte else '')
        com_legenda = com_legenda and not forte and not cena
        escrever_ass(legenda, palavras if com_legenda else [],
                     opcoes_legenda['estilo_legenda'], centro=lugar, titulo=linha)
        # Zoom e tremor entram antes da legenda: a imagem amplia e treme, o texto fica firme.
        camera = efeitos_corte.filtro_camera(lista, partes)
        # Texto por trás da pessoa (Texto animado e Fala na cena): o recorte dela, com a mesma montagem e a mesma câmera da imagem.
        plano, montagem = [], config
        if cena:
            de_onde, desvio = pessoa.fonte_do_aplicar(base, fonte, dados, config, segmentos, partes, inicio, lista, original)
            planejar = fala_na_cena.do_corte(de_onde, desvio, palavras, {**opcoes_legenda, 'posicao_legenda': posicao, 'altura_legenda': altura},
                                             config, dados, segmentos, duracao, efeitos_corte.inseridos(partes),
                                             [(a, b) for _, a, b in efeitos_corte.no_corte(lista, partes, ('zoom',))], cenas)
            plano = planejar()
            montagem = fala_na_cena.com_zoom(config, plano, de_onde.taxa)
        lista, recorte = pessoa.usar_no_corte(base, tmp, lista, fonte, dados, montagem, segmentos, partes, inicio, camera,
                                              2 if dados['marca'] else 1, fala_na_cena.janelas(plano), original=original)
        if plano and not recorte:
            plano = planejar(atras=False)
            montagem = fala_na_cena.com_zoom(config, plano, de_onde.taxa)
        fala = fala_na_cena.escrever(tmp, plano, opcoes_legenda)
        camera += efeitos_corte.filtro_transicoes(lista, partes) + efeitos_corte.filtro_clima(lista, partes)
        # Ele tem os arquivos dele, embaixo da legenda: ela continua legível quando os dois se cruzam.
        desenhos = {camada: filtro_desenhado(*arquivo) for camada, arquivo in texto_animado.escrever(tmp, lista, partes).items()}
        atras = desenhos.get('atras', '') + fala.get('atras', '')
        camera += (pessoa.filtro_por_tras(atras, recorte[2]) if recorte and atras else atras) + desenhos.get('frente', '') + fala.get('frente', '')
        filtro, altura = compor_video(montagem, dados['largura'], dados['altura'],
                                      camera + da_legenda + (filtro_legenda(legenda, opcoes_legenda) if com_legenda or linha else ''),
                                      segmentos)
        entradas = ['ffmpeg', '-y', '-i', str(fonte)]
        saida = '[v_final]'
        if dados['marca']:
            entradas += ['-i', str(base/'marca.png')]
            filtro += ';' + filtro_marca(dados['marca'], altura, topo=modo_podcast(config),
                                         sem_divisao=trechos_sem_divisao(config, segmentos))
            saida = '[v_marca]'
        if recorte and atras:
            entradas += [parte for arquivo in recorte[0] for parte in ('-i', str(arquivo))]
            filtro += ';' + recorte[1]
        video = tmp/'corrigido.mp4'
        audio_final = args_audio(medir_volume(fonte, lambda comando: executar_comando(
            comando, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)))
        nome_encoder, resultado = renderizar(
            lambda codec: entradas + ['-filter_complex', filtro, '-map', saida, '-map', '0:a'] + codec
                          + audio_final + [str(video)],
            lambda comando, **vigia: executar_comando(comando, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                                      text=True, **vigia),
            f'[Revisão] {dados["nome"]}')
        if nome_encoder is None:
            raise ErroFFmpeg(tr('ffmpeg.revisao'), resultado.stderr)
        validar_video(str(video))
        # Exportações anteriores nunca são sobrescritas.
        destino = Path(PASTA_DESTINO)/dados['nome']
        try:
            substituir(video, destino)
        except PermissionError as erro:
            # Um player ou editor com o corte aberto: o Windows não deixa trocar o arquivo.
            raise ErroEsperado(tr('revisao.video_aberto', nome=dados['nome']), 'arquivos') from erro
        if com_cenas:
            substituir(original, base/'original.mp4')
        dados.update(legendas=legendas, config=config, revisao=revisao+1,
                     inicio_corte=inicio, fim_corte=fim, titulo=titulo, altura_legenda=altura_legenda, efeitos=salvos,
                     destaque_titulo=destaque_titulo)
        salvar_json(base/'dados.json', dados)
