-- 1. Cobertura e distribuição temática no recorte da Etapa 3.
select situacao, tema_catalogo, tema, sum(quantidade) as proposicoes
from ouro.proposicoes_por_tema
where dia between date '2026-10-20' and date '2026-11-18'
group by situacao, tema_catalogo, tema
order by situacao, proposicoes desc, tema, tema_catalogo;

-- 2. Rótulos sinalizados para revisão, inclusive os de Tecnologia.
select id, tipo, ementa, tema, motivo_revisao,
       round(similaridade_tema::numeric, 4) as similaridade
from ouro.qualidade_temas
where situacao_qualidade = 'revisar'
  and data_apresentacao between date '2026-10-20' and date '2026-11-18'
order by data_apresentacao desc, id
limit 30;

-- 3. Candidatas de Tecnologia para revisão editorial antes de um alerta.
select id, tipo, numero, ano, data_apresentacao, ementa, uri,
       round(similaridade_tema::numeric, 4) as similaridade
from ouro.qualidade_temas
where tema_codigo = 'tecnologia'
  and situacao_qualidade = 'sem_sinal'
  and data_apresentacao between date '2026-10-20' and date '2026-11-18'
order by data_apresentacao desc, id
limit 30;
