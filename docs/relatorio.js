"use strict";

const select = selector => document.querySelector(selector);
const cards = [...document.querySelectorAll("[data-field]")];
const presets = [...document.querySelectorAll("[data-days]")];
const fields = ["proposicoes", "votacoes", "despesas"];
const names = ["Proposições", "Votações", "Registros de despesas"];
const number = new Intl.NumberFormat("pt-BR", { maximumFractionDigits: 1 });
const format = value => number.format(value);
const date = iso => iso.split("-").reverse().join("/");
const shortDate = iso => date(iso).slice(0, 5);
const weekday = new Intl.DateTimeFormat("pt-BR", { weekday: "short", timeZone: "UTC" });
const sum = (list, key) => list.reduce((total, row) => total + row[key], 0);
const plot = select("#plot");
const picker = select("#picker");
let allRows = [];
let rows = [];
let field = "proposicoes";
let view = "bars";
let activeDay = 0;

function loadWindow(data) {
  const list = data.indicadores;
  if (!Array.isArray(list) || list.length !== 30) throw Error("Janela incompleta");
  const start = Date.parse(data.inicio);
  list.forEach((row, index) => {
    const expected = new Date(start + index * 86400000).toISOString().slice(0, 10);
    if (row.dia !== expected || fields.some(key => !Number.isSafeInteger(row[key]) || row[key] < 0)) {
      throw Error("Indicadores inválidos ou datas fora de ordem");
    }
  });
  if (list.at(-1).dia !== data.fim) throw Error("Data final divergente");
  return list;
}

// As minigráficas usam escalas independentes para mostrar o perfil de cada indicador.
function sparkline(key) {
  const max = Math.max(...rows.map(row => row[key]), 1);
  const points = rows.map((row, i) => {
    const x = rows.length === 1 ? 60 : 2 + 116 * i / (rows.length - 1);
    return [x, 43 - 38 * row[key] / max];
  });
  const path = points.map(pair => pair.join(",")).join(" ");
  const [x, y] = points.at(-1);
  return `<svg viewBox="0 0 120 48" preserveAspectRatio="none">
    <defs><linearGradient id="fill-${key}" x2="0" y2="1">
      <stop stop-color="currentColor" stop-opacity=".24"/>
      <stop offset="1" stop-color="currentColor" stop-opacity=".01"/>
    </linearGradient></defs>
    <polygon points="${path} ${x},47 2,47" fill="url(#fill-${key})" stroke="none"/>
    <polyline points="${path}" vector-effect="non-scaling-stroke"/>
    <circle cx="${x}" cy="${y}" r="1.8" fill="currentColor"/>
  </svg>`;
}

function renderCards() {
  for (const card of cards) {
    const key = card.dataset.field;
    const total = sum(rows, key);
    card.setAttribute("aria-pressed", String(key === field));
    card.querySelector("strong").textContent = format(total);
    card.querySelector(".average").textContent = format(total / rows.length) + " por dia";
    card.querySelector(".spark").innerHTML = sparkline(key);
  }
}

