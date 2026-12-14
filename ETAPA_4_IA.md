# Etapa 4 — Classificação temática

A Etapa 4 segue o Caminho A do enunciado. O ponto de partida é o lote de 20/10 a 18/11/2026 já carregado na Prata, com 6.199 proposições e 6.142 ementas preenchidas na conferência inicial.

| Subetapa | O que fica pronto | Como conferir |
|---|---|---|
| 4.1 — Catálogo | Dez temas com nomes e descrições em português. | Conferir temas únicos e descrições preenchidas. |
| 4.2 — PostgreSQL | Catálogo vetorial no pgvector e novas colunas de tema em proposições. | Conferir chaves, similaridade e invalidação ao editar a ementa. |
| 4.3 — Piloto | Enviar as descrições e dez ementas para o modelo, calcular similaridade e registrar tokens. | Revisar ID, tema, similaridade e custo antes de aumentar o lote. |
| 4.4 — Relatório | Somar proposições por tema, aplicar o filtro Tecnologia e informar a cobertura da classificação. | Conferir os totais da saída com os registros da Prata. |
| 4.5 — Ampliação | Usar o custo medido para decidir sobre a execução em lotes no recorte existente. | Registrar consumo e cobertura ao longo da carga. |

O catálogo fica em [temas.json](temas.json). Cada entrada combina o nome com uma descrição para representar melhor o assunto. A classificação compara cada ementa com os dez temas e usa o de maior similaridade. Proposições sem ementa entram na cobertura do relatório como sem texto para classificar.

O preço de referência na modalidade padrão é **US$ 0,02 por milhão de tokens de entrada**. O piloto registra separadamente os tokens do catálogo e das dez ementas. A projeção para as demais ementas usa a média das dez apenas como estimativa. A conferência qualitativa do piloto vem antes da ampliação.

[Modelo de embeddings e preço](https://developers.openai.com/api/docs/models/text-embedding-3-small) · [Distância de cosseno no Supabase](https://supabase.com/docs/guides/ai/vector-columns)

## Como executar o piloto

1. Na pasta do código, mantenha as credenciais no arquivo local .env, usando [.env.example](.env.example) como referência. Use uma conexão PostgreSQL com TLS e uma chave da API da OpenAI.
2. Execute os testes e depois o piloto de dez proposições.

    .\.venv\Scripts\python.exe -m unittest -v
    .\.venv\Scripts\python.exe classificar_temas.py

3. O programa registra no banco os IDs da amostra e os tokens informados pela API. O resultado em JSON mostra tema, similaridade, custo de referência e projeção. Rodar novamente com o mesmo catálogo recupera o piloto do banco e não faz novas chamadas.
4. Abra [consultar_temas.sql](sql/consultar_temas.sql) no SQL Editor. O primeiro bloco mostra a cobertura por tema, incluindo pendentes e proposições sem ementa. O segundo mostra os rótulos a revisar. O terceiro lista candidatas de Tecnologia para revisão editorial antes de usar um alerta na Etapa 5.
5. Depois de conferir a qualidade e o custo de ampliação, use o modo abaixo para processar mais um grupo de pendentes. O limite explícito admite de 1 a 100 ementas por execução.

    .\.venv\Scripts\python.exe classificar_temas.py --lote --limite 100

Para classificar um período além do piloto, informe as duas datas. Cada lote continua limitado a cem ementas. A consulta de pendentes pula as proposições já classificadas com o catálogo vigente.

    .\.venv\Scripts\python.exe classificar_temas.py --lote --limite 100 --inicio 2026-10-20 --fim 2026-12-04

Os testes locais usam respostas simuladas para verificar os índices dos vetores, os tokens e o limite de execução. No Supabase, [verificar_etapa4.sql](sql/verificar_etapa4.sql) usa vetores sintéticos em uma transação revertida para comprovar a escolha por cosseno e a invalidação do tema quando a ementa muda. A medição de custo exige uma chamada real da OpenAI.

## Resultado do piloto real

A OpenAI informou **856 tokens de entrada** no total. Foram **389** para os dez temas e **467** para as dez ementas. Pelo preço de referência do modelo, o piloto custou aproximadamente **US$ 0,00001712**. Com a média da amostra, classificar mil ementas custaria cerca de **US$ 0,000934**. Processar as 6.132 ementas restantes custaria cerca de **US$ 0,00573**, reutilizando os vetores de tema já gravados.

| Tema atribuído | Proposições |
|---|---:|
| Assistência Social e Direitos | 1 |
| Infraestrutura e Transporte | 2 |
| Saúde | 2 |
| Tecnologia | 2 |
| Trabalho e Previdência | 1 |
| Tributário | 2 |

A consulta da Ouro mostrou as dez classificações, **6.132 pendentes** e **57 sem ementa**. A revisão das ementas encontrou limitações práticas. O PL 5830/2026 trata da jornada em serviços de saúde e recebeu Saúde. A ata nº 179/2026 recebeu Tecnologia com uma ementa que informa apenas o número da ata. O tema escolhido por cosseno é uma hipótese. Em ementas procedimentais, vale revisar a matéria principal antes de usar a classificação em alertas.

[Resultado do piloto com IDs, temas e similaridades](evidencias/piloto-etapa4.json) · [Consulta do relatório](sql/consultar_temas.sql)

[Revisão das dez ementas e efeito da triagem](evidencias/revisao-qualidade-temas.md)

## Fechamento do recorte da Etapa 4

A ampliação classificou 9.658 ementas adicionais de 20/10 a 04/12/2026. A API informou 450.211 tokens de entrada, com custo de referência de US$ 0,00900422. Os dez vetores do catálogo foram reaproveitados.

A conferência de 12/12 confirmou 9.668 de 9.668 ementas elegíveis classificadas no recorte. Havia 105 proposições sem ementa. A triagem sinalizou 3.431 classificações para revisão editorial. Das 501 proposições rotuladas como Tecnologia, 284 passaram pelas regras de triagem sem sinalização. Isso registra a cobertura e o resultado da triagem, sem estimar a precisão dos rótulos.

A ingestão diária continuou após o fechamento do recorte. Em 12/12, havia 2.129 ementas novas pendentes de classificação na Prata. O roteiro de lotes continua disponível para esses dados.

[Evidência da ampliação e da conferência no Supabase](evidencias/ampliacao-etapa4.json)

## Conferência de 13/12/2026

As 2.129 pendências foram resolvidas em 22 lotes com o catálogo original. O processamento consumiu 105.489 tokens de entrada, com custo de referência de US$ 0,00210978. Uma nova execução consumiu zero tokens. O histórico do banco entre 20/10 e 12/12 passou a ter 11.797 ementas classificadas e 112 proposições sem texto.

No recorte de 30 dias da entrega, as 8.089 ementas disponíveis receberam tema. Há 72 proposições sem ementa. A triagem sinalizou 2.899 rótulos para revisão. O indicador de cobertura usa as ementas disponíveis como denominador. O gráfico e os percentuais do tooltip incluem todas as proposições do dia. [Contagens verificadas](evidencias/cobertura-entrega.json).