import { api, session, ApiError } from "./api.js";
import { esc, icons, setCurrency, dateLong } from "./util.js";
import { setup as setupCharts, destroyCharts } from "./charts.js";
import * as overview from "./pages/overview.js";
import * as segments from "./pages/segments.js";
import * as customers from "./pages/customers.js";
import * as movement from "./pages/movement.js";
import * as lookup from "./pages/lookup.js";

const app = document.getElementById("app");
const state = { config: null, filters: { region: "", channel: "" } };
const PAGES = [
  { id: "overview", label: "Overview", sub: "Customer base, revenue and what to act on", icon: icons.overview },
  { id: "segments", label: "Segments", sub: "Who each segment is and how to treat them", icon: icons.segments },
  { id: "customers", label: "Customers", sub: "Search, review and export individual customers", icon: icons.customers },
  { id: "movement", label: "Movement", sub: "How customers have shifted between segments", icon: icons.movement },
  { id: "lookup", label: "Segment finder", sub: "Place a customer profile into a segment", icon: icons.lookup },
];

/* ---------- Login ---------- */
function loginArt() {
  const colors = ["#0E7C66", "#2E6FB7", "#6B46C1", "#C98A0C", "#C4531F", "#B8344D", "#6F8097"];
  let seed = 11; const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
  const gauss = () => Math.sqrt(-2 * Math.log(rnd() + 1e-9)) * Math.cos(2 * Math.PI * rnd());
  const centres = [[210, 190], [430, 150], [330, 330], [520, 380], [150, 430], [420, 560], [250, 620]];
  let dots = "";
  centres.forEach(([cx, cy], i) => { for (let k = 0; k < 46; k++) dots += `<circle cx="${(cx + gauss() * 38).toFixed(1)}" cy="${(cy + gauss() * 38).toFixed(1)}" r="${(2 + rnd() * 2.4).toFixed(1)}" fill="${colors[i]}" opacity="${(0.55 + rnd() * 0.4).toFixed(2)}"/>`; });
  return `<svg class="field-art" viewBox="0 0 640 760" preserveAspectRatio="xMidYMid slice" aria-hidden="true">${dots}</svg>`;
}

function showLogin(message = "") {
  destroyCharts();
  app.innerHTML = `<div class="login">
    <div class="login-art">${loginArt()}<div class="name" style="position:relative">Troyreece</div>
      <div class="copy"><h1>Know which customers to keep, grow and win back.</h1><p>Customer segments built from purchase behaviour and refreshed as new orders arrive.</p></div></div>
    <div class="login-form"><form id="lf" novalidate>
      <h2>Sign in</h2><p class="sub">Troyreece Customer Intelligence</p>
      <div class="field"><label for="u">Username</label><input id="u" autocomplete="username" required></div>
      <div class="field"><label for="p">Password</label><input id="p" type="password" autocomplete="current-password" required></div>
      <div class="form-error" id="le" role="alert">${esc(message)}</div>
      <button class="btn" type="submit">Sign in</button></form></div></div>`;
  const form = document.getElementById("lf");
  document.getElementById("u").focus();
  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const err = document.getElementById("le"); err.textContent = "";
    try {
      const r = await api("/auth/login", { method: "POST", body: { username: document.getElementById("u").value, password: document.getElementById("p").value } });
      session.set(r); await start();
    } catch (ex) { err.textContent = ex instanceof ApiError ? ex.message : "The server could not be reached."; }
  });
}