// O diagnóstico descreve apenas o recorte selecionado, incluindo dias sem registros.
function renderInsights() {
  const values = rows.map(row => row[field]);
  const total = sum(rows, field);
  const peak = Math.max(...values);
  const peakDays = rows.filter(row => row[field] === peak);
  const active = values.filter(value => value > 0).length;
  const days = rows.length;
  const results = [];
  if (!total) {
    results.push(["Sem registros", "O indicador ficou em <strong>zero</strong> durante todo o período selecionado."]);
    results.push(["Cobertura", `O recorte inclui ${days === 1 ? "uma data" : format(days) + " datas"} na base publicada.`]);
  } else {
    const peakDate = shortDate(peakDays[0].dia);
    const peakText = peakDays.length === 1
      ? `O dia <strong>${peakDate}</strong> teve <strong>${format(peak)}</strong> ${peak === 1 ? "registro" : "registros"}, ${format(100 * peak / total)}% do total.`
      : `O máximo de <strong>${format(peak)}</strong> ocorreu em <strong>${peakDays.length} dias</strong>, a partir de ${peakDate}.`;
    results.push(["Pico diário", peakText]);
    if (days > 1) {
      const fraction = format(100 * active / days);
      results.push(["Frequência", `Houve atividade em <strong>${active} de ${days} dias</strong> (${fraction}% do período).`]);
    }
    // Compara dois blocos de igual duração. Para um intervalo ímpar, exclui o dia mais antigo.
    const block = Math.min(7, Math.floor(days / 2));
    if (block) {
      const recent = sum(rows.slice(-block), field);
      const earlier = sum(rows.slice(-2 * block, -block), field);
      const end = shortDate(rows.at(-1).dia);
      const range = block === 1 ? end : shortDate(rows.at(-block).dia) + " a " + end;
      const delta = earlier ? 100 * (recent - earlier) / earlier : null;
      let comparison = "mesmo volume";
      if (delta) comparison = format(Math.abs(delta)) + "% " + (delta > 0 ? "a mais" : "a menos");
      const prior = block === 1 ? "no dia anterior" : "nos " + block + " dias anteriores";
      if (!earlier && recent) comparison = "alta de " + format(recent) + " em números absolutos";
      results.push(["Variação recente", `<strong>${range}</strong> somou ${format(recent)}, ante ${format(earlier)} ${prior} (${comparison}).`]);
    } else {
      results.push(["Recorte diário", "Selecione dois ou mais dias para comparar a evolução do indicador."]);
    }
  }
  select("#findings").innerHTML = results.map(([heading, text]) =>
    `<article><h3>${heading}</h3><p>${text}</p></article>`
  ).join("");
}

function renderTable() {
  const cells = row => fields.map(key => "<td>" + format(row[key]) + "</td>").join("");
  select("#rows").innerHTML = rows.map(row =>
    `<tr><th scope="row">${date(row.dia)}</th>${cells(row)}</tr>`
  ).join("");
  const totals = Object.fromEntries(fields.map(key => [key, sum(rows, key)]));
  select("#totals").innerHTML = `<tr><th scope="row">Total</th>${cells(totals)}</tr>`;
  select("#table thead th:nth-child(2)").textContent = inExplore() && hasFilters() ? "Proposições filtradas" : "Proposições";
  select("#row-count").textContent = rows.length === 1 ? "1 data" : rows.length + " datas";
}

function highlight(index) {
  activeDay = index;
  const row = rows[index];
  select("#daily").hidden = !inExplore() || !row.proposicoes;
  select("#daily").textContent = "Ver ementas de " + shortDate(row.dia) + " →";
  plot.querySelectorAll(".datum").forEach((node, i) => {
    node.classList.toggle("selected", i === index);
    node.setAttribute("aria-pressed", String(i === index));
    node.setAttribute("tabindex", i === index ? "0" : "-1");
  });
  select("#day").innerHTML = `<strong>${weekday.format(new Date(row.dia))} ${date(row.dia)}</strong>` +
    fields.map((key, i) => `<span class="${key === field ? "current" : ""}">${names[i]} · ${format(row[key])}</span>`).join("");
  select("#rows").querySelectorAll("tr").forEach((tr, i) => tr.classList.toggle("active", i === index));
}

