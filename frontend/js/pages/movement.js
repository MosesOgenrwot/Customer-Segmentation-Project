import { api, qs } from "../api.js";
import { esc, int, dateLong } from "../util.js";
import { flows } from "../charts.js";

export async function render({ root, filters }) {
  const d = await api("/dashboard/movement" + qs(filters));
  if (!d.available) {
    root.innerHTML = `<div class="panel empty"><h2>No earlier segmentation to compare with</h2><p>Segment movement appears after the customer base has been re-segmented at least once.</p></div>`;
    return;
  }
  const max = Math.max(...d.matrix.flat(), 1);
  const head = d.cols.map((c) => `<th><span class="sw" style="background:${d.colors[c]}"></span>${esc(c)}</th>`).join("");
  const body = d.rows.map((r, i) => `<tr><th class="row">${d.colors[r] ? `<span class="sw" style="background:${d.colors[r]}"></span>` : ""}${esc(r)}</th>${d.matrix[i].map((v, j) => {
    const a = v === 0 ? 0 : 0.1 + 0.8 * Math.sqrt(v / max);
    const same = d.rows[i] === d.cols[j];
    return `<td style="background:rgba(15,34,54,${a.toFixed(2)});color:${a > 0.5 ? "#fff" : "#15202E"};${same ? "outline:1px solid #0F2236;outline-offset:-1px;" : ""}">${v ? int(v) : ""}</td>`;
  }).join("")}</tr>`).join("");
  const s = d.summary;
  root.innerHTML = `
  <div class="stack">
    <section class="panel kpis" style="grid-template-columns:repeat(4,minmax(0,1fr))">
      <div class="kpi"><div class="k">Stayed in segment</div><div class="v">${int(s.stayed)}</div></div>
      <div class="kpi"><div class="k">Moved up</div><div class="v up">${int(s.improved)}</div><div class="d">Toward a more valuable segment</div></div>
      <div class="kpi"><div class="k">Moved down</div><div class="v down">${int(s.declined)}</div><div class="d">Toward a less valuable segment</div></div>
      <div class="kpi"><div class="k">New customers</div><div class="v">${int(s.new_customers)}</div><div class="d">Not in the earlier view</div></div>
    </section>
    <div class="grid g-21">
      <section class="panel"><div class="panel-head"><h2>Where customers moved</h2><span class="note">Rows show the earlier segment (${dateLong(d.previous_as_of)}), columns the current one (${dateLong(d.current_as_of)}).</span></div>
        <div class="panel-body table-wrap"><table class="heat"><thead><tr><th></th>${head}</tr></thead><tbody>${body}</tbody></table></div></section>
      <section class="panel"><div class="panel-head"><h2>Customers joining and leaving</h2></div>
        <div class="panel-body"><div class="chart-box tall"><canvas id="c-flow"></canvas></div></div></section>
    </div>
  </div>`;
  flows(root.querySelector("#c-flow"), d.flows);
}
