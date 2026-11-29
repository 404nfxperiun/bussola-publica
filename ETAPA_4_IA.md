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
