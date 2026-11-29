"""Coleta o JSON original da Câmara e verifica a integridade do lote em disco."""
# Etapa 2 do desafio. As bibliotecas abaixo leem os argumentos do terminal, fazem requisições,
# organizam arquivos, calculam hashes e coordenam consultas em paralelo.
import argparse
import hashlib
import json
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date, datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import parse_qs, urljoin, urlsplit
from uuid import uuid4

import requests

# Endereço comum às rotas, identificação da aplicação e códigos HTTP que podem justificar uma nova
# tentativa.
API = "https://dadosabertos.camara.leg.br/api/v2"
AGENT = "BussolaPublicaProjetoAcademico/1.0"
RETRYABLE = {408, 429, 500, 502, 503, 504}


# Cliente HTTP compartilhado pelas consultas. Controla a frequência e concentra o tratamento de
# timeout, indisponibilidade e limite de acesso.
class Client:
    def __init__(self, rate=3):
        # Com o padrão rate=3, o início de duas requisições fica separado por cerca de um terço de
        # segundo. O cadeado protege esse intervalo quando várias tarefas usam o cliente.
        self.spacing = 1 / rate if rate else 0
        self.allowed = 0.0
        self.lock = threading.Lock()

    # Reserva o horário da próxima chamada com um relógio monotônico. Aguarda fora do cadeado para
    # permitir o progresso das outras tarefas.
    def pace(self):
        if not self.spacing:
            return
        while True:
            with self.lock:
                delay = self.allowed - time.monotonic()
                if delay <= 0:
                    self.allowed = time.monotonic() + self.spacing
                    return
            time.sleep(delay)

    # Tenta obter uma página até cinco vezes. Recebe URL e filtros, e devolve os bytes originais
    # quando a API responde com HTTP 200.
    def get(self, url, params):
        for attempt in range(5):
            self.pace()
            retry = None
            try:
                # Chamada real à Câmara. params vira a query da URL; timeout define os limites de
                # conexão e leitura, em segundos.
                with requests.get(
                    url, params=params, timeout=(10, 35), allow_redirects=False,
                    headers={"Accept": "application/json", "User-Agent": AGENT},
                ) as response:
                    # HTTP 200 encerra a consulta com sucesso. Erros fora da lista de tentativas,
                    # ou a última tentativa sem sucesso, interrompem esta página.
                    if response.status_code == 200:
                        return response.content
                    if response.status_code not in RETRYABLE or attempt == 4:
                        response.raise_for_status()
                        raise ValueError(f"HTTP inesperado: {response.status_code} em {url}")
                    # Combina a espera crescente do extrator com o pedido de espera enviado pelo
                    # servidor. Se o servidor limitar a frequência com HTTP 429, a pausa vale para
                    # o cliente compartilhado.
                    delay = retry_delay(response.headers.get("Retry-After"))
                    retry = max(2 ** attempt, delay)
                    if response.status_code == 429 and self.spacing:
                        with self.lock:
                            self.allowed = max(self.allowed, time.monotonic() + retry)
                    reason = f"HTTP {response.status_code}"
            # Timeout e erro de conexão recebem nova tentativa até atingir o limite. O teste
            # automatizado simula os retornos e também a espera.
            except (requests.Timeout, requests.ConnectionError) as error:
                if attempt == 4:
                    raise
                retry = 2 ** attempt
                reason = type(error).__name__
            # Registra no terminal o motivo, a próxima tentativa e quantos segundos o programa vai
            # esperar.
            print(f"{reason} em {url}; tentativa {attempt + 2}/5 em {retry:.0f}s", file=sys.stderr, flush=True)
            time.sleep(retry)


# Interpreta Retry-After como segundos ou data HTTP. Uma espera acima de 120 segundos interrompe a
# consulta e pede uma nova execução mais tarde.
def retry_delay(value):
    if value is None:
        return 0
    try:
        seconds = int(value)
    except ValueError:
        try:
            seconds = (parsedate_to_datetime(value) - datetime.now(timezone.utc)).total_seconds()
        except (TypeError, ValueError, OverflowError):
            return 0
    if seconds > 120:
        raise ValueError(f"Retry-After pede {seconds:.0f}s; execute novamente mais tarde")
    return max(0, seconds)


# Escreve em um arquivo temporário na mesma pasta e só então troca pelo nome final. Isso reduz a
# chance de ficar um JSON final escrito pela metade.
def save(path, data):
    temporary = path.with_name(path.name + "." + uuid4().hex + ".tmp")
    temporary.write_bytes(data)
    temporary.replace(path)


# Serializa metadados produzidos pelo programa, como manifestos. Páginas vindas da Câmara usam save
# diretamente com os bytes da resposta.
def json_save(path, data):
    save(path, (json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))


