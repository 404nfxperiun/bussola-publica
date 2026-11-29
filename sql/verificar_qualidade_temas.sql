-- Confere a triagem da amostra revisada. Execute depois da migração de qualidade.
do $$
declare
    amostra bigint[] := array[2649060,2650236,2650801,2651357,2652766,
                              2652841,2653050,2654817,2654943,2655447];
    esperados bigint[] := array[2650236,2650801,2651357,2652766,2652841,2654817,2654943];
    sinalizados bigint[];
begin
    if (select count(*) from ouro.qualidade_temas where id = any(amostra)) <> 10 then
        raise exception 'A revisão precisa incluir as dez classificações do piloto';
    end if;

    select array_agg(id order by id) into sinalizados
    from ouro.qualidade_temas where id = any(amostra) and situacao_qualidade = 'revisar';
    if sinalizados is distinct from esperados then
        raise exception 'A triagem diverge da revisão das ementas do piloto';
    end if;

    if exists (
        select 1 from ouro.qualidade_temas where id = any(amostra)
        and tema_codigo = 'tecnologia' and situacao_qualidade = 'sem_sinal'
    ) then
        raise exception 'Um candidato de Tecnologia sem evidência passou na triagem do piloto';
    end if;

    if has_table_privilege('anon', 'ouro.qualidade_temas', 'select') then
        raise exception 'A visão de qualidade deve ficar interna';
    end if;
end;
$$;
