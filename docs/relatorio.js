const source="dados-publicados.json";
const format=new Intl.NumberFormat("pt-BR");
const captions={proposicoes:"Proposições",votacoes:"Votações",despesas:"Registros de despesas"};
const fields=Object.keys(captions);
const buttons=[...document.querySelectorAll("[data-field]")];
const date=value=>value.split("-").reverse().join("/");
function draw(rows,field){
  const max=Math.max(1,...rows.map(row=>row[field]));
  const bars=rows.map(row=>{
    const bar=document.createElement("span");
    bar.className="bar";
    bar.style.height=(100*row[field]/max)+"%";
    bar.title=date(row.dia)+" · "+format.format(row[field]);
    return bar;
  });
  document.querySelector("#barras").replaceChildren(...bars);
  document.querySelector("#titulo-grafico").textContent=captions[field]+" por data";
  document.querySelector("#maior-dia").textContent="Máximo diário: "+format.format(Math.max(...rows.map(row=>row[field])));
  buttons.forEach(button=>button.setAttribute("aria-pressed",String(button.dataset.field===field)));
}
async function init(){
  const response=await fetch(source);
  if(!response.ok)throw Error("Falha ao ler os dados da entrega.");
  const data=await response.json();
  const rows=data.indicadores;
  document.querySelector("#janela").textContent=date(data.inicio)+" a "+date(data.fim);
  document.querySelector("#primeiro-dia").textContent=date(data.inicio).slice(0,5);
  document.querySelector("#ultimo-dia").textContent=date(data.fim).slice(0,5);
  for(const field of fields){
    const total=rows.reduce((s,row)=>s+row[field],0);
    document.querySelector("#total-"+field).textContent=format.format(total);
  }
  const lines=rows.map(row=>{
    const tr=document.createElement("tr");
    for(const value of [date(row.dia),...fields.map(key=>format.format(row[key]))]){
      const cell=document.createElement("td");
      cell.textContent=value;
      tr.appendChild(cell);
    }
    return tr;
  });
  document.querySelector("#linhas").replaceChildren(...lines);
  draw(rows,"proposicoes");
  buttons.forEach(button=>button.addEventListener("click",()=>draw(rows,button.dataset.field)));
}
init().catch(()=>{document.querySelector("#status").textContent="O recorte não carregou. Use o link da consulta pública abaixo.";});
