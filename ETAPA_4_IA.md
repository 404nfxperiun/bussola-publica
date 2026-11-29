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
4. Abra [consultar_temas.sql](sql/consultar_temas.sql) no SQL Editor. O primeiro bloco mostra a cobertura por tema, incluindo pendentes e proposições sem ementa. O segundo mostra as proposições de Tecnologia e pode alimentar um alerta na Etapa 5.
5. Depois de conferir a qualidade e o custo de ampliação, use o modo abaixo para processar mais um grupo de pendentes. O limite explícito admite de 1 a 100 ementas por execução.

    .\.venv\Scripts\python.exe classificar_temas.py --lote --limite 100

Os testes locais usam respostas simuladas para verificar os índices dos vetores, os tokens e o limite de execução. No Supabase, [verificar_etapa4.sql](sql/verificar_etapa4.sql) usa vetores sintéticos em uma transação revertida para comprovar a escolha por cosseno e a invalidação do tema quando a ementa muda. A medição de custo exige uma chamada real da OpenAI.
