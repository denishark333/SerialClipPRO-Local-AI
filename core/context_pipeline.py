"""Preparação dos cortes por contexto, sem alterar a composição visual final."""
from pathlib import Path
import subprocess
import uuid
from core.textos import tr
import time

from core.config import DATA_DIR, estado_pipeline, estado_lock, atualizar_estado
from core.execution import executar_comando, PipelineCancelado, tem_trilha, vigiar_avanco, SemAvanco
from core.transcription import transcrever_completo, salvar_json
from core.curation import analisar_contexto
from core.hybrid import transcrever_hibrido, estender_bordas
from core.curation_status import resumir_curadoria
from core.erros import ErroEsperado, ErroFFmpeg, com_motivo
from core.janela_hls import abrir_em
from core import cores, nomes, registro
from core.plataformas import plataforma
from core.resultado import REDE, motivo_da_falha, pular_corte
from core.review_margin import MARGEM as MARGEM_REVISAO
from core.subtitles import juntar_partidas
from core.whisper import identificador

REPORT_DIR = DATA_DIR / "relatorios_curadoria"
#: Modos que transcrevem amostras da fonte em vez da fonte inteira.
AMOSTRADOS = ("hibrido", "picos")
#: Extração sem nenhum avanço por esse tempo (s) é dada como travada. Uma queda de conexão com a CDN
#: (anti-cheat de jogo, troca de rede) deixa o FFmpeg esperando para sempre um dado que não vem.
LIMITE_SEM_AVANCO = 60
#: Tentativas por corte antes de desistir; cada uma baixa o trecho inteiro de novo.
TENTATIVAS_EXTRACAO = 3
#: Quanto (s) a extração entra antes do corte para depois cortar exato na saída: maior que um segmento
#: HLS (2 s na Twitch, até ~6 s em outras fontes), para vídeo e áudio separados começarem juntos.
MARGEM_EXTRACAO = 10.0
#: Pausa (s) antes de tentar de novo, para a rede se recompor.
ESPERA_NOVA_TENTATIVA = 3
#: Cortes seguidos perdidos pela rede antes de desistir dos que faltam: parada, ela custa minutos em cada um.
LIMITE_SEM_REDE = 2


