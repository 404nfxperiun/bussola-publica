"""Testes locais do contrato da API e da medição, sem custo externo."""

import unittest
from unittest.mock import Mock

from classificar_temas import MODELO, custo_usd, embeddings_api, estimar_ementas, opcoes


class TesteClassificacao(unittest.TestCase):
    def resposta(self, dados, tokens=37):
        sessao = Mock()
        sessao.post.return_value.status_code = 200
        sessao.post.return_value.json.return_value = {
            "model": MODELO, "data": dados, "usage": {"prompt_tokens": tokens},
        }
        return sessao

    def test_api_preserva_a_ordem_do_texto_e_usa_tokens_reais(self):
        primeiro = [1.0] + [0.0] * 1535
        segundo = [0.0, 1.0] + [0.0] * 1534
        sessao = self.resposta([
            {"index": 1, "embedding": segundo}, {"index": 0, "embedding": primeiro},
        ])
        vetores, tokens = embeddings_api(sessao, ["ementa A", "ementa B"])
        self.assertEqual(vetores, [primeiro, segundo])
        self.assertEqual(tokens, 37)
        self.assertEqual(sessao.post.call_args.kwargs["json"]["model"], MODELO)

    def test_api_recusa_indice_repetido_e_vetor_nulo(self):
        vetor = [1.0] + [0.0] * 1535
        sessao = self.resposta([{"index": 0, "embedding": vetor}] * 2)
        with self.assertRaisesRegex(ValueError, "índices"):
            embeddings_api(sessao, ["A", "B"])

        sessao = self.resposta([{"index": 0, "embedding": [0.0] * 1536}])
        with self.assertRaisesRegex(ValueError, "vetor"):
            embeddings_api(sessao, ["A"])

    def test_custo_separa_medicao_e_projecao(self):
        self.assertEqual(custo_usd(1_000_000), "0.02000000")
        self.assertEqual(estimar_ementas(51, 1_000), "0.00010200")

    def test_piloto_e_a_opcao_padrao_e_lote_tem_limite_explicito(self):
        self.assertFalse(opcoes([]).lote)
        for argumentos in (["--lote"], ["--limite", "11"], ["--lote", "--limite", "1000"]):
            with self.subTest(argumentos=argumentos), self.assertRaises(SystemExit):
                opcoes(argumentos)


if __name__ == "__main__":
    unittest.main()
