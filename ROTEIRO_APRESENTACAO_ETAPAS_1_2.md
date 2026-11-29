# Roteiro para apresentar as etapas 1 e 2

**Ordem da apresentação** — API da Câmara → amostras → extração paginada → JSON bruto → conferência do lote. Abra a pasta `codigo` no VS Code. Use o terminal PowerShell e o Python da `.venv`. Para ir a uma linha do arquivo aberto, use **Ctrl+G** e digite o número.

## 1 Explorar a API da Câmara

1. Abra [explorar.py](explorar.py). Na **linha 21**, mostre as quatro rotas do enunciado e diga que `itens` limita o tamanho da amostra. A consulta de proposições filtra pela data de apresentação. A de votações usa a data do evento.
2. Na **linha 39**, mostre como o código lê o primeiro ID do JSON de deputados e monta `/deputados/{id}/despesas`. A **linha 56** envia o GET. Na **linha 62**, o corpo original da resposta é gravado.
3. Rode o comando abaixo. Abra `dados/exploracao/deputados.json` e `deputados_pagina_2.json` no Explorer. Na resposta, `dados` contém os registros. Encontre em `links` o item com `"rel": "next"` e mostre que ele aponta para `pagina=2`. Na **linha 43**, o código usa esse link para consultar a segunda página de deputados e de proposições.
4. Abra [EXPLORACAO_API.md](EXPLORACAO_API.md). Mostre os campos escolhidos, as chaves e uma pergunta que a base permite responder, como “qual o total de despesas por tipo e deputado?”.

```powershell
.\.venv\Scripts\python.exe explorar.py
```

**O que dizer** — “Comecei com poucas linhas de cada rota para entender os dados e a paginação. Um deputado se conecta ao partido pelo ID no fim de `uriPartido`. Uma despesa se conecta ao deputado pelo ID usado na URL da consulta.”

![Quadro 1 com as rotas, a despesa e o GET](evidencias/apresentacao_etapas_1_2/01-etapa-1-consultas.png)

![Quadro 2 com a resposta e as chaves observadas](evidencias/apresentacao_etapas_1_2/02-etapa-1-resposta.png)

## 2 Extrair e salvar o JSON bruto

1. Abra [extrair.py](extrair.py) na **linha 266**, função `dimensions`, para mostrar deputados e partidos. Na **linha 311**, o extrator lê os IDs de deputados já coletados. Volte à **linha 276**, função `facts`, para mostrar proposições, votações e o laço que cria uma consulta de despesas para cada deputado e mês.
2. Vá à **linha 58** para mostrar o GET com `requests` e os limites de espera. Mostre o `try/except` ao redor da consulta. Em seguida, vá à **linha 192** para mostrar o `while`. A **linha 198** grava o JSON original antes de interpretar seu conteúdo. Na **linha 210**, o próximo link alimenta a próxima volta do laço. A **linha 219** grava o manifesto da partição concluída.
3. No Explorer, abra `dados/2026-11-12_a_2026-11-18/manifesto-geral.json`. Navegue até uma pasta de fonte, abra o `manifesto.json` e depois uma `pagina-0001.json` apontada por ele. Mostre que o manifesto guarda a contagem e a assinatura SHA-256 de cada arquivo.
4. Rode a conferência abaixo. Ela lê o lote já salvo, verifica as páginas e imprime o total no terminal. O piloto verificado tem **549 páginas JSON**, **514 deputados**, **21 partidos**, **2.451 proposições** e **210 votações**. Foram preservadas **3.615 despesas mensais** no bruto. A contagem diagnóstica encontrou **1.004** com data do documento dentro dos sete dias.

```powershell
.\.venv\Scripts\python.exe extrair.py --inicio 2026-11-12 --fim 2026-11-18 --verificar
```

**O que dizer** — “Na extração, sigo todas as páginas. A resposta é salva antes de transformar. Se uma parte falhar, a coleta reaproveita as partes já concluídas. Despesas são consultadas por competência mensal na API. O recorte pela data do documento entra na próxima etapa.”

![Quadro 3 com as cinco fontes da extração](evidencias/apresentacao_etapas_1_2/03-etapa-2-fontes.png)

![Quadro 4 com a paginação, o JSON bruto e a verificação](evidencias/apresentacao_etapas_1_2/04-etapa-2-paginas.png)

### Se o professor pedir para coletar ao vivo

Este comando faz uma nova coleta em outra pasta e pode levar alguns minutos. O lote já entregue permanece disponível para demonstração.

```powershell
.\.venv\Scripts\python.exe extrair.py --inicio 2026-11-12 --fim 2026-11-18 --destino .\dados\demo_professor
```

### Se o professor perguntar sobre testes ou chaves

- **Testes.** Em [test_extrair.py](test_extrair.py), **linha 69**, o teste simula timeout, HTTP 503 e uma resposta OK. O resultado confirma que o extrator tentou novamente. Rode `.\.venv\Scripts\python.exe -m unittest -v` para ver os seis casos.
- **Chaves.** Em [verificar_chaves.py](verificar_chaves.py), **linha 21**, o código lê as páginas registradas nos manifestos e conta IDs distintos, vínculos e repetições. O resultado está em [perfil-chaves.json](evidencias/perfil-chaves.json). Exemplo de decisão para a etapa 3: vincular votação e proposição quando houver uma referência válida. Há votações sem `uriProposicaoObjeto`.
- **Fluxo inicial do n8n.** Em [01-teste-api-camara.json](workflows/01-teste-api-camara.json), `nodes` descreve o gatilho manual e o GET da amostra de proposições. `queryParameters` guarda as datas e `itens=2`. `connections` liga os dois nós. `active: false` deixa o fluxo desativado até a configuração da automação. O arquivo usa JSON padrão e as explicações ficam neste roteiro.

## Ferramentas e entregas do enunciado

| Etapa | Ferramentas | Evidência para mostrar |
|---|---|---|
| 1 Exploração | Swagger, Python e requests | Rotas consultadas, formato das respostas, hipóteses, campos escolhidos e amostras |
| 2 Extração | Python, requests, while, try/except e arquivos locais | Código, manifesto, páginas JSON brutas, resumo do piloto e testes |

[Documentação da API da Câmara](https://dadosabertos.camara.leg.br/swagger/api.html) · [Evidência da exploração](evidencias/exploracao-consultas.json) · [Resumo verificado do piloto](evidencias/piloto-verificado.json)

