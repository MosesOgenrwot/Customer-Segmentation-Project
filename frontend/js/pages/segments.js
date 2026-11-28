import { api, qs } from "../api.js";
import { esc, money, int, pct, dec } from "../util.js";
import { radar, scatter, shareBars, line } from "../charts.js";

export async function render({ root, filters }) {
  const [d, map] = await Promise.all([api("/dashboard/segments" + qs(filters)), api("/dashboard/map" + qs(filters))]);
  if (d.empty) { root.innerHTML = `<div class="panel empty"><h2>No customers match these filters</h2><p>Clear a filter to see results.</p></div>`; return; }
  const rows = d.segments.map((s) => `
    <article class="panel seg" style="--c:${s.color}">
      <div><h3><a href="#/segments/${encodeURIComponent(s.segment)}">${esc(s.segment)}</a></h3><p>${esc(s.description)}</p></div>
      <div class="m"><div class="k">Customers</div><div class="v">${int(s.customers)}</div><div class="k">${pct(s.customer_share, 1)} of base</div></div>
      <div class="m"><div class="k">Revenue share</div><div class="v">${pct(s.revenue_share, 1)}</div><div class="k">${money(s.revenue, true)}</div></div>
      <div class="m"><div class="k">Avg lifetime spend</div><div class="v">${money(s.avg_spend)}</div><div class="k">${money(s.avg_order_value)} per order</div></div>
      <div class="m"><div class="k">Days since last order</div><div class="v">${int(s.avg_recency)}</div><div class="k">on average</div></div>
      <div class="m"><div class="k">Orders</div><div class="v">${dec(s.avg_frequency)}</div><div class="k">${pct(s.discount_share)} discounted</div></div>
      <div class="act"><b>Recommended action.</b> ${esc(s.action)}</div>
    </article>`).join("");
  root.innerHTML = `
  <div class="stack">
    <div class="grid g-12">
      <section class="panel"><div class="panel-head"><h2>Segment profiles</h2><span class="note">Relative strength on six measures</span></div>
        <div class="panel-body"><div class="chart-box tall"><canvas id="c-radar" role="img" aria-label="Segment profile comparison"></canvas></div></div></section>
      <section class="panel"><div class="panel-head"><h2>Customer map</h2><span class="note">Each point is a customer. Closer points behave more alike.</span></div>
        <div class="panel-body"><div class="chart-box tall"><canvas id="c-map" role="img" aria-label="Customer map by segment"></canvas></div></div></section>
    </div>
    <div class="ledger">${rows}</div>
  </div>`;
  radar(root.querySelector("#c-radar"), d.radar);
  scatter(root.querySelector("#c-map"), map);
}

export async function renderDetail({ root, filters, name }) {
  const d = await api(`/dashboard/segments/${encodeURIComponent(name)}` + qs(filters));
  if (d.empty) { root.innerHTML = `<p><a href="#/segments">Back to segments</a></p><div class="panel empty"><h2>No ${esc(name)} customers match these filters</h2></div>`; return; }
  const s = d.summary;
  root.innerHTML = `
  <div class="stack">
    <p><a href="#/segments">Back to all segments</a></p>
    <section class="panel seg" style="--c:${d.color}; grid-template-columns: minmax(0,1.6fr) repeat(4, minmax(0,.6fr));">
      <div><h3>${esc(d.segment)}</h3><p>${esc(d.description)}</p></div>
      <div class="m"><div class="k">Customers</div><div class="v">${int(d.customers)}</div></div>
      <div class="m"><div class="k">Avg lifetime spend</div><div class="v">${money(s.avg_spend)}</div></div>
      <div class="m"><div class="k">Days since last order</div><div class="v">${int(s.avg_recency)}</div></div>
      <div class="m"><div class="k">Loyalty members</div><div class="v">${pct(s.loyalty_share)}</div></div>
      <div class="act"><b>Recommended action.</b> ${esc(d.action)}</div>
    </section>
    <div class="grid g-2">
      <section class="panel"><div class="panel-head"><h2>Revenue over time</h2></div><div class="panel-body"><div class="chart-box short"><canvas id="c-trend"></canvas></div></div></section>
      <section class="panel"><div class="panel-head"><h2>Revenue by category</h2></div><div class="panel-body"><div class="chart-box short"><canvas id="c-cat"></canvas></div></div></section>
      <section class="panel"><div class="panel-head"><h2>Age profile</h2><span class="note">Average age ${s.avg_age ?? "-"}</span></div><div class="panel-body"><div class="chart-box short"><canvas id="c-age"></canvas></div></div></section>
      <section class="panel"><div class="panel-head"><h2>Regions</h2></div><div class="panel-body"><div class="chart-box short"><canvas id="c-reg"></canvas></div></div></section>
      <section class="panel"><div class="panel-head"><h2>How they were acquired</h2></div><div class="panel-body"><div class="chart-box short"><canvas id="c-acq"></canvas></div></div></section>
      <section class="panel"><div class="panel-head"><h2>Where they order</h2></div><div class="panel-body"><div class="chart-box short"><canvas id="c-chan"></canvas></div></div></section>
    </div>
    <section class="panel"><div class="panel-head"><h2>Highest-value customers in this segment</h2></div>
      <div class="table-wrap"><table class="data"><thead><tr><th>Customer</th><th>ID</th><th class="r">Lifetime spend</th><th class="r">Orders</th><th class="r">Days since last order</th></tr></thead><tbody>
      ${d.top_customers.map((c) => `<tr class="click" data-id="${esc(c.customer_id)}"><td>${esc(c.name || "-")}</td><td>${esc(c.customer_id)}</td><td class="r num">${money(c.monetary)}</td><td class="r num">${c.frequency}</td><td class="r num">${c.recency_days}</td></tr>`).join("")}
      </tbody></table></div></section>
  </div>`;
  line(root.querySelector("#c-trend"), d.monthly.months, d.monthly.values, d.color);
  shareBars(root.querySelector("#c-cat"), d.categories, d.color);
  shareBars(root.querySelector("#c-age"), d.age, d.color, false);
  shareBars(root.querySelector("#c-reg"), d.regions, d.color);
  shareBars(root.querySelector("#c-acq"), d.acquisition, d.color);
  shareBars(root.querySelector("#c-chan"), d.order_channels, d.color);
  root.querySelectorAll("tr.click").forEach((tr) => tr.addEventListener("click", () => window.dispatchEvent(new CustomEvent("open-customer", { detail: tr.dataset.id }))));
}
