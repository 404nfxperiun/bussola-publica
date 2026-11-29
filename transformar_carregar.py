"""Aplica regras de qualidade em Pandas e carrega as três camadas no PostgreSQL."""

import argparse
from datetime import date
from decimal import Decimal, InvalidOperation
from hashlib import sha256
import json
import os
from pathlib import Path
import sys

import numpy as np
import pandas as pd
import psycopg2
from dotenv import load_dotenv
from psycopg2 import sql
from psycopg2.extras import Json, execute_values

from extrair import assemble, inspect_partition, unpack

FONTES = ("partidos", "deputados", "proposicoes", "votacoes", "despesas")
CHAVES = {
    "partidos": ("id",), "deputados": ("id",), "proposicoes": ("id",), "votacoes": ("id",),
    "despesas": ("deputado_id", "documento", "cod_lote", "parcela"),
}
ORIGEM = ("_particao", "_pagina", "_linha")
CENTAVO = Decimal("0.01")
LIMITE_MOEDA = Decimal("99999999999999.99")


def inteiro(coluna, minimo=1, maximo=9_007_199_254_740_991):
    """Converte números inteiros válidos e marca ausentes ou inválidos."""
    numero = pd.to_numeric(coluna, errors="coerce")
    numero = numero.where(numero.between(minimo, maximo))
    return numero.where(numero.mod(1).eq(0)).astype("Int64")


def texto(coluna):
    return coluna.astype("string").str.strip().replace("", pd.NA)


def dinheiro(valor):
    # Decimal preserva a precisão dos centavos antes de gravar em NUMERIC.
    try:
        importe = Decimal(str(valor))
        if not importe.is_finite() or not CENTAVO <= importe <= LIMITE_MOEDA:
            return None
        return importe if importe == importe.quantize(CENTAVO) else None
    except InvalidOperation:
        return None


def id_da_uri(coluna, rota):
    # Extrai o ID original da referência. O vínculo relacional é conferido à parte.
    return inteiro(texto(coluna).str.extract(r"/" + rota + r"/([0-9]+)/?$", expand=False))


def transformar(fonte, df, inicio, fim, ids_aceitos):
    """Normaliza uma fonte e separa aceitos e descartes com uma razão por linha."""
    def campo(nome):
        return df.get(nome, pd.Series(pd.NA, index=df.index, dtype="object"))

    def num(nome, minimo=1, maximo=9_007_199_254_740_991):
        return inteiro(campo(nome), minimo, maximo)

    def txt(nome):
        return texto(campo(nome))

    tabela = pd.DataFrame(index=df.index)
    motivos = pd.Series("", index=df.index, dtype="string")

    def marcar(condicao, motivo):
        # Uma linha entra em uma só categoria para o relatório fechar com o bruto.
        motivos.loc[motivos.eq("") & condicao.fillna(False)] = motivo

    def data_coluna(origem, destino):
        dias = pd.to_datetime(txt(origem).str.slice(0, 10), format="%Y-%m-%d", errors="coerce")
        tabela[destino] = dias.dt.date
        marcar(dias.isna(), "data_ausente_ou_invalida")
        marcar(~dias.between(pd.Timestamp(inicio), pd.Timestamp(fim)), "fora_periodo")

    if fonte == "partidos":
        tabela["id"], tabela["sigla"], tabela["nome"] = num("id"), txt("sigla"), txt("nome")
        obrigatorios = ("id", "sigla", "nome")
    elif fonte == "deputados":
        tabela["id"], tabela["nome"] = num("id"), txt("nome")
        uf = txt("siglaUf").str.upper()
        tabela["uf"] = uf.where(uf.str.fullmatch(r"[A-Z]{2}").fillna(False))
        tabela["legislatura"] = num("idLegislatura", maximo=2_147_483_647)
        partido = id_da_uri(campo("uriPartido"), "partidos")
        tabela["partido_id"] = partido.where(partido.isin(ids_aceitos["partidos"]))
        tabela["sigla_partido"] = txt("siglaPartido")
        obrigatorios = ("id", "nome", "uf")
    elif fonte == "proposicoes":
        data_coluna("dataApresentacao", "data_apresentacao")
        tabela["id"], tabela["tipo"] = num("id"), txt("siglaTipo")
        tabela["numero"] = num("numero", 0, 2_147_483_647)
        tabela["ano"] = num("ano", 1, 9999)
        tabela["ementa"], tabela["uri"] = txt("ementa"), txt("uri")
        obrigatorios = ("id", "tipo")
    elif fonte == "votacoes":
        data_coluna("data", "data")
        tabela["id"], tabela["orgao"], tabela["descricao"] = txt("id"), txt("siglaOrgao"), txt("descricao")
        tabela["aprovacao"] = num("aprovacao", -32768, 32767)
        proposicao = id_da_uri(campo("uriProposicaoObjeto"), "proposicoes")
        tabela["proposicao_id_origem"] = proposicao
        tabela["proposicao_id"] = proposicao.where(proposicao.isin(ids_aceitos["proposicoes"]))
        obrigatorios = ("id",)
    else:
        data_coluna("dataDocumento", "data_documento")
        tabela["deputado_id"], tabela["documento"] = num("_deputado_id"), num("codDocumento")
        tabela["cod_lote"], tabela["parcela"] = num("codLote", 0), num("parcela", 0, 2_147_483_647)
        tabela["ano_competencia"], tabela["mes_competencia"] = num("ano", 2000, 9999), num("mes", 1, 12)
        tabela["tipo"] = txt("tipoDespesa")
        tabela["valor_documento"] = campo("valorDocumento").map(dinheiro)
        obrigatorios = (*CHAVES["despesas"], "ano_competencia", "mes_competencia", "tipo")
        marcar(tabela["valor_documento"].isna(), "valor_documento_invalido")

    marcar(tabela[list(obrigatorios)].isna().any(axis=1), "campo_obrigatorio_invalido")
    if fonte == "despesas":
        marcar(~tabela["deputado_id"].isin(ids_aceitos["deputados"]), "deputado_sem_dimensao")

    # Primeiro escolhemos as linhas válidas. Entre elas, conservamos a primeira
    # ocorrência de cada chave e mantemos o endereço das demais no Bronze.
    validas = tabela.loc[motivos.eq("")]
    unicas = validas.drop_duplicates(subset=list(CHAVES[fonte]), keep="first")
    motivos.loc[validas.index.difference(unicas.index)] = "duplicado"
    rejeitadas = df.loc[motivos.ne(""), list(ORIGEM)].copy()
    rejeitadas.columns = ["particao", "pagina", "linha"]
    rejeitadas["motivo"] = motivos.loc[rejeitadas.index]
    contagens = {
        "brutos": len(df),
        "fora_periodo": int(motivos.eq("fora_periodo").sum()),
        "invalidos": int((~motivos.isin(["", "fora_periodo", "duplicado"])).sum()),
        "duplicados": int(motivos.eq("duplicado").sum()),
        "aceitos": len(unicas),
    }
    return unicas, rejeitadas, contagens


