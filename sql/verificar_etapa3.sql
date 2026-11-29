-- Execute no SQL Editor do projeto. As consultas conferem a última carga publicada.
select inicio, fim, fim - inicio + 1 as dias, paginas
from bronze.lotes
order by fim desc, carregado_em desc
limit 1;

select q.fonte, q.brutos, q.fora_periodo, q.invalidos, q.duplicados, q.aceitos
from bronze.qualidade q
where q.lote_id = (
    select lote_id from ouro.cargas_publicadas order by fim desc, publicado_em desc, lote_id desc limit 1
)
order by q.fonte;

select count(*) as dias, min(dia) as primeiro_dia, max(dia) as ultimo_dia,
       sum(proposicoes) as proposicoes, sum(votacoes) as votacoes,
       sum(despesas) as despesas, sum(valor_documentos) as valor_documentos
from public.bussola_leitura;

select has_schema_privilege('anon', 'bronze', 'usage') as acesso_bronze,
       has_schema_privilege('anon', 'prata', 'usage') as acesso_prata,
       has_table_privilege('anon', 'public.bussola_leitura', 'select') as le_ouro,
       has_table_privilege('anon', 'public.bussola_leitura', 'insert,update,delete') as altera_ouro;