function renderPlot() {
  hideTip();
  if (!rows.length) return;
  const count = rows.length;
  const values = rows.map(row => row[field]);
  const mean = sum(rows, field) / count;
  const peak = Math.max(...values);
  const top = 23;
  const bottom = plot.clientHeight - 34;
  const step = Math.max(1, Math.ceil(peak / 4 / (peak > 100 ? 25 : 1)) * (peak > 100 ? 25 : 1));
  const axisMax = step * 4;
  const y = value => bottom - value * (bottom - top) / axisMax;
  plot.style.minWidth = 42 + count * 25 + "px";
  const width = plot.clientWidth;
  const cell = (width - 40) / count;
  const x = i => 34 + cell * (i + 0.5);
  const barWidth = Math.min(46, cell * .62);
  const points = values.map((value, i) => x(i) + "," + y(value)).join(" ");
  const stride = Math.max(1, Math.ceil(44 / cell));
  const dateLabel = i => {
    if (i === count - 1 || (i % stride === 0 && count - 1 - i >= stride)) return shortDate(rows[i].dia);
    return "";
  };
  const grid = Array.from({length:5}, (_,i) => {
    const position = y(step * i);
    return `<path class="axis" d="M32 ${position} H${width}"/>
      <text class="tick" x="25" y="${position+4}" text-anchor="end">${format(step*i)}</text>`;
  }).join("");
  const line = view === "line" ? `<polyline points="${points}" fill="none" stroke="#126754" stroke-width="2.3"/>` : "";
  const marks = values.map((value,i) => {
    const px = x(i);
    const py = y(value);
    const marker = view === "bars"
      ? `<rect class="mark" x="${px - barWidth/2}" y="${py}" width="${barWidth}" height="${bottom-py}" rx="3"/>`
      : `<circle class="mark" cx="${px}" cy="${py}" r="3.6"/>`;
    return `<g class="datum" data-index="${i}" role="button" aria-label="${date(rows[i].dia)}, ${names[fields.indexOf(field)]}, ${value}">
      <rect class="highlight" x="${px-cell/2+1}" y="3" width="${cell-2}" height="${bottom+22}" rx="4" fill-opacity=".55"/>
      ${marker}
      <text x="${px}" y="${py-9}" class="number">${format(value)}</text>
      <text x="${Math.min(width-18,px)}" y="${bottom+19}" class="tick">${dateLabel(i)}</text>
    </g>`;
  }).join("");
  plot.innerHTML = `<svg viewBox="0 0 ${width} ${plot.clientHeight}" text-anchor="middle" role="group" aria-label="Valores diários">
    ${grid}${line}
    <path d="M32 ${y(mean)} H${width}" stroke="#bc8537" stroke-width="1.4" stroke-dasharray="5 5"/>
    ${marks}
  </svg>`;
  highlight(activeDay);
}

function render() {
  applyFilters();
  const first = rows[0].dia;
  const last = rows.at(-1).dia;
  select("#period").textContent = date(first) + " – " + date(last);
  for (const button of presets) {
    const matches = rows.length === Number(button.dataset.days) && last === allRows.at(-1).dia;
    button.setAttribute("aria-pressed", String(matches));
  }
  const caption = names[fields.indexOf(field)];
  select("#chart-title").textContent = caption + " por dia";
  select(".series").textContent = caption;
  select("#mean").textContent = "Média diária · " + format(sum(rows, field) / rows.length);
  activeDay = rows.reduce((best, row, i) => row[field] > rows[best][field] ? i : best, 0);
  renderCards();
  renderTable();
  renderInsights();
  renderPlot();
  centerDay();
}

function centerDay() {
  const scroller = select("#scroller");
  const current = plot.querySelector(".selected");
  select("#hint").hidden = scroller.scrollWidth <= scroller.clientWidth;
  scroller.scrollLeft = current.getBoundingClientRect().left - plot.getBoundingClientRect().left - scroller.clientWidth / 2;
}

function exportCsv() {
  const headers = [...names];
  if(inExplore() && hasFilters()) headers[0] += " (filtradas)";
  const lines = [["Data", ...headers], ...rows.map(row => [date(row.dia), ...fields.map(key => row[key])])];
  const content = lines.map(line => line.join(";")).join("\r\n");
  const link = document.createElement("a");
  link.href = URL.createObjectURL(new Blob(["\ufeff", content], {type:"text/csv;charset=utf-8"}));
  link.download = `bussola-publica_${rows[0].dia}_${rows.at(-1).dia}.csv`;
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
}

