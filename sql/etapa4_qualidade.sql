-- Triagem de ementas procedimentais para consumo dos rótulos em relatórios.
-- O tema de maior similaridade continua armazenado na Prata.
create view ouro.qualidade_temas with (security_invoker = true) as
with avaliadas as (
    select id, tipo, numero, ano, data_apresentacao, ementa, uri,
           tema_catalogo, tema_codigo, similaridade_tema,
           case
               when tipo = 'ATA' then 'ata_exige_contexto'
               when tipo = 'RPD' then 'requerimento_de_procedimento'
               when tipo in ('PRL', 'PAR')
                    and char_length(ementa) <= 150
                    and btrim(ementa) ~* '^parecer (da|do) (relator(a)?|comiss[aã]o).*(pela (aprovaç[aã]o|rejeiç[aã]o)|a[oa] (pl|pdl|pec) [0-9]+/[0-9]{4})[.]?$'
                   then 'parecer_com_encaminhamento_ou_referencia'
               when tipo = 'SBT-A'
                    and btrim(ementa) ~* '^substitutivo adotado pela comiss[aã]o a[oa] (pl|pdl|pec) [0-9]+/[0-9]{4}[.]?$'
                   then 'substitutivo_com_referencia'
           end as motivo_revisao
    from prata.proposicoes
    where tema_codigo is not null
)
select a.*, t.nome as tema,
       case when a.motivo_revisao is not null then 'revisar' else 'sem_sinal' end as situacao_qualidade
from avaliadas a
join prata.temas_embedding t on (t.catalogo, t.codigo) = (a.tema_catalogo, a.tema_codigo);

revoke all on ouro.qualidade_temas from public, anon, authenticated;
comment on view ouro.qualidade_temas is
    'Triagem interna de rótulos para revisão. Sem sinal indica ausência das regras conhecidas.';
