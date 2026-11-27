import * as E from "./engine.js";
import { startScanner } from "./scanner.js";

const DATA = "data/web/";
const $ = (id) => document.getElementById(id);
const EXAMPLES = [
  ["03424607", "Kit Kat"],
  ["0040000424314", "Snickers"],
  ["0070074676081", "Pedialyte"],
  ["04965802", "Diet Coke"],
  ["0052000135176", "Gatorade"],
  ["0044000060237", "Oreo"],
];
const ICONS = { eligible: "&#10003;", restricted: "&#10005;", needs_human_check: "?" };
const VERIFY_LABEL = { transcribed: "state text", assumed: "assumed definition", untranscribed: "not transcribed" };

const store = {
  get(k) {
    try { return localStorage.getItem(k); } catch { return null; }
  },
  set(k, v) {
    try { localStorage.setItem(k, v); } catch { /* private mode */ }
  },
};

let rules = null;
let manifest = null;
let mode = store.get("snap-rules:mode") === "shopper" ? "shopper" : "cashier";
let stopScan = null;
let last = null;
const shardCache = new Map();

function esc(s) {
  return String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
}

async function loadJson(path) {
  const r = await fetch(path, { cache: "no-cache" });
  if (!r.ok) throw new Error(`${path}: HTTP ${r.status}`);
  return r.json();
}

async function findRecord(code) {
  for (const key of E.candidates(code)) {
    const shard = E.shardOf(key, manifest.shard_digits);
    if (manifest.shard_names && !manifest.shard_names.includes(shard)) continue;
    if (!shardCache.has(shard)) {
      shardCache.set(shard, loadJson(`${DATA}products/${shard}.json`).catch(() => ({})));
    }
    const recs = await shardCache.get(shard);
    if (recs[key]) return { key, rec: recs[key] };
  }
  return null;
}

function onDate() {
  return $("on").value || E.todayIso();
}

function stateLabel(code, on) {
  const st = E.stateStatus(rules, code, on);
  const name = E.getState(rules, code).name;
  return { st, name };
}

function fillStates() {
  const sel = $("state");
  const on = onDate();
  const current = sel.value || new URLSearchParams(location.search).get("state") || store.get("snap-rules:state") || "ID";
  const groups = { active: [], upcoming: [], other: [] };
  for (const code of Object.keys(rules.state_names).sort((a, b) => rules.state_names[a].localeCompare(rules.state_names[b]))) {
    const { st, name } = stateLabel(code, on);
    const bucket = st === "active" ? "active" : st === "upcoming" ? "upcoming" : "other";
    groups[bucket].push([code, name]);
  }
  const labels = { active: "Restrictions in effect", upcoming: "Restrictions starting soon", other: "No state restriction in effect" };
  sel.innerHTML = Object.entries(groups)
    .filter(([, list]) => list.length)
    .map(([g, list]) => `<optgroup label="${labels[g]}">${list.map(([c, n]) => `<option value="${c}">${esc(n)}</option>`).join("")}</optgroup>`)
    .join("");
  sel.value = rules.state_names[current.toUpperCase()] ? current.toUpperCase() : "ID";
  describeState();
}

function describeState() {
  const code = $("state").value;
  const on = onDate();
  const st = E.getState(rules, code);
  const active = st.rules.filter((r) => E.appliesOn(r, on)).map((r) => r.title.toLowerCase());
  const upcoming = st.rules.filter((r) => E.statusOn(r, on) === "upcoming");
  let text = active.length ? `In effect: ${active.join(", ")}.` : "No state food restriction in effect; federal SNAP rules only.";
  if (upcoming.length) {
    text += " Coming: " + upcoming.map((r) => `${r.title.toLowerCase()} on ${E.dateText(r.effective, r.effective_exact)}`).join("; ") + ".";
  }
  $("state-status").textContent = text;
  $("sheet-link").href = `cheatsheet.html?state=${code}`;
}

function setMode(m) {
  mode = m;
  store.set("snap-rules:mode", m);
  $("mode-cashier").setAttribute("aria-pressed", String(m === "cashier"));
  $("mode-shopper").setAttribute("aria-pressed", String(m === "shopper"));
  if (last) render(last);
}