function bindControls() {
  for (const button of presets) button.addEventListener("click", () => {
    rows = allRows.slice(-Number(button.dataset.days));
    render();
  });
  for (const card of cards) card.addEventListener("click", () => {
    field = card.dataset.field;
    render();
  });
  for (const button of document.querySelectorAll(".view-switch button")) {
    button.addEventListener("click", () => {
      view = button.id;
      select("#bars").setAttribute("aria-pressed", String(view === "bars"));
      select("#line").setAttribute("aria-pressed", String(view === "line"));
      renderPlot();
    });
  }
  select("#export").addEventListener("click", exportCsv);
  const start = select("#start");
  const end = select("#end");
  for (const input of [start,end]) {
    input.min = allRows[0].dia;
    input.max = allRows.at(-1).dia;
  }
  select("#limits").textContent = "Disponível de " + date(start.min) + " a " + date(start.max) + ".";
  select("#dates").addEventListener("click", () => {
    start.value = rows[0].dia;
    end.value = rows.at(-1).dia;
    select("#error").textContent = "";
    picker.showModal();
  });
  select("#cancel").addEventListener("click", () => picker.close());
  select("#date-form").addEventListener("submit", event => {
    event.preventDefault();
    if (start.value > end.value) {
      select("#error").textContent = "A data inicial deve ser anterior ou igual à data final.";
      return;
    }
    rows = allRows.filter(row => row.dia >= start.value && row.dia <= end.value);
    picker.close();
    render();
  });
  function pickDay(event) {
    const group = event.target.closest(".datum");
    if (group && Number(group.dataset.index) !== activeDay) highlight(Number(group.dataset.index));
  }
  plot.addEventListener("click", pickDay);
  plot.addEventListener("pointerover", event => {
    if (event.pointerType === "mouse") pickDay(event);
  });
  select("#scroller").addEventListener("keydown", event => {
    if (!["ArrowLeft", "ArrowRight", "Home", "End"].includes(event.key)) return;
    event.preventDefault();
    const next = {ArrowLeft:activeDay-1, ArrowRight:activeDay+1, Home:0, End:rows.length-1};
    highlight(Math.max(0, Math.min(next[event.key], rows.length-1)));
    plot.querySelector(".selected").focus();
  });
  new ResizeObserver(() => {
    renderPlot();
    centerDay();
  }).observe(select("#scroller"));
}

async function init() {
  const response = await fetch("dados-publicados.json");
  if (!response.ok) throw Error("Dados indisponíveis");
  allRows = loadWindow(await response.json());
  rows = allRows;
  select("#status").hidden = true;
  select("#report").hidden = false;
  bindControls();
  render();
  loadProposals();
}

// A camada de detalhe complementa a série publicada. Se o arquivo faltar ou
// divergir, os indicadores originais continuam acessíveis e o aviso fica visível.
const unknown = "Pendente de IA", noText = "Sem ementa";
const themes = select("#theme"), kinds = select("#kind"), quality = select("#quality"), search = select("#query");
const tip = select("#tip");
const fold = value => value.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().trim();
const share = (part,total) => total ? format(part * 100 / total) + "%" : "—";
const label = item => item.kind + " " + item.no + (item.year ? "/" + item.year : "");
const inExplore = () => proposals.length > 0 && field === "proposicoes";
const hasFilters = () => Boolean(themes.value || kinds.value || quality.value || search.value.trim());
let kindPeers = [], proposals = [], filtered = [], byDay = new Map(), typeNames = {};
let pageNumber = 0, onlyDay = "", expanded = false;
const pageSize = 6;
const reason = {
  ata_exige_contexto:"Ata que exige contexto",
  requerimento_de_procedimento:"Requerimento de procedimento",
  parecer_com_encaminhamento_ou_referencia:"Parecer com encaminhamento ou referência",
  substitutivo_com_referencia:"Substitutivo com referência"
};

// Usa nós de texto para exibir ementas e rótulos externos sem interpretar HTML.
function add(parent, tag, text, cls) {
  const el = document.createElement(tag);
  if (text != null) el.textContent = text;
  if (cls) el.className = cls;
  parent.append(el);
  return el;
}
function rank(data,key) {
  const counts = new Map();
  for(const item of data) counts.set(item[key],(counts.get(item[key]) || 0)+1);
  return [...counts].sort(([a,n],[b,m]) => m-n || a.localeCompare(b,"pt-BR"));
}
async function loadProposals() {
  try {
    const response = await fetch("proposicoes.json?v=4");
    if (!response.ok) throw Error("Detalhe indisponível");
    const {tipos,registros} = await response.json();
    const daily = new Map(allRows.map(r=>[r.dia,0]));
    const ids = new Set();
    const records = registros.map(([id,day,kind,no,year,theme,flag,text])=>{
      if(!daily.has(day) || !Number.isSafeInteger(id) || ids.has(id) || !Object.hasOwn(tipos,kind)) throw Error("Chave inválida");
      daily.set(day,daily.get(day)+1);
      ids.add(id);
      const item = {id,day,kind,no,year,theme:theme || (text?.trim() ? unknown : noText),flag,text};
      item.find = fold([label(item),id,text].join(" "));
      return item;
    });
    if (!allRows.every(r=>daily.get(r.dia)===r.proposicoes)) throw Error("Contagem por dia divergente");
    typeNames = tipos;
    const options = [...new Set(records.map(item=>item.theme))].sort((a,b)=>a.localeCompare(b,"pt-BR"));
    for (const value of options) themes.add(new Option(value,value));
    for (const [key,name] of Object.entries(tipos)) kinds.add(new Option(key+" · "+name,key));
    // Links da demonstração aceitam apenas valores presentes no catálogo.
    const params = new URLSearchParams(location.search);
    for (const [key,control] of [["tema",themes],["tipo",kinds]]) {
      if (Array.from(control.options).some(o=>o.value===params.get(key))) control.value=params.get(key);
    }
    proposals = records;
    bindExploration();
    render();
  } catch(error) {
    proposals = [];
    select("#note").hidden = false;
    select("#note").textContent = "Detalhes das proposições indisponíveis. Exibindo apenas os totais diários.";
    render();
  }
}

