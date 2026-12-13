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
  select("#row-count").textContent = rows.length === 1 ? "1 data" : rows.length + " datas";
}

function highlight(index) {
  activeDay = index;
  const row = rows[index];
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
  const lines = [["Data", ...names], ...rows.map(row => [date(row.dia), ...fields.map(key => row[key])])];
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
}

init().catch(() => {
  select("#report").hidden = true;
  select("#status").hidden = false;
  select("#status").textContent = "Não foi possível carregar os indicadores. Consulte os dados pelo link do Supabase abaixo.";
});
