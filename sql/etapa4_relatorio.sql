-- Resumo interno. O SQL Editor permite consultar contagens por data e tema.
create view ouro.proposicoes_por_tema with (security_invoker = true) as
select p.data_apresentacao as dia, p.tema_catalogo, p.tema_codigo, t.nome as tema,
       case
           when p.tema_codigo is not null then 'classificada'
           when p.ementa ~ '[^[:space:]]' then 'pendente'
           else 'sem_ementa'
       end as situacao,
       count(*) as quantidade
from prata.proposicoes p
left join prata.temas_embedding t
    on t.catalogo = p.tema_catalogo and t.codigo = p.tema_codigo
group by p.data_apresentacao, p.tema_catalogo, p.tema_codigo, t.nome, situacao;

revoke all on ouro.proposicoes_por_tema from public, anon, authenticated;
comment on view ouro.proposicoes_por_tema is
    'Contagens por dia, tema e situação da classificação de proposições.';
