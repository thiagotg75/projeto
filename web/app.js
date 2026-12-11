"use strict";

const $ = (selector) => document.querySelector(selector);
const $$ = (selector) => [...document.querySelectorAll(selector)];
const number = (value, digits = 2) => new Intl.NumberFormat("pt-BR", { minimumFractionDigits: digits, maximumFractionDigits: digits }).format(value);
const currency = (value) => new Intl.NumberFormat("pt-BR", { style: "currency", currency: "BRL" }).format(value);
const month = (value) => new Intl.DateTimeFormat("pt-BR", { month: "short", year: "numeric", timeZone: "UTC" }).format(new Date(`${value}T12:00:00Z`)).replace(" de ", "/").replace(".", "");
const fullDate = (value) => new Intl.DateTimeFormat("pt-BR", { timeZone: "UTC" }).format(new Date(`${value.slice(0, 10)}T12:00:00Z`));
const escapeHTML = (value) => String(value).replace(/[&<>"']/g, (char) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[char]));
const icon = (name) => `<svg aria-hidden="true"><use href="#i-${name}"/></svg>`;
const state = { months: 12, mode: "rates", overview: null, series: [], page: "overview", points: [], tablePage: 0, tableMeta: null, request: 0, overviewRequest: 0 };
const titles = { overview: "Visão geral", explore: "Explorador de dados", lab: "Laboratório", investments: "Investimentos", method: "Fontes e método" };
const investmentState = { result: null, view: "monthly", page: 0 };
let toastTimeout;

async function api(path, options = {}) {
  const response = await fetch(path, { ...options, headers: { "Content-Type": "application/json", ...options.headers } });
  if (response.status === 204) return null;
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || "Não foi possível carregar os dados.");
  return data;
}

function showError(error) {
  $("#error-banner").textContent = `${error.message} Verifique a conexão com o servidor e recarregue a página.`;
  $("#error-banner").hidden = false;
}

function toast(message) {
  clearTimeout(toastTimeout);
  $("#toast").textContent = message;
  $("#toast").hidden = false;
  toastTimeout = setTimeout(() => { $("#toast").hidden = true; }, 4200);
}

function renderOverview() {
  const data = state.overview;
  const { ipca, selic, usd, purchasing } = data.kpis;
  $("#range-label").textContent = `${month(data.start)} — ${month(data.end)}`;
  $("#kpi-ipca").innerHTML = `${number(ipca.value)}<small>%</small>`;
  $("#kpi-selic").innerHTML = `${number(selic.value)}<small>%</small>`;
  $("#kpi-usd").textContent = currency(usd.value);
  $("#kpi-power").textContent = currency(purchasing.purchasing_power);
  $("#ipca-date").textContent = month(ipca.date);
  $("#selic-date").textContent = fullDate(selic.date);
  $("#usd-date").textContent = fullDate(usd.date);
  const direction = ipca.delta < 0 ? "↘" : ipca.delta > 0 ? "↗" : "→";
  $("#ipca-delta").textContent = `${direction} ${number(Math.abs(ipca.delta))} p.p. no mês`;
  $("#ipca-delta").classList.toggle("warm", ipca.delta > 0);
  $("#ipca-delta").title = "Variação do IPCA acumulado em 12 meses contra o acumulado do mês anterior.";
  $("#power-caption").textContent = `R$ 1.000 após ${data.months} meses de inflação`;
  $("#insight-title").textContent = ipca.delta < 0 ? "Inflação perde força na margem" : ipca.delta > 0 ? "Inflação acelera na margem" : "Inflação estável na margem";
  $("#insight-inflation").textContent = `O IPCA em 12 meses chegou a ${number(ipca.value)}% em ${month(ipca.date)}, ${number(Math.abs(ipca.delta))} p.p. ${ipca.delta < 0 ? "abaixo" : ipca.delta > 0 ? "acima" : "de variação frente ao valor"} do mês anterior.`;
  $("#insight-power").textContent = `Em ${data.months} meses, R$ 1.000 sem rendimento perderam ${currency(purchasing.loss)} de poder de compra pelo IPCA.`;
  $("#observation-count").textContent = number(data.observations, 0);
  $$(".export-link").forEach((link) => { link.href = `/api/export.csv?months=${state.months}`; });
  $$("[data-months]").forEach((button) => {
    const selected = Number(button.dataset.months) === state.months;
    button.classList.toggle("selected", selected);
    button.setAttribute("aria-pressed", String(selected));
  });
  renderChart();
  renderMicroCharts();
}

function renderMicroCharts() {
  // Small chart previews use the same observed monthly data as the main chart.
  const containers = [$(".micro-bars"), ...$$("svg.micro-line")];
  ["ipca", "selic", "usd"].forEach((key, index) => {
    const values = state.overview.chart.slice(-12).map((point) => point[key]).filter((value) => value !== null);
    const low = Math.min(...values), spread = Math.max(...values) - low || 1;
    const path = values.map((value, i) => `${i ? "L" : "M"}${i / (values.length - 1) * 180} ${22 - (value - low) / spread * 19}`).join(" ");
    if (index === 0) {
      containers[index].innerHTML = `<svg viewBox="0 0 180 24" aria-hidden="true"><path d="${path}"/></svg>`;
    } else {
      containers[index].innerHTML = `<path d="${path}"/>`;
    }
  });
}

function renderChart() {
  const points = state.overview.chart;
  const isCurrency = state.mode === "usd";
  const series = isCurrency ? [{ key: "usd", color: "#9b86ad", name: "Dólar", unit: "R$" }] : [{ key: "selic", color: "#6e8957", name: "Selic", unit: "% a.a." }, { key: "ipca", color: "#d4946d", name: "IPCA 12m", unit: "%" }];
  $("#chart-rates").classList.toggle("selected", !isCurrency);
  $("#chart-usd").classList.toggle("selected", isCurrency);
  $("#chart-rates").setAttribute("aria-pressed", String(!isCurrency));
  $("#chart-usd").setAttribute("aria-pressed", String(isCurrency));
  $("#chart-legend").innerHTML = isCurrency ? '<span><i class="legend-dot violet-dot"></i>Dólar comercial · venda</span>' : '<span><i class="legend-dot green"></i>Meta Selic</span><span><i class="legend-dot orange"></i>IPCA em 12 meses</span>';
  $("#chart-unit").textContent = isCurrency ? "R$ por US$" : "% ao ano / % em 12m";
  $("#chart-note").textContent = isCurrency ? "Câmbio: última cotação disponível de cada mês. Escala em reais." : "Selic: último registro do mês. IPCA: acumulado composto em 12 meses.";
  const width = 720, height = 260, left = 34, right = 12, top = 20, bottom = 34;
  const values = points.flatMap((point) => series.map((s) => point[s.key])).filter((value) => value !== null);
  const maximum = isCurrency ? Math.ceil((Math.max(...values) + .1) * 2) / 2 : Math.ceil((Math.max(...values) + 1) / 5) * 5;
  const minimum = isCurrency ? Math.floor((Math.min(...values) - .1) * 2) / 2 : Math.min(0, Math.floor(Math.min(...values) / 5) * 5);
  const x = (i) => left + (i / (points.length - 1)) * (width - left - right);
  const y = (value) => top + (maximum - value) / (maximum - minimum || 1) * (height - top - bottom);
  let content = `<svg viewBox="0 0 ${width} ${height}" role="group" aria-label="${isCurrency ? "Dólar comercial" : "Meta Selic e IPCA acumulado em 12 meses"} entre ${escapeHTML(month(points[0].date))} e ${escapeHTML(month(points.at(-1).date))}"><defs><linearGradient id="area-fill" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="${series[0].color}" stop-opacity="0.08"/><stop offset="100%" stop-color="${series[0].color}" stop-opacity="0"/></linearGradient></defs>`;
  for (let i = 0; i <= 4; i++) {
    const value = minimum + (maximum - minimum) * i / 4;
    const yy = y(value);
    content += `<line class="grid-line" x1="${left}" x2="${width - right}" y1="${yy}" y2="${yy}"/><text class="axis-label" x="${left - 10}" y="${yy + 3}" text-anchor="end">${number(value, isCurrency ? 1 : 0)}</text>`;
  }
  points.forEach((point, i) => {
    const labelEvery = points.length <= 12 ? 2 : points.length <= 24 ? 4 : 6;
    if (i % labelEvery === 0 || i === points.length - 1) {
      content += `<text class="axis-label" x="${x(i)}" y="${height - 9}" text-anchor="${i === 0 ? "start" : i === points.length - 1 ? "end" : "middle"}">${escapeHTML(month(point.date))}</text>`;
    }
  });
  series.forEach((s, seriesIndex) => {
    let path = "", segment = false;
    points.forEach((p, i) => {
      if (p[s.key] === null) { segment = false; return; }
      path += `${segment ? "L" : "M"}${x(i).toFixed(1)} ${y(p[s.key]).toFixed(1)} `;
      segment = true;
    });
    if (seriesIndex === 0 && points.every((p) => p[s.key] !== null)) {
      content += `<path d="${path} L${x(points.length - 1)} ${y(minimum)} L${x(0)} ${y(minimum)} Z" fill="url(#area-fill)"/>`;
    }
    content += `<path class="chart-line" d="${path}" stroke="${s.color}"/>`;
    points.forEach((p, i) => {
      if (p[s.key] === null) return;
      const label = `${month(p.date)} · ${s.name}: ${number(p[s.key])} ${s.unit}`;
      content += `<circle class="chart-point" cx="${x(i)}" cy="${y(p[s.key])}" r="3.6" fill="${s.color}" tabindex="0" role="img" aria-label="${escapeHTML(label)}" data-tooltip="${escapeHTML(label)}"><title>${escapeHTML(label)}</title></circle>`;
    });
  });
  content += '</svg><div class="chart-tooltip" hidden></div>';
  $("#chart-container").innerHTML = content;
  $("#chart-container").setAttribute("aria-busy", "false");
  $$("#chart-container .chart-point").forEach((circle) => {
    const show = () => { const tooltip = $("#chart-container .chart-tooltip"); tooltip.textContent = circle.dataset.tooltip; tooltip.hidden = false; };
    const hide = () => { $("#chart-container .chart-tooltip").hidden = true; };
    circle.addEventListener("mouseenter", show);
    circle.addEventListener("focus", show);
    circle.addEventListener("mouseleave", hide);
    circle.addEventListener("blur", hide);
  });
}

function renderSources() {
  const names = { ipca: "Inflação ao consumidor", selic: "Taxa básica de juros", usd: "Câmbio comercial" };
  $("#source-rows").innerHTML = state.series.map((s) => `<div class="source-row"><span class="source-icon">${s.code === 433 ? "IP" : s.code === 432 ? "SE" : "US"}</span><div><h3>${escapeHTML(names[s.id])}</h3><p>${escapeHTML(s.name)} · SGS ${s.code} · ${escapeHTML(s.frequency)}</p></div><span class="verified">${icon("check")}FONTE OFICIAL</span><a href="${escapeHTML(s.source_url)}" target="_blank" rel="noopener" aria-label="Conferir ${escapeHTML(s.name)} na fonte">${icon("link")}</a></div>`).join("");
  $("#method-sources").innerHTML = state.series.map((s) => `<article class="panel method-source"><span class="source-icon">${s.code}</span><h2>${escapeHTML(s.name)}</h2><p>${escapeHTML(s.description)}</p><dl><div><dt>Produtor / distribuidor</dt><dd>${escapeHTML(s.producer)}</dd></div><div><dt>Periodicidade · unidade</dt><dd>${escapeHTML(s.frequency)} · ${escapeHTML(s.unit)}</dd></div><div><dt>Cobertura</dt><dd>${month(s.start)} — ${month(s.end)}</dd></div><div><dt>Observações</dt><dd>${number(s.count, 0)}</dd></div><div><dt>Capturado em (UTC)</dt><dd>${fullDate(s.fetched_at)}</dd></div></dl><div class="hash"><span>SHA-256 DO SNAPSHOT</span>${escapeHTML(s.sha256)}</div><a href="${escapeHTML(s.source_url)}" target="_blank" rel="noopener">Conferir resposta original ↗</a></article>`).join("");
  const starts = state.series.map((s) => s.start).sort();
  const ends = state.series.map((s) => s.end).sort();
  for (const selector of ["#date-start", "#date-end"]) { $(selector).min = starts[0]; $(selector).max = ends.at(-1); }
}

async function changePeriod(months) {
  const sequence = ++state.overviewRequest;
  $("#chart-container").setAttribute("aria-busy", "true");
  try {
    const data = await api(`/api/overview?months=${months}`);
    if (sequence !== state.overviewRequest) return;
    state.months = months;
    state.overview = data;
    renderOverview();
    $("#error-banner").hidden = true;
  } catch (error) { showError(error); $("#chart-container").setAttribute("aria-busy", "false"); }
}

async function loadExplorer() {
  const sequence = ++state.request;
  const start = $("#date-start").value, end = $("#date-end").value;
  if (start > end) { toast("A data inicial precisa ser anterior à final."); return; }
  $("#table-count").textContent = "Consultando…";
  const data = await api(`/api/series/${$("#series-select").value}?${new URLSearchParams({ start, end })}`);
  if (sequence !== state.request) return;
  state.points = data.points.toReversed();
  state.tablePage = 0;
  state.tableMeta = data;
  renderTable();
}

function renderTable() {
  const data = state.tableMeta, start = state.tablePage * 12;
  const current = state.points.slice(start, start + 12);
  $("#table-name").textContent = data.name;
  $("#table-count").textContent = `${number(data.count, 0)} observações · SGS ${data.code}`;
  $("#observations-body").innerHTML = current.length ? current.map((p) => `<tr><td>${fullDate(p.date)}</td><td>${number(p.value, data.id === "usd" ? 4 : 2)}</td><td>${escapeHTML(data.unit)}</td><td><a href="https://www3.bcb.gov.br/sgspub/consultarvalores/consultarValoresSeries.do?method=consultarValores&series=${data.code}" target="_blank" rel="noopener">BCB · SGS ${data.code} ↗</a></td></tr>`).join("") : '<tr><td colspan="4">Nenhuma observação neste intervalo. Experimente outro período.</td></tr>';
  $("#pagination-info").textContent = current.length ? `${start + 1}–${start + current.length} de ${number(data.count, 0)} · mais recentes primeiro` : "0 observações";
  $("#prev-page").disabled = state.tablePage === 0;
  $("#next-page").disabled = start + 12 >= state.points.length;
}

async function runSimulation() {
  const button = $('#simulation-form button[type="submit"]');
  const amount = Number($("#amount").value), months = Number($("#simulation-months").value);
  button.disabled = true;
  try {
    const result = await api("/api/simulate", { method: "POST", body: JSON.stringify({ amount, months }) });
    $("#simulation-output").innerHTML = `<div class="result-number">${currency(result.purchasing_power)}</div><p class="result-caption">é o poder de compra dos seus ${currency(result.amount)} ao final.</p><div class="power-bar" role="img" aria-label="${number(result.purchasing_power / result.amount * 100)}% do poder de compra preservado"><div class="power-bar-fill" id="power-bar-fill"></div></div><div class="bar-legend"><span>● Poder de compra preservado</span><span>● Efeito da inflação</span></div><div class="result-comparison"><div class="result-row"><span>Valor nominal sem rendimento</span><strong>${currency(result.amount)}</strong></div><div class="result-row"><span>Inflação acumulada no período</span><strong>${number(result.inflation_pct)}%</strong></div><div class="result-row"><span>Perda de poder de compra</span><strong class="loss">${currency(result.loss)}</strong></div><div class="result-row"><span>Valor para preservar o poder inicial</span><strong>${currency(result.equivalent_amount)}</strong></div></div><p class="result-context">Recorte de ${month(result.start)} a ${month(result.end)} · ${result.months} observações mensais de IPCA. O poder de compra é expresso em reais do início do período; o valor de reposição, em reais do fim. Experimento histórico, sem previsão.</p>`;
    $("#power-bar-fill").style.width = `${Math.min(100, Math.max(0, result.purchasing_power / result.amount * 100))}%`;
  } finally { button.disabled = false; }
}

async function runInvestment() {
  const form = $("#investment-form");
  if (!form.reportValidity()) return;
  const payload = {
    amount: Number($("#investment-amount").value),
    monthly_contribution: Number($("#investment-contribution").value),
    rate: Number($("#investment-rate").value),
    rate_period: $("#investment-rate-period").value,
    months: Number($("#investment-months").value),
  };
  const controls = [...form.elements];
  controls.forEach((control) => { control.disabled = true; });
  $("#investment-results").setAttribute("aria-busy", "true");
  $("#investment-error").hidden = true;
  try {
    investmentState.result = await api("/api/investments/simulate", { method: "POST", body: JSON.stringify(payload) });
    investmentState.page = 0;
    renderInvestment();
    $("#investment-dirty").hidden = true;
  } catch (error) {
    $("#investment-error").textContent = `${error.message}${investmentState.result ? " Os resultados anteriores continuam exibidos." : ""}`;
    $("#investment-error").hidden = false;
  } finally {
    controls.forEach((control) => { control.disabled = false; });
    $("#investment-results").setAttribute("aria-busy", "false");
  }
}

function renderInvestment() {
  const result = investmentState.result;
  $("#investment-balance").textContent = currency(result.final_balance);
  $("#investment-invested").textContent = currency(result.total_invested);
  $("#investment-interest").textContent = currency(result.total_interest);
  $("#investment-horizon").textContent = result.months % 12 === 0 ? `Em ${result.months / 12} ${result.months === 12 ? "ano" : "anos"}` : `Em ${result.months} ${result.months === 1 ? "mês" : "meses"}`;
  $("#investment-subtitle").textContent = `Começando com ${currency(result.amount)} e aportando ${currency(result.monthly_contribution)} no fim de cada mês.`;
  $("#investment-first-month").textContent = currency(result.first_month_interest);
  $("#investment-first-year").textContent = currency(result.first_year_interest);
  $("#investment-first-year-label").textContent = result.first_year_months === 12 ? "RENDIMENTO NO 1º ANO" : `RENDIMENTO EM ${result.first_year_months} ${result.first_year_months === 1 ? "MÊS" : "MESES"} · ANO PARCIAL`;
  $("#investment-monthly-rate").textContent = `${number(result.monthly_rate_pct, 4)}% ao mês · taxa efetiva`;
  $("#investment-annual-rate").textContent = `${number(result.annual_rate_pct, 4)}% ao ano · taxa efetiva`;
  $("#investment-ledger-summary").textContent = `Taxa de ${number(result.rate, 4)}% ${result.rate_period === "annual" ? "ao ano" : "ao mês"} · ${result.months} meses · juros reinvestidos · valores brutos.`;
  $("#investment-export").disabled = false;
  renderInvestmentChart();
  renderInvestmentTable();
}

function renderInvestmentChart() {
  const result = investmentState.result;
  const points = [{ month: 0, balance: result.amount, invested: result.amount }, ...result.monthly];
  const width = 640, height = 230, left = 70, right = 18, top = 16, bottom = 32;
  const maximum = Math.max(1, result.final_balance) * 1.12;
  const x = (i) => left + i / result.months * (width - left - right);
  const y = (value) => top + (1 - value / maximum) * (height - top - bottom);
  const compact = (value) => new Intl.NumberFormat("pt-BR", { notation: "compact", maximumFractionDigits: 1 }).format(value);
  let svg = `<svg viewBox="0 0 ${width} ${height}" role="group" aria-label="Projeção de saldo bruto e capital investido em ${result.months} meses"><defs><linearGradient id="investment-fill" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#78905c" stop-opacity="0.2"/><stop offset="100%" stop-color="#78905c" stop-opacity="0.02"/></linearGradient></defs>`;
  for (let i = 0; i <= 4; i++) {
    const value = maximum * i / 4;
    svg += `<line class="grid-line" x1="${left}" x2="${width - right}" y1="${y(value)}" y2="${y(value)}"/><text class="axis-label" x="${left - 8}" y="${y(value) + 3}" text-anchor="end">R$ ${escapeHTML(compact(value))}</text>`;
  }
  for (const field of ["balance", "invested"]) {
    const path = points.map((point) => `${point.month ? "L" : "M"}${x(point.month).toFixed(2)} ${y(point[field]).toFixed(2)}`).join(" ");
    if (field === "balance") svg += `<path d="${path} L${x(result.months)} ${y(0)} L${x(0)} ${y(0)} Z" fill="url(#investment-fill)"/>`;
    svg += `<path class="chart-line${field === "invested" ? " investment-capital-line" : ""}" d="${path}" stroke="${field === "balance" ? "#67854d" : "#b8ad91"}"/>`;
  }
  const interval = Math.max(1, Math.ceil(result.months / 5));
  points.forEach((point) => {
    if (point.month % interval !== 0 && point.month !== result.months) return;
    if (point.month !== result.months && result.months - point.month < interval / 2) return;
    svg += `<text class="axis-label" x="${x(point.month)}" y="${height - 9}" text-anchor="${point.month === 0 ? "start" : point.month === result.months ? "end" : "middle"}">Mês ${point.month}</text>`;
    const label = `Mês ${point.month}: saldo ${currency(point.balance)}; investido ${currency(point.invested)}`;
    svg += `<circle class="chart-point" cx="${x(point.month)}" cy="${y(point.balance)}" r="3.6" fill="#67854d" tabindex="0" role="img" aria-label="${escapeHTML(label)}" data-tooltip="${escapeHTML(label)}"><title>${escapeHTML(label)}</title></circle>`;
  });
  $("#investment-chart").innerHTML = `${svg}</svg><div class="chart-tooltip" hidden></div>`;
  $$("#investment-chart .chart-point").forEach((point) => {
    const show = () => { const tooltip = $("#investment-chart .chart-tooltip"); tooltip.textContent = point.dataset.tooltip; tooltip.hidden = false; };
    const hide = () => { $("#investment-chart .chart-tooltip").hidden = true; };
    point.addEventListener("focus", show);
    point.addEventListener("mouseenter", show);
    point.addEventListener("blur", hide);
    point.addEventListener("mouseleave", hide);
  });
}

function investmentPeriod(row) {
  if (investmentState.view === "monthly") return `Mês ${row.month}`;
  return `Ano ${row.year}${row.months < 12 ? ` · ${row.months} ${row.months === 1 ? "mês" : "meses"} (parcial)` : ""}`;
}

function renderInvestmentTable() {
  const result = investmentState.result;
  if (!result) return;
  const isMonthly = investmentState.view === "monthly";
  const rows = result[investmentState.view], start = investmentState.page * 12;
  const current = rows.slice(start, start + 12);
  $("#investment-period-heading").textContent = isMonthly ? "MÊS" : "ANO DA SIMULAÇÃO";
  $("#investment-ledger-body").innerHTML = current.map((row) => `<tr><td>${investmentPeriod(row)}</td><td>${currency(isMonthly ? row.contribution : row.contributions)}</td><td class="investment-yield-cell">${currency(row.interest)}</td><td>${currency(row.invested)}</td><td>${currency(row.cumulative_interest)}</td><td class="investment-balance-cell">${currency(row.balance)}</td></tr>`).join("");
  $("#investment-pagination-info").textContent = `${start + 1}–${start + current.length} de ${rows.length} ${isMonthly ? "meses" : "anos/blocos"}`;
  $("#investment-prev").disabled = start === 0;
  $("#investment-next").disabled = start + 12 >= rows.length;
  for (const view of ["monthly", "yearly"]) {
    const selected = investmentState.view === view;
    $(`#investment-view-${view}`).classList.toggle("selected", selected);
    $(`#investment-view-${view}`).setAttribute("aria-pressed", String(selected));
  }
}

function exportInvestment() {
  const result = investmentState.result;
  if (!result) return;
  const isMonthly = investmentState.view === "monthly";
  const decimal = (value) => value.toFixed(2).replace(".", ",");
  const rows = [["periodo", "meses_no_periodo", "aportes_BRL", "rendimento_bruto_BRL", "total_investido_BRL", "rendimento_acumulado_BRL", "saldo_bruto_BRL", "taxa_informada_pct", "periodicidade_taxa", "aporte_no_fim_do_mes"]];
  for (const row of result[investmentState.view]) rows.push([
    isMonthly ? row.month : row.year, isMonthly ? 1 : row.months,
    decimal(isMonthly ? row.contribution : row.contributions), decimal(row.interest),
    decimal(row.invested), decimal(row.cumulative_interest), decimal(row.balance),
    String(result.rate).replace(".", ","), result.rate_period, "sim",
  ]);
  const blob = new Blob(["\ufeff", rows.map((row) => row.join(";")).join("\r\n")], { type: "text/csv;charset=utf-8" });
  const url = URL.createObjectURL(blob), link = document.createElement("a");
  link.href = url;
  link.download = `vertice-investimento-${result.months}m-${investmentState.view}.csv`;
  document.body.append(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

function bindInvestmentEvents() {
  $("#investment-form").addEventListener("submit", (event) => { event.preventDefault(); void runInvestment(); });
  const markDirty = () => {
    $("#investment-dirty").hidden = !investmentState.result;
    $$("[data-investment-months]").forEach((button) => {
      const selected = button.dataset.investmentMonths === $("#investment-months").value;
      button.classList.toggle("selected", selected);
      button.setAttribute("aria-pressed", String(selected));
    });
  };
  $("#investment-form").addEventListener("input", markDirty);
  $("#investment-form").addEventListener("change", markDirty);
  $("#investment-rate-period").addEventListener("change", () => { $("#investment-rate").max = $("#investment-rate-period").value === "annual" ? "100" : "10"; });
  $$("[data-investment-months]").forEach((button) => button.addEventListener("click", () => { $("#investment-months").value = button.dataset.investmentMonths; markDirty(); }));
  for (const view of ["monthly", "yearly"]) $(`#investment-view-${view}`).addEventListener("click", () => { investmentState.view = view; investmentState.page = 0; renderInvestmentTable(); });
  $("#investment-prev").addEventListener("click", () => { investmentState.page--; renderInvestmentTable(); });
  $("#investment-next").addEventListener("click", () => { investmentState.page++; renderInvestmentTable(); });
  $("#investment-export").addEventListener("click", exportInvestment);
  markDirty();
}

async function loadSaved() {
  const data = await api("/api/investigations");
  $("#saved-count").textContent = data.investigations.length;
  const container = $("#saved-list");
  container.replaceChildren();
  if (!data.investigations.length) { const p = document.createElement("p"); p.textContent = "Nenhuma análise salva."; container.append(p); }
  data.investigations.forEach((item) => {
    const button = document.createElement("button");
    button.className = "saved-item";
    const bullet = document.createElement("span"), text = document.createElement("span");
    bullet.textContent = "↗";
    text.textContent = item.title;
    button.title = `${item.title} · ${item.period} meses`;
    button.append(bullet, text);
    button.addEventListener("click", () => { window.location.hash = "overview"; void changePeriod(item.period); });
    const row = document.createElement("div"), remove = document.createElement("button");
    row.className = "saved-row";
    remove.className = "saved-remove";
    remove.textContent = "×";
    remove.setAttribute("aria-label", `Excluir análise ${item.title}`);
    remove.addEventListener("click", async () => {
      remove.disabled = true;
      try { await api(`/api/investigations/${item.id}`, { method: "DELETE" }); await loadSaved(); toast("Análise excluída."); }
      catch (error) { toast(error.message); remove.disabled = false; }
    });
    row.append(button, remove);
    container.append(row);
  });
}

async function route() {
  const requested = window.location.hash.slice(1);
  const page = requested in titles ? requested : "overview";
  state.page = page;
  $$(".page").forEach((section) => { section.hidden = section.id !== `page-${page}`; });
  $$(".nav-item").forEach((link) => {
    link.classList.toggle("active", link.dataset.page === page);
    if (link.dataset.page === page) link.setAttribute("aria-current", "page"); else link.removeAttribute("aria-current");
  });
  $("#breadcrumb").textContent = titles[page];
  $(".historical").innerHTML = `<span class="status-dot"></span>${page === "investments" ? "Simulação de investimentos" : "Recorte histórico"}`;
  document.title = `${titles[page]} · Vértice`;
  $("#sidebar").classList.remove("open");
  $("#menu-toggle").setAttribute("aria-expanded", "false");
  if (page === "explore") await loadExplorer();
  if (page === "lab") await runSimulation();
  if (page === "investments" && !investmentState.result) await runInvestment();
}

function bindEvents() {
  window.addEventListener("hashchange", () => { void route().catch(showError); });
  $$("[data-months]").forEach((button) => button.addEventListener("click", () => { void changePeriod(Number(button.dataset.months)); }));
  $("#chart-rates").addEventListener("click", () => { state.mode = "rates"; renderChart(); });
  $("#chart-usd").addEventListener("click", () => { state.mode = "usd"; renderChart(); });
  $("#explore-form").addEventListener("submit", (event) => { event.preventDefault(); void loadExplorer().catch(showError); });
  $("#prev-page").addEventListener("click", () => { state.tablePage--; renderTable(); });
  $("#next-page").addEventListener("click", () => { state.tablePage++; renderTable(); });
  $("#simulation-form").addEventListener("submit", (event) => { event.preventDefault(); void runSimulation().catch(showError); });
  bindInvestmentEvents();
  $("#sidebar-save").addEventListener("click", () => {
    $("#analysis-title").value = `Cenário econômico · ${state.months} meses`;
    $("#save-dialog").showModal();
  });
  $("#close-dialog").addEventListener("click", () => { $("#save-dialog").close(); });
  $("#save-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const button = $('#save-form button[type="submit"]');
    button.disabled = true;
    try {
      await api("/api/investigations", { method: "POST", body: JSON.stringify({ title: $("#analysis-title").value, months: state.months }) });
      $("#save-dialog").close();
      await loadSaved();
      toast("Análise salva no workspace.");
    } catch (error) { toast(error.message); } finally { button.disabled = false; }
  });
  $("#menu-toggle").addEventListener("click", () => {
    const open = $("#sidebar").classList.toggle("open");
    $("#menu-toggle").setAttribute("aria-expanded", String(open));
  });
  document.addEventListener("click", (event) => {
    if (!event.target.closest("#sidebar, #menu-toggle")) { $("#sidebar").classList.remove("open"); $("#menu-toggle").setAttribute("aria-expanded", "false"); }
  });
  document.addEventListener("keydown", (event) => { if (event.key === "Escape") { $("#sidebar").classList.remove("open"); $("#menu-toggle").setAttribute("aria-expanded", "false"); } });
}

async function init() {
  try {
    const [overview, catalog] = await Promise.all([api("/api/overview"), api("/api/series")]);
    state.overview = overview;
    state.series = catalog.series;
    renderOverview();
    renderSources();
    bindEvents();
    await loadSaved();
    await route();
  } catch (error) { showError(error); }
}
void init();
