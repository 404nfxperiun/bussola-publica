# Revisão de qualidade do piloto de embeddings

Recorte de 20/10 a 18/11/2026. Foram revisadas as dez ementas usadas no piloto. O critério foi verificar se o tema atribuído tem apoio no texto enviado ao modelo. Rótulos sem apoio suficiente podem coincidir com a matéria principal, que exige consulta própria. A similaridade mede proximidade entre os textos e não representa uma probabilidade de acerto.

| ID | Tema atribuído | O que a ementa permite concluir |
|---:|---|---|
| 2649060 | Trabalho e Previdência | Tema plausível. Trata de carreiras, cargos e indenizações de servidores. |
| 2650236 | Tributário | Revisar. A inversão de pauta só identifica o PL 4454/2019. |
| 2650801 | Assistência Social e Direitos | Revisar. O parecer informa a aprovação e a relatora. |
| 2651357 | Tecnologia | Revisar. O substitutivo só identifica o PL 1379/2025. |
| 2652766 | Infraestrutura e Transporte | Revisar. A votação informa retirada de pauta e identifica o PL 215/2015. |
| 2652841 | Tributário | Revisar. O requerimento trata de adiar a discussão do PL 5143/2019. |
| 2653050 | Saúde | Tema plausível. Trata da jornada de trabalho em serviços de saúde e também dialoga com Trabalho. |
| 2654817 | Tecnologia | Revisar. A ementa informa apenas o número e o ano da ata. |
| 2654943 | Infraestrutura e Transporte | Revisar. O parecer cita a comissão e o PDL 703/2026. |
| 2655447 | Saúde | Tema plausível. A audiência discute o enquadramento de profissionais de enfermagem. |

## Efeito no relatório

A triagem SQL marca atas, requerimentos de procedimento e padrões curtos de pareceres e substitutivos que só informam o encaminhamento ou a referência. A visão preserva o tema e a similaridade e acrescenta o motivo da revisão. O filtro de candidatas a alerta exclui os rótulos sinalizados. O status `sem_sinal` indica que as regras atuais não foram acionadas e ainda comporta revisão editorial.

No Supabase, a consulta marcou **7 para revisão** e deixou **3 sem sinal**. Os dois rótulos de Tecnologia aparecem no bloco de revisão e o filtro de candidatas retornou zero resultados. Esse resultado verifica a triagem na amostra revisada. Amostras de outras proposições podem conter ementas vagas que escapam às regras. O piloto continuou com dez classificações, sem chamadas adicionais de embeddings.

[Resultado original do piloto](piloto-etapa4.json) · [Consultas do relatório](../sql/consultar_temas.sql)
