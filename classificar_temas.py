"""Classifica ementas da Câmara por similaridade de cosseno no Supabase."""

import argparse
from contextlib import closing
from datetime import date
from decimal import Decimal
from hashlib import sha256
import json
from math import isfinite
import os
from pathlib import Path
import sys

from dotenv import load_dotenv
import psycopg2
from psycopg2.extras import execute_values
import requests


MODELO = "text-embedding-3-small"
DIMENSOES = 1536
PRECO_MILHAO = Decimal("0.02")
INICIO, FIM = "2026-10-20", "2026-11-18"
ARQUIVOS = Path(__file__).resolve().parent


def custo_usd(tokens):
    return f"{Decimal(tokens) * PRECO_MILHAO / 1_000_000:.8f}"


def estimar_ementas(tokens_piloto, quantidade):
    return custo_usd(Decimal(tokens_piloto) / 10 * quantidade)


def opcoes(argumentos=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lote", action="store_true", help="classifica pendentes após registrar o piloto")
    parser.add_argument("--limite", type=int, help="quantidade explícita do lote, de 1 a 100")
    parser.add_argument("--inicio", type=date.fromisoformat, help="início do recorte do lote (AAAA-MM-DD)")
    parser.add_argument("--fim", type=date.fromisoformat, help="fim do recorte do lote (AAAA-MM-DD)")
    args = parser.parse_args(argumentos)
    if args.lote != (args.limite is not None) or (args.lote and not 1 <= args.limite <= 100):
        parser.error("use o piloto padrão ou informe --lote --limite com um número de 1 a 100")
    if args.inicio is not None or args.fim is not None:
        if not args.lote or args.inicio is None or args.fim is None or args.inicio > args.fim:
            parser.error("informe --inicio e --fim válidos e em ordem, somente no modo lote")
    args.periodo = (args.inicio.isoformat(), args.fim.isoformat()) if args.inicio else (INICIO, FIM)
    return args


def ler_catalogo():
    # Alterar o modelo ou os textos cria uma versão própria para os vetores.
    temas = json.loads((ARQUIVOS / "temas.json").read_text(encoding="utf-8"))
    temas.sort(key=lambda tema: tema["codigo"])
    if len(temas) != 10 or len({tema["codigo"] for tema in temas}) != 10:
        raise ValueError("O catálogo exige dez códigos únicos.")
    if any(not tema[chave].strip() for tema in temas for chave in ("codigo", "nome", "descricao")):
        raise ValueError("O catálogo tem campos vazios.")
    conteudo = json.dumps([MODELO, DIMENSOES, temas], ensure_ascii=False, sort_keys=True)
    return temas, sha256(conteudo.encode("utf-8")).hexdigest()


def embeddings_api(sessao, textos):
    """Envia só os textos públicos selecionados e devolve vetores na ordem original."""
    if not 1 <= len(textos) <= 100 or any(not texto.strip() for texto in textos):
        raise ValueError("A chamada exige de um a cem textos preenchidos.")
    try:
        resposta = sessao.post(
            "https://api.openai.com/v1/embeddings",
            json={"model": MODELO, "input": textos, "encoding_format": "float", "dimensions": DIMENSOES},
            timeout=(10, 90),
        )
    except requests.RequestException:
        raise RuntimeError("A conexão com a API falhou. Confira o uso da OpenAI antes de reenviar.") from None
    if resposta.status_code != 200:
        raise RuntimeError(f"A API de embeddings retornou HTTP {resposta.status_code}.")
    try:
        corpo = resposta.json()
        if corpo["model"] != MODELO:
            raise ValueError("modelo inesperado")
        tokens = corpo["usage"]["prompt_tokens"]
        if type(tokens) is not int or tokens <= 0:
            raise ValueError("contagem inválida")
        dados = corpo["data"]
        indices = [item["index"] for item in dados]
    except (KeyError, TypeError, ValueError):
        raise ValueError("Resposta da API sem os campos de modelo, vetores ou uso esperados.") from None

    if any(type(i) is not int for i in indices) or sorted(indices) != list(range(len(textos))):
        raise ValueError("A resposta da API não contém os índices esperados.")
    vetores = [item.get("embedding") for item in sorted(dados, key=lambda item: item["index"])]
    for vetor in vetores:
        if (not isinstance(vetor, list) or len(vetor) != DIMENSOES
                or not all(type(x) in (int, float) and isfinite(x) for x in vetor)
                or not any(vetor)):
            raise ValueError("A API retornou um vetor inválido.")
    return vetores, tokens


# O piloto combina ementas curtas e longas. Divide o recorte em dez grupos por
# tamanho e escolhe um ID estável de cada grupo. O lote seguinte lê pendentes.
AMOSTRA_SQL = """
    with faixas as (
        select id, ementa, ntile(10) over (order by length(ementa), id) as faixa
        from prata.proposicoes
        where data_apresentacao between %s and %s and ementa ~ '[^[:space:]]'
    )
    select distinct on (faixa) id, ementa from faixas
    order by faixa, md5(id::text), id
"""
PENDENTES_SQL = """
    select id, ementa from prata.proposicoes
    where data_apresentacao between %s and %s and ementa ~ '[^[:space:]]'
      and tema_catalogo is distinct from %s
    order by id limit %s
"""

# A cláusula que compara a ementa evita gravar um vetor calculado para texto
# que foi alterado enquanto a requisição estava em andamento.
GRAVAR_SQL = """
    with entrada (id, ementa, vetor, versao) as (values %s)
    update prata.proposicoes p
    set tema_catalogo = e.versao, tema_codigo = t.codigo,
        similaridade_tema = t.similaridade, ementa_embedding = e.vetor, classificado_em = now()
    from entrada e
    cross join lateral prata.escolher_tema(e.versao, e.vetor) t
    where p.id = e.id and p.ementa = e.ementa and p.tema_catalogo is distinct from e.versao
    returning p.id, p.tema_codigo, p.similaridade_tema
"""


def executar(conn, args, temas, versao):
    with conn, conn.cursor() as cur:
        # O lock de sessão protege as chamadas pagas contra duas execuções simultâneas.
        cur.execute("select pg_try_advisory_lock(4404533)")
        if not cur.fetchone()[0]:
            raise RuntimeError("Já existe uma classificação em andamento.")
        cur.execute("select proposicoes, tokens_temas, tokens_ementas from prata.pilotos_tema where catalogo = %s", (versao,))
        piloto = cur.fetchone()
        cur.execute("""
            select count(*) from prata.proposicoes
            where data_apresentacao between %s and %s and ementa ~ '[^[:space:]]'
        """, args.periodo)
        elegiveis = cur.fetchone()[0]

        if piloto and not args.lote:
            ids, tokens_temas, tokens_ementas = piloto
            cur.execute("""
                select id, tema_codigo, similaridade_tema from prata.proposicoes
                where id = any(%s) and tema_catalogo = %s order by id
            """, (ids, versao))
            return relatorio("piloto_registrado", cur.fetchall(), tokens_temas, tokens_ementas, elegiveis, versao)

        if args.lote and not piloto:
            raise RuntimeError("Registre o piloto de dez ementas antes de executar um lote maior.")
        if args.lote:
            cur.execute(PENDENTES_SQL, (*args.periodo, versao, args.limite))
        else:
            cur.execute(AMOSTRA_SQL, (INICIO, FIM))
        pendentes = cur.fetchall()
        if not args.lote and len(pendentes) != 10:
            raise RuntimeError("O recorte precisa fornecer dez ementas para medir o piloto.")
        if not pendentes:
            return relatorio("lote", [], 0, 0, elegiveis, versao, args.periodo)

        cur.execute("select codigo from prata.temas_embedding where catalogo = %s", (versao,))
        codigos = {linha[0] for linha in cur.fetchall()}
        if codigos and codigos != {tema["codigo"] for tema in temas}:
            raise RuntimeError("O catálogo vetorial no banco está incompleto.")

    chave = os.getenv("OPENAI_API_KEY", "").strip()
    if not chave:
        raise RuntimeError("Configure OPENAI_API_KEY no .env local ou no ambiente.")

    # A contagem vem de usage.prompt_tokens, informada pela própria API.
    with requests.Session() as sessao:
        sessao.headers["Authorization"] = f"Bearer {chave}"
        vetores_temas, tokens_temas = [], 0
        if not codigos:
            textos = [f'{tema["nome"]}. {tema["descricao"]}' for tema in temas]
            vetores_temas, tokens_temas = embeddings_api(sessao, textos)
        vetores, tokens_ementas = embeddings_api(sessao, [ementa.strip() for _, ementa in pendentes])

    # Vetores, classes e o registro do piloto entram na mesma transação.
    with conn, conn.cursor() as cur:
        if vetores_temas:
            execute_values(cur, """
                insert into prata.temas_embedding (catalogo, codigo, nome, descricao, modelo, embedding)
                values %s
            """, [(versao, tema["codigo"], tema["nome"], tema["descricao"], MODELO, json.dumps(vetor))
                  for tema, vetor in zip(temas, vetores_temas, strict=True)],
                template="(%s, %s, %s, %s, %s, %s::extensions.vector)")
        linhas = execute_values(cur, GRAVAR_SQL,
            [(ident, ementa, json.dumps(vetor), versao)
             for (ident, ementa), vetor in zip(pendentes, vetores, strict=True)],
            template="(%s::bigint, %s::text, %s::extensions.vector, %s::text)", fetch=True,
        )
        if len(linhas) != len(pendentes):
            raise RuntimeError("Uma ementa mudou durante a execução. A gravação foi revertida. Confira o uso antes de tentar de novo.")
        if not args.lote:
            cur.execute("""
                insert into prata.pilotos_tema (catalogo, proposicoes, tokens_temas, tokens_ementas)
                values (%s, %s, %s, %s)
            """, (versao, [ident for ident, _ in pendentes], tokens_temas, tokens_ementas))
    return relatorio("lote" if args.lote else "piloto", linhas, tokens_temas, tokens_ementas, elegiveis, versao, args.periodo)


def relatorio(modo, linhas, tokens_temas, tokens_ementas, elegiveis, versao, periodo=(INICIO, FIM)):
    saida = {
        "modo": modo, "modelo": MODELO, "catalogo": versao, "inicio": periodo[0], "fim": periodo[1],
        "ementas_elegiveis": elegiveis, "tokens_temas": tokens_temas, "tokens_ementas": tokens_ementas,
        "custo_referencia_usd": custo_usd(tokens_temas + tokens_ementas),
        "classificacoes": [{"id": ident, "tema": codigo, "similaridade": nota}
                           for ident, codigo, nota in sorted(linhas)],
    }
    if modo.startswith("piloto"):
        saida["estimativa_1000_ementas_usd"] = estimar_ementas(tokens_ementas, 1_000)
        saida["estimativa_todas_ementas_usd"] = estimar_ementas(tokens_ementas, elegiveis)
    return saida


def main():
    args = opcoes()
    load_dotenv(ARQUIVOS / ".env")
    dsn = os.getenv("DATABASE_URL", "").strip()
    if not dsn or "USUARIO:SENHA@HOST" in dsn:
        sys.exit("Configure DATABASE_URL no .env local ou no ambiente.")
    try:
        temas, versao = ler_catalogo()
        with closing(psycopg2.connect(dsn, connect_timeout=15)) as conn:
            resultado = executar(conn, args, temas, versao)
        print(json.dumps(resultado, ensure_ascii=False, indent=2))
    except psycopg2.Error as erro:
        # Exiba apenas o código SQLSTATE para preservar os detalhes da conexão.
        sys.exit(f"Falha PostgreSQL. SQLSTATE: {erro.pgcode or 'conexão indisponível'}.")
    except (RuntimeError, ValueError) as erro:
        sys.exit(str(erro))


if __name__ == "__main__":
    main()