// Data, tema, tipo, triagem e texto são condições cumulativas. A contagem de
// votações e despesas fica sempre no período, pois os vínculos são diferentes.
function applyFilters() {
  hideTip();
  const first = rows[0].dia, last = rows.at(-1).dia;
  rows = allRows.filter(r=>r.dia>=first && r.dia<=last);
  select("#explore").hidden = select("#exploration").hidden = !inExplore();
  select("#chart-actions").hidden = !inExplore();
  select("#coverage").hidden = true;
  if (!inExplore()) return;
  const period = proposals.filter(p=>p.day>=first && p.day<=last);
  const eligible = period.filter(p=>p.theme!==noText).length;
  const pending = period.filter(p=>p.theme===unknown).length;
  const missing = period.length - eligible;
  if (period.length) {
    select("#coverage").hidden = false;
    select("#coverage").textContent = (eligible
      ? "A IA classificou "+format(eligible-pending)+" de "+format(eligible)+" ementas disponíveis."
      : "Nenhuma ementa disponível neste período.")+
      (missing ? " Sem ementa na Câmara · "+format(missing)+"." : "")+
      (pending ? " Pendentes de classificação · "+format(pending)+"." : "");
  }
  const term = fold(search.value);
  const base = period.filter(p=>{
    if(term && !p.find.includes(term)) return false;
    switch (quality.value) {
      case "classified": return p.theme!==unknown && p.theme!==noText;
      case "flag": return !!p.flag;
      case "ok": return !p.flag && p.theme!==unknown && p.theme!==noText;
      case "missing": return p.theme===noText;
      default: return true;
    }
  });
  const isTheme = p=>!themes.value || p.theme===themes.value;
  const isKind = p=>!kinds.value || p.kind===kinds.value;
  filtered = base.filter(p=>isTheme(p) && isKind(p));
  byDay = new Map(rows.map(row=>[row.dia,[]]));
  for (const p of filtered) byDay.get(p.day).push(p);
  const total = sum(rows,"proposicoes");
  rows = rows.map(r=>({...r,proposicoes:byDay.get(r.dia).length}));
  select("#scope").textContent = format(filtered.length)+" de "+format(total)+" proposições · Filtros exclusivos deste indicador";
  select("#clear").disabled = !hasFilters();
  // Preserve no endereço somente os dois eixos de análise, sem publicar a busca digitada.
  const url = new URL(location.href);
  for (const [key,control] of [["tema",themes],["tipo",kinds]]) {
    if (control.value) url.searchParams.set(key,control.value);
    else url.searchParams.delete(key);
  }
  if (url.href !== location.href) history.replaceState(null,"",url);
  // Cada distribuição preserva as alternativas do próprio eixo. Assim, o
  // usuário pode trocar de categoria sem remover o filtro anterior.
  drawRank(themes,base.filter(isKind));
  kindPeers = base.filter(isTheme);
  drawRank(kinds,kindPeers);
  describe();
  pageNumber = 0;
  onlyDay = "";
  listItems();
}
function drawRank(control,data) {
  const key = control.id;
  const groups = rank(data,key);
  const chart = select("#"+key+"-chart");
  chart.replaceChildren();
  const isType = key==="kind";
  const title = control.value ? (isType ? "Comparação entre todos os tipos" : "Comparação entre todos os temas") : "Distribuição";
  select("#"+key+"-caption").textContent = title+" · Base de "+format(data.length)+" proposições";
  if (!groups.length) add(chart,"p","Sem registros para esta combinação.","empty");
  let visible = groups;
  if(isType) {
    const more = select("#more");
    more.hidden = groups.length<=11;
    more.setAttribute("aria-expanded",String(expanded));
    more.textContent = expanded ? "Mostrar os 11 principais" : "Ver todos os "+groups.length+" tipos";
    if(!expanded) {
      visible = groups.slice(0,11);
      const chosen = groups.findIndex(([name])=>name===control.value);
      if(chosen>=11) visible[10] = groups[chosen];
    }
  }
  for(const [category,value] of visible) {
    const button = add(chart,"button",null,"rank"+(category===unknown || category===noText?" unassigned":""));
    button.setAttribute("aria-pressed", String(category===control.value));
    button.dataset.value=category;
    const name = isType ? category+" · "+typeNames[category] : category;
    button.title = name;
    add(button,"span",name,"category");
    const track = add(button,"span",null,"track");
    add(track,"i").style.width = (100*value/groups[0][1])+"%";
    add(button,"strong",format(value));
    add(button,"span",share(value,data.length),"percent");
    button.onclick=()=>{
      control.value = category===control.value ? "" : category;
      render();
      Array.from(chart.children).find(b=>b.dataset.value===category)?.focus({preventScroll:true});
    };
  }
}
function describe() {
  const box = select("#summary");
  box.replaceChildren();
  const n = filtered.length;
  if(!n) { add(box,"p","Nenhuma proposição encontrada. Altere o período ou limpe os filtros."); return; }
  const classified = filtered.filter(p=>p.theme!==unknown && p.theme!==noText);
  const flags = classified.filter(p=>p.flag).length;
  const top = rank(classified,"theme")[0];
  const common = rank(filtered,"kind")[0];
  const stat = (title,text) => {
    const node = add(box,"div");
    add(node,"span",title);
    add(node,"strong",text);
  };
  const eligible = filtered.filter(p=>p.theme!==noText).length;
  stat("Cobertura das ementas",eligible ? format(classified.length)+" de "+format(eligible)+" ("+share(classified.length,eligible)+")" : "Sem ementa");
  if(top) stat("Destaque entre as classificadas",top[0]+" · "+share(top[1],classified.length));
  else stat("Sem tema atribuído",format(n));
  stat("Tipo mais frequente",common[0]+" · "+share(common[1],n));
  stat("Revisão sugerida",format(flags));
}