# Confere o formato mínimo para navegar pelas páginas: um objeto com as listas dados e links.
# Também verifica os tipos dos registros e dos links. Os campos dos registros permanecem como
# vieram.
def unpack(raw):
    envelope = json.loads(raw)
    if not isinstance(envelope, dict):
        raise ValueError("A resposta não é um objeto JSON")
    records, links = envelope.get("dados"), envelope.get("links")
    if not isinstance(records, list) or not isinstance(links, list):
        raise ValueError("Resposta sem listas dados e links")
    if any(not isinstance(row, dict) for row in records):
        raise ValueError("Registro fora do formato JSON esperado")
    if any(not isinstance(link, dict) or not isinstance(link.get("href"), str) for link in links):
        raise ValueError("Link de paginação inválido")
    return records, links


# Lê o número da página na query da URL. O resultado permite conferir se o próximo link representa
# a sequência esperada.
def linked_page(url):
    page = parse_qs(urlsplit(url).query).get("pagina", [])
    return int(page[0]) if len(page) == 1 and page[0].isdigit() else None


# Localiza a relação next. Se ela faltar e last indicar mais páginas, sinaliza uma inconsistência.
# Sem páginas restantes, devolve None para encerrar o laço.
def next_page(links, url, first_path, number):
    next_urls = [link["href"] for link in links if link.get("rel") == "next"]
    last_pages = [linked_page(link["href"]) for link in links if link.get("rel") == "last"]
    if not next_urls:
        if any(last is not None and last > number for last in last_pages):
            raise ValueError("A resposta indica páginas restantes sem fornecer links.next")
        return None
    if len(next_urls) != 1:
        raise ValueError("A resposta tem mais de um links.next")
    # Resolve o endereço informado pela API e exige a mesma rota, o mesmo domínio e a página
    # imediatamente seguinte. Isso evita repetir páginas ou seguir um link fora da consulta.
    target = urlsplit(urljoin(url, next_urls[0]))
    origin = urlsplit(API)
    if target.scheme == "http" and target.netloc == origin.netloc:
        target = target._replace(scheme="https")
    if (target.scheme, target.netloc, target.path) != ("https", origin.netloc, first_path):
        raise ValueError("O links.next aponta para fora da rota consultada")
    if linked_page(target.geturl()) != number + 1:
        raise ValueError("O links.next não aponta para a página imediatamente seguinte")
    return target.geturl()


# Coleta uma partição, isto é, uma consulta com filtros fixos. Exemplo: despesas de um deputado em
# novembro. A função recebe get como parâmetro para executar tanto chamadas reais quanto respostas
# simuladas nos testes.
def collect(folder, endpoint, params, get):
    # A presença do manifesto indica que uma tentativa terminou. Confirma a integridade das páginas
    # e os filtros originais antes de reaproveitar os arquivos.
    marker = folder / "manifesto.json"
    if marker.exists():
        result = inspect_partition(folder)
        if result["endpoint"] != endpoint or result["parameters"] != params:
            raise ValueError(f"Parâmetros diferentes no lote existente: {folder}")
        return result, True

    # Uma partição incompleta começa uma tentativa em outra pasta. As páginas da tentativa anterior
    # continuam em disco, e o novo manifesto só referencia a tentativa concluída.
    attempt = folder / uuid4().hex
    attempt.mkdir(parents=True)
    pages = []
    url, query = API + endpoint, params
    first_path = urlsplit(url).path
    # Este é o while exigido pelo professor. O laço obtém uma página por vez e continua enquanto a
    # resposta indicar uma próxima URL.
    while url is not None:
        number = len(pages) + 1
        raw = get(url, query)
        # Salva o corpo original da página antes de interpretar dados ou links. O nome inclui a
        # ordem da página dentro desta tentativa.
        path = attempt / f"pagina-{number:04}.json"
        save(path, raw)
        records, links = unpack(raw)
        # Anota no manifesto o caminho, a assinatura SHA-256, o tamanho e a quantidade de registros
        # da página. O hash permite detectar alterações posteriores.
        pages.append({
            "file": path.relative_to(folder).as_posix(),
            "sha256": hashlib.sha256(raw).hexdigest(),
            "records": len(records),
            "bytes": len(raw),
        })
        # A próxima URL já vem com a query pronta. Passamos None em query para evitar acrescentar
        # os filtros iniciais de novo.
        url, query = next_page(links, url, first_path, number), None

    # Depois de chegar ao fim das páginas, registra a consulta, soma as linhas e grava o manifesto
    # de conclusão.
    result = {
        "endpoint": endpoint, "parameters": params, "pages": pages,
        "records": sum(page["records"] for page in pages),
        "completed_at": datetime.now(timezone.utc).isoformat(),
    }
    json_save(marker, result)
    return result, False


