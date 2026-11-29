"""Testes das regras de qualidade, sem conexão ao Supabase."""
from datetime import date
from decimal import Decimal
import unittest

import pandas as pd

from transformar_carregar import transformar


INICIO = date(2026, 10, 20)
FIM = date(2026, 11, 18)


def quadro(registros):
    # Simula os metadados que o leitor adiciona a cada página do Bronze.
    dados = pd.json_normalize(registros)
    dados["_particao"] = "amostra"
    dados["_pagina"] = 1
    dados["_linha"] = range(1, len(dados) + 1)
    return dados


class TestQualidade(unittest.TestCase):
    def test_despesas_separam_fora_do_periodo_invalidos_e_duplicados(self):
        base = dict(_deputado_id=7, codDocumento="9", codLote=1, parcela=0,
                    dataDocumento="2026-11-12T00:00:00", ano=2026, mes=11,
                    tipoDespesa="SERVIÇOS", valorDocumento=42.35, valorLiquido=-42.35)
        tabela, descartes, contagens = transformar(
            "despesas",
            quadro([base, base, dict(base, codDocumento="10", valorDocumento=-5),
                    dict(base, codDocumento="11", dataDocumento="2026-10-01"),
                    dict(base, codDocumento="0"), dict(base, codDocumento="12", dataDocumento="2026-11-31")]),
            INICIO, FIM, {"deputados": {7}},
        )
        self.assertEqual(tabela["valor_documento"].tolist(), [Decimal("42.35")])
        self.assertEqual(contagens, dict(brutos=6, fora_periodo=1, invalidos=3, duplicados=1, aceitos=1))
        self.assertIn("valor_documento_invalido", descartes["motivo"].tolist())

    def test_votacao_preserva_proposicao_fora_do_lote_e_vinculo_opcional(self):
        tabela, _, _ = transformar(
            "votacoes",
            quadro([
                {"id": "8-2", "data": "2026-11-12", "uriProposicaoObjeto": "https://host/api/v2/proposicoes/97"},
                {"id": "8-3", "data": "2026-11-12", "uriProposicaoObjeto": "https://host/api/v2/proposicoes/2"},
                {"id": "8-4", "data": "2026-11-12", "uriProposicaoObjeto": None},
            ]),
            INICIO, FIM, {"proposicoes": {2}},
        )
        self.assertEqual(tabela.loc[0, "proposicao_id_origem"], 97)
        self.assertTrue(pd.isna(tabela.loc[0, "proposicao_id"]))
        self.assertEqual(tabela.loc[1, "proposicao_id"], 2)
        self.assertTrue(pd.isna(tabela.loc[2, "proposicao_id"]))

    def test_partido_nulo_e_duplicado_sao_contabilizados(self):
        base = {"id": 1, "nome": "Partido", "sigla": "PA"}
        tabela, _, contagens = transformar(
            "partidos", quadro([base, base, dict(base, id=None), dict(base, id=2, nome=" ")]),
            INICIO, FIM, {},
        )
        self.assertEqual(tabela["id"].tolist(), [1])
        self.assertEqual(contagens, dict(brutos=4, fora_periodo=0, invalidos=2, duplicados=1, aceitos=1))


if __name__ == "__main__":
    unittest.main()


