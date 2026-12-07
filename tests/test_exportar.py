"""Exportar cortes: só vídeos da galeria, nunca uma cópia pela metade, resultado por corte."""
import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi import HTTPException

from api.models import ExportRequest
from api.routes import exportar_selecionados


class ExportarTests(unittest.TestCase):
    def setUp(self):
        pasta = tempfile.TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        self.prontos = Path(pasta.name) / 'Cortes_Prontos'
        self.exportados = Path(pasta.name) / 'Cortes_Exportados'
        self.prontos.mkdir()
        for alvo, valor in (('PASTA_DESTINO', self.prontos), ('PASTA_EXPORTADOS', self.exportados)):
            caminho = patch(f'api.routes.{alvo}', str(valor))
            caminho.start()
            self.addCleanup(caminho.stop)

    def corte(self, nome, conteudo=b'video novo'):
        (self.prontos / nome).write_bytes(conteudo)

    def exportar(self, *nomes):
        return exportar_selecionados(ExportRequest(videos=[f'/videos/{n}' for n in nomes]))

    def test_exporta_e_cria_a_pasta(self):
        self.corte('a.mp4')
        resultado = self.exportar('a.mp4')
        self.assertEqual(resultado['arquivos'], ['a.mp4'])
        self.assertEqual((self.exportados / 'a.mp4').read_bytes(), b'video novo')
        self.assertEqual(resultado['atualizados'], [])
        self.assertEqual(os.listdir(self.exportados), ['a.mp4'])  # nenhum temporário sobrou

    def test_exportar_de_novo_substitui_a_copia_e_avisa(self):
        # Depois de uma correção na Revisão, exportar de novo é como a cópia exportada se atualiza.
        self.exportados.mkdir()
        (self.exportados / 'a.mp4').write_bytes(b'video antigo')
        self.corte('a.mp4')
        resultado = self.exportar('a.mp4')
        self.assertEqual(resultado['atualizados'], ['a.mp4'])
        self.assertEqual((self.exportados / 'a.mp4').read_bytes(), b'video novo')

    def test_so_aceita_videos_da_galeria(self):
        self.corte('a.mp4.json', b'{}')
        for pedido in (['a.mp4.json'], ['..'], ['a.mp4', 'notas.txt']):
            with self.subTest(pedido=pedido):
                with self.assertRaises(HTTPException) as erro:
                    exportar_selecionados(ExportRequest(videos=pedido))
                self.assertEqual(erro.exception.status_code, 400)
        self.assertFalse(self.exportados.exists())

    def test_falha_no_meio_nao_deixa_copia_cortada_e_nao_para_os_outros(self):
        self.exportados.mkdir()
        (self.exportados / 'a.mp4').write_bytes(b'video antigo')
        self.corte('a.mp4')
        self.corte('b.mp4')
        copia_real = shutil.copy2

        def disco_cheio_no_a(origem, destino):
            if os.path.basename(origem) == 'a.mp4':
                Path(destino).write_bytes(b'vid')  # parte gravada antes do erro
                raise OSError(28, 'No space left on device')
            return copia_real(origem, destino)
        with patch('api.routes.shutil.copy2', side_effect=disco_cheio_no_a):
            resultado = self.exportar('a.mp4', 'b.mp4')
        self.assertEqual(resultado['arquivos'], ['b.mp4'])
        self.assertEqual([f['nome'] for f in resultado['falhas']], ['a.mp4'])
        self.assertIn('No space left on device', resultado['falhas'][0]['motivo'])
        # A cópia anterior ficou intacta e nenhum pedaço sobrou na pasta.
        self.assertEqual((self.exportados / 'a.mp4').read_bytes(), b'video antigo')
        self.assertEqual(sorted(os.listdir(self.exportados)), ['a.mp4', 'b.mp4'])

    def test_copia_aberta_em_outro_programa_tem_frase_propria(self):
        self.corte('a.mp4')
        with patch('api.routes.os.replace', side_effect=PermissionError):
            resultado = self.exportar('a.mp4')
        self.assertEqual(resultado['arquivos'], [])
        self.assertIn('outro programa', resultado['falhas'][0]['motivo'])
        self.assertEqual(os.listdir(self.exportados), [])

    def test_corte_que_sumiu_entra_nas_falhas(self):
        self.corte('a.mp4')
        resultado = self.exportar('a.mp4', 'sumiu.mp4')
        self.assertEqual(resultado['arquivos'], ['a.mp4'])
        self.assertEqual(resultado['falhas'][0]['nome'], 'sumiu.mp4')


if __name__ == '__main__':
    unittest.main()
