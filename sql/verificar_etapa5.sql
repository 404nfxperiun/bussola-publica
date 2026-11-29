-- Simula uma carga incremental e um salto de data. O rollback preserva o banco.
begin;
do $$
declare
    fim_atual date;
    inicio_atual date;
    lote_seguinte text := repeat('1',64);
    lote_distante text := repeat('2',64);
begin
    select min(dia), max(dia) into inicio_atual, fim_atual from public.bussola_leitura;
    if fim_atual - inicio_atual is distinct from 29 then
        raise exception 'A janela inicial deve ter 30 dias consecutivos';
    end if;

    insert into bronze.lotes (id, inicio, fim, paginas)
    values (lote_seguinte,fim_atual+1,fim_atual+1,1),
           (lote_distante,fim_atual+40,fim_atual+40,1);
    insert into ouro.cargas_publicadas (lote_id, inicio, fim, deputados, partidos)
    values (lote_seguinte,fim_atual+1,fim_atual+1,1,1),
           (lote_distante,fim_atual+40,fim_atual+40,1,1);
    insert into ouro.indicadores_diarios (lote_id,dia,proposicoes,votacoes,despesas,valor_documentos)
    values (lote_seguinte,fim_atual+1,1,1,1,1),
           (lote_distante,fim_atual+40,2,2,2,2);

    if (select count(*) from public.bussola_leitura) <> 30
       or (select min(dia) from public.bussola_leitura) is distinct from inicio_atual+1
       or (select max(dia) from public.bussola_leitura) is distinct from fim_atual+1 then
        raise exception 'A janela deve avançar um dia e ignorar o salto';
    end if;
end;
$$;
rollback;
select count(*) as dias, min(dia) as inicio, max(dia) as fim from public.bussola_leitura;
