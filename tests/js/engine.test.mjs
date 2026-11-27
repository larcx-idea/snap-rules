// node --test tests/js
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync, readdirSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";
import * as E from "../../assets/engine.js";

const ROOT = join(dirname(fileURLToPath(import.meta.url)), "..", "..");
const read = (p) => JSON.parse(readFileSync(join(ROOT, p), "utf8"));
const rules = read("data/web/rules.json");
const manifest = read("data/web/manifest.json");
const products = {};
for (const f of readdirSync(join(ROOT, "data/web/products"))) Object.assign(products, read(`data/web/products/${f}`));

test("barcodes normalise the same way as Python", () => {
  assert.equal(E.checkDigit("03600029145"), 2);
  assert.equal(E.expandUpcE("03424607"), "034000002467");
  assert.equal(E.canonical("03424607"), "0034000002467");
  assert.equal(E.canonical("040000424314"), "0040000424314");
  assert.equal(E.canonical("0040000424314"), "0040000424314");
  assert.equal(E.canonical("00040000424314"), "0040000424314");
  assert.equal(E.canonical("90162602"), "90162602"); // EAN-8 (Red Bull)
  assert.equal(E.canonical("04000042431"), "0040000424314"); // UPC-A missing check digit
  assert.equal(E.canonical("123"), null);
  assert.deepEqual(E.candidates("0 40000 42431 4"), ["0040000424314"]);
  assert.equal(E.describe("040000424315").checkOk, false);
  assert.equal(E.describe("03424607").format, "UPC-E");
  assert.equal(E.describe("03424607").checkOk, true);
  assert.equal(E.describe("90162602").checkOk, true);
});

test("every product key sits in the shard the page will request", () => {
  for (const f of readdirSync(join(ROOT, "data/web/products"))) {
    const shard = f.replace(".json", "");
    for (const key of Object.keys(read(`data/web/products/${f}`))) {
      assert.equal(E.shardOf(key, manifest.shard_digits), shard, key);
      assert.equal(E.canonical(key), key, `${key} is canonical`);
    }
  }
});

test("documented cases render the expected verdicts", () => {
  const kitkat = products["0034000002467"].f;
  const snickers = products["0040000424314"].f;
  const pedialyte = products["0070074676081"].f;
  assert.equal(E.evaluate(kitkat, rules, "ID", "2026-11-27").status, E.ELIGIBLE);
  assert.equal(E.evaluate(snickers, rules, "ID", "2026-11-27").status, E.RESTRICTED);
  assert.equal(E.evaluate(pedialyte, rules, "ID", "2026-11-27").status, E.RESTRICTED);
  assert.equal(E.evaluate(pedialyte, rules, "NE", "2026-12-15").status, E.ELIGIBLE);
  assert.equal(E.evaluate(kitkat, rules, "NE", "2027-03-15").status, E.RESTRICTED);
  assert.equal(E.evaluate(snickers, rules, "IA", "2026-03-01").status, E.RESTRICTED);
  assert.equal(E.evaluate(snickers, rules, "IA", "2026-11-27").status, E.ELIGIBLE);
  const v = E.evaluate(kitkat, rules, "ID", "2026-11-27");
  assert.match(v.allowed[0].text, /flour/);
  assert.match(v.allowed[0].citation_url, /^https:\/\//);
});

test("JS engine matches the Python engine on every parity case", () => {
  const cases = read("tests/fixtures/parity.json");
  assert.ok(cases.length > 5000);
  let n = 0;
  for (const [key, state, on, status, restricted, check, allowed, notes] of cases) {
    const rec = products[key];
    assert.ok(rec, `missing product ${key}`);
    const v = E.evaluate(rec.f, rules, state, on);
    const where = `${key} ${state} ${on}`;
    assert.equal(v.status, status, where);
    assert.deepEqual(v.restricted.map((r) => r.rule_id), restricted, where);
    assert.deepEqual(v.check.map((r) => r.rule_id), check, where);
    assert.deepEqual(v.allowed.map((r) => r.rule_id), allowed, where);
    if (Array.isArray(notes)) assert.deepEqual(v.notes, notes, where);
    else assert.equal(v.notes.length, notes, where);
    n++;
  }
  assert.equal(n, cases.length);
});

test("grouped findings expand to every definition they name", () => {
  const f = E.expandFindings({ "id_candy,in_candy": ["N", "x"], id_soda: ["Y", "y"] });
  assert.deepEqual(Object.keys(f).sort(), ["id_candy", "id_soda", "in_candy"]);
  assert.deepEqual(f.in_candy, ["N", "x"]);
  const grouped = Object.keys(products["0034000560028"].f).some((k) => k.includes(",")); // Twizzlers
  assert.ok(grouped, "web data is stored grouped");
});

test("not-found barcodes never get a confident verdict", () => {
  const v = E.notFoundVerdict("012345678905", rules, "TX", "2026-11-27");
  assert.equal(v.status, E.CHECK);
  assert.ok(v.notFound);
});

test("issue links are prefilled and carry no personal data", () => {
  const url = new URL(E.issueUrl("larcx-idea/snap-rules", { upc: "0034000002467", state: "ID", name: "Kit Kat", status: "eligible", reason: "Contains flour" }));
  assert.equal(url.hostname, "github.com");
  assert.equal(url.pathname, "/larcx-idea/snap-rules/issues/new");
  assert.equal(url.searchParams.get("template"), "product.yml");
  assert.equal(url.searchParams.get("upc"), "0034000002467");
  assert.equal(url.searchParams.get("state"), "ID");
  assert.match(url.searchParams.get("title"), /Kit Kat/);
  assert.deepEqual([...url.searchParams.keys()].sort(), ["product", "shown", "state", "template", "title", "upc"]);
});

test("dates format like the Python side", () => {
  assert.equal(E.dateText("2026-12-01"), "Dec 1, 2026");
  assert.equal(E.dateText("2026-11-01", false), "Nov 1, 2026 (approximate)");
  assert.equal(E.todayIso(new Date(2027, 2, 5)), "2027-03-05");
});
