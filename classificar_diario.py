"""Completa a IA após a carga e mede a cobertura sem registrar textos ou segredos."""
from contextlib import closing
from datetime import date
import json
import os
import sys

import psycopg2
from dotenv import load_dotenv

import classificar_temas as ia


# Janela do projeto. O fim acompanha o último dia efetivamente publicado.
# Cada chamada usa o mesmo catálogo do piloto. A trava de sessão é liberada
# ao fechar a conexão e cada lote bem-sucedido tem sua própria transação.
MAXIMO = 3000


def medir(conn, periodo, versao):
    with conn, conn.cursor() as cur:
        cur.execute("""
            select count(*),
                   count(*) filter (where ementa ~ '[^[:space:]]'),
                   count(*) filter (where ementa ~ '[^[:space:]]' and tema_catalogo = %s
                                     and tema_codigo is not null and ementa_embedding is not null),
                   max(octet_length(ementa)) filter (where tema_catalogo is distinct from %s)
            from prata.proposicoes where data_apresentacao between %s and %s
        """, (versao, versao, *periodo))
        total, elegiveis, completas, tamanho = cur.fetchone()
    return dict(total=total, elegiveis=elegiveis, sem_ementa=total-elegiveis,
                classificadas=completas, pendentes=elegiveis-completas, maior_pendente=tamanho or 0)


def completar(conn, validar=False):
    temas, versao = ia.ler_catalogo()
    with conn, conn.cursor() as cur:
        cur.execute("select pg_try_advisory_lock(4404533)")
        if not cur.fetchone()[0]:
            raise RuntimeError("Já existe uma classificação em andamento.")
        cur.execute("select max(fim) from ouro.cargas_publicadas")
        fim = cur.fetchone()[0]
        if not fim or fim < date.fromisoformat(ia.INICIO):
            raise RuntimeError("Nenhuma janela publicada para classificar.")
        periodo = (ia.INICIO, fim.isoformat())
        # Falhar antes de uma chamada paga se a conta não conseguir ler os
        # vetores, usar a função de cosseno ou encontrar o piloto desta versão.
        cur.execute("""
            select count(*) from prata.temas_embedding t
            join prata.pilotos_tema p using (catalogo)
            cross join lateral prata.escolher_tema(t.catalogo, t.embedding) x
            where t.catalogo = %s and x.codigo = t.codigo
        """, (versao,))
        if cur.fetchone()[0] != len(temas):
            raise RuntimeError("Confira o piloto, os vetores e a versão do catálogo.")
    antes = medir(conn, periodo, versao)
    print(json.dumps(dict(inicio=periodo[0], fim=periodo[1], antes=antes)), flush=True)
    if validar:
        return antes
    # Não expandir o gasto automaticamente em caso de recarga histórica.
    if antes["pendentes"] > MAXIMO or antes["maior_pendente"] > 8000:
        raise RuntimeError("Volume ou tamanho acima do limite. Revise a carga antes de chamar a IA.")
    processadas = tokens = 0
    while processadas < antes["pendentes"]:
        limite = min(100, antes["pendentes"] - processadas)
        args = ia.opcoes(["--lote", "--limite", str(limite), "--inicio", periodo[0], "--fim", periodo[1]])
        lote = ia.executar(conn, args, temas, versao)
        quantidade = len(lote["classificacoes"])
        if not quantidade:
            break
        processadas += quantidade
        tokens += lote["tokens_temas"] + lote["tokens_ementas"]
        print(json.dumps(dict(lote=quantidade, processadas=processadas, tokens_acumulados=tokens)), flush=True)
    depois = medir(conn, periodo, versao)
    resultado = dict(inicio=periodo[0], fim=periodo[1], processadas=processadas,
                     tokens=tokens, custo_referencia_usd=ia.custo_usd(tokens), **depois)
    if depois["pendentes"]:
        raise RuntimeError("Ainda existem ementas pendentes. A próxima execução retoma do banco.")
    return resultado


if __name__ == "__main__":
    if sys.argv[1:] not in ([], ["--validar"]):
        sys.exit("Use --validar para checar a conexão sem chamar a API.")
    load_dotenv(ia.ARQUIVOS / ".env.n8n")
    load_dotenv(ia.ARQUIVOS / ".env")
    try:
        with closing(psycopg2.connect(os.environ["BUSSOLA_N8N_DATABASE_URL"], connect_timeout=15)) as banco:
            print(json.dumps(completar(banco, "--validar" in sys.argv)))
    except psycopg2.Error as erro:
        sys.exit("Erro PostgreSQL durante a classificação. SQLSTATE " + (erro.pgcode or "indisponível"))
    except (ValueError, RuntimeError) as erro:
        sys.exit(str(erro))
