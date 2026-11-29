# Testes automatizados da etapa 2. Cada teste monta um cenário, chama o código do extrator e
# compara o resultado com o esperado.
import json
import tempfile
import unittest
from pathlib import Path
# Mock e patch substituem a rede e a espera por respostas controladas. Assim é possível simular
# erros sem depender da API ao vivo.
from unittest.mock import MagicMock, Mock, patch

import requests

from extrair import API, Client, collect, inspect_partition

# Monta uma resposta fictícia com o mesmo formato básico da Câmara: dados e links. Devolve bytes
# para testar o arquivo tal como sairia da consulta.
def page(records, next_url=None):
    links = [] if next_url is None else [{"rel": "next", "href": next_url}]
    return json.dumps({"dados": records, "links": links}, ensure_ascii=False).encode()

class ExtractionTests(unittest.TestCase):
    # Cria uma pasta temporária nova para cada teste. O unittest limpa essa pasta ao final,
    # mantendo os dados reais do projeto separados.
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.next = API + "/deputados?pagina=2"

    # Simula duas páginas. Confere que a segunda URL foi seguida, que a soma das linhas está certa
    # e que os arquivos têm exatamente os bytes recebidos.
    def test_follows_pages_and_preserves_raw_bytes(self):
        bodies = [page([{"nome": "João"}], self.next), page([{"id": 2}])]
        get = Mock(side_effect=bodies)
        folder = self.root / "deputados"
        info, reused = collect(folder, "/deputados", {"itens": 100}, get)
        self.assertFalse(reused)
        # As asserções comparam o endereço usado, o total e o conteúdo salvo com os valores
        # esperados. Uma diferença faz o teste falhar.
        self.assertEqual(get.call_args_list[1].args, (self.next, None))
        self.assertEqual(info["records"], 2)
        self.assertEqual([(folder / x["file"]).read_bytes() for x in info["pages"]], bodies)
        self.assertEqual(inspect_partition(folder)["records"], 2)

    # Simula uma queda depois de salvar a primeira página. A tentativa parcial deve conservar a
    # página em disco, sem criar manifesto de conclusão.
    def test_resume_reuses_complete_partition_and_restarts_partial(self):
        folder = self.root / "partidos"
        failing = Mock(side_effect=[page([{"id": 1}], self.next), requests.ConnectionError("offline")])
        with self.assertRaises(requests.ConnectionError):
            collect(folder, "/deputados", {}, failing)
        self.assertFalse((folder / "manifesto.json").exists())
        self.assertEqual(len(list(folder.glob("*/pagina-*.json"))), 1)
        # A execução seguinte recomeça essa partição desde a primeira página. Depois de terminar,
        # uma terceira chamada reaproveita o manifesto.
        get = Mock(side_effect=[page([{"id": 1}], self.next), page([{"id": 2}])])
        baked, reused = collect(folder, "/deputados", {}, get)
        self.assertEqual(get.call_args_list[0].args, (API + "/deputados", {}))
        self.assertEqual(baked["records"], 2)
        self.assertFalse(reused)
        # Zera o histórico do mock para provar que a terceira chamada não pede nenhuma página à
        # API.
        get.reset_mock()
        self.assertTrue(collect(folder, "/deputados", {}, get)[1])
        get.assert_not_called()

    # Força três resultados na ordem: timeout, HTTP 503 e uma página válida. A saída do terminal
    # mostra as tentativas simuladas mesmo com o teste aprovado.
    def test_timeout_and_503_then_success(self):
        client = Client(rate=0)
        unavailable = MagicMock(status_code=503, headers={"Retry-After": "2"})
        ok = MagicMock(status_code=200, content=page([]))
        unavailable.__enter__.return_value = unavailable
        ok.__enter__.return_value = ok
        # Substitui a requisição e a espera durante este teste. Na saída, os números de segundos
        # mostram o que a coleta faria, enquanto a simulação roda imediatamente.
        with patch("extrair.requests.get", side_effect=[requests.Timeout(), unavailable, ok]) as get, patch("extrair.time.sleep") as sleep:
            self.assertEqual(client.get(API + "/deputados", None), ok.content)
        # Confere três chamadas e duas esperas de um e dois segundos.
        self.assertEqual(get.call_count, 3)
        self.assertEqual([call.args[0] for call in sleep.call_args_list], [1, 2])

    # Simula HTTP 404. O teste espera a exceção e verifica que o extrator fez apenas uma chamada.
    def test_non_retryable_http_stops(self):
        client = Client(rate=0)
        bad = MagicMock(status_code=404)
        bad.__enter__.return_value = bad
        bad.raise_for_status.side_effect = requests.HTTPError("404")
        with patch("extrair.requests.get", return_value=bad) as get:
            with self.assertRaises(requests.HTTPError):
                client.get(API + "/deputados", None)
        get.assert_called_once()

    # Entrega um link next de outro domínio. O teste exige que o extrator sinalize o link inválido
    # e deixe a partição sem manifesto.
    def test_bad_next_cannot_complete(self):
        get = Mock(return_value=page([], "https://example.com/outside"))
        folder = self.root / "despesas"
        with self.assertRaises(ValueError):
            collect(folder, "/deputados", {}, get)
        self.assertFalse((folder / "manifesto.json").exists())

    # Altera um JSON de teste após a gravação. A verificação deve detectar a diferença no tamanho
    # ou na assinatura SHA-256.
    def test_verify_detects_modified_raw_file(self):
        folder = self.root / "votacoes"
        info, _ = collect(folder, "/votacoes", {}, Mock(return_value=page([])))
        (folder / info["pages"][0]["file"]).write_bytes(b"alterado")
        with self.assertRaises(ValueError):
            inspect_partition(folder)

# Permite executar este arquivo diretamente. No terminal, python -m unittest -v exibe o nome e o
# resultado de cada cenário.
if __name__ == "__main__":
    unittest.main()


