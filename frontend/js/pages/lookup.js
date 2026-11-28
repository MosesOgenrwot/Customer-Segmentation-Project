import { api } from "../api.js";
import { esc } from "../util.js";

export async function render({ root }) {
  root.innerHTML = `
  <div class="grid g-2">
    <section class="panel"><div class="panel-head"><h2>Find the segment for a customer profile</h2></div>
      <div class="panel-body"><form id="f" novalidate>
        <div class="field"><label for="r">Days since last order</label><input id="r" type="number" min="0" value="20" required></div>
        <div class="field"><label for="n">Number of orders</label><input id="n" type="number" min="1" value="8" required></div>
        <div class="field"><label for="m">Total spend</label><input id="m" type="number" min="0" value="900" required><span class="hint">Lifetime spend in the reporting currency, net of returns.</span></div>
        <div class="field"><label for="t">Days since first order</label><input id="t" type="number" min="0" placeholder="Optional"></div>
        <div class="field"><label for="d">Average discount used</label><input id="d" type="number" min="0" max="100" placeholder="Optional, percent"></div>
        <div id="err" class="form-error" role="alert"></div>
        <button class="btn" type="submit">Find segment</button></form></div></section>
    <section class="panel" id="out"><div class="empty"><h2>Result</h2><p>Enter a customer profile to see which segment fits and what to do next.</p></div></section>
  </div>`;
  root.querySelector("#f").addEventListener("submit", async (e) => {
    e.preventDefault();
    const v = (id) => { const x = root.querySelector(id).value; return x === "" ? null : Number(x); };
    const body = { recency_days: v("#r"), frequency: v("#n"), monetary: v("#m") };
    if (v("#t") !== null) body.tenure_days = v("#t");
    if (v("#d") !== null) body.discount_share = v("#d") / 100;
    const err = root.querySelector("#err"); err.textContent = "";
    if (body.recency_days === null || body.frequency === null || body.monetary === null) { err.textContent = "Enter days since last order, number of orders and total spend."; return; }
    try {
      const r = await api("/dashboard/lookup", { method: "POST", body });
      root.querySelector("#out").innerHTML = `<div class="result" style="--c:${r.color}"><h3>${esc(r.segment)}</h3><p style="color:var(--muted);margin:6px 0 16px">${esc(r.description)}</p><div class="callout" style="--c:${r.color}"><b>Recommended action.</b> ${esc(r.action)}</div></div>`;
    } catch (ex) { err.textContent = ex.message; }
  });
}
