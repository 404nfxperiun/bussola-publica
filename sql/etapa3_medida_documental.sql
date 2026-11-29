-- O fato mede o valor do documento, que a Câmara distingue do valor líquido.
alter table prata.despesas rename column valor_liquido to valor_documento;
alter table ouro.indicadores_diarios rename column valor_despesas to valor_documentos;
alter view public.bussola_leitura rename column valor_despesas to valor_documentos;
comment on column prata.despesas.valor_documento is
    'Valor positivo de face do documento comprobatório. O valor líquido original é preservado no Bronze.';
comment on column ouro.indicadores_diarios.valor_documentos is
    'Soma dos valores de face dos documentos de despesa aceitos na Prata.';

