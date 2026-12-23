"""Cada modelo tem o próprio prompt: ajustar um não muda o pedido nem o cache dos outros."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from core import curation, ia, prompts, provedores
from core.execution import Execucao
from core.idiomas import IDIOMAS

NEMOTRON = 'nvidia:nvidia/nemotron-3-ultra-550b-a55b'


class PromptsTests(unittest.TestCase):
    def test_todo_modelo_avaliado_tem_a_propria_linha(self):
        avaliados = set(ia.CATALOGO)
        for servico, dados in provedores.PROVEDORES.items():
            avaliados |= {servico} if dados.get('conta') else {f'{servico}:{modelo}' for modelo in dados['modelos']}
        self.assertEqual(set(prompts.PROMPTS), avaliados)

    def test_todo_prompt_explica_os_campos_que_o_app_exige(self):
        campos = [*curation.Resposta.model_json_schema()['$defs']['Momento']['required'], 'prioridades_do_criador', 'idioma_da_live']
        for identificador, prompt in prompts.PROMPTS.items():
            for campo in campos:
                with self.subTest(modelo=identificador, campo=campo):
                    self.assertIn(campo, prompt)

    def test_a_lista_de_campos_traz_cada_campo_da_resposta_na_ordem_da_resposta(self):
        # Sem formato obrigatório, o modelo segue a lista; um campo fora dela é esquecido.
        campos = list(curation.Momento.model_fields)
        for identificador, prompt in prompts.PROMPTS.items():
            lista = prompt.split('Campos, nesta ordem:', 1)[1].split('\n\n', 1)[0]
            itens = [linha[2:].split(':', 1)[0] for linha in lista.splitlines() if linha.startswith('- ')]
            nomes = [nome.strip() for item in itens for nome in item.replace(' e ', ',').replace(', ', ',').split(',')]
            with self.subTest(modelo=identificador):
                self.assertEqual(nomes, campos)

    def test_modelo_sem_linha_recebe_a_base_e_o_chatgpt_vale_para_todos_os_modelos_da_conta(self):
        with patch.dict(prompts.PROMPTS, {'chatgpt': 'do chatgpt', NEMOTRON: 'do nemotron'}):
            self.assertEqual(prompts.para('chatgpt:gpt-qualquer'), 'do chatgpt')
            self.assertEqual(prompts.para(NEMOTRON), 'do nemotron')
            for outro in ('gemma4:31b-cloud', 'nvidia:outro', 'gemini:gemini-3.1-flash-lite', 'modelo-novo'):
                self.assertEqual(prompts.para(outro), prompts.BASE)

    def test_motivo_e_titulo_saem_no_idioma_da_live(self):
        for identificador, prompt in prompts.PROMPTS.items():
            # Em português nada muda: o que já foi analisado continua valendo.
            self.assertEqual(prompts.para(identificador, 'pt'), prompt)
            for idioma in set(IDIOMAS) - {'pt', 'auto'}:
                with self.subTest(modelo=identificador, idioma=idioma):
                    pedido = prompts.para(identificador, idioma)
                    self.assertIn(prompts.TEXTOS_NO_IDIOMA[idioma], pedido)
                    self.assertNotIn(prompts.TEXTOS_EM_PORTUGUES, pedido)
                    self.assertIn(f'- motivo (em {IDIOMAS[idioma]}): ', pedido)
                    self.assertIn(f'- titulo (em {IDIOMAS[idioma]}): ', pedido)

    def test_idioma_nao_reconhecido_fica_com_o_pedido_de_sempre(self):
        self.assertEqual(prompts.para('gemma4:12b', None), prompts.BASE)

    def test_a_analise_usa_o_idioma_escolhido_ou_o_reconhecido_na_fala(self):
        fala = 'And this is what we have to do, you know, it was the best of the two.'
        segmentos = [{'id': f's{n:06}', 'start': n * 10, 'end': n * 10 + 9, 'text': fala} for n in range(4)]
        enviados = []

        class Cliente:
            def chat(self, **pedido):
                enviados.append(pedido['messages'][0]['content'])
                return {'message': {'content': json.dumps({'momentos': []})}}
        with patch.object(ia, 'identificador', return_value='gemma4:12b'), patch.object(ia, 'cliente', return_value=Cliente()):
            for idioma in ('pt', 'en', 'auto'):
                curation.analisar_contexto({'duracao': 40, 'segmentos': segmentos}, 1, Execucao(), idioma=idioma)
        self.assertEqual(enviados, [prompts.BASE, *[prompts.para('gemma4:12b', 'en')] * 2])

    def test_ajustar_um_modelo_so_refaz_a_analise_dele(self):
        segmentos = [{'id': f's{n:06}', 'start': n * 10, 'end': n * 10 + 9, 'text': 'Fala de teste.'} for n in range(4)]
        enviados = []

        class Cliente:
            def chat(self, **pedido):
                enviados.append(pedido['messages'][0]['content'])
                return {'message': {'content': json.dumps({'momentos': []})}}

        def analisar(identificador):
            with patch.object(ia, 'identificador', return_value=identificador), patch.object(ia, 'cliente', return_value=Cliente()):
                return curation.analisar_contexto({'duracao': 40, 'segmentos': segmentos}, 1, Execucao(), usar_cache=True)
        with tempfile.TemporaryDirectory() as pasta, patch.object(curation.transcription, 'CACHE_DIR', Path(pasta)):
            antes = analisar(NEMOTRON)
            analisar('gemma4:12b')
            self.assertEqual(enviados, [prompts.BASE] * 2)
            with patch.dict(prompts.PROMPTS, {NEMOTRON: prompts.BASE + ' Ajuste.'}):
                depois = analisar(NEMOTRON)
                analisar('gemma4:12b')
            self.assertEqual(enviados[2:], [prompts.BASE + ' Ajuste.'], 'só o Nemotron é analisado de novo')
        self.assertNotEqual(antes['prompt_id'], depois['prompt_id'])


if __name__ == '__main__':
    unittest.main()
