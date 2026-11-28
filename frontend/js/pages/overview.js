import { api, qs } from "../api.js";
import { esc, money, int, pct, dateLong } from "../util.js";
import { monthlyStacked } from "../charts.js";

export async function render({ root, filters }) {
  const d = await api("/dashboard/overview" + qs(filters));
  if (d.empty) { root.innerHTML = `<div class="panel empty"><h2>No customers match these filters</h2><p>Clear a filter to see results.</p></div>`; return; }
  const k = d.kpis;
  const change = k.revenue_90d_change;
  const delta = change === null ? "" : `<span class="${change >= 0 ? "up" : "down"}">${change >= 0 ? "Up" : "Down"} ${pct(Math.abs(change))}</span> on previous 90 days`;

  const bar = (key) => d.mix.map((m) => `<i style="background:${m.color}" data-w="${(m[key] * 100).toFixed(2)}" title="${esc(m.segment)}: ${pct(m[key], 1)}">${m[key] >= 0.07 ? pct(m[key]) : ""}</i>`).join("");
  const avgRev = k.revenue_per_customer;
  const legend = d.mix.map((m) => `<tr>
      <td><span class="sw" style="background:${m.color}"></span><a href="#/segments/${encodeURIComponent(m.segment)}">${esc(m.segment)}</a></td>
      <td class="num">${int(m.customers)}</td><td class="num">${pct(m.customer_share, 1)}</td>
      <td class="num">${pct(m.revenue_share, 1)}</td><td class="num">${money(m.avg_spend)}</td>
      <td class="num">${(m.avg_spend / avgRev).toFixed(1)}x</td></tr>`).join("");

  root.innerHTML = `
  <div class="stack">
    <section class="panel hero">
      <div class="hero-main">
        <h2>Where revenue comes from</h2>
        <p class="note">Share of customers compared with share of lifetime revenue, by segment.</p>
        <div class="bars">
          <span class="lbl">Customers</span><div class="bar" id="bar-c">${bar("customer_share")}</div>
          <span class="lbl">Revenue</span><div class="bar" id="bar-r">${bar("revenue_share")}</div>
        </div>
        <table class="legend">
          <thead><tr><th>Segment</th><th>Customers</th><th>Share</th><th>Revenue share</th><th>Avg lifetime spend</th><th>vs average</th></tr></thead>
          <tbody>${legend}</tbody>
        </table>
      </div>
      <aside class="hero-side">
        <h2>Key findings</h2>
        <ul class="findings">${d.insights.map((t) => `<li>${esc(t)}</li>`).join("")}</ul>
      </aside>
    </section>

    <section class="panel kpis" aria-label="Key metrics">
      <div class="kpi"><div class="k">Customers</div><div class="v">${int(k.customers)}</div><div class="d">${int(k.active_90d)} bought in the last 90 days</div></div>
      <div class="kpi"><div class="k">Lifetime revenue</div><div class="v">${money(k.revenue, true)}</div><div class="d">${money(k.revenue_per_customer)} per customer</div></div>
      <div class="kpi"><div class="k">Revenue, last 90 days</div><div class="v">${money(k.revenue_90d, true)}</div><div class="d">${delta}</div></div>
      <div class="kpi"><div class="k">Average order value</div><div class="v">${money(k.avg_order_value)}</div><div class="d">Excludes returned orders</div></div>
      <div class="kpi"><div class="k">Repeat customers</div><div class="v">${pct(k.repeat_rate)}</div><div class="d">Placed more than one order</div></div>
    </section>

    <section class="panel">
      <div class="panel-head"><h2>Monthly revenue by segment</h2><span class="note">Last 18 complete months, net of returns. Data as of ${dateLong(d.as_of)}.</span></div>
      <div class="panel-body"><div class="chart-box tall"><canvas id="c-monthly" role="img" aria-label="Monthly revenue by segment"></canvas></div></div>
    </section>
  </div>`;

  monthlyStacked(root.querySelector("#c-monthly"), d.monthly);
  requestAnimationFrame(() => requestAnimationFrame(() => {
    root.querySelectorAll(".bar > i").forEach((el) => { el.style.width = el.dataset.w + "%"; });
  }));
}