function reasonItem(r) {
  const cls = r.code === "?" || r.text.includes("That call depends") ? "q" : r.code;
  const badge = r.verification && r.verification !== "transcribed" ? `<span class="badge ${esc(r.verification)}">${esc(VERIFY_LABEL[r.verification] || r.verification)}</span>` : "";
  const src = r.citation_url ? `<div class="src">Source: <a href="${esc(r.citation_url)}" target="_blank" rel="noopener">${esc(r.citation_title)}</a></div>` : "";
  return `<li class="${esc(cls)}"><span class="rtitle">${esc(r.title)}</span>${badge}<div>${esc(r.text)}</div>${src}</li>`;
}

function render(ctx) {
  last = ctx;
  const { v, info, rec } = ctx;
  const reasons = E.mainReasons(v);
  const others = v.status === E.ELIGIBLE ? [] : v.status === E.RESTRICTED ? v.check : [];
  const name = rec ? rec.n || "(no name in the data)" : "";
  const product = rec
    ? `<div class="product">${esc(name)} <small>${esc(rec.b || "")}${rec.q ? " · " + esc(rec.q) : ""}</small></div>`
    : `<div class="product">Barcode ${esc(info.input)} <small>${esc(info.format)}</small></div>`;
  const sub = `${esc(v.state_name)} · as of ${esc(E.dateText(v.on))} · barcode ${esc(ctx.key || info.input)}`;
  const noReasons = v.status === E.ELIGIBLE && !reasons.length
    ? `<p>${esc(v.notes[0] || "Not in any category your state restricts.")}</p>`
    : "";
  const notes = v.notes.filter((n) => !(noReasons && n === v.notes[0]));
  const checkHint = info.checkOk ? "" : `<p class="msg">The check digit doesn't match. The barcode may be mistyped.</p>`;
  const notFound = v.notFound
    ? `<p>${manifest.source === "sample" ? `This demo is loaded with ${manifest.count} common products. ` : ""}Check the package against your state's rules, and help by reporting it.</p>
       <div class="actions"><button type="button" class="secondary" id="off-btn">Look up name on Open Food Facts</button></div>
       <p class="msg" id="off-msg"></p>`
    : "";
  const shown = reasons.map((r) => r.text).join(" ");
  const issue = E.issueUrl(rules.repo, { upc: ctx.key || info.input, state: v.state, name, status: v.status, reason: shown });
  $("result").innerHTML = `
    <article class="verdict ${v.status}">
      <div class="head">
        <div class="icon" aria-hidden="true">${ICONS[v.status]}</div>
        <div><h2>${esc(E.HEADLINES[mode][v.status])}</h2><div class="sub">${sub}</div></div>
      </div>
      <div class="body">
        ${product}
        ${checkHint}
        ${noReasons}
        ${reasons.length ? `<ul class="reasons">${reasons.map(reasonItem).join("")}</ul>` : ""}
        ${others.length ? `<p class="msg">Also unclear:</p><ul class="reasons">${others.map(reasonItem).join("")}</ul>` : ""}
        ${notFound}
        ${notes.length ? `<ul class="notes">${notes.map((n) => `<li>${esc(n)}</li>`).join("")}</ul>` : ""}
        <div class="actions">
          <a class="btn secondary" href="${esc(issue)}" target="_blank" rel="noopener">${v.notFound ? "Report missing product" : "Missing or wrong? Report it"}</a>
          <a class="btn secondary" href="cheatsheet.html?state=${esc(v.state)}">Cheat sheet for ${esc(v.state_name)}</a>
        </div>
      </div>
    </article>`;
  const off = $("off-btn");
  if (off) off.addEventListener("click", () => lookupOff(info.input));
}

