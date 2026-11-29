"""Resume as chaves observadas no JSON bruto sem alterar os arquivos."""
# Este diagnóstico ajuda a planejar as relações da próxima etapa. A execução lê os dados existentes
# e imprime contagens, preservando os JSONs.
import argparse
from collections import Counter
import json
from pathlib import Path
import re

# Reaproveita o leitor que respeita a lista de páginas confirmadas no manifesto.
from extrair import records_of

# Extrai o número final de uma referência, como /partidos/37903. Se a URI estiver ausente ou não
# corresponder à fonte, devolve None.
def uri_id(value, dataset):
    match = re.search(r"/" + dataset + r"/(\d+)/?$", value or "")
    return int(match.group(1)) if match else None

# Abre o manifesto geral. Para cada partição, abre o manifesto local e reúne os registros
# confirmados por tipo de fonte.
def profile(root):
    manifest = json.loads((root / "manifesto-geral.json").read_bytes())
    sources = {name: [] for name in manifest["datasets"]}
    for part in manifest["partitions"]:
        folder = root / part["key"]
        info = json.loads((folder / "manifesto.json").read_bytes())
        # Nas despesas, recupera o ID do deputado pelo caminho da partição, pois esse identificador
        # veio na URL original da consulta.
        deputy = int(part["key"].split("/")[1]) if part["key"].startswith("despesas/") else None
        source = part["key"].split("/")[0]
        sources[source].extend((deputy, row) for row in records_of(folder, info))

    # Para cada cadastro ou fato com ID próprio, conta IDs distintos, ausentes e repetidos. Essas
    # contagens ajudam a escolher a chave primária.
    primary = {}
    for name in ("deputados", "partidos", "proposicoes", "votacoes"):
        ids = [row.get("id") for _, row in sources[name]]
        unique = set(i for i in ids if i not in (None, ""))
        primary[name] = {"distinct_ids": len(unique), "null_ids": ids.count(None) + ids.count(""),
                         "repeated_ids": sum(i not in (None, "") for i in ids) - len(unique)}

    # Monta conjuntos de IDs para checar quais referências de deputados e votações encontram o
    # registro correspondente no lote.
    parties = {row["id"] for _, row in sources["partidos"]}
    deputy_parties = [uri_id(row.get("uriPartido"), "partidos") for _, row in sources["deputados"]]
    propositions = {row["id"] for _, row in sources["proposicoes"]}
    vote_targets = [uri_id(row.get("uriProposicaoObjeto"), "proposicoes") for _, row in sources["votacoes"]]

    # Conta quantas ocorrências excedem uma linha por chave candidata. Três linhas com a mesma
    # chave correspondem a duas repetições.
    def repeats(items):
        counts = Counter(items)
        return sum(n - 1 for n in counts.values())

    # As despesas vieram por competência mensal. O corte pela data do documento é usado aqui apenas
    # para contagem diagnóstica.
    expenses = sources["despesas"]
    start, end = manifest["inicio"], manifest["fim"]
    expense_dates = [(row.get("dataDocumento") or "")[:10] for _, row in expenses]
    # Compara uma chave simples (deputado e documento) com uma candidata mais detalhada (deputado,
    # documento, lote e parcela).
    docs = [(deputy, row.get("codDocumento")) for deputy, row in expenses]
    candidates = [(deputy, row.get("codDocumento"), row.get("codLote"), row.get("parcela"))
                  for deputy, row in expenses]
    # Produz o relatório de unicidade, cobertura dos vínculos, datas e chaves de despesas em
    # formato JSON.
    return {
        "primary_keys": primary,
        "deputados_partidos": {
            "matched": sum(i in parties for i in deputy_parties),
            "without_uri_id": deputy_parties.count(None),
            "missing_party_ids": sorted(set(i for i in deputy_parties if i is not None and i not in parties)),
        },
        # Separa votações com vínculo no piloto, sem URI e com URI para uma proposição que está
        # fora do lote.
        "votacoes_proposicoes": {
            "matched_in_window": sum(i in propositions for i in vote_targets),
            "without_uri_id": vote_targets.count(None),
            "missing_in_window": sum(i is not None and i not in propositions for i in vote_targets),
        },
        "despesas": {
            "rows_in_month": len(expenses),
            "document_dates_in_pilot": sum(start <= value <= end for value in expense_dates),
            "missing_document_date": expense_dates.count(""),
            "duplicate_deputy_document_key": repeats(docs),
            "duplicate_deputy_document_batch_installment_key": repeats(candidates),
            "missing_document_number": sum(i[1] in (None, "", "0", 0) for i in docs),
            "unique_deputies_with_expenses": len({deputy for deputy, _ in expenses}),
        },
    }

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    # Recebe o diretório do lote no terminal e imprime o diagnóstico para a equipe revisar.
    parser.add_argument("lote", type=Path)
    args = parser.parse_args()
    print(json.dumps(profile(args.lote), ensure_ascii=False, indent=2))

