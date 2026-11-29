"""Verifica a ordem da retomada e o recorte do e-mail semanal."""

from datetime import date, timedelta
import unittest

from executar_incremental import dias_pendentes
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