async function lookupOff(code) {
  const msg = $("off-msg");
  msg.textContent = "Asking Open Food Facts…";
  try {
    const r = await fetch(`https://world.openfoodfacts.org/api/v2/product/${encodeURIComponent(code)}.json?fields=product_name,brands,quantity`);
    const d = await r.json();
    if (d.status === 1 && d.product) {
      const p = d.product;
      msg.textContent = `Open Food Facts lists this as: ${[p.product_name, p.brands, p.quantity].filter(Boolean).join(" · ") || "a product with no name"}. It isn't in this dataset's build yet, so there is no verdict.`;
    } else {
      msg.textContent = "Open Food Facts doesn't know this barcode either. You can add it at world.openfoodfacts.org.";
    }
  } catch {
    msg.textContent = "Couldn't reach Open Food Facts.";
  }
}

async function check(code) {
  const info = E.describe(code);
  const state = $("state").value;
  const on = onDate();
  if (!info.key) {
    $("result").innerHTML = `<div class="card"><p>That doesn't look like a UPC or EAN barcode (8, 12 or 13 digits).</p></div>`;
    return;
  }
  const found = await findRecord(code);
  const v = found ? E.evaluate(found.rec.f, rules, state, on) : E.notFoundVerdict(info.input, rules, state, on);
  render({ v, info, rec: found?.rec, key: found?.key });
  const url = new URL(location.href);
  url.searchParams.set("upc", info.input);
  url.searchParams.set("state", state);
  history.replaceState(null, "", url);
}

async function toggleScan() {
  if (stopScan) {
    stopScan();
    stopScan = null;
    $("video-wrap").classList.remove("on");
    $("scan-msg").textContent = "";
    return;
  }
  $("video-wrap").classList.add("on");
  try {
    stopScan = await startScanner($("video"), (code) => {
      stopScan = null;
      $("video-wrap").classList.remove("on");
      $("scan-msg").textContent = `Scanned ${code}`;
      $("upc").value = code;
      check(code);
    }, (m) => ($("scan-msg").textContent = m));
  } catch (err) {
    $("video-wrap").classList.remove("on");
    stopScan = null;
    $("scan-msg").textContent = err && err.name === "NotAllowedError" ? "Camera permission was denied. Type the barcode instead." : String(err.message || err);
  }
}

async function init() {
  try {
    [rules, manifest] = await Promise.all([loadJson(`${DATA}rules.json`), loadJson(`${DATA}manifest.json`)]);
  } catch (err) {
    $("result").innerHTML = `<div class="card"><p>Couldn't load the rules data (${esc(err.message)}). If you opened this file directly, serve the folder instead: <code>python -m http.server</code>.</p></div>`;
    return;
  }
  $("on").value = E.todayIso();
  $("data-line").textContent = `Rules v${rules.version}, sources checked ${E.dateText(rules.sources_checked)}. Dataset: ${manifest.source === "sample" ? `demo sample of ${manifest.count} products` : `${manifest.count.toLocaleString()} products from Open Food Facts`}${manifest.built ? `, built ${E.dateText(manifest.built)}` : ""}.`;
  $("repo-link").href = `https://github.com/${rules.repo}`;
  fillStates();
  setMode(mode);
  $("examples").innerHTML = "<span class=\"msg\" style=\"margin:0;align-self:center\">Try:</span>" +
    EXAMPLES.map(([c, n]) => `<button type="button" class="chip" data-upc="${c}">${esc(n)}</button>`).join("");
  $("examples").addEventListener("click", (e) => {
    const b = e.target.closest("button[data-upc]");
    if (!b) return;
    $("upc").value = b.dataset.upc;
    check(b.dataset.upc);
  });
  $("state").addEventListener("change", () => {
    store.set("snap-rules:state", $("state").value);
    describeState();
    if ($("upc").value) check($("upc").value);
  });
  $("on").addEventListener("change", () => {
    fillStates();
    if ($("upc").value) check($("upc").value);
  });
  $("lookup").addEventListener("submit", (e) => {
    e.preventDefault();
    check($("upc").value);
  });
  $("scan-btn").addEventListener("click", toggleScan);
  $("stop-scan").addEventListener("click", toggleScan);
  $("mode-cashier").addEventListener("click", () => setMode("cashier"));
  $("mode-shopper").addEventListener("click", () => setMode("shopper"));
  const qs = new URLSearchParams(location.search);
  if (qs.get("upc")) {
    $("upc").value = qs.get("upc");
    check(qs.get("upc"));
  }
}

init();
