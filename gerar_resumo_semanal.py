"""Gera o texto do e-mail semanal usando os sete dias mais recentes publicados."""

from datetime import date, timedelta
import json
import os
from pathlib import Path
import sys

from dotenv import load_dotenv
import requests


LEITURA = "https://tbgrjdacfuoyocllkile.supabase.co/functions/v1/bussola-leitura"


def gerar(dados, destino):
    fim = date.fromisoformat(dados["fim"])
    inicio = fim - timedelta(days=6)
    linhas = {date.fromisoformat(item["dia"]): item for item in dados["indicadores"]}
    semana = [linhas[inicio + timedelta(days=i)] for i in range(7)]
    proposicoes, votacoes, despesas = (
        sum(int(item[campo]) for item in semana)
        for campo in ("proposicoes", "votacoes", "despesas")
    )
    janela = f"{inicio:%d/%m/%Y} a {fim:%d/%m/%Y}"
    mensagem = (
        f"Olá, equipe 404NotFound!\n\n"
        f"Resumo dos sete dias mais recentes publicados no Bússola Pública ({janela}).\n\n"
        f"Proposições apresentadas: {proposicoes}\n"
        f"Votações: {votacoes}\n"
        f"Despesas validadas: {despesas}\n\n"
        f"Consulte o relatório completo de 30 dias em modo leitura:\n{LEITURA}\n\n"
        f"Bússola Pública"
    )
    return {"destino": destino, "assunto": f"Bússola Pública | Resumo de {janela}", "mensagem": mensagem}


def main():
    load_dotenv(Path(__file__).with_name(".env.n8n"))
    destino = os.getenv("BUSSOLA_EMAIL_DESTINO", "").strip()
    if not destino or "@" not in destino:
        raise SystemExit("Configure BUSSOLA_EMAIL_DESTINO em .env.n8n.")
    try:
        resposta = requests.get(LEITURA, timeout=(10, 30))
        resposta.raise_for_status()
        print(json.dumps(gerar(resposta.json(), destino), ensure_ascii=True))
    except (requests.RequestException, KeyError, TypeError, ValueError):
        sys.exit("Não foi possível montar o resumo dos sete dias publicados.")


if __name__ == "__main__":
    main()
