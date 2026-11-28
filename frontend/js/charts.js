import { monthShort, money } from "./util.js";

const registry = [];
export function destroyCharts() { while (registry.length) registry.pop().destroy(); }

export function setup() {
  const C = window.Chart;
  C.defaults.font.family = '"IBM Plex Sans", "Segoe UI", system-ui, sans-serif';
  C.defaults.font.size = 12;
  C.defaults.color = "#5B6B7E";
  C.defaults.borderColor = "#E3E9F0";
  C.defaults.plugins.legend.labels.usePointStyle = true;
  C.defaults.plugins.legend.labels.boxWidth = 8;
  C.defaults.plugins.tooltip.backgroundColor = "#0F2236";
  C.defaults.plugins.tooltip.padding = 10;
  C.defaults.plugins.tooltip.cornerRadius = 4;
  C.defaults.plugins.tooltip.titleFont = { weight: "600" };
  C.defaults.animation.duration = window.matchMedia("(prefers-reduced-motion: reduce)").matches ? 0 : 500;
}

function make(canvas, config) {
  const chart = new window.Chart(canvas, config);
  registry.push(chart);
  return chart;
}

const grid = { color: "#E8EDF3", drawTicks: false };
const noGrid = { display: false };

export function monthlyStacked(canvas, monthly) {
  return make(canvas, {
    type: "bar",
    data: { labels: monthly.months.map(monthShort),
      datasets: monthly.series.map((s) => ({ label: s.segment, data: s.values, backgroundColor: s.color, borderWidth: 0, stack: "a" })) },
    options: { responsive: true, maintainAspectRatio: false, interaction: { mode: "index", intersect: false },
      plugins: { legend: { position: "bottom" }, tooltip: { callbacks: { label: (c) => `${c.dataset.label}: ${money(c.parsed.y)}` } } },
      scales: { x: { stacked: true, grid: noGrid }, y: { stacked: true, grid, border: { display: false }, ticks: { callback: (v) => money(v, true) } } } },
  });
}

export function radar(canvas, data) {
  return make(canvas, {
    type: "radar",
    data: { labels: data.axes, datasets: data.series.map((s) => ({ label: s.segment, data: s.values, borderColor: s.color,
      backgroundColor: s.color + "1F", borderWidth: 2, pointRadius: 2, pointBackgroundColor: s.color })) },
    options: { responsive: true, maintainAspectRatio: false,
      plugins: { legend: { position: "bottom" } },
      scales: { r: { min: 0, max: 100, ticks: { display: false, stepSize: 25 }, grid: { color: "#E3E9F0" }, angleLines: { color: "#E3E9F0" },
        pointLabels: { font: { size: 12, weight: "500" }, color: "#15202E" } } } },
  });
}

export function scatter(canvas, map) {
  return make(canvas, {
    type: "scatter",
    data: { datasets: map.groups.map((g) => ({ label: g.segment, data: g.points.map(([x, y]) => ({ x, y })),
      backgroundColor: g.color + "B3", borderColor: g.color, pointRadius: 2.6, pointHoverRadius: 4 })) },
    options: { responsive: true, maintainAspectRatio: false,
      plugins: { legend: { position: "bottom" }, tooltip: { callbacks: { label: (c) => c.dataset.label } } },
      scales: { x: { grid: noGrid, ticks: { display: false }, border: { display: false } },
                y: { grid: noGrid, ticks: { display: false }, border: { display: false } } } },
  });
}

export function shareBars(canvas, rows, color, horizontal = true) {
  const value = { grid: horizontal ? { color: "#E8EDF3", drawTicks: false } : noGrid, border: { display: false },
    beginAtZero: true, ticks: { callback: (v) => v + "%" } };
  const index = { type: "category", grid: noGrid, border: { display: false } };
  return make(canvas, {
    type: "bar",
    data: { labels: rows.map((r) => r.label), datasets: [{ data: rows.map((r) => +(r.share * 100).toFixed(1)),
      backgroundColor: color, borderRadius: 2, maxBarThickness: 26 }] },
    options: { indexAxis: horizontal ? "y" : "x", responsive: true, maintainAspectRatio: false,
      plugins: { legend: { display: false }, tooltip: { callbacks: { label: (c) => `${c.parsed[horizontal ? "x" : "y"]}%` } } },
      scales: horizontal ? { x: { ...value, type: "linear" }, y: index }
        : { x: index, y: { ...value, type: "linear", grid: { color: "#E8EDF3", drawTicks: false } } } },
  });
}

export function line(canvas, months, values, color) {
  return make(canvas, {
    type: "line",
    data: { labels: months.map(monthShort), datasets: [{ data: values, borderColor: color, backgroundColor: color + "22", fill: true,
      tension: 0.15, borderWidth: 2, pointRadius: 0, pointHoverRadius: 4 }] },
    options: { responsive: true, maintainAspectRatio: false,
      plugins: { legend: { display: false }, tooltip: { callbacks: { label: (c) => money(c.parsed.y) } } },
      scales: { x: { grid: noGrid }, y: { beginAtZero: true, grid, border: { display: false }, ticks: { callback: (v) => money(v, true) } } } },
  });
}

export function flows(canvas, rows) {
  return make(canvas, {
    type: "bar",
    data: { labels: rows.map((r) => r.segment), datasets: [
      { label: "Joined", data: rows.map((r) => r.inflow), backgroundColor: "#0E7C66", borderRadius: 2 },
      { label: "Left", data: rows.map((r) => -r.outflow), backgroundColor: "#B8344D", borderRadius: 2 } ] },
    options: { indexAxis: "y", responsive: true, maintainAspectRatio: false,
      plugins: { legend: { position: "bottom" }, tooltip: { callbacks: { label: (c) => `${c.dataset.label}: ${Math.abs(c.parsed.x).toLocaleString()}` } } },
      scales: { x: { stacked: true, grid, border: { display: false }, ticks: { callback: (v) => Math.abs(v).toLocaleString() } },
                y: { stacked: true, grid: noGrid } } },
  });
}
