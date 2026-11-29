"""Mostra amostras dos JSONs já extraídos em tabelas no terminal."""

import argparse
from itertools import islice
import json
from pathlib import Path

# Cada coluna define o cabeçalho, o campo da fonte e a largura máxima no terminal.
# As colunas id_partido e id_deputado são referências exibidas a partir da URI
# do partido e da partição de despesas, respectivamente.
COLUNAS = {
    "deputados": (
        ("ID", "id", 10), ("Nome", "nome", 44), ("Partido", "siglaPartido", 13),
        ("UF", "siglaUf", 3), ("ID partido", "id_partido", 10),
    ),
    "partidos": (
        ("ID", "id", 10), ("Sigla", "sigla", 13), ("Nome", "nome", 68),
    ),
    "proposicoes": (
        ("ID", "id", 10), ("Tipo", "siglaTipo", 8), ("Número", "numero", 7),
        ("Apresentação", "dataApresentacao", 12), ("Ementa", "ementa", 63),
    ),
    "votacoes": (
        ("ID votação", "id", 16), ("Data", "data", 10), ("Órgão", "siglaOrgao", 12),
        ("Aprov. API", "aprovacao", 10), ("Descrição", "descricao", 60),
    ),
    "despesas": (
        ("ID deputado", "id_deputado", 11), ("Documento", "codDocumento", 12),
        ("Data doc.", "dataDocumento", 10), ("Tipo de despesa", "tipoDespesa", 60),
        ("Valor líquido", "valorLiquido", 14),
    ),
}
TITULOS = {
    "deputados": "DEPUTADOS",
    "partidos": "PARTIDOS",
    "proposicoes": "PROPOSIÇÕES",
    "votacoes": "VOTAÇÕES",
    "despesas": "DESPESAS (RESPOSTA MENSAL)",
}
DATAS = {"dataApresentacao", "data", "dataDocumento"}


def amostrar(lote, particoes, fonte):
    # O manifesto aponta para partições concluídas e lista seus arquivos.
    # Para a prévia, basta ler o JSON de cada página com a biblioteca padrão.
    for particao in particoes:
        chave = particao["key"]
        if chave.split("/")[0] != fonte:
            continue
        pasta = lote / chave
        manifesto = json.loads((lote / particao["manifest"]).read_bytes())

        # Nas despesas, o ID do deputado vem no caminho da partição, como
        # em despesas/62881/2026-11. O JSON da página contém os lançamentos.
        id_deputado = chave.split("/")[1] if fonte == "despesas" else None
        for pagina in manifesto["pages"]:
            conteudo = json.loads((pasta / pagina["file"]).read_bytes())
            for registro in conteudo["dados"]:
                yield registro, id_deputado


def valor_coluna(registro, campo, id_deputado):
    if campo == "id_deputado":
        return id_deputado
    if campo == "id_partido":
        return (registro.get("uriPartido") or "").rstrip("/").rsplit("/", 1)[-1]
    valor = registro.get(campo)
    # Para a prévia, mostramos só o dia. Os horários continuam no JSON bruto.
    if campo in DATAS and isinstance(valor, str):
        return valor[:10]
    return valor


def cell_text(valor, largura):
    # Deixa o terminal legível. O travessão representa valor ausente e os
    # textos longos recebem reticências. Nada é escrito de volta nos arquivos.
    if valor is None or valor == "":
        return "—"
    texto = " ".join(str(valor).split())
    return texto if len(texto) <= largura else texto[:largura - 1] + "…"


def imprimir_tabela(fonte, amostras, total):
    colunas = COLUNAS[fonte]
    print(f"{TITULOS[fonte]} | {len(amostras)} de {total:,} registros".replace(",", "."))
    print(" | ".join(f"{rotulo:<{largura}}" for rotulo, _, largura in colunas).rstrip())
    print("-+-".join("-" * largura for _, _, largura in colunas))
    for registro, id_deputado in amostras:
        celulas = (
            cell_text(valor_coluna(registro, campo, id_deputado), largura).ljust(largura)
            for _, campo, largura in colunas
        )
        print(" | ".join(celulas).rstrip())
    if not amostras:
        print("(sem registros)")
    print()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    pasta_padrao = Path(__file__).resolve().parent / "dados" / "2026-11-12_a_2026-11-18"
    parser.add_argument("--lote", type=Path, default=pasta_padrao, help="Pasta com manifesto-geral.json")
    parser.add_argument("--fonte", choices=COLUNAS, help="Mostra apenas uma das cinco fontes.")
    parser.add_argument("--linhas", type=int, default=5, help="Quantidade de linhas por fonte.")
    args = parser.parse_args()
    if args.linhas < 1:
        parser.error("--linhas precisa ser maior que zero.")

    manifesto = json.loads((args.lote / "manifesto-geral.json").read_bytes())
    print(f"PRÉVIA DAS EXTRAÇÕES | {manifesto['inicio']} a {manifesto['fim']}")
    print()
    fontes = (args.fonte,) if args.fonte else COLUNAS
    for fonte in fontes:
        # islice lê apenas as primeiras linhas necessárias para esta amostra.
        linhas = list(islice(amostrar(args.lote, manifesto["partitions"], fonte), args.linhas))
        imprimir_tabela(fonte, linhas, manifesto["datasets"][fonte]["records"])


if __name__ == "__main__":
    main()

