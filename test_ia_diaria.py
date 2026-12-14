"""Testes sem chamadas à OpenAI nem escrita no banco."""
import unittest
from unittest.mock import MagicMock, patch
from datetime import date

import classificar_diario as job
from atualizar_relatorio import sincronizar


class TesteRotina(unittest.TestCase):
    def setUp(self):
        self.conn = MagicMock()
        self.cursor = self.conn.cursor.return_value.__enter__.return_value
        self.cursor.fetchone.side_effect = [(True,), (date(2026, 12, 12),), (10,)]

    def cobertura(self, n):
        return dict(pendentes=n, maior_pendente=321)

    @patch.object(job.ia, "executar")
    @patch.object(job, "medir")
    def test_limite_e_ultimo_lote(self, medir, chamar):
        medir.side_effect = [self.cobertura(129), self.cobertura(0)]
        chamar.side_effect = [dict(classificacoes=[None]*n, tokens_temas=0, tokens_ementas=n)
                              for n in (100, 29)]
        saida = job.completar(self.conn)
        self.assertEqual([chamada.args[1].limite for chamada in chamar.call_args_list], [100, 29])
        self.assertEqual(saida["tokens"], 129)
        self.assertEqual(saida["pendentes"], 0)

    @patch.object(job.ia, "executar")
    @patch.object(job, "medir")
    def test_em_dia_nao_gasta(self, medir, chamar):
        medir.return_value = self.cobertura(0)
        self.assertEqual(job.completar(self.conn)["tokens"], 0)
        chamar.assert_not_called()

    @patch.object(job.ia, "executar")
    @patch.object(job, "medir")
    def test_validacao_nao_chama_api(self, medir, chamar):
        medir.return_value = self.cobertura(50)
        self.assertEqual(job.completar(self.conn, validar=True)["pendentes"], 50)
        chamar.assert_not_called()

    @patch.object(job.ia, "executar")
    @patch.object(job, "medir")
    def test_volume_excessivo(self, medir, chamar):
        medir.return_value = self.cobertura(3001)
        with self.assertRaises(RuntimeError):
            job.completar(self.conn)
        chamar.assert_not_called()

    def test_atualiza_apenas_tema_preservando_sem_texto(self):
        original = [[1,"dia","PL",1,2026,None,None,"Internet"],
                    [2,"dia","PL",2,2026,None,None,None]]
        banco = [[1,"dia","PL",1,2026,"Tecnologia",None,"Internet"],original[1]]
        self.assertEqual(sincronizar(original,banco,{"dia":2}),banco)
        for invalido in [original, banco[:1], [banco[0],banco[0]]]:
            with self.assertRaises(ValueError):
                sincronizar(original,invalido,{"dia":2})
