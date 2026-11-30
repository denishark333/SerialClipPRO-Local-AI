"""Preparação dos cortes por contexto, sem alterar a composição visual final."""
from pathlib import Path
import subprocess
import uuid
from core.textos import tr
import time

from core.config import DATA_DIR, estado_pipeline, estado_lock, atualizar_estado
from core.execution import executar_comando, PipelineCancelado, tem_trilha
from core.transcription import transcrever_completo, salvar_json
from core.curation import analisar_contexto
from core.hybrid import transcrever_hibrido
from core.curation_status import resumir_curadoria
from core.erros import ErroFFmpeg

REPORT_DIR = DATA_DIR / "relatorios_curadoria"
#: Modos que transcrevem amostras da fonte em vez da fonte inteira.
AMOSTRADOS = ("hibrido", "picos")
#: Extração sem nenhum avanço por esse tempo (s) é dada como travada. Uma queda de conexão com a CDN
#: (anti-cheat de jogo, troca de rede) deixa o FFmpeg esperando para sempre um dado que não vem.
LIMITE_SEM_AVANCO = 60
#: Tentativas por corte antes de desistir; cada uma baixa o trecho inteiro de novo.
TENTATIVAS_EXTRACAO = 3
#: Pausa (s) antes de tentar de novo, para a rede se recompor.
ESPERA_NOVA_TENTATIVA = 3


class ExtracaoParada(Exception):
    """O FFmpeg da extração ficou sem avançar além do limite."""


def renovar_fontes(resolver_video, fonte_audio, fonte_video):
    """Links novos da plataforma (os de CDN vencem ou podem ser recusados). O áudio local da análise
    é mantido quando a plataforma só devolve o vídeo."""
    audio_separado = fonte_audio != fonte_video
    fontes = resolver_video()
    if isinstance(fontes, tuple):
        return fontes
    return (fonte_audio if audio_separado else fontes), fontes


