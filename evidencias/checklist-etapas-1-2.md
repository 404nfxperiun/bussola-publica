# Checklist das etapas 1 e 2

Revisão em **28/11/2026** contra o enunciado do professor e as etapas 1 e 2 do Word oficial. O piloto cobre **12 a 18/11/2026**, com sete dias completos.

## Etapa 1 — Exploração da API

- [x] **Consultar a documentação.** Swagger/OpenAPI oficial consultado.
- [x] **Explorar as quatro rotas exigidas em Python.** `/deputados`, `/proposicoes`, `/votacoes` e `/partidos`. A rota `/deputados/{id}/despesas` também foi conferida.
- [x] **Entender o retorno.** O código e as notas mostram os campos `dados` e `links`, a próxima página e exemplos de resposta.
- [x] **Registrar hipóteses, campos escolhidos e campos descartados.** As notas registram as perguntas de negócio e as chaves candidatas para a etapa 3.
- [x] **Conferir os filtros ao vivo.** Foram lidas duas páginas de cada fonte. Os parâmetros da consulta permaneceram no próximo link. Proposições foram verificadas pela data de apresentação, votações pela data do evento e despesas pela competência mensal.

A orientação de reservar uma hora para estudar a API consta do plano. A exploração tem evidências. A duração exata da sessão de estudo não foi registrada.

[Notas de exploração](../EXPLORACAO_API.md) · [Amostras salvas](exploracao-consultas.json) · [Conferência ao vivo de 28/11](api-auditado-2026-11-28.json) · [OpenAPI da Câmara](https://dadosabertos.camara.leg.br/api/v2/api-docs)

## Etapa 2 — Extração e JSON bruto

- [x] **Script Python com requests.** O extrator envia GETs com timeout e os filtros documentados.
- [x] **Paginação com while.** O extrator segue o link com `rel=next` em `links` até chegar ao fim da consulta. Os testes incluem a leitura da segunda página e o bloqueio de um próximo link inválido.
- [x] **Tratamento de erros com try/except.** Os testes simulam timeout, HTTP 503, HTTP 404 e interrupção. A retomada usa as consultas concluídas e refaz a consulta parcial.
- [x] **Salvar o JSON local antes de interpretar.** O corpo original é gravado por página, com caminho e hash registrados no manifesto. A conferência local passou nas **549 páginas**.
- [x] **Começar com sete dias.** O piloto está salvo. As despesas permanecem no bruto mensal, conforme recebido da Câmara.
- [x] **Preparar o workflow inicial previsto no plano.** O JSON tem gatilho manual e consulta à Câmara. A requisição configurada foi reproduzida com sucesso em Python. A execução e o agendamento no n8n pertencem à etapa de automação.

| Fonte | Registros brutos |
|---|---:|
| Deputados | 514 |
| Partidos | 21 |
| Proposições | 2.451 |
| Votações | 210 |
| Despesas da resposta mensal | 3.615 |

Dentre as despesas mensais, **1.004** têm data do documento dentro do piloto. O corte oficial e o tratamento dos valores ficam para a etapa 3.

[Script de extração](../extrair.py) · [Manifesto geral local](../dados/2026-11-12_a_2026-11-18/manifesto-geral.json) · [Resumo do piloto](piloto-verificado.json) · [Workflow inicial](../workflows/01-teste-api-camara.json)

## Ambiente e código

- [x] **Dependências.** A versão de `requests` está no `requirements.txt`. `pip check` confirmou o ambiente sem dependências quebradas.
- [x] **Sintaxe e testes.** Os cinco arquivos Python passaram na análise de sintaxe e os seis testes automatizados passaram. A prévia imprimiu as cinco tabelas com o Python padrão, com os pacotes de terceiros desativados no teste.
- [x] **Proteção de arquivos locais.** O Git confirmou que `.env`, `.env.local`, `.env.production`, `.venv/`, `dados/` e caches ficam ignorados. A regra permite versionar um `.env.example` com valores fictícios.
- [x] **Credenciais.** Não há `.env` a validar no código destas etapas. A API consultada é pública e essa execução não exige chaves de OpenAI ou Supabase. A busca por padrões de chaves e conexões em scripts, documentos e evidências revisados não encontrou ocorrências.
- [ ] **Publicação do projeto.** A cópia local está conectada ao repositório, ainda sem commits. O histórico Git, o envio dos arquivos e a evidência do workflow automático seguem no checklist da etapa 5.

**Conclusão.** As entregas técnicas das etapas 1 e 2 passaram nos cenários verificados. O Supabase e as regras de validação com Pandas aguardam autorização para a etapa 3.

