# Etapa 5 — Automação da Bússola Pública

## Ingestão diária às 06h

O workflow [Ingestão incremental diária](workflows/02-ingestao-incremental.json) usa dois gatilhos, um agendado e um manual. Ambos executam [executar_incremental.py](executar_incremental.py). O script consulta a última data publicada, coleta os dias pendentes em ordem, reaproveita páginas já confirmadas após interrupção e chama a carga transacional da Etapa 3. Por padrão, processa até três dias por rodada. O relatório público seleciona a última janela completa de 30 dias consecutivos. O piloto temático continua sendo um processo controlado à parte, com custo medido.

## Resumo semanal por e-mail

O [workflow de e-mail](workflows/03-resumo-semanal-email.json) foi preparado para segunda-feira às 08h. Ele soma proposições, votações e despesas dos sete dias mais recentes disponíveis na leitura pública. O destinatário é lido de `BUSSOLA_EMAIL_DESTINO` no arquivo local `.env.n8n`. No nó **Enviar resumo no Gmail**, selecione a credencial Gmail OAuth2 da conta remetente, execute um teste manual e publique o fluxo para ativar o agendamento.

O teste de entrega manual pelo Gmail chegou à caixa da equipe com o resumo de 12 a 18/11/2026. A execução automática do e-mail usa a própria credencial OAuth2 no n8n.

## Como reproduzir em Windows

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

O workflow diário foi publicado na instância local às **06h**, no fuso `America/Sao_Paulo`. Os JSONs do repositório são exportações da instância, com o estado de publicação desativado para permitir importação em outro ambiente. O teste de e-mail pelo Gmail chegou à caixa do projeto. O workflow semanal na instância local requer a vinculação da credencial Gmail OAuth2 para publicação. A versão oficial no n8n Cloud já está publicada.

## Resumo semanal no n8n Cloud

O workspace oficial é [404NotFound no n8n Cloud](https://nf404-xperiun.app.n8n.cloud/workflow/xyIx1sAlWv5NEiPp). O [workflow exportado](workflows/04-resumo-semanal-cloud.json) usa Schedule Trigger, HTTP Request, Code e Gmail. O HTTP consulta o endereço público do Supabase e tenta novamente em caso de falha. O código confere a janela de 30 dias, valida a presença dos sete dias mais recentes e soma as contagens. O nó Gmail envia o resumo em HTML com o período no assunto e no corpo, os três indicadores e o link de consulta pública. A janela do resumo segue a última data publicada no banco.

O agendamento em produção dispara diariamente **às 08h de 30/11 a 15/12/2026**, no horário de Brasília. A validação de data completa impede o envio automático após o prazo. O [teste manual com Gmail](https://nf404-xperiun.app.n8n.cloud/workflow/xyIx1sAlWv5NEiPp/executions/2) concluiu em 3,352 segundos em 29/11/2026, às 21h01 no horário de Brasília. O e-mail de **13 a 19/11/2026** chegou à caixa **404nf.xperiun@gmail.com**, que também foi o remetente. O resumo registrou **1.914 proposições, 210 votações e 933 despesas**.

Para reproduzir em outro workspace, importe o JSON, abra **Executions** após o teste manual e publique o agendamento quando o resultado estiver conferido. A exportação usa `active: false` para nova importação e explicita o fuso `America/Sao_Paulo`. Ela preserva os nós e as conexões, com metadados administrativos da instância omitidos.

A ingestão incremental de 06h usa Python no ambiente local. O [workflow de ingestão Cloud](https://nf404-xperiun.app.n8n.cloud/workflow/wxN0a6cJh9kFbgZQ) foi criado para disparar o GitHub Actions às 06h, de 1 a 15/12/2026. A publicação da ingestão Cloud depende da configuração das credenciais e do teste da carga. A [exportação do fluxo](workflows/05-ingestao-incremental-cloud.json) e o [executor do GitHub Actions](.github/workflows/ingerir-camara.yml) estão no repositório. O resumo Cloud lê a saída publicada. Ao importar o JSON para outro ambiente, conecte a conta da equipe no nó **Enviar resumo por Gmail**, execute um teste manual, confira a entrega e publique o workflow para ativar o agendamento.

[Disponibilidade do nó Execute Command](https://docs.n8n.io/integrations/builtin/core-nodes/n8n-nodes-base.executecommand)
