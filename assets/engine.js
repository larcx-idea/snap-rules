// Browser/Node port of snap_rules.upc and snap_rules.engine.evaluate_findings.
// Pure functions only: no DOM, no network. Kept in step with Python by tests/js/engine.test.mjs.

export const ELIGIBLE = "eligible";
export const RESTRICTED = "restricted";
export const CHECK = "needs_human_check";

export const HEADLINES = {
  cashier: {
    [ELIGIBLE]: "OK to ring up on EBT/SNAP",
    [RESTRICTED]: "Not SNAP-eligible: use another payment",
    [CHECK]: "Needs a human check",
  },
  shopper: {
    [ELIGIBLE]: "You can buy this with SNAP",
    [RESTRICTED]: "You can't buy this with SNAP here",
    [CHECK]: "Not sure: check the package or ask the store",
  },
};

// ---- barcodes -------------------------------------------------------------------------------

export function checkDigit(body) {
  let total = 0;
  const digits = String(body).split("").reverse();
  digits.forEach((ch, i) => {
    total += Number(ch) * (i % 2 === 0 ? 3 : 1);
  });
  return (10 - (total % 10)) % 10;
}

export function hasValidCheck(code) {
  return /^\d{8,}$/.test(code) && checkDigit(code.slice(0, -1)) === Number(code.slice(-1));
}

export function expandUpcE(code) {
  if (!/^[01]\d{7}$/.test(code)) return null;
  const ns = code[0];
  const [d1, d2, d3, d4, d5, d6] = code.slice(1, 7).split("");
  const chk = code[7];
  let body;
  if ("012".includes(d6)) body = `${ns}${d1}${d2}${d6}0000${d3}${d4}${d5}`;
  else if (d6 === "3") body = `${ns}${d1}${d2}${d3}00000${d4}${d5}`;
  else if (d6 === "4") body = `${ns}${d1}${d2}${d3}${d4}00000${d5}`;
  else body = `${ns}${d1}${d2}${d3}${d4}${d5}0000${d6}`;
  if (checkDigit(body) !== Number(chk)) return null;
  return body + chk;
}

export function digitsOnly(code) {
  return String(code ?? "").replace(/\D/g, "");
}

export function canonical(code) {
  const d = digitsOnly(code);
  if (d.length === 8) {
    const upca = expandUpcE(d);
    return upca ? "0" + upca : d;
  }
  if (d.length === 11) return "0" + d + String(checkDigit(d));
  if (d.length === 12) return "0" + d;
  if (d.length === 13) return d;
  if (d.length === 14 && d[0] === "0") return d.slice(1);
  return null;
}

export function candidates(code) {
  const d = digitsOnly(code);
  const keys = [];
  const key = canonical(d);
  if (key) keys.push(key);
  if (d.length === 8 && !keys.includes(d) && hasValidCheck(d)) keys.push(d);
  return keys;
}

export function describe(code) {
  const d = digitsOnly(code);
  const key = canonical(d);
  const formats = { 8: expandUpcE(d) ? "UPC-E" : "EAN-8", 11: "UPC-A (no check digit)", 12: "UPC-A", 13: "EAN-13", 14: "GTIN-14" };
  return {
    input: d,
    key,
    format: formats[d.length] || "unknown",
    checkOk: Boolean(key) && (d.length === 11 || hasValidCheck(d) || (d.length === 8 && expandUpcE(d) !== null)),
  };
}

export function shardOf(key, digits) {
  return key.slice(-(digits + 1), -1);
}

// ---- dates ----------------------------------------------------------------------------------

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

export function dateText(iso, exact = true) {
  if (!iso) return "date not announced";
  const [y, m, d] = iso.split("-").map(Number);
  const text = `${MONTHS[m - 1]} ${d}, ${y}`;
  return exact ? text : `${text} (approximate)`;
}

export function todayIso(now = new Date()) {
  const p = (n) => String(n).padStart(2, "0");
  return `${now.getFullYear()}-${p(now.getMonth() + 1)}-${p(now.getDate())}`;
}

// ---- rules ----------------------------------------------------------------------------------

export function appliesOn(rule, on) {
  if (!rule.effective || on < rule.effective) return false;
  if (rule.vacated && on >= rule.vacated) return false;
  return true;
}

export function statusOn(rule, on) {
  if (rule.vacated && on >= rule.vacated) return "vacated";
  if (!rule.effective) return "announced";
  if (on < rule.effective) return "upcoming";
  return "active";
}

export function getState(rules, code) {
  const c = String(code).toUpperCase();
  if (rules.states[c]) return { code: c, ...rules.states[c] };
  if (rules.state_names[c]) return { code: c, name: rules.state_names[c], rules: [] };
  throw new Error(`Unknown state code: ${code}`);
}

export function stateStatus(rules, code, on) {
  const st = getState(rules, code);
  const statuses = new Set(st.rules.map((r) => statusOn(r, on)));
  for (const s of ["active", "upcoming", "announced", "vacated"]) if (statuses.has(s)) return s;
  return "none";
}

