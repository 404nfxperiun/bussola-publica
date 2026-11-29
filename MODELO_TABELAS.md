# Modelo das tabelas da Etapa 3

Este documento descreve as 11 tabelas implantadas no PostgreSQL do projeto Bússola Pública. A **chave primária (PK)** identifica uma linha. A **chave estrangeira (FK)** aponta para uma linha de outra tabela. Uma chave composta usa várias colunas em conjunto.

## Bronze — origem e validação

| Tabela | O que uma linha representa | Chave primária | Colunas |
|---|---|---|---|
| `bronze.lotes` | Um lote de extração | `id` | `id`, `inicio`, `fim`, `paginas`, `carregado_em` |
| `bronze.paginas_api` | Uma página bruta da API | `lote_id`, `particao`, `pagina` | `lote_id`, `particao`, `pagina`, `endpoint`, `parametros`, `arquivo`, `sha256`, `registros`, `payload` |
| `bronze.qualidade` | Um resumo de validação por fonte do lote | `lote_id`, `fonte` | `lote_id`, `fonte`, `brutos`, `fora_periodo`, `invalidos`, `duplicados`, `aceitos` |
| `bronze.rejeicoes` | Uma linha descartada de uma página bruta | `lote_id`, `particao`, `pagina`, `linha` | `lote_id`, `particao`, `pagina`, `linha`, `motivo` |

- Um lote pode ter várias páginas e vários resumos de qualidade. `bronze.paginas_api.lote_id` e `bronze.qualidade.lote_id` apontam para `bronze.lotes.id`.
- Uma página pode ter várias rejeições. Em `bronze.rejeicoes`, a chave estrangeira composta `(lote_id, particao, pagina)` aponta para a mesma combinação em `bronze.paginas_api`. A coluna `linha` identifica a posição descartada dentro da página.

## Prata — dimensões e fatos

| Tabela | O que uma linha representa | Chave primária | Colunas |
|---|---|---|---|
| `prata.deputados` | Um deputado (dimensão) | `id` | `id`, `nome`, `uf`, `legislatura`, `partido_id`, `sigla_partido`, `lote_id` |
| `prata.despesas` | Uma despesa por documento, lote da Câmara e parcela, vinculada ao deputado (fato) | `deputado_id`, `documento`, `cod_lote`, `parcela` | `deputado_id`, `documento`, `cod_lote`, `parcela`, `data_documento`, `ano_competencia`, `mes_competencia`, `tipo`, `valor_documento`, `lote_id` |
| `prata.partidos` | Um partido (dimensão) | `id` | `id`, `sigla`, `nome`, `lote_id` |
| `prata.proposicoes` | Uma proposição (fato) | `id` | `id`, `tipo`, `numero`, `ano`, `data_apresentacao`, `ementa`, `uri`, `lote_id` |
| `prata.votacoes` | Uma votação (fato) | `id` | `id`, `data`, `orgao`, `descricao`, `aprovacao`, `proposicao_id_origem`, `proposicao_id`, `lote_id` |

| Chave estrangeira | Aponta para | Relacionamento |
|---|---|---|
| `prata.deputados.partido_id` | `prata.partidos.id` | Um partido pode ter vários deputados. O partido é opcional na linha do deputado. |
| `prata.despesas.deputado_id` | `prata.deputados.id` | Um deputado pode ter várias despesas. Cada despesa exige um deputado. |
| `prata.votacoes.proposicao_id` | `prata.proposicoes.id` | Uma proposição pode ter várias votações. O vínculo é preenchido quando a proposição referenciada está no conjunto validado. |

As cinco tabelas da Prata usam `lote_id` como chave estrangeira para `bronze.lotes.id`. Em votações, `proposicao_id_origem` preserva o identificador fornecido pela API quando disponível, inclusive se a proposição referenciada estiver fora do recorte. Em despesas, `cod_lote` vem da Câmara e compõe a chave da despesa. Já `lote_id` identifica a extração. `valor_documento` guarda o valor de face do comprovante.

O relacionamento entre partido e despesa passa pelo deputado: `despesas.deputado_id` → `deputados.id` e `deputados.partido_id` → `partidos.id`.

## Ouro — publicação e indicadores

| Tabela | O que uma linha representa | Chave primária | Colunas |
|---|---|---|---|
| `ouro.cargas_publicadas` | Um lote publicado | `lote_id` | `lote_id`, `inicio`, `fim`, `deputados`, `partidos`, `publicado_em` |
| `ouro.indicadores_diarios` | Um dia de um lote publicado | `lote_id`, `dia` | `lote_id`, `dia`, `proposicoes`, `votacoes`, `despesas`, `valor_documentos` |

- `ouro.cargas_publicadas.lote_id` aponta para `bronze.lotes.id`. Como também é chave primária, cada lote de origem pode ter no máximo uma publicação.
- `ouro.indicadores_diarios.lote_id` aponta para `ouro.cargas_publicadas.lote_id`. Cada lote publicado pode ter vários indicadores diários, com uma linha por data. Os totais diários derivam da Prata.
- A visão `public.bussola_leitura` seleciona a última janela completa de 30 dias consecutivos, combinando os dias das cargas publicadas por `lote_id`. Exibe `inicio`, `fim`, `deputados`, `partidos`, `publicado_em`, `dia`, `proposicoes`, `votacoes`, `despesas`, `valor_documentos`.

[Guia da Etapa 3](ETAPA_3_MEDALHAO.md) · [Consultas de verificação](sql/verificar_etapa3.sql)

## Extensão da Etapa 4 — classificação temática

| Objeto | Colunas e relacionamentos |
|---|---|
| `prata.temas_embedding` | `catalogo`, `codigo`, `nome`, `descricao`, `modelo` e `embedding`. A chave primária é `(catalogo, codigo)`. |
| `prata.proposicoes` | Recebe `tema_catalogo`, `tema_codigo`, `similaridade_tema`, `ementa_embedding` e `classificado_em`. A chave estrangeira composta aponta para `prata.temas_embedding(catalogo, codigo)`. Alterar a ementa limpa os valores calculados. |
| `prata.pilotos_tema` | `catalogo` é a chave primária. `proposicoes` guarda os dez IDs da amostra. `tokens_temas`, `tokens_ementas` e `executado_em` registram o uso. |
| `ouro.proposicoes_por_tema` | Visão interna com `dia`, `tema_catalogo`, `tema_codigo`, `tema`, `situacao` e `quantidade`. Usa a chave composta do tema para mostrar seu nome e inclui a situação das proposições ainda sem classificação. |