def preparar_cortes_contextuais(entrada, fonte_audio, fonte_video, pasta_temp, max_cortes, execucao, ignorar_inicio, termos, resolver_video=None, modo="contexto", limite_amostras=40, idioma="pt", foco=""):
    report_id = uuid.uuid4().hex + ".json"
    caminho = REPORT_DIR / report_id
    estado_pipeline["relatorio_curadoria"] = f"/api/relatorios-curadoria/{report_id}"
    relatorio = {"entrada": entrada, "estado": "transcrevendo", "selecionados": []}

    def registrar(dados):
        relatorio.update(dados)
        relatorio['modo'] = modo
        salvar_json(caminho, relatorio)

    registrar({})
    try:
        if modo in AMOSTRADOS:
            transcricao, _ = transcrever_hibrido(fonte_audio, pasta_temp, execucao, termos, ignorar_inicio,
                                                 limite_amostras, registrar, entrada=entrada, modo=modo, idioma=idioma)
            cache = str(REPORT_DIR / (report_id[:-5] + "_amostras.json"))
            salvar_json(cache, transcricao)
        else:
            transcricao, cache = transcrever_completo(fonte_audio, entrada, pasta_temp, execucao, termos, idioma)
        registrar({"transcricao": cache, "termos_jogo": termos, "idioma": idioma, "foco": foco, "estado": "analisando"})
        inicio_curadoria = time.monotonic()
        resultado = analisar_contexto(transcricao, max_cortes, execucao, ignorar_inicio, termos, registrar,
                                      usar_cache=True, idioma=idioma, foco=foco)
        resumo = resultado.get('resumo_curadoria') or resumir_curadoria(resultado)
        with estado_lock:
            estado_pipeline['resumo_curadoria'] = resumo
        registrar({**resultado, "estado": "extraindo", "tempo_curadoria": time.monotonic()-inicio_curadoria})
        # A análise completa pode levar horas na CPU; renova URLs temporárias de CDN.
        if resolver_video and resultado["selecionados"]:
            execucao.verificar()
            fonte_audio, fonte_video = renovar_fontes(resolver_video, fonte_audio, fonte_video)
            execucao.verificar()
        cortes = []
        inicio_extracao = time.monotonic()
        for indice, candidato in enumerate(resultado["selecionados"]):
            execucao.verificar()
            inicio, fim = candidato["inicio"], candidato["fim"]
            trecho = str(Path(pasta_temp) / f"trecho_contexto_{indice+1}.mp4")
            atualizar_estado(tr('status.corte_contexto', atual=indice+1, total=len(resultado['selecionados'])), 2, 49)
            identificacao = f"[Extração {indice+1}/{len(resultado['selecionados'])}]"
            print(f"{identificacao} Iniciando trecho {inicio:.2f}s–{fim:.2f}s (duração {fim-inicio:.2f}s).", flush=True)
            progresso = Path(pasta_temp) / f"progresso_contexto_{indice+1}.txt"
            ultimo = [None, time.monotonic()]
            def monitorar(decorrido):
                dados = {}
                try:
                    with progresso.open('rb') as arquivo:
                        arquivo.seek(0, 2)
                        arquivo.seek(max(0, arquivo.tell() - 8192))
                        linhas = arquivo.read().decode('utf-8', errors='replace').splitlines()
                    for linha in linhas:
                        chave, separador, valor = linha.partition('=')
                        if separador:
                            dados[chave] = valor
                except OSError:
                    pass
                sinal = (dados.get('frame'), dados.get('out_time_us'))
                if sinal != ultimo[0] and sinal != (None, None):
                    ultimo[:] = [sinal, time.monotonic()]
                sem_avanco = time.monotonic() - ultimo[1]
                detalhe = (f"vídeo processado {dados.get('out_time', '?')}; velocidade {dados.get('speed', '?')}"
                           if dados else 'aguardando o primeiro progresso do FFmpeg')
                print(f"{identificacao} {decorrido:.0f}s decorridos; {detalhe}; "
                      f"{sem_avanco:.0f}s sem novo avanço observado.", flush=True)
                if sem_avanco >= LIMITE_SEM_AVANCO:
                    raise ExtracaoParada()
            def montar_comando():
                cmd = ["ffmpeg", "-y", "-nostats", "-progress", str(progresso), "-ss", str(inicio), "-i", fonte_video]
                if fonte_audio != fonte_video:
                    cmd += ["-ss", str(inicio), "-i", fonte_audio, "-map", "0:v:0", "-map", "1:a:0"]
                return cmd + ["-t", str(fim-inicio), "-c:v", "libx264", "-preset", "ultrafast", "-c:a", "aac", "-b:a", "192k", trecho]
            cmd = montar_comando()
            marco_corte = time.monotonic()
            # Sem -rw_timeout de propósito: no HLS ele faz o FFmpeg pular o pedaço que não chegou e seguir,
            # e o corte sairia com um salto. Travou, o trecho inteiro é baixado de novo.
            for tentativa in range(1, TENTATIVAS_EXTRACAO + 1):
                progresso.unlink(missing_ok=True)
                ultimo[:] = [None, time.monotonic()]
                marco_tentativa = time.monotonic()
                try:
                    res = executar_comando(cmd, execucao=execucao, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                           monitor=monitorar)
                    falha = f"FFmpeg terminou com erro {res.returncode}" if res.returncode else None
                except PipelineCancelado:
                    print(f"{identificacao} Cancelado após {time.monotonic()-marco_corte:.1f}s.", flush=True)
                    raise
                except ExtracaoParada:
                    res, falha = None, f"Sem avanço por {LIMITE_SEM_AVANCO}s; FFmpeg encerrado"
                finally:
                    progresso.unlink(missing_ok=True)
                if not falha:
                    break
                print(f"{identificacao} {falha} após {time.monotonic()-marco_tentativa:.1f}s "
                      f"(tentativa {tentativa}/{TENTATIVAS_EXTRACAO}).", flush=True)
                if tentativa == TENTATIVAS_EXTRACAO:
                    raise ErroFFmpeg(tr('ffmpeg.extrair_trecho'), res.stderr if res is not None else falha)
                execucao.verificar()
                time.sleep(ESPERA_NOVA_TENTATIVA)
                execucao.verificar()
                # Repetir um link recusado (403) ou vencido não adianta: pede links novos antes de tentar de novo.
                if resolver_video:
                    try:
                        fonte_audio, fonte_video = renovar_fontes(resolver_video, fonte_audio, fonte_video)
                        cmd = montar_comando()
                        print(f"{identificacao} Links novos obtidos da plataforma.", flush=True)
                    except Exception as erro:  # noqa: BLE001 - sem links novos, tenta com os atuais
                        print(f"{identificacao} Não foi possível renovar os links ({erro}); usando os atuais.", flush=True)
                    execucao.verificar()
                print(f"{identificacao} Baixando o trecho de novo.", flush=True)
            # Um trecho sem imagem (a fonte só liberou o áudio) quebraria só na renderização, com o erro do FFmpeg.
            if not tem_trilha(trecho, 'v', execucao):
                raise ValueError(tr('link.so_audio'))
            print(f"{identificacao} Extração concluída em {time.monotonic()-marco_corte:.1f}s.", flush=True)
            palavras = [
                {"word": p["word"], "start": max(0, p["start"]-inicio), "end": min(fim, p["end"])-inicio}
                for p in transcricao["palavras"] if p["end"] > inicio and p["start"] < fim
                and (modo not in AMOSTRADOS or p.get("amostra") == candidato.get("amostra"))
            ]
            cortes.append({"inicio": inicio, "duracao": fim-inicio, "palavras": palavras,
                           "trecho_path": trecho, "curadoria": {**candidato, "relatorio": report_id}})
        registrar({"estado": "selecao_concluida", "tempo_extracao_video": time.monotonic()-inicio_extracao,
                   "observacao": "A renderização dos arquivos é uma etapa posterior."})
        if not cortes:
            raise ValueError(tr('pipeline.sem_cortes_falas'))
        return cortes
    except PipelineCancelado:
        registrar({"estado": "cancelado"})
        raise
    except Exception as erro:
        registrar({"estado": "erro", "erro": str(erro), **({"erro_detalhe": erro.detalhe} if isinstance(erro, ErroFFmpeg) else {})})
        raise
