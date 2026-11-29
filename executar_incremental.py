"""Avança a ingestão publicada até o dia anterior em São Paulo."""

from contextlib import closing
from datetime import datetime, timedelta
import json
import os
from pathlib import Path
import subprocess
import sys
from zoneinfo import ZoneInfo

from dotenv import load_dotenv
import psycopg2


RAIZ = Path(__file__).resolve().parent


def dias_pendentes(ultimo, alvo, limite):
    """Enumera os dias na ordem, deixando o restante para a próxima execução."""
    quantidade = min(limite, max(0, (alvo - ultimo).days))
    return [ultimo + timedelta(days=passo) for passo in range(1, quantidade + 1)]


def executar_script(arquivo, *argumentos):
    # Os scripts devolvem JSON. Uma falha para todo o workflow e mantém o
    # manifesto já confirmado para que a próxima execução possa retomá-lo.
    processo = subprocess.run(
        [sys.executable, "-B", str(RAIZ / arquivo), *map(str, argumentos)],
        cwd=RAIZ,
        env={**os.environ, "PYTHONUTF8": "1"},
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        encoding="utf-8",
        timeout=1800,
    )
    if processo.returncode:
        raise RuntimeError(f"{arquivo} falhou (código {processo.returncode}). Verifique o lote local e rode de novo.")
    return json.loads(processo.stdout)


def executar(dsn, destino, alvo, limite):
    cargas = []
    with closing(psycopg2.connect(dsn, connect_timeout=15)) as conn:
        # Este lock impede dois disparos do n8n de apurar o mesmo próximo dia.
        # A carga da Etapa 3 mantém sua própria transação por dia.
        conn.autocommit = True
        with conn.cursor() as cur:
            cur.execute("select pg_try_advisory_lock(503119)")
            if not cur.fetchone()[0]:
                raise RuntimeError("Já existe uma ingestão incremental em andamento.")
            cur.execute("select max(fim) from ouro.cargas_publicadas")
            ultimo = cur.fetchone()[0]
        if ultimo is None:
            raise RuntimeError("Carregue o lote inicial antes da primeira execução incremental.")
        for dia in dias_pendentes(ultimo, alvo, limite):
            executar_script("extrair.py", "--inicio", dia, "--fim", dia, "--destino", destino)
            pasta = destino / f"{dia}_a_{dia}"
            carga = executar_script("transformar_carregar.py", "--lote", pasta, "--carregar")
            cargas.append(carga)
    return {"status": "publicado" if cargas else "em_dia",
            "alvo": alvo.isoformat(), "dias_publicados": len(cargas), "cargas": cargas}


def main():
    # O n8n tem um arquivo de configuração próprio, com acesso somente à carga.
    load_dotenv(RAIZ / ".env.n8n")
    dsn = os.getenv("BUSSOLA_N8N_DATABASE_URL")
    if not dsn:
        raise RuntimeError("Configure BUSSOLA_N8N_DATABASE_URL no arquivo local .env.n8n.")
    os.environ["DATABASE_URL"] = dsn
    limite = int(os.getenv("BUSSOLA_MAX_DIAS", "3"))
    if not 1 <= limite <= 7:
        raise ValueError("BUSSOLA_MAX_DIAS deve estar entre 1 e 7.")
    destino = Path(os.getenv("BUSSOLA_DADOS", str(RAIZ / "dados"))).resolve()
    alvo = datetime.now(ZoneInfo("America/Sao_Paulo")).date() - timedelta(days=1)
    print(json.dumps(executar(dsn, destino, alvo, limite), ensure_ascii=True))


if __name__ == "__main__":
    try:
        main()
    except psycopg2.Error as erro:
        sys.exit(f"Falha de conexão ou consulta no PostgreSQL. SQLSTATE: {erro.pgcode or 'indisponível'}.")
    except (OSError, ValueError, RuntimeError, subprocess.TimeoutExpired) as erro:
        sys.exit(str(erro))