def preparar(pasta):
    """Lê e confere o lote da etapa 2 antes de montar os DataFrames."""
    manifesto = json.loads((pasta / "manifesto-geral.json").read_bytes())
    inicio, fim = date.fromisoformat(manifesto["inicio"]), date.fromisoformat(manifesto["fim"])

    def conferir(chave, rota, filtros):
        parte = inspect_partition(pasta / chave)
        if (parte["endpoint"], parte["parameters"]) != (rota, filtros):
            raise ValueError(f"Consulta divergente para {chave}")
        return parte

    if assemble(pasta, inicio, fim, conferir, 1) != manifesto:
        raise ValueError("Manifesto geral divergente")
    quadros = {fonte: [] for fonte in FONTES}
    paginas = []
    assinatura = sha256(f"{inicio}/{fim}\n".encode())
    for item in manifesto["partitions"]:
        chave = item["key"]
        parte = json.loads((pasta / item["manifest"]).read_bytes())
        fonte = chave.split("/")[0]
        for numero, pagina in enumerate(parte["pages"], start=1):
            raw = (pasta / chave / pagina["file"]).read_bytes()
            digest = sha256(raw).hexdigest()
            if digest != pagina["sha256"]:
                raise ValueError(f"JSON mudou durante a leitura: {chave}, página {numero}")
            assinatura.update(f"{chave}/{numero}/{digest}\n".encode())
            paginas.append((chave, numero, parte["endpoint"], Json(parte["parameters"]),
                            f"{chave}/{pagina['file']}", digest, pagina["records"], raw.decode("utf-8-sig")))
            registros, _ = unpack(raw)
            if registros:
                # json_normalize transforma dados em um DataFrame e mantém
                # a posição da linha para ligar os descartes ao JSON original.
                quadro = pd.json_normalize(registros)
                quadro["_particao"], quadro["_pagina"] = chave, numero
                quadro["_linha"] = range(1, len(quadro) + 1)
                if fonte == "despesas":
                    quadro["_deputado_id"] = int(chave.split("/")[1])
                quadros[fonte].append(quadro)

    tabelas, rejeicoes, qualidade, ids = {}, [], {}, {}
    for fonte in FONTES:
        partes = quadros[fonte]
        df = pd.concat(partes, ignore_index=True) if partes else pd.DataFrame(columns=ORIGEM)
        tabela, descartes, contagens = transformar(fonte, df, inicio, fim, ids)
        if contagens["brutos"] != manifesto["datasets"][fonte]["records"]:
            raise ValueError(f"Total bruto divergente: {fonte}")
        tabelas[fonte], qualidade[fonte] = tabela, contagens
        rejeicoes.append(descartes)
        if "id" in tabela:
            ids[fonte] = set(tabela["id"])
    return assinatura.hexdigest(), inicio, fim, paginas, tabelas, pd.concat(rejeicoes, ignore_index=True), qualidade


def linhas(df):
    # Converte tipos do Pandas e do NumPy em valores aceitos por psycopg2.
    for linha in df.itertuples(index=False, name=None):
        yield tuple(None if pd.isna(v) else v.item() if isinstance(v, np.generic) else v for v in linha)


