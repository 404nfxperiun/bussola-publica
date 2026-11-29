# Etapa 3 Transformação e carga no Supabase

O lote de 30 dias cobre **20/10 a 18/11/2026**. O caminho da etapa é **JSON local → Pandas → PostgreSQL**. A transformação preserva o arquivo original e as três camadas são gravadas com `psycopg2` em uma transação.

[Consultar indicadores em modo leitura](https://tbgrjdacfuoyocllkile.supabase.co/functions/v1/bussola-leitura) · [Abrir o painel do projeto](https://supabase.com/dashboard/project/tbgrjdacfuoyocllkile)

## Papel das camadas

| Camada | Objetos | O que mostrar ao professor |
|---|---|---|
| Bronze | `lotes`, `paginas_api`, `rejeicoes` e `qualidade` | Respostas originais em JSONB, filtros, hash, posição de cada linha rejeitada e contagens por motivo. Os bytes originais continuam em arquivos locais. |
| Prata | Dimensões `partidos` e `deputados`. Fatos `proposicoes`, `votacoes` e `despesas` | Colunas tipadas e chaves. Deputados vinculam a partidos; despesas vinculam a deputados. Uma votação pode referenciar uma proposição da carga. |
| Ouro | `cargas_publicadas` e `indicadores_diarios` | Uma linha por dia, incluindo dias sem movimento. O link de leitura publica contagens e a soma dos valores documentados. |

A extensão pgvector está habilitada para a etapa de IA. O Ouro desta etapa é um conjunto de indicadores da carga.

## Regras aplicadas em Pandas

1. **Ler.** O script verifica o manifesto e as assinaturas SHA-256 das páginas. Para cada página, `pd.json_normalize()` cria um DataFrame a partir de `dados`.
2. **Validar campos.** Os IDs e os campos exigidos por cada tabela precisam estar preenchidos. Datas são lidas como dia do calendário e conferidas no intervalo inclusivo. A competência de despesas informa o mês da consulta; o recorte usa `dataDocumento`.
3. **Validar despesas.** `valorDocumento` é o valor de face do comprovante. A Prata aceita somente valores positivos, com precisão de centavos. Valores líquidos assinados são preservados no JSON bruto. A coluna `valor_documentos` do Ouro soma os documentos aceitos.
4. **Deduplicar.** `drop_duplicates()` mantém a primeira linha válida de cada chave na ordem do manifesto. Para despesas, a chave é deputado, documento, lote e parcela.
5. **Relacionar.** URI de partido fornece o ID para a dimensão. O ID do deputado da despesa vem da rota original. Em votações, `proposicao_id_origem` guarda a referência quando existe e a FK `proposicao_id` é preenchida se a proposição estiver no conjunto aceito.
6. **Reconciliar.** Para cada fonte, bruto = fora do período + inválidos + duplicados + aceitos. Cada registro descartado tem um motivo e uma referência para a linha do Bronze.

[Descrição dos campos de despesas da Câmara](https://dadosabertos.camara.leg.br/howtouse/2023-12-26-dados-ceap.html)

## Como reproduzir

Na pasta `codigo`, instale as dependências desta etapa e execute a validação local.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe transformar_carregar.py --lote .\dados\2026-10-20_a_2026-11-18
.\.venv\Scripts\python.exe -m unittest -v
```

Para repetir a gravação, use a conexão PostgreSQL autorizada em um `.env` local baseado em `.env.example`. Use a opção `--carregar`, mantenha `.env` fora do Git e use o certificado de banco fornecido pelo Supabase. Os schemas e a view já foram migrados no projeto indicado acima.

```powershell
.\.venv\Scripts\python.exe transformar_carregar.py --lote .\dados\2026-10-20_a_2026-11-18 --carregar
```

O primeiro SQL define Bronze, Prata, Ouro e os acessos. O segundo nomeia a medida documental de despesas. O terceiro contém consultas que você pode abrir no SQL Editor durante a apresentação.

[Conexão PostgreSQL no Supabase](https://supabase.com/docs/guides/database/psql) · [Consulta de verificação](sql/verificar_etapa3.sql)

