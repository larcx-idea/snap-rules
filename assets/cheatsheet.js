import * as E from "./engine.js";

const DATA = "data/web/";
const $ = (id) => document.getElementById(id);
const LABEL = { eligible: "OK", restricted: "NO", needs_human_check: "CHECK" };
const ORDER = { restricted: 0, needs_human_check: 1, eligible: 2 };

function esc(s) {
  return String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
}

async function loadJson(path) {
  const r = await fetch(path, { cache: "no-cache" });
  if (!r.ok) throw new Error(`${path}: HTTP ${r.status}`);
  return r.json();
}

export function buildSheet(rules, examples, code, on) {
  const st = E.getState(rules, code);
  const active = st.rules.filter((r) => E.appliesOn(r, on));
  const upcoming = st.rules.filter((r) => E.statusOn(r, on) === "upcoming");
  const vacated = st.rules.filter((r) => E.statusOn(r, on) === "vacated" && r.effective);
  const ruleBlock = (r) => `
    <section class="rule">
      <h3>${esc(r.title)} <span class="badge ${esc(r.verification)}">${r.verification === "transcribed" ? "state text" : r.verification === "assumed" ? "assumed definition" : "not transcribed"}</span></h3>
      <div class="meta">Since ${esc(E.dateText(r.effective, r.effective_exact))} · ${esc(r.citation.title)}</div>
      <div class="cols">
        <div class="no"><h4>Not allowed</h4><ul>${(r.restricted_examples.length ? r.restricted_examples : ["See state guidance"]).map((x) => `<li>${esc(x)}</li>`).join("")}</ul></div>
        <div class="yes"><h4>Still allowed</h4><ul>${(r.allowed_examples.length ? r.allowed_examples : ["Everything outside this category"]).map((x) => `<li>${esc(x)}</li>`).join("")}</ul></div>
      </div>
      ${r.note ? `<p class="meta" style="margin:8px 0 0">${esc(r.note)}</p>` : ""}
    </section>`;
  const rows = Object.entries(examples)
    .map(([key, rec]) => {
      const v = E.evaluate(rec.f, rules, code, on);
      const why = E.mainReasons(v)[0];
      return { key, rec, v, why: why ? why.text.replace(/ That call depends on wording.*$/, "") : "" };
    })
    .sort((a, b) => ORDER[a.v.status] - ORDER[b.v.status] || a.rec.n.localeCompare(b.rec.n));
  const table = rows.length
    ? `<h2 style="font-size:1.1rem;margin:16px 0 6px">Common items</h2>
       <div class="table-scroll"><table class="items">
         <thead><tr><th>Item</th><th>EBT</th><th>Why</th></tr></thead>
         <tbody>${rows.map(({ rec, v, why }) => `<tr><td>${esc(rec.n)}</td><td class="st ${v.status}">${LABEL[v.status]}</td><td>${esc(why || (v.status === "eligible" ? "Not in a restricted category" : ""))}</td></tr>`).join("")}</tbody>
       </table></div>`
    : "";
  return `
    <h1>SNAP at the register: ${esc(st.name)}</h1>
    <p class="meta">As of ${esc(E.dateText(on))} · rules checked ${esc(E.dateText(rules.sources_checked))} · CHECK means read the package or ask a manager</p>
    ${active.length ? active.map(ruleBlock).join("") : `<section class="rule"><h3>No state food restriction in effect</h3><p class="meta" style="margin:0">Only federal SNAP rules apply.</p></section>`}
    <section class="rule">
      <h3>Never SNAP-eligible anywhere (federal)</h3>
      <div class="cols"><div class="no"><ul><li>Beer, wine, hard seltzer, liquor, tobacco</li><li>Vitamins, medicine, anything with a "Supplement Facts" label</li><li>Hot foods, non-food items</li></ul></div></div>
    </section>
    ${upcoming.length ? `<section class="rule"><h3>Coming up</h3><ul>${upcoming.map((r) => `<li>${esc(E.dateText(r.effective, r.effective_exact))}: ${esc(r.title)}${r.note ? ` (${esc(r.note)})` : ""}</li>`).join("")}</ul></section>` : ""}
    ${vacated.length ? `<p class="meta">Earlier rules vacated: ${vacated.map((r) => `${esc(r.title)} (${esc(E.dateText(r.vacated))})`).join(", ")}.</p>` : ""}
    ${table}`;
}

async function init() {
  let rules, examples;
  try {
    [rules, examples] = await Promise.all([loadJson(`${DATA}rules.json`), loadJson(`${DATA}examples.json`)]);
  } catch (err) {
    $("sheet").innerHTML = `<p>Couldn't load data (${esc(err.message)}). Serve the folder over http (python -m http.server).</p>`;
    return;
  }
  const qs = new URLSearchParams(location.search);
  $("on").value = qs.get("on") || E.todayIso();
  const codes = Object.keys(rules.state_names).sort((a, b) => rules.state_names[a].localeCompare(rules.state_names[b]));
  $("state").innerHTML = codes.map((c) => `<option value="${c}">${esc(rules.state_names[c])}</option>`).join("");
  $("state").value = (qs.get("state") || "ID").toUpperCase();
  const draw = () => {
    const code = $("state").value;
    const on = $("on").value || E.todayIso();
    $("sheet").innerHTML = buildSheet(rules, examples, code, on);
    document.title = `SNAP Register Cheat Sheet: ${rules.state_names[code]}`;
    const url = new URL(location.href);
    url.searchParams.set("state", code);
    history.replaceState(null, "", url);
  };
  $("state").addEventListener("change", draw);
  $("on").addEventListener("change", draw);
  $("print-btn").addEventListener("click", () => window.print());
  draw();
}

if (typeof document !== "undefined") init();
