# Etapa 5 — Automação da Bússola Pública

## Ingestão incremental na instância local

O workflow [Ingestão incremental diária](workflows/02-ingestao-incremental.json) usa dois gatilhos, um agendado e um manual. Ambos executam [executar_incremental.py](executar_incremental.py). O script consulta a última data publicada, coleta os dias pendentes em ordem, reaproveita páginas já confirmadas após interrupção e chama a carga transacional da Etapa 3. Por padrão, processa até três dias por rodada. O relatório público seleciona a última janela completa de 30 dias consecutivos. O piloto temático continua sendo um processo controlado à parte, com custo medido.

## Resumo por e-mail na instância local

O [workflow de e-mail](workflows/03-resumo-semanal-email.json) foi preparado para segunda-feira às 08h. Ele soma proposições, votações e despesas dos sete dias mais recentes disponíveis na leitura pública. O destinatário é lido de `BUSSOLA_EMAIL_DESTINO` no arquivo local `.env.n8n`. No nó **Enviar resumo no Gmail**, selecione a credencial Gmail OAuth2 da conta remetente, execute um teste manual e publique o fluxo para ativar o agendamento.

O teste de entrega manual pelo Gmail chegou à caixa da equipe com o resumo de 12 a 18/11/2026. A execução automática do e-mail usa a própria credencial OAuth2 no n8n.

## Como reproduzir a configuração local em Windows

1. Use Node.js 24 e o ambiente Python descrito no README. O script instala ou reutiliza n8n 2.49.8 via npx.
2. Crie `.env.n8n` com base em [.env.n8n.example](.env.n8n.example). Use uma conexão PostgreSQL TLS com um login membro de `bussola_etl`, conforme as migrações da Etapa 3. Aplique [a migração da janela pública](sql/etapa5_janela_publica.sql).
3. No PowerShell, da pasta do projeto, execute os comandos abaixo, um por vez.

```powershell
.\n8n-local.ps1 -Acao importar
.\n8n-local.ps1 -Acao testar
.\n8n-local.ps1 -Acao publicar
.\n8n-local.ps1 -Acao iniciar
```

A interface local está em `http://localhost:5678`. A execução às 06h depende de o n8n estar rodando, com rede e máquina disponíveis. O nó Execute Command é habilitado nessa instalação local para reaproveitar os scripts Python. A execução se limita a comandos fixos da pasta do projeto. A interface escuta apenas no computador local.

