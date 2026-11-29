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

O workflow diário foi publicado na instância local às **06h**, no fuso `America/Sao_Paulo`. Os JSONs do repositório são exportações da instância, com o estado de publicação desativado para permitir importação em outro ambiente. O teste de e-mail pelo Gmail chegou à caixa do projeto. O workflow semanal do n8n aguarda vinculação da credencial Gmail OAuth2 para ser publicado.
