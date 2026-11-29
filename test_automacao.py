"""Verifica a ordem da retomada e o recorte do e-mail semanal."""

from contextlib import redirect_stderr, redirect_stdout
from datetime import date, timedelta
from io import StringIO
from pathlib import Path
import unittest
from unittest.mock import patch

from executar_incremental import dias_pendentes
from extrair import assemble
from gerar_resumo_semanal import gerar


class TesteAutomacao(unittest.TestCase):
    def test_sequencia_limitada_e_retomada(self):
        dia = date(2026, 11, 18)
        alvo = dia + timedelta(days=5)
        primeira = dias_pendentes(dia, alvo, 3)
        self.assertEqual(primeira, [date(2026, 11, n) for n in (19, 20, 21)])
        self.assertEqual(dias_pendentes(primeira[-1], alvo, 3),
                         [date(2026, 11, n) for n in (22, 23)])
        self.assertEqual(dias_pendentes(alvo, alvo, 3), [])

    def test_extracao_mantem_stdout_livre_para_json_do_n8n(self):
        dia = date(2026, 11, 19)
        saida, progresso = StringIO(), StringIO()
        def processar(*_args):
            return {"pages": [], "records": 0}
        with patch("extrair.records_of", return_value=[{"id": 1}]):
            with redirect_stdout(saida), redirect_stderr(progresso):
                assemble(Path("."), dia, dia, processar, 2)
        self.assertEqual(saida.getvalue(), "")
        self.assertIn("Partições visitadas:", progresso.getvalue())

    def test_resumo_soma_apenas_os_ultimos_sete_dias(self):
        dados = {
            "fim": "2026-11-09",
            "indicadores": [{"dia": f"2026-11-{n:02}", "proposicoes": 1,
                             "votacoes": 2, "despesas": 3} for n in range(1, 10)],
        }
        resultado = gerar(dados, "exemplo@example.com")
        self.assertEqual(resultado["destino"], "exemplo@example.com")
        self.assertIn("03/11/2026 a 09/11/2026", resultado["assunto"])
        self.assertIn("Proposições apresentadas: 7", resultado["mensagem"])
        self.assertIn("Despesas validadas: 21", resultado["mensagem"])


if __name__ == "__main__":
    unittest.main()
