"""Mensagens do backend no idioma da interface."""
import re
import unittest
from unittest.mock import patch

from core import interface, textos
from core.curation_status import mensagem_conclusao, resumir_curadoria
from core.erros import resumir_ffmpeg
from core.textos import TEXTOS, tr


class TextosTests(unittest.TestCase):
    def em(self, idioma):
        return patch.object(interface, 'idioma', return_value=idioma)

    def test_mesmas_variaveis_nos_dois_idiomas(self):
        for chave, (pt, en) in TEXTOS.items():
            variaveis = lambda texto: sorted(re.findall(r'\{(\w+)\}', texto))
            self.assertEqual(variaveis(pt), variaveis(en), chave)
            self.assertTrue(pt.strip() and en.strip(), chave)

    def test_segue_o_idioma_da_interface(self):
        with self.em('en'):
            self.assertEqual(tr('status.passo3', atual=2, total=5), 'Step 3/3: Rendering clip 2 of 5...')
            self.assertEqual(mensagem_conclusao(None, '01:02'), 'Pipeline Completed Successfully! (01:02)')
        with self.em('pt-BR'):
            self.assertEqual(tr('status.passo3', atual=2, total=5), 'Passo 3/3: Renderizando corte 2 de 5...')

    def test_toda_chave_usada_no_codigo_existe(self):
        from pathlib import Path
        raiz = Path(__file__).resolve().parent.parent
        arquivos = [arquivo for arquivo in [*raiz.glob('core/*.py'), *raiz.glob('api/*.py'), raiz / 'desktop.py', raiz / 'main.py']
                    if arquivo.name != 'textos.py']  # a docstring de textos.py tem tr('chave') como exemplo
        usadas = {chave for arquivo in arquivos
                  for chave in re.findall(r"""\btr\(\s*['"]([\w.:]+)['"]""", arquivo.read_text(encoding="utf-8"))}
        self.assertGreater(len(usadas), 100)
        self.assertEqual(sorted(usadas - set(TEXTOS)), [])

    def test_chave_desconhecida_volta_como_esta(self):
        self.assertEqual(tr('nao.existe'), 'nao.existe')

    def test_erro_do_ffmpeg_e_resumo_da_curadoria_em_ingles(self):
        with self.em('en'):
            self.assertIn('the server refused access', resumir_ffmpeg('HTTP error 403 Forbidden'))
            resumo = resumir_curadoria({'janelas': [{'estado': 'analisado'}, {'estado': 'erro'}], 'selecionados': []})
        self.assertEqual(resumo['mensagem'], 'Partial curation: 1 of 2 blocks were not evaluated.')

    def test_perfil_do_modelo_traduzido_mas_ordenacao_estavel(self):
        from core import ia
        with self.em('en'):
            item = ia.descrever({'nome': 'gemma4:12b', 'tamanho_gb': 8.0})
        self.assertEqual((item['perfil'], item['perfil_id']), ('Recommended', 'Recomendado'))
        self.assertTrue(item['descricao'].startswith('Best curation'))


if __name__ == '__main__':
    unittest.main()