def inserir(cursor, schema, tabela, colunas, chaves, registros, lote=200):
    nome = sql.Identifier(schema, tabela)
    cols = sql.SQL(", ").join(map(sql.Identifier, colunas))
    conflito = sql.SQL(", ").join(map(sql.Identifier, chaves))
    atualizacoes = sql.SQL(", ").join(
        sql.SQL("{x} = excluded.{x}").format(x=sql.Identifier(c)) for c in colunas if c not in chaves
    )
    comando = sql.SQL("insert into {} ({}) values %s on conflict ({}) do update set {}").format(
        nome, cols, conflito, atualizacoes
    )
    execute_values(cursor, comando, registros, page_size=lote)


def carregar(dsn, pacote):
    lote_id, inicio, fim, paginas, tabelas, rejeicoes, qualidade = pacote
    con = psycopg2.connect(dsn, connect_timeout=15)
    try:
        # Uma transação publica o conjunto completo ou desfaz a rodada.
        with con, con.cursor() as cur:
            cur.execute("select pg_advisory_xact_lock(%s)", (314031,))
            inserir(cur, "bronze", "lotes", ("id", "inicio", "fim", "paginas"), ("id",),
                    [(lote_id, inicio, fim, len(paginas))])
            inserir(cur, "bronze", "paginas_api",
                    ("lote_id", "particao", "pagina", "endpoint", "parametros", "arquivo", "sha256", "registros", "payload"),
                    ("lote_id", "particao", "pagina"), [(lote_id, *p) for p in paginas], lote=20)
            inserir(cur, "bronze", "rejeicoes", ("lote_id", *rejeicoes.columns),
                    ("lote_id", "particao", "pagina", "linha"), [(lote_id, *r) for r in linhas(rejeicoes)])
            campos = tuple(qualidade["partidos"])
            inserir(cur, "bronze", "qualidade", ("lote_id", "fonte", *campos),
                    ("lote_id", "fonte"), [(lote_id, f, *[totais[c] for c in campos]) for f, totais in qualidade.items()])
            for fonte, df in tabelas.items():
                inserir(cur, "prata", fonte, (*df.columns, "lote_id"), CHAVES[fonte],
                        [(*r, lote_id) for r in linhas(df)])

            # Ouro agrega a Prata. O calendário de 30 dias inclui dias zerados.
            inserir(cur, "ouro", "cargas_publicadas", ("lote_id", "inicio", "fim", "deputados", "partidos"),
                    ("lote_id",), [(lote_id, inicio, fim, len(tabelas["deputados"]), len(tabelas["partidos"]))])
            cur.execute("""
                with dias as (select generate_series(%(inicio)s::date, %(fim)s::date, interval '1 day')::date dia),
                p as (select data_apresentacao dia, count(*) n from prata.proposicoes
                      where lote_id=%(lote)s group by 1),
                v as (select data dia, count(*) n from prata.votacoes where lote_id=%(lote)s group by 1),
                d as (select data_documento dia, count(*) n, sum(valor_documento) valor from prata.despesas
                      where lote_id=%(lote)s group by 1)
                insert into ouro.indicadores_diarios(lote_id, dia, proposicoes, votacoes, despesas, valor_documentos)
                select %(lote)s, dias.dia, coalesce(p.n,0), coalesce(v.n,0), coalesce(d.n,0), coalesce(d.valor,0)
                from dias left join p using (dia) left join v using (dia) left join d using (dia)
                on conflict(lote_id, dia) do update set proposicoes=excluded.proposicoes,
                    votacoes=excluded.votacoes, despesas=excluded.despesas, valor_documentos=excluded.valor_documentos
            """, {"lote": lote_id, "inicio": inicio, "fim": fim})
    finally:
        con.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lote", type=Path, required=True, help="Pasta com manifesto-geral.json")
    parser.add_argument("--carregar", action="store_true", help="Grava no Supabase usando DATABASE_URL.")
    args = parser.parse_args()
    if args.carregar:
        load_dotenv(Path(__file__).with_name(".env"))
    if args.carregar and not os.environ.get("DATABASE_URL"):
        parser.error("configure DATABASE_URL no ambiente antes de carregar")
    pacote = preparar(args.lote)
    lote_id, inicio, fim, paginas, _, _, qualidade = pacote
    if args.carregar:
        carregar(os.environ["DATABASE_URL"], pacote)
    print(json.dumps({
        "lote_id": lote_id, "inicio": inicio.isoformat(), "fim": fim.isoformat(),
        "dias": (fim - inicio).days + 1, "paginas": len(paginas),
        "carregado": args.carregar, "qualidade": qualidade,
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, KeyError) as erro:
        sys.exit(str(erro))
    except psycopg2.Error as erro:
        # Evita imprimir a conexão. Inclui SQLSTATE e a mensagem do servidor.
        sys.exit(f"Falha no PostgreSQL ({erro.pgcode or 'conexão'}): {erro.diag.message_primary or 'verifique a conexão'}")



