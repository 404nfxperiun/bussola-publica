# Etapa 1 do desafio. Este script faz consultas pequenas para conhecer a API, seus campos e seus
# links de navegação. A coleta de todas as páginas fica em extrair.py.
import json
from pathlib import Path

# Biblioteca usada para enviar requisições HTTP à Câmara. A sessão permite reaproveitar conexões
# nas várias consultas de amostra.
import requests

# Endereço base da API e período de demonstração. As rotas abaixo serão anexadas a esse endereço.
API = "https://dadosabertos.camara.leg.br/api/v2"
START, END = "2026-11-12", "2026-11-18"

def main():
    # A pasta é relativa ao terminal. Rode o script a partir de codigo para encontrar as amostras
    # em dados/exploracao.
    dest = Path("dados/exploracao")
    dest.mkdir(parents=True, exist_ok=True)
    # Cada item traz um nome de arquivo, uma rota e os filtros enviados na URL. O parâmetro itens é
    # pequeno de propósito: queremos conhecer o formato de cada fonte.
    calls = [
        ("deputados", "/deputados", {"dataInicio": START, "dataFim": END, "ordenarPor": "id", "itens": 2}),
        ("partidos", "/partidos", {"dataInicio": START, "dataFim": END, "ordenarPor": "sigla", "itens": 2}),
        # O recorte de proposições usa a data de apresentação. Em votações, o recorte usa a data do
        # evento.
        ("proposicoes", "/proposicoes", {"dataApresentacaoInicio": START, "dataApresentacaoFim": END, "ordenarPor": "id", "itens": 2}),
        ("votacoes", "/votacoes", {"dataInicio": START, "dataFim": END, "ordenarPor": "id", "itens": 4}),
    ]
    # O dicionário acumula um resumo das amostras para exibir no terminal. Os JSONs já ficam
    # separados em arquivos.
    evidence = {}
    with requests.Session() as session:
        # Solicita JSON como formato da resposta e usa a mesma sessão nas quatro rotas iniciais.
        session.headers["Accept"] = "application/json"
        for name, endpoint, params in calls:
            evidence[name] = sample(session, dest, name, endpoint, params)
        # A resposta de despesas é vinculada ao deputado pela URL. Lemos um ID da amostra de
        # deputados e usamos esse ID para consultar um mês de despesas.
        deputies = json.loads((dest / "deputados.json").read_bytes())["dados"]
        evidence["despesas"] = sample(session, dest, "despesas", f"/deputados/{deputies[0]['id']}/despesas", {"ano": 2026, "mes": 11, "itens": 4})
        # A resposta informa o endereço da página seguinte em links.next. Neste estudo abrimos só
        # uma página adicional de deputados e de proposições.
        for name in ("deputados", "proposicoes"):
            nxt = evidence[name]["next"]
            if nxt:
                evidence[name + "_pagina_2"] = sample(session, dest, name + "_pagina_2", nxt, None)
    # Exibe a evidência para a apresentação: URL chamada, campos observados, amostra de chaves e
    # URLs de navegação.
    print(json.dumps(evidence, ensure_ascii=False, indent=2))

# Esta função centraliza o ciclo de uma amostra: consultar a API, salvar o corpo original e
# preparar um resumo legível.
def sample(session, dest, name, endpoint, params):
    # Aqui a chamada HTTP realmente acontece. Uma rota curta recebe o prefixo API; um link completo
    # da próxima página já traz o endereço. O timeout limita conexão e leitura.
    response = session.get(endpoint if endpoint.startswith("https://") else API + endpoint, params=params, timeout=(10, 45))
    # Interrompe a amostra se a API retornar erro HTTP, antes de tratar a resposta como uma página
    # bem-sucedida.
    response.raise_for_status()
    # Grava os bytes recebidos antes de interpretar o JSON. O resumo abaixo é separado: o arquivo
    # bruto conserva todos os campos.
    (dest / f"{name}.json").write_bytes(response.content)
    # dados contém as linhas retornadas. links contém endereços com relações como next (próxima
    # página) e last (última página informada).
    payload = response.json()
    records = payload["dados"]
    links = {item["rel"]: item["href"] for item in payload["links"]}
    # O resumo mostra apenas chaves, datas e referências úteis. Os arquivos brutos continuam com o
    # conteúdo integral da resposta.
    safe = {"id", "uriPartido", "dataApresentacao", "data", "uriProposicaoObjeto", "codDocumento", "codLote", "parcela", "numRessarcimento", "dataDocumento", "ano", "mes"}
    return {"endpoint": response.url, "keys": sorted({key for row in records for key in row}), "sample": [{k: v for k, v in row.items() if k in safe} for row in records], "next": links.get("next"), "last": links.get("last")}

# Executa main apenas quando este arquivo é chamado diretamente no terminal.
if __name__ == "__main__":
    main()