def cortar_trecho_local(ampliado, trecho, deslocamento, duracao, execucao):
    """Tira o trecho exato do arquivo já baixado com a margem, sem rede.

    Decodifica e corta na saída (o -ss depois do -i), como a extração: áudio e vídeo saem na mesma
    régua de tempo. Uma cópia sem recodificar (-c copy) cortaria o áudio por pacote e dependeria da
    "edit list" do MP4, que cada player trata de um jeito: era o risco de dessincronia.
    """
    cmd = ["ffmpeg", "-y", "-nostats", "-i", ampliado, "-ss", f"{deslocamento:.3f}", "-t", str(duracao),
           "-c:v", "libx264", "-preset", "ultrafast", "-crf", "18", "-c:a", "aac", "-b:a", "192k", trecho]
    res = executar_comando(cmd, execucao=execucao, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if res.returncode:
        raise ErroFFmpeg(tr('ffmpeg.extrair_trecho'), res.stderr)


def renovar_fontes(resolver_video, fonte_audio, fonte_video):
    """Links novos da plataforma (os de CDN vencem ou podem ser recusados). O áudio local da análise
    é mantido quando a plataforma só devolve o vídeo."""
    audio_separado = fonte_audio != fonte_video
    fontes = resolver_video()
    if isinstance(fontes, tuple):
        return fontes
    return (fonte_audio if audio_separado else fontes), fontes


def trechos_manuais(trechos, fonte_audio, fonte_video, pasta_temp, execucao, termos, idioma, com_audio):
    """Modo manual: (transcrição, resultado) no formato da curadoria, com os trechos marcados à mão.

    Não há IA: cada trecho vira um corte, na ordem do vídeo. Com áudio, o Whisper transcreve só os
    trechos (a legenda); sem áudio, os cortes saem sem legenda. Trecho além do fim do vídeo é
    recusado com a duração real, antes de baixar qualquer coisa.
    """
    from core.audio import medir_duracao
    from core.config import formatar_tempo
    from core.hybrid import _transcrever_amostra
    from core.whisper import MAXIMO_CANTADO, carregar_modelo
    duracao = medir_duracao(fonte_video, execucao)
    if not duracao:
        raise com_motivo(ErroEsperado(tr('manual.sem_duracao')), 'video')
    ordenados = sorted(trechos, key=lambda t: (t['inicio'], t['fim']))
    fora = [str(n) for n, t in enumerate(ordenados, 1) if t['fim'] > duracao + .5]
    if fora:
        raise com_motivo(ErroEsperado(tr('manual.fora_do_video', duracao=formatar_tempo(duracao), trechos=', '.join(fora))), 'video')
    modelo = carregar_modelo(execucao) if com_audio else None
    tempos = {'extracao_audio_trechos': 0., 'transcricao_trechos': 0.}
    palavras, selecionados = [], []
    for indice, trecho in enumerate(ordenados):
        execucao.verificar()
        inicio, fim = trecho['inicio'], min(trecho['fim'], duracao)
        if modelo is not None:
            atualizar_estado(tr('status.manual_transcrevendo', atual=indice+1, total=len(ordenados)), 2,
                             30 + int(18 * indice / len(ordenados)))
            amostra = (modelo, fonte_audio, {'inicio': inicio, 'fim': fim}, Path(pasta_temp) / f"manual_{indice}.wav",
                       execucao, termos, tempos, idioma)
            extra = _transcrever_amostra(*amostra)
            if not extra['segmentos'] and fim - inicio <= MAXIMO_CANTADO:
                extra = _transcrever_amostra(*amostra, so_fala=False)   # pode ser um trecho só cantado
            palavras += [{'start': inicio + p['start'], 'end': inicio + p['end'], 'word': p['word'], 'amostra': indice}
                         for seg in extra['segmentos'] for p in seg['palavras']]
        selecionados.append({'inicio': inicio, 'fim': fim, 'amostra': indice, 'avaliacao': 'manual'})
    resumo = dict(situacao='manual', mensagem=tr('curadoria.manual', total=len(selecionados)),
                  selecionados=len(selecionados))
    # A margem da Revisão transcreve só o que ficou fora dos trechos (com áudio); sem áudio, não há o que transcrever.
    amostragem = [{'inicio': t['inicio'], 'fim': t['fim']} for t in selecionados] if modelo is not None else []
    return ({'duracao': duracao, 'palavras': palavras, 'amostragem': amostragem, 'manual': True},
            {'selecionados': selecionados, 'resumo_curadoria': resumo, 'tempos_manual': tempos})


def preparar_cortes_contextuais(entrada, fonte_audio, fonte_video, pasta_temp, max_cortes, execucao, ignorar_inicio, termos, resolver_video=None, modo="contexto", limite_amostras=40, idioma="pt", foco="", trechos=None):
    report_id = uuid.uuid4().hex + ".json"
    caminho = REPORT_DIR / report_id
    with estado_lock:
        estado_pipeline["relatorio_curadoria"] = f"/api/relatorios-curadoria/{report_id}"
    relatorio = {"entrada": entrada, "estado": "transcrevendo", "selecionados": [], "transcricao_por": identificador()}

    def registrar(dados):
        relatorio.update(dados)
        relatorio['modo'] = modo
        salvar_json(caminho, relatorio)

    registrar({})
    try:
        # Sem trilha de áudio (só no modo manual chega aqui): o corte ganha uma faixa de silêncio.
        com_audio = modo != 'manual' or tem_trilha(fonte_audio, 'a', execucao)
        # Vídeo do computador (celular): 10 bits e HDR viram SDR de 8 bits aqui, uma vez (core/cores.py).
        # Links (Twitch, YouTube, Kick) já chegam em 8 bits: só o formato vai junto, sem medir pela rede.
        filtro_cor = cores.filtro_do_arquivo(fonte_video) if plataforma(entrada) == 'arquivo' else cores.OITO_BITS
        if modo == 'manual':
            transcricao, resultado = trechos_manuais(trechos or [], fonte_audio, fonte_video, pasta_temp, execucao,
                                                     termos, idioma, com_audio)
            with estado_lock:
                estado_pipeline['resumo_curadoria'] = resultado['resumo_curadoria']
            registrar({**resultado, "termos_jogo": termos, "idioma": idioma, "estado": "extraindo"})
        elif modo in AMOSTRADOS:
            transcricao, _ = transcrever_hibrido(fonte_audio, pasta_temp, execucao, termos, ignorar_inicio,
                                                 limite_amostras, registrar, entrada=entrada, modo=modo, idioma=idioma)
            cache = str(REPORT_DIR / (report_id[:-5] + "_amostras.json"))
            salvar_json(cache, transcricao)
        else:
            transcricao, cache = transcrever_completo(fonte_audio, entrada, pasta_temp, execucao, termos, idioma)
        if modo != 'manual':
            registrar({"transcricao": cache, "termos_jogo": termos, "idioma": idioma, "foco": foco, "estado": "analisando"})
            inicio_curadoria = time.monotonic()
            resultado = analisar_contexto(transcricao, max_cortes, execucao, ignorar_inicio, termos, registrar,
                                          usar_cache=True, idioma=idioma, foco=foco)
            resumo = resultado.get('resumo_curadoria') or resumir_curadoria(resultado)
            with estado_lock:
                estado_pipeline['resumo_curadoria'] = resumo
            registrar({**resultado, "estado": "extraindo", "tempo_curadoria": time.monotonic()-inicio_curadoria})
        # Os links da CDN não são renovados por precaução: cada consulta à plataforma pode esbarrar num
        # bloqueio (o "not a bot" do YouTube) mesmo com os links atuais ainda válidos, e a análise inteira
        # se perdia. Um link vencido falha logo na extração (403), que pede links novos e tenta de novo.
        # Cortes que encostam na borda da amostra: transcreve além dela para fechar a frase.
        if modo in AMOSTRADOS and resultado["selecionados"]:
            reajustados = estender_bordas(resultado["selecionados"], transcricao, fonte_audio, pasta_temp,
                                          execucao, termos, idioma, ignorar_inicio)
            if reajustados:
                registro.atividade('transcricao', f"[Curadoria] {reajustados} corte(s) reajustado(s) com a fala além da amostra.")
                registrar({"selecionados": resultado["selecionados"], "bordas_estendidas": reajustados})
            execucao.verificar()
        inicio_extracao = time.monotonic()

        def extrair(indice, candidato):
            """Baixa um corte com a margem da Revisão e separa o trecho exato e as palavras dele."""
            # Links renovados num corte valem para os próximos.
            nonlocal fonte_audio, fonte_video
            execucao.verificar()
            inicio, fim = candidato["inicio"], candidato["fim"]
            trecho = str(Path(pasta_temp) / f"trecho_contexto_{indice+1}.mp4")
            # Baixa uma vez só o corte com a margem da Revisão de cada lado; o trecho exato sai desse
            # arquivo, localmente. Antes a margem era baixada de novo, pela rede, depois de cada render.
            a, b = max(0., inicio - MARGEM_REVISAO), min(transcricao['duracao'], fim + MARGEM_REVISAO)
            ampliado = str(Path(pasta_temp) / f"ampliado_contexto_{indice+1}.mp4")
            atualizar_estado(tr('status.corte_contexto', atual=indice+1, total=len(resultado['selecionados'])), 2, 49)
            identificacao = f"[Extração {indice+1}/{len(resultado['selecionados'])}]"
            registro.atividade('fonte', f"{identificacao} Iniciando trecho {inicio:.2f}s–{fim:.2f}s (duração {fim-inicio:.2f}s).")
            progresso = Path(pasta_temp) / f"progresso_contexto_{indice+1}.txt"
            def montar_comando():
                # Entra um pouco antes e corta exato na saída, já com os fluxos decodificados na mesma régua
                # de tempo. Com vídeo e áudio em listas HLS separadas (Twitch), o -ss na entrada cai em
                # segmentos diferentes: o vídeo chegava a começar quase 2 s depois do áudio, e o corte saía
                # dessincronizado.
                margem = min(MARGEM_EXTRACAO, a)
                def abrir(fonte):
                    opcoes, origem, antes = abrir_em(fonte, a - margem, b, pasta_temp)
                    return [*opcoes, "-ss", f"{antes:.3f}", "-i", origem]
                cmd = ["ffmpeg", "-y", "-nostats", "-progress", str(progresso), *abrir(fonte_video)]
                if not com_audio:
                    # Vídeo mudo: silêncio do tamanho do trecho, para o corte e a Revisão terem áudio.
                    cmd += ["-f", "lavfi", "-t", f"{b - a + margem:.3f}", "-i", "anullsrc=r=48000:cl=stereo",
                            "-map", "0:v:0", "-map", "1:a:0"]
                elif fonte_audio != fonte_video:
                    cmd += [*abrir(fonte_audio), "-map", "0:v:0", "-map", "1:a:0"]
                # crf 18: este arquivo vira a base da Revisão, que é renderizada de novo a cada ajuste.
                return cmd + ["-ss", f"{margem:.3f}", "-t", str(b-a), "-vf", filtro_cor,
                              "-c:v", "libx264", "-preset", "ultrafast",
                              "-crf", "18", "-c:a", "aac", "-b:a", "192k", ampliado]
            marco_corte = time.monotonic()
            # Sem -rw_timeout de propósito: no HLS ele faz o FFmpeg pular o pedaço que não chegou e seguir,
            # e o corte sairia com um salto. Travou, o trecho inteiro é baixado de novo.
            for tentativa in range(1, TENTATIVAS_EXTRACAO + 1):
                progresso.unlink(missing_ok=True)
                marco_tentativa = time.monotonic()
                try:
                    # A cada tentativa: os links podem ter sido renovados.
                    res = executar_comando(montar_comando(), execucao=execucao, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                           monitor=vigiar_avanco(progresso, LIMITE_SEM_AVANCO, identificacao))
                    falha = f"FFmpeg terminou com erro {res.returncode}" if res.returncode else None
                except PipelineCancelado:
                    registro.atividade('fonte', f"{identificacao} Cancelado após {time.monotonic()-marco_corte:.1f}s.")
                    raise
                except (SemAvanco, ErroFFmpeg) as parada:   # ErroFFmpeg: a lista do VOD longo não abriu
                    res, falha = None, str(parada)
                finally:
                    progresso.unlink(missing_ok=True)
                if not falha:
                    break
                registro.aviso('ffmpeg', f"{identificacao} {falha} após {time.monotonic()-marco_tentativa:.1f}s "
                                         f"(tentativa {tentativa}/{TENTATIVAS_EXTRACAO}).")
                if tentativa == TENTATIVAS_EXTRACAO:
                    erro = ErroFFmpeg(tr('ffmpeg.extrair_trecho'), res.stderr if res is not None else falha)
                    # Travou sem avançar em todas as tentativas: foi a conexão, não o vídeo.
                    raise erro if res is not None else com_motivo(erro, 'rede')
                execucao.verificar()
                time.sleep(ESPERA_NOVA_TENTATIVA)
                execucao.verificar()
                # Repetir um link recusado (403) ou vencido não adianta: pede links novos antes de tentar de novo.
                if resolver_video:
                    try:
                        fonte_audio, fonte_video = renovar_fontes(resolver_video, fonte_audio, fonte_video)
                        registro.atividade('fonte', f"{identificacao} Links novos obtidos da plataforma.")
                    except Exception as erro:  # noqa: BLE001 - sem links novos, tenta com os atuais
                        registro.aviso('fonte', f"{identificacao} Não foi possível renovar os links ({erro}); usando os atuais.")
                    execucao.verificar()
                registro.atividade('fonte', f"{identificacao} Baixando o trecho de novo.")
            # Um trecho sem imagem (a fonte só liberou o áudio) quebraria só na renderização, com o erro do FFmpeg.
            if not tem_trilha(ampliado, 'v', execucao):
                raise com_motivo(ValueError(tr('link.so_audio')), 'rede')
            cortar_trecho_local(ampliado, trecho, inicio - a, fim - inicio, execucao)
            registro.atividade('fonte', f"{identificacao} Extração concluída em {time.monotonic()-marco_corte:.1f}s.")
            palavras = [
                {"word": p["word"], "start": max(0, p["start"]-inicio), "end": min(fim, p["end"])-inicio}
                for p in transcricao["palavras"] if p["end"] > inicio and p["start"] < fim
                and (modo not in AMOSTRADOS + ("manual",) or p.get("amostra") == candidato.get("amostra"))
            ]
            palavras = nomes.corrigir(juntar_partidas(palavras), idioma)
            return {"inicio": inicio, "duracao": fim-inicio, "palavras": palavras,
                    "trecho_path": trecho, "curadoria": {**candidato, "relatorio": report_id},
                    "reserva_origem": dict(inicio=inicio, fim=fim, a=a, b=b, ampliado=ampliado,
                                           duracao=transcricao['duracao'], transcricao=transcricao,
                                           termos=termos, idioma=idioma)}

        # Um corte que falha não leva os outros junto: fica anotado, e os que deram certo seguem para a renderização.
        cortes, perdidos, sem_rede = [], [], 0
        for indice, candidato in enumerate(resultado["selecionados"]):
            rotulo = f"Corte {indice+1}/{len(resultado['selecionados'])} (extração)"
            if sem_rede == LIMITE_SEM_REDE:
                pular_corte(rotulo, candidato['inicio'], ErroEsperado(tr('pipeline.corte_sem_rede'), categoria='fonte'))
                continue
            try:
                cortes.append(extrair(indice, candidato))
                sem_rede = 0
            except PipelineCancelado:
                raise
            except Exception as erro:  # noqa: BLE001 - o motivo vai ao log e à tela; os outros cortes seguem
                execucao.verificar()
                pular_corte(rotulo, candidato['inicio'], erro)
                perdidos.append(erro)
                sem_rede = sem_rede + 1 if motivo_da_falha(erro) == REDE else 0
        if perdidos and not cortes:
            raise perdidos[0]
        registrar({"estado": "selecao_concluida", "tempo_extracao_video": time.monotonic()-inicio_extracao,
                   "observacao": "A renderização dos arquivos é uma etapa posterior."})
        if not cortes:
            raise com_motivo(ValueError(tr('pipeline.sem_cortes_falas')), 'sem_cortes')
        return cortes
    except PipelineCancelado:
        registrar({"estado": "cancelado"})
        raise
    except Exception as erro:
        registrar({"estado": "erro", "erro": str(erro), **({"erro_detalhe": erro.detalhe} if isinstance(erro, ErroFFmpeg) else {})})
        raise
