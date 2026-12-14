-- O usuário da carga já lê e atualiza prata.proposicoes via bussola_etl.
-- O job pode consultar o piloto e os temas existentes, sem alterar o catálogo.
grant usage on schema extensions to bussola_n8n_diario;
grant select on prata.temas_embedding, prata.pilotos_tema to bussola_n8n_diario;
grant execute on function prata.escolher_tema(text, extensions.vector) to bussola_n8n_diario;
grant select on ouro.qualidade_temas to bussola_n8n_diario;

do $$
begin
    if not exists (select 1 from pg_policies where schemaname='prata'
                   and tablename='temas_embedding' and policyname='diario_le_temas') then
        create policy diario_le_temas on prata.temas_embedding
            for select to bussola_n8n_diario using (true);
    end if;
    if not exists (select 1 from pg_policies where schemaname='prata'
                   and tablename='pilotos_tema' and policyname='diario_le_piloto') then
        create policy diario_le_piloto on prata.pilotos_tema
            for select to bussola_n8n_diario using (true);
    end if;
end $$;