# Verifica localmente uma partição já coletada. Lê o manifesto, confere a ordem das páginas,
# compara tamanho e SHA-256 e refaz a contagem dos registros.
def inspect_partition(folder):
    info = json.loads((folder / "manifesto.json").read_bytes())
    if not info["pages"]:
        raise ValueError(f"Partição sem páginas: {folder}")
    previous_url = API + info["endpoint"]
    first_path = urlsplit(previous_url).path
    total = 0
    for index, page in enumerate(info["pages"], start=1):
        # Aceita só o caminho relativo esperado dentro da partição. O nome do arquivo deve refletir
        # a ordem registrada no manifesto.
        relative = Path(page["file"])
        if len(relative.parts) != 2 or relative.is_absolute() or ".." in relative.parts:
            raise ValueError(f"Caminho de página inválido: {relative}")
        if relative.name != f"pagina-{index:04}.json":
            raise ValueError(f"Página fora de ordem: {relative}")
        # Compara os bytes atuais com o tamanho e o hash originais. Depois confere novamente os
        # links da sequência e a contagem registrada.
        raw = (folder / relative).read_bytes()
        if len(raw) != page["bytes"] or hashlib.sha256(raw).hexdigest() != page["sha256"]:
            raise ValueError(f"Conteúdo bruto alterado: {folder / relative}")
        records, links = unpack(raw)
        if len(records) != page["records"] or previous_url is None:
            raise ValueError(f"Contagem ou paginação inválida: {folder / relative}")
        total += len(records)
        previous_url = next_page(links, previous_url, first_path, index)
    # A última página deve encerrar a sequência e o total recalculado deve coincidir com o
    # manifesto.
    if previous_url is not None or total != info["records"]:
        raise ValueError(f"Partição incompleta: {folder}")
    return info


# Lê somente as páginas listadas no manifesto escolhido. Entrega os registros um a um para obter
# IDs e produzir o perfil local das chaves.
def records_of(folder, result):
    for page in result["pages"]:
        yield from unpack((folder / page["file"]).read_bytes())[0]


# Define as duas consultas de cadastro, deputados e partidos. Cada tupla contém a pasta de saída, a
# rota da Câmara e os filtros que irão na URL.
def dimensions(start, end):
    scope = {"dataInicio": start.isoformat(), "dataFim": end.isoformat(), "itens": 100, "ordem": "ASC"}
    return [
        ("deputados", "/deputados", dict(scope, ordenarPor="id")),
        ("partidos", "/partidos", dict(scope, ordenarPor="sigla")),
    ]


# Define as consultas de proposições, votações e despesas. Usa os IDs já obtidos no cadastro de
# deputados para construir as URLs de despesas.
def facts(start, end, deputies):
    # Proposições usam o intervalo da data de apresentação para captar matérias apresentadas dentro
    # do recorte.
    jobs = [("proposicoes", "/proposicoes", {
        "dataApresentacaoInicio": start.isoformat(), "dataApresentacaoFim": end.isoformat(),
        "itens": 100, "ordem": "ASC", "ordenarPor": "id",
    })]
    # Votações usam a data do evento. A separação por ano evita enviar uma consulta que cruza a
    # virada de ano.
    for year in range(start.year, end.year + 1):
        jobs.append((f"votacoes/{year}", "/votacoes", {
            "dataInicio": max(start, date(year, 1, 1)).isoformat(),
            "dataFim": min(end, date(year, 12, 31)).isoformat(),
            "itens": 100, "ordem": "ASC", "ordenarPor": "id",
        }))
    # A rota de despesas aceita ano e mês. Criamos uma consulta por deputado e por mês coberto.
    # Assim o JSON bruto guarda a competência completa.
    month = start.replace(day=1)
    while month <= end:
        for deputy in deputies:
            jobs.append((f"despesas/{deputy}/{month:%Y-%m}", f"/deputados/{deputy}/despesas", {
                "ano": month.year, "mes": month.month, "itens": 100, "ordem": "ASC", "ordenarPor": "codDocumento",
            }))
        # Avança ao primeiro dia do mês seguinte, inclusive ao trocar de dezembro para janeiro.
        month = (month.replace(day=28) + timedelta(days=4)).replace(day=1)
    return jobs


