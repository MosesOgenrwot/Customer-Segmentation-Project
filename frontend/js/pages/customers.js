import { api, qs } from "../api.js";
import { esc, money, money2, int, pct, dateLong, icons } from "../util.js";
import { line } from "../charts.js";

const state = { search: "", segment: "", sort: "monetary", order: "desc", page: 1 };
let segmentsCache = null;

export async function render({ root, filters, config }) {
  segmentsCache = config.segments;
  root.innerHTML = `
  <section class="panel">
    <div class="toolbar">
      <div class="grow"><input type="search" id="q" placeholder="Search by name or customer ID" aria-label="Search customers" value="${esc(state.search)}"></div>
      <select id="seg" aria-label="Segment"><option value="">All segments</option>${config.segments.map((s) => `<option ${s.name === state.segment ? "selected" : ""}>${esc(s.name)}</option>`).join("")}</select>
      <a class="btn secondary" id="export" href="#">${icons.download}Export CSV</a>
    </div>
    <div class="table-wrap" id="tbl"><div class="loading">Loading customers</div></div>
    <div class="pager" id="pager"></div>
  </section>`;
  const q = root.querySelector("#q");
  let timer;
  q.addEventListener("input", () => { clearTimeout(timer); timer = setTimeout(() => { state.search = q.value; state.page = 1; load(root, filters); }, 250); });
  root.querySelector("#seg").addEventListener("change", (e) => { state.segment = e.target.value; state.page = 1; load(root, filters); });
  root.querySelector("#export").addEventListener("click", async (e) => {
    e.preventDefault();
    const res = await api("/dashboard/customers/export" + qs({ ...filters, search: state.search, segment: state.segment, sort: state.sort, order: state.order }), { raw: true });
    const url = URL.createObjectURL(await res.blob());
    const a = Object.assign(document.createElement("a"), { href: url, download: "customer_segments.csv" });
    document.body.appendChild(a); a.click(); a.remove(); URL.revokeObjectURL(url);
  });
  await load(root, filters);
}

async function load(root, filters) {
  const d = await api("/dashboard/customers" + qs({ ...filters, search: state.search, segment: state.segment, sort: state.sort, order: state.order, page: state.page, page_size: 20 }));
  const th = (key, label, right) => `<th class="${right ? "r" : ""}" aria-sort="${state.sort === key ? (state.order === "asc" ? "ascending" : "descending") : "none"}"><button data-sort="${key}">${label}${state.sort === key ? (state.order === "asc" ? " (asc)" : " (desc)") : ""}</button></th>`;
  const body = d.rows.length ? d.rows.map((r) => `<tr class="click" data-id="${esc(r.customer_id)}">
      <td>${esc(r.name || "-")}<div style="color:var(--muted);font-size:12.5px">${esc(r.customer_id)}</div></td>
      <td><span class="chip"><i style="background:${r.color}"></i>${esc(r.segment)}</span></td><td>${esc(r.region)}</td>
      <td class="r num">${money(r.monetary)}</td><td class="r num">${r.frequency}</td><td class="r num">${money2(r.avg_order_value)}</td>
      <td class="r num">${r.recency_days}</td><td>${dateLong(r.last_order_date)}</td></tr>`).join("")
    : `<tr><td colspan="8"><div class="empty"><h2>No customers found</h2><p>Try a different name or clear the segment filter.</p></div></td></tr>`;
  root.querySelector("#tbl").innerHTML = `<table class="data"><thead><tr>${th("full_name", "Customer")}${th("segment", "Segment")}${th("region", "Region")}${th("monetary", "Lifetime spend", true)}${th("frequency", "Orders", true)}${th("avg_order_value", "Avg order", true)}${th("recency_days", "Days since order", true)}${th("last_order_date", "Last order")}</tr></thead><tbody>${body}</tbody></table>`;
  const pages = Math.max(1, Math.ceil(d.total / d.page_size));
  root.querySelector("#pager").innerHTML = `<span>${int(d.total)} customers. Page ${d.page} of ${pages}.</span><span class="btns"><button id="prev" ${d.page <= 1 ? "disabled" : ""}>Previous</button><button id="next" ${d.page >= pages ? "disabled" : ""}>Next</button></span>`;
  root.querySelectorAll("th button").forEach((b) => b.addEventListener("click", () => {
    const key = b.dataset.sort; if (state.sort === key) state.order = state.order === "asc" ? "desc" : "asc"; else { state.sort = key; state.order = "desc"; }
    state.page = 1; load(root, filters);
  }));
  root.querySelectorAll("tr.click").forEach((tr) => tr.addEventListener("click", () => window.dispatchEvent(new CustomEvent("open-customer", { detail: tr.dataset.id }))));
  root.querySelector("#prev").addEventListener("click", () => { state.page--; load(root, filters); });
  root.querySelector("#next").addEventListener("click", () => { state.page++; load(root, filters); });
}