// A lista abre o texto integral da ementa e dá acesso à ficha pública oficial.
function listItems() {
  const source = onlyDay ? byDay.get(onlyDay) : filtered;
  const start = pageNumber*pageSize;
  const items = select("#items");
  items.replaceChildren();
  const size = source.length;
  const pages = Math.ceil(size/pageSize);
  select("#whole").hidden = !onlyDay;
  select("#count").textContent = (onlyDay ? date(onlyDay) : date(rows[0].dia)+" – "+date(rows.at(-1).dia))+" · "+
    (size ? format(start+1)+"–"+format(Math.min(size,start+pageSize))+" de "+format(size) : "Nenhum resultado");
  select(".pages").hidden = pages<=1;
  select("#back").disabled = !pageNumber;
  select("#next").disabled = pageNumber+1>=pages;
  select("#page").textContent = "Página "+(pageNumber+1)+" de "+format(pages);
  if(!size) add(items,"p","Nenhuma ementa para os filtros selecionados.","empty");
  for(const item of source.slice(start,start+pageSize)){
    const article = add(items,"article");
    const meta = add(article,"div",null,"meta");
    add(meta,"strong",label(item));
    add(meta,"span",date(item.day));
    add(meta,"span",item.theme,"badge"+(item.theme===unknown || item.theme===noText?" no-theme":""));
    if(item.flag) add(meta,"span","Revisar · "+reason[item.flag],"flag");
    const link = add(meta,"a","Ficha da Câmara ↗");
    link.href = "https://www.camara.leg.br/proposicoesWeb/fichadetramitacao?idProposicao="+item.id;
    link.target = "_blank";
    link.rel = "noopener";
    add(article,"p",item.text || "Ementa não informada pela Câmara neste recorte.");
  }
}
function goList(day="",page=0) {
  onlyDay=day;
  pageNumber=page;
  listItems();
  select("#doc-heading").focus({preventScroll:true});
  select("#docs").scrollIntoView({block:"start"});
}

