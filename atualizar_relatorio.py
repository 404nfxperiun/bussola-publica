"""Atualiza apenas tema e triagem no recorte público congelado da apresentação."""
from collections import Counter
from contextlib import closing
import json
import os
from pathlib import Path
import sys

from dotenv import load_dotenv
import psycopg2

from classificar_temas import ler_catalogo


DOCS = Path(__file__).resolve().parent / "docs"


def sincronizar(registros, banco, contagens):
    # O cadastro da entrega é fixo. Qualquer divergência de ID, texto ou data
    # exige revisão em vez de publicar dados de um período diferente.
    por_id = {linha[0]: linha for linha in banco}
    if len(por_id) != len(banco) or len({r[0] for r in registros}) != len(registros):
        raise ValueError("IDs duplicados na consulta ou na entrega.")
    if set(por_id) != {r[0] for r in registros} or Counter(r[1] for r in registros) != Counter(contagens):
        raise ValueError("A janela publicada não confere com o banco.")
    saida = []
    for anterior in registros:
        linha = por_id[anterior[0]]
        if list(linha[:5]) != anterior[:5] or linha[7] != anterior[7]:
            raise ValueError("A proposição original mudou. Confira o recorte.")
        if bool((linha[7] or "").strip()) != bool(linha[5]):
            raise ValueError("A cobertura das ementas não está completa.")
        saida.append([*anterior[:5], linha[5], linha[6], anterior[7]])
    return saida


def atualizar(conn, conferir):
    resumo = json.loads((DOCS / "dados-publicados.json").read_text("utf-8"))
    arquivo = DOCS / "proposicoes.json"
    dados = json.loads(arquivo.read_text("utf-8"))
    _, catalogo = ler_catalogo()
    with conn, conn.cursor() as cur:
        cur.execute("""
            select p.id, p.data_apresentacao::text, p.tipo, p.numero, p.ano,
                   q.tema, q.motivo_revisao, p.ementa
            from prata.proposicoes p
            left join ouro.qualidade_temas q on q.id=p.id and q.tema_catalogo=%s
            where p.data_apresentacao between %s and %s
        """, (catalogo, resumo["inicio"], resumo["fim"]))
        registros = sincronizar(dados["registros"], cur.fetchall(),
                                {d["dia"]:d["proposicoes"] for d in resumo["indicadores"]})
    mudou = registros != dados["registros"]
    if mudou and conferir:
        raise ValueError("Execute atualizar_relatorio.py e publique os rótulos atualizados.")
    if mudou:
        dados["registros"] = registros
        temporario = arquivo.with_suffix(".tmp")
        temporario.write_text(json.dumps(dados, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        temporario.replace(arquivo)
    print(json.dumps(dict(total=len(registros), classificadas=sum(bool(r[5]) for r in registros),
                          revisar=sum(bool(r[6]) for r in registros), mudou=mudou)))


if __name__ == "__main__":
    if sys.argv[1:] not in ([], ["--conferir"]):
        sys.exit("Use --conferir para validar sem escrever no arquivo.")
    load_dotenv(DOCS.parent / ".env.n8n")
    try:
        with closing(psycopg2.connect(os.environ["BUSSOLA_N8N_DATABASE_URL"], connect_timeout=15)) as conexao:
            conexao.set_session(readonly=True)
            atualizar(conexao, "--conferir" in sys.argv)
    except psycopg2.Error as erro:
        sys.exit("Erro ao conferir relatório. SQLSTATE " + (erro.pgcode or "indisponível"))
    except ValueError as erro:
        sys.exit(str(erro))