export async function openDrawer(id) {
  const d = await api(`/dashboard/customers/${encodeURIComponent(id)}`);
  const m = d.metrics, p = d.profile;
  const host = document.createElement("div");
  host.innerHTML = `<div class="scrim"></div><aside class="drawer" role="dialog" aria-modal="true" aria-label="Customer detail" style="--c:${d.color}">
    <div class="drawer-head"><div><h2>${esc(d.name || d.customer_id)}</h2><div class="id">${esc(d.customer_id)}</div>
      <div style="margin-top:8px"><span class="chip"><i style="background:${d.color}"></i>${esc(d.segment)}</span></div></div>
      <button class="close" aria-label="Close">x</button></div>
    <div class="drawer-body">
      <div class="callout" style="--c:${d.color}"><b>Recommended action.</b> ${esc(d.action)}</div>
      <div><div class="h3">Purchase behaviour</div><div class="dl">
        <div><div class="k">Lifetime spend</div><div class="v">${money2(m.monetary)}</div></div>
        <div><div class="k">Orders</div><div class="v">${m.frequency}</div></div>
        <div><div class="k">Average order value</div><div class="v">${money2(m.avg_order_value)}</div></div>
        <div><div class="k">Days since last order</div><div class="v">${m.recency_days}</div></div>
        <div><div class="k">First order</div><div class="v">${dateLong(m.first_order)}</div></div>
        <div><div class="k">Last order</div><div class="v">${dateLong(m.last_order)}</div></div>
        <div><div class="k">Orders on discount</div><div class="v">${pct(m.discount_share)} average discount</div></div>
        <div><div class="k">Return rate</div><div class="v">${pct(m.return_rate)}</div></div></div></div>
      <div><div class="h3">Spend, last 12 months</div><div class="chart-box short"><canvas id="c-cust"></canvas></div></div>
      <div><div class="h3">Profile</div><div class="dl">
        <div><div class="k">Region</div><div class="v">${esc(p.region)}</div></div>
        <div><div class="k">Acquired through</div><div class="v">${esc(p.acquisition_channel)}</div></div>
        <div><div class="k">Age</div><div class="v">${p.age ?? "-"}</div></div>
        <div><div class="k">Loyalty member</div><div class="v">${p.loyalty_member ? "Yes" : "No"}</div></div></div></div>
      <div><div class="h3">Recent orders</div><div class="table-wrap"><table class="data"><thead><tr><th>Date</th><th>Category</th><th class="r">Amount</th><th></th></tr></thead><tbody>
        ${d.recent_orders.map((o) => `<tr><td>${dateLong(o.date)}</td><td>${esc(o.category)}</td><td class="r num">${money2(o.amount)}</td><td>${o.returned ? "Returned" : o.discount_pct > 0 ? o.discount_pct + "% off" : ""}</td></tr>`).join("")}
      </tbody></table></div></div>
    </div></aside>`;
  document.body.appendChild(host);
  const close = () => host.remove();
  host.querySelector(".scrim").addEventListener("click", close);
  host.querySelector(".close").addEventListener("click", close);
  const onKey = (e) => { if (e.key === "Escape") { close(); document.removeEventListener("keydown", onKey); } };
  document.addEventListener("keydown", onKey);
  host.querySelector(".close").focus();
  line(host.querySelector("#c-cust"), d.monthly.months, d.monthly.values, d.color);
}