// O tooltip agrega as mesmas proposições da barra. A porcentagem usa o total
// do dia e inclui a categoria sem tema para que nenhum registro seja omitido.
function hideTip() {
  tip.hidden = true;
  plot.querySelector('[aria-describedby="tip"]')?.removeAttribute("aria-describedby");
}
function showTip(group) {
  if (!inExplore() || !group) return hideTip();
  hideTip();
  const row = rows[Number(group.dataset.index)];
  const items = byDay.get(row.dia);
  tip.replaceChildren();
  const head = add(tip,"div",null,"tip-head");
  add(head,"strong",date(row.dia));
  add(head,"span",format(items.length)+(items.length===1?" proposição":" proposições"));
  for(const [theme,num] of rank(items,"theme")){
    const line = add(tip,"div",null,"tip-row");
    add(line,"span",theme);
    add(line,"b",format(num));
    add(line,"small",share(num,items.length));
  }
  if(!items.length) add(tip,"p","Nenhum registro nesta data.");
  tip.hidden = false;
  const box=group.getBoundingClientRect();
  const width=tip.offsetWidth, height=tip.offsetHeight;
  let left=box.right+10;
  if(left+width>innerWidth-10) left=box.left-width-10;
  let top=box.top+(box.height-height)/2;
  if(innerWidth<720) top=box.top-height-6>=6 ? box.top-height-6 : box.bottom+5;
  tip.style.left=Math.max(8,Math.min(innerWidth-width-8,left))+"px";
  tip.style.top=Math.max(8,Math.min(innerHeight-height-8,top))+"px";
  tip.style.pointerEvents="none";
  group.setAttribute("aria-describedby","tip");
}
function bindExploration() {
  for (const filter of [themes,kinds,quality]) filter.onchange=render;
  search.oninput=render;
  select("#clear").onclick=()=>{
    for(const f of [themes,kinds,quality,search]) f.value="";
    expanded=false;
    render();
  };
  select("#more").onclick=()=>{
    expanded=!expanded;
    drawRank(kinds,kindPeers);
    if(!expanded) select("#kind-chart").scrollIntoView({block:"nearest"});
  };
  select("#back").onclick=()=>goList(onlyDay,pageNumber-1);
  select("#next").onclick=()=>goList(onlyDay,pageNumber+1);
  select("#whole").onclick=()=>goList();
  select("#daily").onclick=()=>goList(rows[activeDay].dia);
  plot.addEventListener("pointerover",e=>{if(e.pointerType==="mouse") showTip(e.target.closest(".datum"));});
  plot.addEventListener("pointerleave",e=>{if(e.pointerType==="mouse") hideTip();});
  plot.addEventListener("click",e=>showTip(e.target.closest(".datum")));
  plot.addEventListener("focusin",e=>showTip(e.target.closest(".datum")));
  plot.addEventListener("focusout",hideTip);
  plot.addEventListener("keydown",e=>{
    if(e.key==="Enter" || e.key===" "){e.preventDefault();showTip(e.target.closest(".datum"));}
  });
  document.addEventListener("keydown",e=>{if(e.key==="Escape") hideTip();});
  document.addEventListener("pointerdown",e=>{if(!plot.contains(e.target)) hideTip();});
  document.addEventListener("scroll",()=>{
    const current = plot.querySelector('[aria-describedby="tip"]');
    if (!current || tip.hidden) return;
    const point = current.getBoundingClientRect(), frame = select("#scroller").getBoundingClientRect();
    if(point.right<=frame.left || point.left>=frame.right || point.top>=innerHeight || point.bottom<=0) hideTip();
    else showTip(current);
  },true);
  document.addEventListener("touchmove",hideTip,{passive:true});
  document.addEventListener("wheel",hideTip,{passive:true});
}

init().catch(() => {
  select("#report").hidden = true;
  select("#status").hidden = false;
  select("#status").textContent = "Não foi possível carregar os indicadores. Consulte os dados pelo link do Supabase abaixo.";
});
