-- Rode o bloco inteiro no SQL Editor. As alterações de teste são revertidas.
begin;
do $$
declare
    versao text := repeat('f', 64);
    vetor extensions.vector := ('[1,' || repeat('0,', 1534) || '0]')::extensions.vector;
    oposto extensions.vector := ('[-1,' || repeat('0,', 1534) || '0]')::extensions.vector;
    alvo bigint;
    escolhido text;
    nota double precision;
begin
    insert into prata.temas_embedding (catalogo, codigo, nome, descricao, modelo, embedding)
    values (versao, 'a-favor', 'A favor', 'Teste', 'text-embedding-3-small', vetor),
           (versao, 'oposto', 'Oposto', 'Teste', 'text-embedding-3-small', oposto);

    select codigo, similaridade into escolhido, nota from prata.escolher_tema(versao, vetor);
    if escolhido is distinct from 'a-favor' or nota is distinct from 1.0 then
        raise exception 'A busca vetorial não selecionou o vetor idêntico';
    end if;

    select id into strict alvo from prata.proposicoes
    where nullif(btrim(ementa), '') is not null order by id limit 1;
    update prata.proposicoes
    set tema_catalogo = versao, tema_codigo = escolhido, similaridade_tema = nota,
        ementa_embedding = vetor, classificado_em = now()
    where id = alvo;

    update prata.proposicoes set ementa = ementa || ' ' where id = alvo;
    if exists (
        select 1 from prata.proposicoes where id = alvo
        and num_nonnulls(tema_catalogo, tema_codigo, similaridade_tema, ementa_embedding, classificado_em) <> 0
    ) then
        raise exception 'A edição da ementa não invalidou o tema';
    end if;
end;
$$;
rollback;

select
    (select count(*) from prata.proposicoes) as proposicoes_preservadas,
    (select count(*) from prata.temas_embedding where catalogo = repeat('f', 64)) as temas_de_teste_persistidos,
    has_schema_privilege('anon', 'prata', 'usage') as prata_publica,
    has_column_privilege('bussola_ia', 'prata.proposicoes', 'tema_codigo', 'UPDATE') as papel_pode_classificar,
    has_column_privilege('bussola_ia', 'prata.proposicoes', 'ementa', 'UPDATE') as papel_pode_editar_ementa;