[Configuração do agendamento do n8n](https://docs.n8n.io/integrations/builtin/core-nodes/n8n-nodes-base.scheduletrigger/) · [Credencial Google no n8n](https://docs.n8n.io/integrations/builtin/credentials/google/oauth-single-service/)

O [teste SQL da janela pública](sql/verificar_etapa5.sql) simula um dia consecutivo e depois uma data separada por uma lacuna. O teste confirma que a consulta avança um dia, mantém 30 datas e ignora o salto. A transação é revertida.

## Teste de ponta a ponta

A execução manual nº 2 do n8n publicou o lote incremental de **19/11/2026** no Supabase. A consulta SQL confirmou **523 páginas na Bronze**, **165 proposições**, **110 despesas validadas** e **0 votações** no dia. A janela pública avançou para **21/10 a 19/11/2026**, com 30 dias consecutivos.

![Execução do workflow incremental concluída no n8n](evidencias/n8n-execucao-sucesso.png)

O agendamento local da ingestão foi despublicado após a migração para o n8n Cloud. O fluxo local fica disponível para reprodução manual. Os JSONs exportados têm o estado de publicação desativado para importação em outro ambiente.

## Resumo semanal no n8n Cloud

O workspace oficial é [404NotFound no n8n Cloud](https://nf404-xperiun.app.n8n.cloud/workflow/xyIx1sAlWv5NEiPp). O [workflow exportado](workflows/04-resumo-semanal-cloud.json) usa Schedule Trigger, HTTP Request, Code e Gmail. O HTTP consulta o endereço público do Supabase e tenta novamente em caso de falha. O código confere a janela de 30 dias, valida a presença dos sete dias mais recentes e soma as contagens. O nó Gmail envia o resumo em HTML com o período no assunto e no corpo, os três indicadores e o link de consulta pública. A janela do resumo segue a última data publicada no banco.

O agendamento em produção dispara diariamente **às 08h de 30/11 a 15/12/2026**, no horário de Brasília. A validação de data completa impede o envio automático após o prazo. O [teste manual com Gmail](https://nf404-xperiun.app.n8n.cloud/workflow/xyIx1sAlWv5NEiPp/executions/2) concluiu em 3,352 segundos em 29/11/2026, às 21h01 no horário de Brasília. O e-mail de **13 a 19/11/2026** chegou à caixa **404nf.xperiun@gmail.com**, que também foi o remetente. O resumo registrou **1.914 proposições, 210 votações e 933 despesas**. O [primeiro disparo automático](https://nf404-xperiun.app.n8n.cloud/workflow/xyIx1sAlWv5NEiPp/executions/4), em **30/11 às 08h**, enviou o resumo de **16 a 22/11/2026**. A entrega foi conferida na caixa 404NotFound.

Para reproduzir em outro workspace, importe o JSON, abra **Executions** após o teste manual e publique o agendamento quando o resultado estiver conferido. A exportação usa `active: false` para nova importação e explicita o fuso `America/Sao_Paulo`. Ela preserva os nós e as conexões, com metadados administrativos da instância omitidos.

## Ingestão diária no n8n Cloud

O [workflow de ingestão Cloud](https://nf404-xperiun.app.n8n.cloud/workflow/wxN0a6cJh9kFbgZQ) está publicado para **06h de 1 a 15/12/2026**, no horário de Brasília. O n8n dispara o [executor do GitHub Actions](.github/workflows/ingerir-camara.yml) e registra o link da execução na resposta do nó HTTP. O GitHub Actions roda o mesmo Python e se conecta ao Supabase pelo Session pooler com TLS. A ingestão processa até três dias pendentes por rodada, com alvo no dia anterior ao disparo. O resumo das 08h usa os sete dias mais recentes efetivamente publicados.

A [execução manual nº 5](https://nf404-xperiun.app.n8n.cloud/workflow/wxN0a6cJh9kFbgZQ/executions/5) acionou a [carga no GitHub Actions](https://github.com/404nfxperiun/bussola-publica/actions/runs/46439425681). O GitHub Actions concluiu com sucesso em **10 minutos e 5 segundos**. O Supabase confirmou os três dias de **23 a 25/11/2026**, com **1.364 proposições, 1 votação e 272 despesas validadas**. A consulta pública passou a cobrir **27/10 a 25/11/2026**, mantendo 30 dias consecutivos.

Para reproduzir, importe a [exportação do workflow](workflows/05-ingestao-incremental-cloud.json) e vincule uma credencial GitHub com acesso ao repositório e permissão **Actions: Read and write**. No GitHub, configure `BUSSOLA_N8N_DATABASE_URL` e `BUSSOLA_SUPABASE_CA` nos segredos do Actions. Use uma conexão Session pooler com `sslmode=verify-full` e o usuário dedicado à carga. O executor oferece o modo `somente_validar` para testar a conexão antes de publicar. Para o e-mail, vincule a credencial Gmail OAuth2 da equipe ao nó **Enviar resumo por Gmail**.

[Disponibilidade do nó Execute Command](https://docs.n8n.io/integrations/builtin/core-nodes/n8n-nodes-base.executecommand)

## Classificação depois da carga

O fluxo de ingestão do n8n Cloud mantém a agenda e o encerramento em 15/12/2026. O executor do GitHub Actions roda também [classificar_diario.py](classificar_diario.py) após a carga, inclusive quando não chega um dia novo. O usuário de ingestão precisa das [permissões de leitura do catálogo e execução do cosseno](sql/etapa5_ia_diaria.sql). A chave OPENAI_API_KEY fica nos segredos do Actions. O modo somente_validar consulta a cobertura sem chamar a OpenAI.

A rotina confere o piloto e os dez temas antes de solicitar até 100 vetores por lote. Acima de 3.000 pendências ou com ementa acima de 8.000 bytes, a execução para para revisão. Cada lote confirmado é preservado. Uma falha antes da confirmação pode gerar nova cobrança no reenvio. O log mostra contagens, tokens e custo estimado. Os testes podem ser executados com `python -m unittest discover`.

O relatório mantém as datas da apresentação, de 12/11 a 11/12/2026. A cada execução, `python atualizar_relatorio.py --conferir` detecta divergências com o Supabase. Para incorporar uma revisão desse período, execute `python atualizar_relatorio.py` com a conexão local do arquivo .env.n8n. Confira os totais e publique docs/proposicoes.json no GitHub. Dias posteriores ficam no banco e no resumo da automação.