/** Findings are stored grouped: a key may be several definition ids joined by commas. */
export function expandFindings(findings) {
  const out = {};
  for (const [key, value] of Object.entries(findings || {})) {
    for (const id of key.split(",")) out[id] = value;
  }
  return out;
}

function findingFor(findings, rule, rules) {
  const f = findings ? findings[rule.definition] : undefined;
  if (!f) return { code: "N", reason: rules.definitions[rule.definition].default, contested: false };
  return { code: f[0], reason: f[1], contested: Boolean(f[2]) };
}

function classify(rule, f) {
  if (f.code === "?") return "?";
  if (rule.verification !== "transcribed" && f.contested) return "?";
  return f.code;
}

function reason(rule, f, text) {
  return {
    rule_id: rule.id,
    category: rule.category,
    title: rule.title,
    code: f.code,
    text: text || f.reason,
    verification: rule.verification,
    citation_title: rule.citation.title,
    citation_url: rule.citation.url,
  };
}

/** Combine one product's findings into a verdict for a state on an ISO date. */
export function evaluate(grouped, rules, stateCode, on) {
  const findings = expandFindings(grouped);
  const state = getState(rules, stateCode);
  const generic = new Set(rules.generic_reasons);
  const v = { status: ELIGIBLE, state: state.code, state_name: state.name, on, restricted: [], check: [], allowed: [], notes: [] };
  const inEffect = [...rules.federal, ...state.rules].filter((r) => appliesOn(r, on));
  const plain = []; // state rules that only said "not in this category"
  for (const rule of inEffect) {
    const f = findingFor(findings, rule, rules);
    const c = classify(rule, f);
    if (c === "Y") v.restricted.push(reason(rule, f));
    else if (c === "?") {
      let text = f.reason;
      if (f.code !== "?") {
        text = `${f.reason} That call depends on wording ${state.name} hasn't published or we haven't transcribed, so check the state's guidance.`;
      }
      v.check.push(reason(rule, f, text));
    } else if (rule.state !== "US") {
      (generic.has(f.reason) ? plain : v.allowed).push(reason(rule, f));
    }
  }
  if (!v.restricted.length && !v.check.length && !v.allowed.length) v.allowed = plain;
  if (v.restricted.length) v.status = RESTRICTED;
  else if (v.check.length) v.status = CHECK;

  const stateRulesInEffect = inEffect.filter((r) => r.state !== "US");
  if (!stateRulesInEffect.length) {
    v.notes.push(`No state food restriction in effect in ${state.name} on ${dateText(on)}; only federal SNAP rules apply.`);
  }
  const vacated = state.rules.filter((r) => statusOn(r, on) === "vacated" && r.effective);
  if (vacated.length) {
    const titles = [...new Set(vacated.map((r) => r.title.toLowerCase()))].join(" and ");
    const dates = [...new Set(vacated.map((r) => r.vacated).filter(Boolean))].sort();
    v.notes.push(`${state.name}'s earlier ${titles} restriction was vacated on ${dateText(dates[0])} and no longer applies.`);
  }
  const checkIds = v.check.map((r) => r.rule_id);
  for (const rule of state.rules) {
    const st = statusOn(rule, on);
    if (st === "upcoming") {
      const c = classify(rule, findingFor(findings, rule, rules));
      const effect = { Y: "this item will be restricted", "?": "this item may be affected", N: "this item is not affected" }[c];
      v.notes.push(`Starting ${dateText(rule.effective, rule.effective_exact)}: ${state.name} ${rule.title.toLowerCase()} rule; ${effect}.`);
    } else if (st === "announced") {
      v.notes.push(`${state.name}: ${rule.note}`);
    } else if (st === "active" && rule.verification !== "transcribed" && !checkIds.includes(rule.id)) {
      if (rule.verification === "assumed") {
        v.notes.push(`${state.name} ${rule.title.toLowerCase()}: definition assumed from the shared multistate wording.`);
      }
    }
  }
  v.notes = [...new Set(v.notes)];
  return v;
}

export function notFoundVerdict(code, rules, stateCode, on) {
  const state = getState(rules, stateCode);
  return {
    status: CHECK,
    state: state.code,
    state_name: state.name,
    on,
    restricted: [],
    check: [{
      rule_id: "not-found", category: "data", title: "Not in the dataset", code: "?",
      text: "This barcode isn't in the dataset yet, so there is nothing to base a verdict on.",
      verification: "transcribed", citation_title: "", citation_url: "",
    }],
    allowed: [],
    notes: [],
    notFound: true,
  };
}

export function mainReasons(v) {
  return v.status === RESTRICTED ? v.restricted : v.status === CHECK ? v.check : v.allowed;
}

/** Prefilled GitHub issue (issue form `product.yml`). Only the barcode, state and verdict are sent. */
export function issueUrl(repo, { upc, state, name, status, reason }) {
  const params = new URLSearchParams({
    template: "product.yml",
    title: `[product] ${upc || "barcode"} in ${state || "state"}${name ? ` (${name})` : ""}`,
    upc: upc || "",
    state: state || "",
    product: name || "",
    shown: status ? `${status}${reason ? `: ${reason}` : ""}`.slice(0, 600) : "",
  });
  return `https://github.com/${repo}/issues/new?${params.toString()}`;
}