/* ---------- Shell ---------- */
function shell() {
  const s = session.get();
  app.innerHTML = `<div class="shell">
    <aside class="rail"><div class="brand">${icons.mark}<div class="brand-name">Troyreece<br>Customer Intelligence</div><div class="brand-sub">Segmentation</div></div>
      <nav class="nav" aria-label="Main">${PAGES.map((p) => `<a href="#/${p.id}" data-page="${p.id}">${p.icon}<span>${p.label}</span></a>`).join("")}</nav>
      <div class="rail-foot"><div class="who">${esc(s.username)}</div><div class="role">${s.role === "admin" ? "Administrator" : "Analyst"}</div>
        <button id="logout">${icons.logout}Sign out</button></div></aside>
    <main class="main"><header class="topbar"><div><h1 id="title"></h1><div class="sub" id="sub"></div></div>
      <div class="filters" id="filters"></div></header><div class="content" id="view"></div></main></div>`;
  document.getElementById("logout").addEventListener("click", () => { session.clear(); showLogin(); });
  const f = state.config;
  document.getElementById("filters").innerHTML = `
    <label for="fr">Region</label><select id="fr"><option value="">All regions</option>${f.regions.map((r) => `<option ${r === state.filters.region ? "selected" : ""}>${esc(r)}</option>`).join("")}</select>
    <label for="fc">Acquired through</label><select id="fc"><option value="">All channels</option>${f.channels.map((r) => `<option ${r === state.filters.channel ? "selected" : ""}>${esc(r)}</option>`).join("")}</select>`;
  const onChange = () => { state.filters.region = document.getElementById("fr").value; state.filters.channel = document.getElementById("fc").value; route(); };
  document.getElementById("fr").addEventListener("change", onChange);
  document.getElementById("fc").addEventListener("change", onChange);
}

/* ---------- Router ---------- */
let token = 0;
async function route() {
  const view = document.getElementById("view");
  if (!view) return;
  const parts = (location.hash.replace(/^#\/?/, "") || "overview").split("/");
  const pageId = PAGES.some((p) => p.id === parts[0]) ? parts[0] : "overview";
  const page = PAGES.find((p) => p.id === pageId);
  const detailName = pageId === "segments" && parts[1] ? decodeURIComponent(parts[1]) : null;

  document.querySelectorAll(".nav a").forEach((a) => a.toggleAttribute("aria-current", a.dataset.page === pageId));
  if (document.querySelector(".nav a[aria-current]")) document.querySelector(".nav a[aria-current]").setAttribute("aria-current", "page");
  document.getElementById("title").textContent = detailName || page.label;
  document.getElementById("sub").textContent = detailName ? "Segment profile" : `${page.sub}. Data as of ${dateLong(state.config.as_of)}.`;
  document.title = `${detailName || page.label} - Troyreece Customer Intelligence`;
  document.getElementById("filters").classList.toggle("hidden", pageId === "lookup");

  const mine = ++token;
  destroyCharts();
  // Each navigation gets its own container, so a slow response from an earlier page can never
  // overwrite the page the user is looking at now.
  const holder = document.createElement("div");
  holder.innerHTML = `<div class="loading">Loading</div>`;
  view.replaceChildren(holder);
  try {
    const mod = { overview, segments, customers, movement, lookup }[pageId];
    const fn = detailName ? mod.renderDetail : mod.render;
    await fn({ root: holder, filters: state.filters, config: state.config, name: detailName });
  } catch (ex) {
    if (mine !== token) return;
    holder.innerHTML = `<div class="panel error"><h2>This page could not be loaded</h2><p>${esc(ex.message)}</p></div>`;
  }
}

/* ---------- Start ---------- */
async function start() {
  const s = session.get();
  if (!s) return showLogin();
  try {
    state.config = await api("/dashboard/config");
  } catch (ex) {
    if (ex.status === 401) return showLogin("Your session has ended. Sign in again.");
    app.innerHTML = `<div class="panel error" style="margin:15vh auto;max-width:520px"><h2>Segments are being prepared</h2><p>${esc(ex.message)} Refresh this page in a minute.</p></div>`;
    return;
  }
  setCurrency(state.config.currency);
  setupCharts();
  shell();
  route();
}

window.addEventListener("hashchange", route);
window.addEventListener("session-expired", () => showLogin("Your session has ended. Sign in again."));
window.addEventListener("open-customer", (e) => customers.openDrawer(e.detail));
start();
