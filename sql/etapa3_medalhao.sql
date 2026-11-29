-- Etapa 3. Bronze preserva a origem, Prata guarda o modelo relacional e Ouro publica indicadores.
create schema if not exists bronze;
create schema if not exists prata;
create schema if not exists ouro;
create extension if not exists vector with schema extensions;

create table bronze.lotes (
    id text primary key check (length(id) = 64),
    inicio date not null,
    fim date not null check (fim >= inicio),
    paginas integer not null check (paginas > 0),
    carregado_em timestamptz not null default now()
);

create table bronze.paginas_api (
    lote_id text not null references bronze.lotes(id),
    particao text not null,
    pagina integer not null check (pagina > 0),
    endpoint text not null,
    parametros jsonb not null,
    arquivo text not null,
    sha256 text not null check (length(sha256) = 64),
    registros integer not null check (registros >= 0),
    payload jsonb not null check (jsonb_typeof(payload) = 'object'),
    primary key (lote_id, particao, pagina)
);

create table bronze.rejeicoes (
    lote_id text not null,
    particao text not null,
    pagina integer not null,
    linha integer not null check (linha > 0),
    motivo text not null,
    primary key (lote_id, particao, pagina, linha),
    foreign key (lote_id, particao, pagina) references bronze.paginas_api(lote_id, particao, pagina)
);

create table bronze.qualidade (
    lote_id text not null references bronze.lotes(id),
    fonte text not null check (fonte in ('deputados', 'partidos', 'proposicoes', 'votacoes', 'despesas')),
    brutos integer not null check (brutos >= 0),
    fora_periodo integer not null check (fora_periodo >= 0),
    invalidos integer not null check (invalidos >= 0),
    duplicados integer not null check (duplicados >= 0),
    aceitos integer not null check (aceitos >= 0),
    primary key (lote_id, fonte),
    check (brutos = fora_periodo + invalidos + duplicados + aceitos)
);

-- Dimensões primeiro para que as chaves estrangeiras possam ser conferidas.
create table prata.partidos (
    id bigint primary key check (id > 0),
    sigla text not null check (btrim(sigla) <> ''),
    nome text not null check (btrim(nome) <> ''),
    lote_id text not null references bronze.lotes(id)
);
create table prata.deputados (
    id bigint primary key check (id > 0),
    nome text not null check (btrim(nome) <> ''),
    uf text not null check (uf ~ '^[A-Z]{2}$'),
    legislatura integer,
    partido_id bigint references prata.partidos(id),
    sigla_partido text,
    lote_id text not null references bronze.lotes(id)
);
create table prata.proposicoes (
    id bigint primary key check (id > 0),
    tipo text not null check (btrim(tipo) <> ''),
    numero integer,
    ano integer,
    data_apresentacao date not null,
    ementa text,
    uri text,
    lote_id text not null references bronze.lotes(id)
);
create table prata.votacoes (
    id text primary key check (btrim(id) <> ''),
    data date not null,
    orgao text,
    descricao text,
    aprovacao smallint,
    proposicao_id_origem bigint,
    proposicao_id bigint references prata.proposicoes(id),
    lote_id text not null references bronze.lotes(id)
);
create table prata.despesas (
    deputado_id bigint not null references prata.deputados(id),
    documento bigint not null check (documento > 0),
    cod_lote bigint not null check (cod_lote >= 0),
    parcela integer not null check (parcela >= 0),
    data_documento date not null,
    ano_competencia integer not null check (ano_competencia >= 2000),
    mes_competencia integer not null check (mes_competencia between 1 and 12),
    tipo text not null check (btrim(tipo) <> ''),
    valor_liquido numeric(16,2) not null check (valor_liquido > 0),
    lote_id text not null references bronze.lotes(id),
    primary key (deputado_id, documento, cod_lote, parcela)
);

create index partidos_lote_idx on prata.partidos(lote_id);
create index deputados_lote_idx on prata.deputados(lote_id);
create index deputados_partido_idx on prata.deputados(partido_id);
create index proposicoes_lote_data_idx on prata.proposicoes(lote_id, data_apresentacao);
create index votacoes_lote_data_idx on prata.votacoes(lote_id, data);
create index votacoes_proposicao_idx on prata.votacoes(proposicao_id);
create index despesas_lote_data_idx on prata.despesas(lote_id, data_documento);

-- Ouro guarda indicadores por data. A série inclui dias sem movimento.
create table ouro.cargas_publicadas (
    lote_id text primary key references bronze.lotes(id),
    inicio date not null,
    fim date not null check (fim >= inicio),
    deputados integer not null,
    partidos integer not null,
    publicado_em timestamptz not null default now()
);
create table ouro.indicadores_diarios (
    lote_id text not null references ouro.cargas_publicadas(lote_id),
    dia date not null,
    proposicoes integer not null check (proposicoes >= 0),
    votacoes integer not null check (votacoes >= 0),
    despesas integer not null check (despesas >= 0),
    valor_despesas numeric(18,2) not null check (valor_despesas >= 0),
    primary key (lote_id, dia)
);

-- O papel da carga recebe somente o acesso necessário aos objetos do projeto.
create role bussola_etl nologin;
revoke all on schema bronze, prata, ouro from public, anon, authenticated;
grant usage on schema bronze, prata, ouro to bussola_etl;
grant select, insert, update on all tables in schema bronze, prata, ouro to bussola_etl;
do $rls$
declare item record;
begin
    for item in select schemaname, tablename from pg_tables
                where schemaname in ('bronze', 'prata', 'ouro')
    loop
        execute format('alter table %I.%I enable row level security', item.schemaname, item.tablename);
        execute format('create policy etl_carga on %I.%I to bussola_etl using (true) with check (true)',
                       item.schemaname, item.tablename);
    end loop;
end
$rls$;

-- Só os totais do Ouro são legíveis pelo público. Bronze e Prata ficam privados.
grant usage on schema ouro to anon, authenticated;
grant select on ouro.cargas_publicadas, ouro.indicadores_diarios to anon, authenticated;
create policy leitura_publica on ouro.cargas_publicadas for select to anon, authenticated using (true);
create policy leitura_publica on ouro.indicadores_diarios for select to anon, authenticated using (true);

create view public.bussola_leitura with (security_invoker = true) as
with atual as (
    select * from ouro.cargas_publicadas
    order by fim desc, publicado_em desc, lote_id desc
    limit 1
)
select c.inicio, c.fim, c.deputados, c.partidos, c.publicado_em,
       i.dia, i.proposicoes, i.votacoes, i.despesas, i.valor_despesas
from atual c
join ouro.indicadores_diarios i using (lote_id);

revoke all on public.bussola_leitura from public, anon, authenticated;
grant select on public.bussola_leitura to anon, authenticated;
comment on view public.bussola_leitura is
    'Bússola Pública. Indicadores agregados e somente leitura da camada Ouro.';

