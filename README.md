# Bússola Pública

O Bússola Pública organiza dados abertos da Câmara dos Deputados para consultar proposições, votações e despesas e relacioná-las aos cadastros de deputados e partidos quando há vínculo disponível. A Etapa 1 explorou os endpoints e as chaves de relacionamento. A Etapa 2 salvou o JSON bruto localmente, incluindo o piloto de **12 a 18 de novembro de 2026**.

## Entrega do desafio

- [Materiais da entrega e apresentação executiva](https://404nfxperiun.github.io/bussola-publica/)
- [Relatório público de 30 dias](https://404nfxperiun.github.io/bussola-publica/relatorio.html)
- [Pitch animado](https://404nfxperiun.github.io/bussola-publica/apresentacao.html) e [versão PDF de seis slides](https://404nfxperiun.github.io/bussola-publica/Bussola_Publica_Pitch.pdf)

### Como explorar o relatório

O recorte da apresentação vai de **12/11 a 11/12/2026**. Selecione **Proposições** e passe o mouse ou toque em uma data para ver a contagem e a participação de cada tema no dia. Use as barras para cruzar tema e tipo. [Abra o exemplo de Tecnologia e PL](https://404nfxperiun.github.io/bussola-publica/relatorio.html?tema=Tecnologia&tipo=PL) para consultar as ementas dos 26 projetos de lei e acessar as fichas da Câmara.

A IA classificou **8.089 de 8.089 ementas disponíveis** nas 8.161 proposições de 12/11 a 11/12/2026. As 72 proposições sem texto aparecem como **Sem ementa**. A triagem sinalizou 2.899 rótulos para revisão. Cobertura mede o volume processado e não a precisão. O filtro de tema só afeta proposições. Cada gráfico de distribuição mantém as alternativas do próprio eixo e aplica os demais filtros. Os diagnósticos, a série diária e a lista de ementas usam a interseção completa.

O arquivo `docs/proposicoes.json` é um retrato da entrega. Cada registro traz, na ordem, ID, data, sigla, número, ano, tema, motivo de revisão e ementa. O cruzamento usa `prata.proposicoes` e `ouro.qualidade_temas` pelo ID, preservando propostas sem tema. O relatório verifica as contagens diárias contra `docs/dados-publicados.json` antes de habilitar a exploração.

A cada carga, o [processamento diário](classificar_diario.py) verifica as ementas pendentes, mede o consumo e confere a cobertura. O [verificador da entrega](atualizar_relatorio.py) compara o recorte do site com o Supabase. [Resultados da correção](evidencias/cobertura-entrega.json).

## Etapa 3 no Supabase

O banco PostgreSQL recebeu **30 dias de dados**, de **20 de outubro a 18 de novembro de 2026**, em três camadas. A Bronze guarda 1.116 páginas de JSON e o relatório de qualidade. A Prata contém 21 partidos, 516 deputados, 6.199 proposições, 1.389 votações e 7.199 despesas validadas. A Ouro apresenta os indicadores dos 30 dias, com zeros nos dias sem registros.

- [Consultar os indicadores no Supabase em modo leitura](https://tbgrjdacfuoyocllkile.supabase.co/functions/v1/bussola-leitura) — link público em JSON com dados agregados.
- [Guia da Etapa 3 e comandos para o VS Code](ETAPA_3_MEDALHAO.md)
- [Modelo das tabelas, colunas e relacionamentos](MODELO_TABELAS.md)
- [Relatório da carga com aceites e rejeições](evidencias/carga-etapa3-30d.json)

![Recorte da resposta pública do Supabase com os metadados do lote e dois indicadores diários](evidencias/consulta-supabase-30-dias.png)

## Etapa 4 no Supabase

A camada de IA usa embeddings das ementas e dos dez temas para classificar proposições por similaridade de cosseno. O relatório agrupa a contagem por tema e permite filtrar Tecnologia. O guia explica como rodar o piloto de dez e medir os tokens antes de ampliar o lote.

- [Guia do piloto e controle de custo](ETAPA_4_IA.md)
- [Relatório de cobertura e filtro por Tecnologia](sql/consultar_temas.sql)
- [Piloto real de 10 proposições e custo medido](ETAPA_4_IA.md#resultado-do-piloto-real)
- [Revisão da qualidade temática e triagem](evidencias/revisao-qualidade-temas.md)
- [Fechamento da Etapa 4 e cobertura de 100% no recorte de 20/10 a 04/12](evidencias/ampliacao-etapa4.json)

## Como as etapas se conectam

```mermaid
flowchart LR
    A["API da Câmara"] --> B["Python · requests"]
    B --> C["JSONs e manifestos locais"]
    C --> D["Pandas · validação"]
    D --> E["Supabase · Bronze e Prata"]
    E --> F["Ouro · indicadores"]
    F --> G["Consulta pública · 30 dias"]
    E --> H["OpenAI · vetor por ementa"]
    H --> I["pgvector · tema por cosseno"]
    I --> J["Relatório de temas e revisão"]
    N["n8n Cloud · 06h"] --> R["GitHub Actions · Python"]
    R --> B
    G --> M["n8n Cloud · resumo diário por e-mail às 08h"]
```

- **Rastreabilidade.** O JSON e os manifestos preservam a resposta original e permitem repetir a transformação sem buscar novamente as páginas confirmadas.
- **Modelagem.** A Prata mantém as chaves entre partidos, deputados, despesas, proposições e votações. O diagrama e as consultas usam esse modelo. [Colunas e relacionamentos](MODELO_TABELAS.md)
- **IA aplicada.** Usamos embeddings para comparar ementas com dez temas, que podem ser usados como filtro. O piloto mediu consumo e sinalizou rótulos procedimentais para revisão.
- **Entradas da IA.** A API de embeddings recebe a ementa completa ou o nome do tema seguido de ponto e da descrição do tema, por exemplo `Saúde. SUS, hospitais, medicamentos, vacinação, vigilância sanitária, saúde mental, assistência e prevenção de doenças.` O Caminho A usa esses textos como entrada e a escolha do tema é feita por similaridade de cosseno no pgvector. [Catálogo completo](temas.json)
- **Automação.** O n8n Cloud aciona o GitHub Actions para a carga incremental às 06h e envia o resumo por Gmail às 08h, no horário de Brasília. Os agendamentos vão até 15/12/2026, inclusive. [Instalação e execução](ETAPA_5_N8N.md)

## Execução validada no n8n

O teste inicial da ingestão local publicou o dia 19/11/2026 no Supabase. A janela pública avançou mantendo 30 dias consecutivos. [Evidência do teste local](ETAPA_5_N8N.md#teste-de-ponta-a-ponta)

![n8n mostrando a execução bem-sucedida do fluxo incremental](evidencias/n8n-execucao-sucesso.png)

## n8n Cloud oficial da 404NotFound

O [Resumo semanal no n8n Cloud](https://nf404-xperiun.app.n8n.cloud/workflow/xyIx1sAlWv5NEiPp) está publicado para **envio diário às 08h, de 30/11 a 15/12/2026**, no horário de Brasília. Ele consulta a janela pública de 30 dias do Supabase e soma os sete dias mais recentes publicados. O resumo chega em HTML à caixa 404NotFound, com o período analisado, as contagens de proposições, votações e despesas e um link para a consulta pública. A conta 404NotFound também é o remetente.

- [JSON exportado do resumo Cloud](workflows/04-resumo-semanal-cloud.json)
- [Envio automático pelo Gmail em 30/11](https://nf404-xperiun.app.n8n.cloud/workflow/xyIx1sAlWv5NEiPp/executions/4)
- [Workflow de ingestão Cloud](https://nf404-xperiun.app.n8n.cloud/workflow/wxN0a6cJh9kFbgZQ) · [Disparo de teste no n8n](https://nf404-xperiun.app.n8n.cloud/workflow/wxN0a6cJh9kFbgZQ/executions/5) · [Execução da carga no GitHub Actions](https://github.com/404nfxperiun/bussola-publica/actions/runs/46439425681)
- [Funcionamento, limites e instruções](ETAPA_5_N8N.md#resumo-semanal-no-n8n-cloud)

## Onde encontrar

| Item | Arquivo ou pasta |
|---|---|
| Exploração e chaves candidatas | [Exploração da API](EXPLORACAO_API.md) |
| Chamadas de amostra | [explorar.py](explorar.py) e [resumo das respostas](evidencias/exploracao-consultas.json) |
| Extração com paginação | [extrair.py](extrair.py) |
| Resultado verificado e análise das chaves | [Resumo do piloto](evidencias/piloto-verificado.json) e [Perfil de chaves](evidencias/perfil-chaves.json) |
| Casos de erro e retomada | [test_extrair.py](test_extrair.py) e [execução dos testes](evidencias/testes-extrator.txt) |
| Primeiro fluxo manual | [Workflow inicial n8n](workflows/01-teste-api-camara.json) |

## Prévia do resultado

A imagem mostra uma amostra das cinco fontes da Câmara no piloto de sete dias. As despesas aparecem como vieram na resposta mensal. O recorte por data do documento é aplicado na transformação.

![Prévia das cinco extrações da Câmara](evidencias/previa-extracoes-python.png)

[Ver o roteiro visual das etapas 1 e 2](ROTEIRO_APRESENTACAO_ETAPAS_1_2.md)

## Reproduzir em Python

Execute os comandos na pasta do código. Crie um ambiente virtual caso ainda não exista.

    python -m venv .venv
    .\.venv\Scripts\python.exe -m pip install -r requirements.txt
    .\.venv\Scripts\python.exe explorar.py
    .\.venv\Scripts\python.exe extrair.py --inicio 2026-11-12 --fim 2026-11-18
    .\.venv\Scripts\python.exe extrair.py --inicio 2026-11-12 --fim 2026-11-18 --verificar
    .\.venv\Scripts\python.exe -m unittest -v

Para reproduzir o lote de 30 dias, execute a extração e depois a validação local:

    .\.venv\Scripts\python.exe extrair.py --inicio 2026-10-20 --fim 2026-11-18
    .\.venv\Scripts\python.exe transformar_carregar.py --lote .\dados\2026-10-20_a_2026-11-18

Para repetir a carga no PostgreSQL, siga as instruções de conexão no guia da Etapa 3.

O lote piloto está em dados/2026-11-12_a_2026-11-18. O manifesto-geral.json lista todas as partições confirmadas. Cada partição tem seu manifesto, com a ordem das páginas, o número de registros e o SHA-256 de cada arquivo. O JSON de cada página preserva o corpo recebido da API. O modo de verificação relê os arquivos e confere o manifesto sem chamar a Câmara.

Em caso de interrupção, rode o mesmo comando. As partições completas são reutilizadas, e a partição incompleta é lida novamente desde a primeira página. As tentativas incompletas permanecem em disco para inspeção. Para ler um lote, use apenas as páginas listadas nos manifestos confirmados.

Para despesas, o endpoint recebe ano e mês. O JSON reúne as respostas mensais dos deputados consultados. A transformação aplica o intervalo do lote pela data do documento. A pasta dados/ está no .gitignore, junto com o ambiente local e arquivos de segredos.

O JSON do n8n é um primeiro fluxo manual que consulta uma página pequena de proposições da Câmara. Ele prepara o ponto de partida para a automação diária da etapa 5. A coleta completa deste piloto foi executada pelo script Python.