# Monta a execução completa. Usa a mesma lista de consultas esperadas tanto para coletar quanto
# para verificar um lote existente.
def assemble(root, start, end, process, workers):
    # Coleta ou inspeciona primeiro os cadastros e monta a lista de IDs únicos dos deputados. Sem
    # esses IDs, não consegue montar a rota de despesas.
    source_jobs = dimensions(start, end)
    available = {key: process(key, path, query) for key, path, query in source_jobs}
    deputy_ids = sorted({int(row["id"]) for row in records_of(root / "deputados", available["deputados"])})
    if not deputy_ids:
        raise ValueError("A listagem de deputados não retornou IDs para a coleta de despesas")
    source_jobs += facts(start, end, deputy_ids)

    # Processa as consultas restantes em paralelo, sob o limite do cliente. Uma partição
    # corresponde a uma consulta inteira, mesmo quando ela tem várias páginas.
    pending = source_jobs[len(available):]
    errors = []
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {pool.submit(process, key, path, query): key for key, path, query in pending}
        for index, future in enumerate(as_completed(futures), start=1):
            key = futures[future]
            try:
                available[key] = future.result()
            # Registra a partição com falha e deixa as outras chegarem ao fim. Uma rodada com erros
            # não publica um manifesto geral de conclusão.
            except (requests.RequestException, OSError, ValueError, KeyError) as error:
                errors.append({"partition": key, "error": str(error)})
                print(f"Falha em {key}: {error}", file=sys.stderr, flush=True)
            if workers > 1 and (index % 50 == 0 or index == len(pending)):
                print(f"Partições visitadas: {index}/{len(pending)}", file=sys.stderr, flush=True)
    if errors:
        json_save(root / "falhas.json", errors)
        raise ValueError(f"{len(errors)} partições falharam. Confira falhas.json e reexecute o mesmo comando.")

    # Soma separadamente por fonte quantas partições, páginas e linhas foram confirmadas. Os
    # manifestos individuais permanecem disponíveis para auditoria.
    totals = {}
    partitions = []
    for key, _, _ in source_jobs:
        manifest = available[key]
        part = {"key": key, "manifest": f"{key}/manifesto.json",
                "pages": len(manifest["pages"]), "records": manifest["records"]}
        totals.setdefault(key.split("/")[0], {"partitions": 0, "pages": 0, "records": 0})
        dataset = totals[key.split("/")[0]]
        dataset["partitions"] += 1
        dataset["pages"] += part["pages"]
        dataset["records"] += part["records"]
        partitions.append(part)

    return {
        "inicio": start.isoformat(), "fim": end.isoformat(),
        "dias": (end - start).days + 1, "deputados_consultados": len(deputy_ids),
        "datasets": totals, "partitions": partitions,
    }


# Lê as datas e o destino do terminal. A opção --verificar alterna da coleta pela rede para uma
# conferência de arquivos no disco.
def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inicio", type=date.fromisoformat, required=True)
    parser.add_argument("--fim", type=date.fromisoformat, required=True)
    parser.add_argument("--destino", type=Path, default=Path(__file__).resolve().parent / "dados")
    parser.add_argument("--verificar", action="store_true", help="Confere o manifesto e os hashes sem chamar a API.")
    args = parser.parse_args()
    if args.fim < args.inicio:
        parser.error("--fim precisa ser igual ou posterior a --inicio")
    # Cria a referência à pasta do intervalo, como dados/2026-11-12_a_2026-11-18. O mesmo intervalo
    # encontra o material já salvo.
    root = args.destino / f"{args.inicio.isoformat()}_a_{args.fim.isoformat()}"
    # A verificação relê cada partição e compara o manifesto geral com o resultado recalculado.
    # Esse caminho funciona sem chamadas à Câmara.
    if args.verificar:
        expected = json.loads((root / "manifesto-geral.json").read_bytes())
        def process(key, path, query):
            manifest = inspect_partition(root / key)
            if manifest["endpoint"] != path or manifest["parameters"] != query:
                raise ValueError(f"Consulta divergente: {key}")
            return manifest
        actual = assemble(root, args.inicio, args.fim, process, 1)
        if actual != expected:
            raise ValueError("Manifesto geral diverge das páginas verificadas")
    else:
        # No modo de coleta, usa get para buscar páginas e grava manifesto-geral.json após a
        # conclusão de todas as partições.
        client = Client()
        def process(key, path, query):
            return collect(root / key, path, query, client.get)[0]
        actual = assemble(root, args.inicio, args.fim, process, 4)
        json_save(root / "manifesto-geral.json", actual)
    # Mostra o resumo no terminal. A lista de partições continua no manifesto do disco e não é
    # repetida toda na tela.
    print(json.dumps({k: v for k, v in actual.items() if k != "partitions"}, ensure_ascii=False, indent=2))


# Só executa a CLI quando chamado como script. Em caso de erro, devolve uma mensagem e um código de
# saída diferente de zero.
if __name__ == "__main__":
    try:
        main()
    except (requests.RequestException, OSError, ValueError, KeyError) as error:
        sys.exit(str(error))

