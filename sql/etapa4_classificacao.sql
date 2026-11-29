-- A extensão vector já foi instalada no schema extensions na Etapa 3.
create table prata.temas_embedding (
    catalogo text not null check (length(catalogo) = 64),
    codigo text not null,
    nome text not null,
    descricao text not null,
    modelo text not null check (modelo = 'text-embedding-3-small'),
    embedding extensions.vector(1536) not null
        check (extensions.vector_norm(embedding) > 0),
    primary key (catalogo, codigo)
);

alter table prata.proposicoes
    add column tema_catalogo text,
    add column tema_codigo text,
    add column similaridade_tema double precision,
    add column ementa_embedding extensions.vector(1536),
    add column classificado_em timestamptz,
    add constraint proposicoes_tema_fk foreign key (tema_catalogo, tema_codigo)
        references prata.temas_embedding(catalogo, codigo),
    add constraint proposicoes_tema_completo check (
        num_nonnulls(tema_catalogo, tema_codigo, similaridade_tema, ementa_embedding, classificado_em) in (0, 5)
        and (similaridade_tema is null or similaridade_tema between -1 and 1)
        and (ementa_embedding is null or (nullif(btrim(ementa), '') is not null
            and extensions.vector_norm(ementa_embedding) > 0))
    );

create index proposicoes_tema_idx on prata.proposicoes (tema_catalogo, tema_codigo)
where tema_catalogo is not null;

-- Uma mudança real no texto exige recalcular o vetor e o tema.
create function prata.invalidar_tema_ao_editar_ementa()
returns trigger
language plpgsql
set search_path = ''
as $$
begin
    new.tema_catalogo := null;
    new.tema_codigo := null;
    new.similaridade_tema := null;
    new.ementa_embedding := null;
    new.classificado_em := null;
    return new;
end;
$$;

create trigger proposicoes_ementa_alterada
before update of ementa on prata.proposicoes
for each row when (old.ementa is distinct from new.ementa)
execute function prata.invalidar_tema_ao_editar_ementa();

-- Para dez temas, a comparação exata com todos os vetores é suficiente.
-- A menor distância de cosseno equivale à maior similaridade (1 - distância).
create function prata.escolher_tema(versao text, vetor extensions.vector)
returns table (codigo text, similaridade double precision)
language sql stable
set search_path = ''
as $$
    select t.codigo, 1 - (t.embedding operator(extensions.<=>) vetor)
    from prata.temas_embedding t
    where t.catalogo = versao
    order by t.embedding operator(extensions.<=>) vetor, t.codigo
    limit 1;
$$;

-- O piloto fica registrado no banco. As duas contagens medem custos distintos.
create table prata.pilotos_tema (
    catalogo text primary key check (length(catalogo) = 64),
    proposicoes bigint[] not null check (cardinality(proposicoes) = 10),
    tokens_temas integer not null check (tokens_temas >= 0),
    tokens_ementas integer not null check (tokens_ementas > 0),
    executado_em timestamptz not null default now()
);

create role bussola_ia nologin;
grant usage on schema prata, extensions to bussola_ia;
grant select on prata.proposicoes to bussola_ia;
grant update (tema_catalogo, tema_codigo, similaridade_tema, ementa_embedding, classificado_em)
    on prata.proposicoes to bussola_ia;
grant select, insert on prata.temas_embedding, prata.pilotos_tema to bussola_ia;
revoke execute on function prata.escolher_tema(text, extensions.vector) from public, anon, authenticated;
grant execute on function prata.escolher_tema(text, extensions.vector) to bussola_ia;

alter table prata.temas_embedding enable row level security;
alter table prata.pilotos_tema enable row level security;
create policy ia_le_proposicoes on prata.proposicoes for select to bussola_ia using (true);
create policy ia_classifica_proposicoes on prata.proposicoes for update to bussola_ia using (true) with check (true);
create policy ia_le_temas on prata.temas_embedding for select to bussola_ia using (true);
create policy ia_insere_temas on prata.temas_embedding for insert to bussola_ia with check (true);
create policy ia_le_pilotos on prata.pilotos_tema for select to bussola_ia using (true);
create policy ia_insere_pilotos on prata.pilotos_tema for insert to bussola_ia with check (true);
