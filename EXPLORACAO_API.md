# Etapa 1 Exploração da API da Câmara

Exploramos a documentação OpenAPI e executamos chamadas com Python e requests. Consultamos as quatro rotas do enunciado e a de despesas. Em deputados e proposições, também lemos a segunda página. O [resumo das consultas](evidencias/exploracao-consultas.json) registra as rotas, os campos observados, exemplos de IDs e os links de paginação. As respostas originais foram guardadas em dados/exploracao/.

## Campos e chaves

Todos os campos continuam no JSON bruto. A seleção abaixo orienta a etapa 3.

| Fonte | Campos a levar para a modelagem | Chave e relação | Campos fora da primeira seleção |
|---|---|---|---|
| /deputados | id, nome, siglaUf, idLegislatura, uriPartido, siglaPartido | PK id. O ID numérico ao final de uriPartido aponta para partidos.id | email, urlFoto |
| /partidos | id, sigla, nome, uri | PK id. Sigla é atributo descritivo | uri pode ficar como referência da fonte |
| /proposicoes | id, siglaTipo, codTipo, numero, ano, ementa, dataApresentacao, uri | PK id. Número e ano são atributos. A amostra já trouxe ano zero em um registro | Campos de detalhe fora da listagem, conforme necessidade futura |
| /votacoes | id, data, dataHoraRegistro, siglaOrgao, uriEvento, descricao, aprovacao, uriProposicaoObjeto | PK textual id, por exemplo 946579-26. Quando houver URI de proposição, o ID final pode conectar à proposição. A relação pode ser ausente ou apontar para matéria apresentada fora do piloto | proposicaoObjeto em texto serve para consulta, sem virar FK |
| /deputados/{id}/despesas | codDocumento, codLote, parcela, numRessarcimento, ano, mes, dataDocumento, tipoDespesa, valorLiquido | FK pelo ID do deputado na URL. A chave candidata combina deputado, codDocumento, codLote e parcela e deve ser validada na etapa 3 | cnpjCpfFornecedor, nomeFornecedor e urlDocumento fora da seleção inicial |

Na extração, a resposta da Câmara é um objeto com dados (registros) e links (navegação). A coleta segue o rel next. Um teste pequeno mostrou que despesas podem indicar next mesmo quando last aponta para a página atual. O próximo link observado orienta a continuação.

Proposições usam dataApresentacaoInicio e dataApresentacaoFim, porque o filtro geral de datas se refere à tramitação. Votações usam a data da votação. A dimensão de deputados usa o intervalo para definir quais IDs serão consultados. Despesas são solicitadas por deputado, ano e mês e o período pela data do documento será aplicado na etapa 3.

## Perguntas que os dados podem responder

- Quantas novas proposições foram apresentadas em cada dia? Após a IA, qual o volume por tema?
- Quantos eventos de votação ocorreram por órgão e semana? Votos individuais por deputado ou partido exigem os dados de votos nominais.
- Qual o total líquido de despesas por tipo e deputado no período após validar datas, valores e chaves?

O [perfil de chaves](evidencias/perfil-chaves.json) registra a unicidade dos IDs no piloto, a cobertura dos vínculos e o comportamento das chaves de despesas nos dados brutos. Os números orientam a modelagem, que começa na etapa 3.

[Especificação oficial da API da Câmara](https://dadosabertos.camara.leg.br/api/v2/api-docs)


## Chaves observadas no piloto

- Os IDs retornados de deputados, partidos, proposições e votações estavam preenchidos e sem repetição no lote. Os 514 deputados encontraram o partido pela uriPartido.
- Das 210 votações, 59 apontavam para uma proposição do lote, 38 apontavam para um ID fora do lote e 113 vieram sem URI de proposição. Na etapa 3, tratar o vínculo como opcional e preservar a referência original para pesquisa posterior.
- Na resposta mensal de despesas, a chave composta candidata não repetiu no piloto. Um lançamento trouxe codDocumento vazio, nulo ou igual a zero. A identidade e a regra de aceitação desse caso serão confirmadas na etapa 3.
- A API devolveu 3.615 despesas da competência consultada. Dessas, 1.004 têm data do documento entre 12 e 18 de novembro. Essa contagem é um diagnóstico dos JSONs, que continuam completos.

