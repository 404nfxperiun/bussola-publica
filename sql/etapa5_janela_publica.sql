-- Mantém o relatório de 30 dias enquanto novas cargas publicam um dia por vez.
create or replace view public.bussola_leitura with (security_invoker = true) as
with por_dia as (
    select distinct on (i.dia)
           i.dia, i.proposicoes, i.votacoes, i.despesas, i.valor_documentos,
           c.deputados, c.partidos, c.publicado_em
    from ouro.indicadores_diarios i
    join ouro.cargas_publicadas c using (lote_id)
    order by i.dia, c.fim desc, c.publicado_em desc, c.lote_id desc
), calendario as (
    select dia, deputados, partidos, publicado_em,
           lag(dia, 29) over (order by dia) as primeiro_dia
    from por_dia
), atual as (
    select * from calendario
    where primeiro_dia = dia - 29
    order by dia desc
    limit 1
)
select a.primeiro_dia as inicio, a.dia as fim, a.deputados, a.partidos, a.publicado_em,
       d.dia, d.proposicoes, d.votacoes, d.despesas, d.valor_documentos
from atual a
join por_dia d on d.dia between a.primeiro_dia and a.dia;

comment on view public.bussola_leitura is
    'Indicadores da última janela completa de 30 dias consecutivos publicada.';
