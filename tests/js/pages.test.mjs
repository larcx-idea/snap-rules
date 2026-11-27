// Static checks on the GitHub Pages site: required elements, local references, no trackers.
import { test } from "node:test";
import assert from "node:assert/strict";
import { existsSync, readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";

const ROOT = join(dirname(fileURLToPath(import.meta.url)), "..", "..");
const html = (p) => readFileSync(join(ROOT, p), "utf8");

for (const page of ["index.html", "cheatsheet.html"]) {
  test(`${page}: local assets exist and nothing phones home`, () => {
    const src = html(page);
    const refs = [...src.matchAll(/(?:src|href)="([^"#]+)"/g)].map((m) => m[1]);
    for (const ref of refs) {
      if (/^(https?:|data:|mailto:)/.test(ref)) continue;
      const path = ref.split("?")[0];
      assert.ok(existsSync(join(ROOT, path)), `${page} references missing ${path}`);
    }
    assert.doesNotMatch(src, /google-analytics|googletagmanager|plausible|segment\.com|hotjar/i);
    assert.match(src, /Not an official USDA or state determination/);
    assert.match(src, /Built with AI agents \(Claude Code\)/);
    assert.match(src, /<meta name="viewport"/);
  });
}

test("index.html has the lookup controls the app script expects", () => {
  const src = html("index.html");
  const app = html("assets/app.js");
  const ids = [...app.matchAll(/\$\("([a-z-]+)"\)/g)].map((m) => m[1]);
  const dynamic = new Set(["off-btn", "off-msg"]); // rendered by app.js itself
  for (const id of new Set(ids)) {
    if (dynamic.has(id)) continue;
    assert.match(src, new RegExp(`id="${id}"`), `index.html is missing #${id}`);
  }
});

test("cheatsheet.html has the controls its script expects", () => {
  const src = html("cheatsheet.html");
  const js = html("assets/cheatsheet.js");
  for (const id of new Set([...js.matchAll(/\$\("([a-z-]+)"\)/g)].map((m) => m[1]))) {
    assert.match(src, new RegExp(`id="${id}"`), `cheatsheet.html is missing #${id}`);
  }
});

test("the only third-party script is the pinned ZXing fallback", () => {
  const js = html("assets/scanner.js") + html("assets/app.js") + html("assets/engine.js");
  const urls = [...js.matchAll(/https:\/\/[^"'`\s)]+/g)].map((m) => m[0]);
  for (const u of urls) {
    assert.ok(
      u.startsWith("https://cdn.jsdelivr.net/npm/@zxing/library@0.21.3/") ||
        u.startsWith("https://world.openfoodfacts.org/api/v2/product/") ||
        u.startsWith("https://github.com/"),
      `unexpected external URL ${u}`,
    );
  }
});

test("cheat sheet renders a state with rules and examples", async () => {
  const { buildSheet } = await import("../../assets/cheatsheet.js");
  const rules = JSON.parse(html("data/web/rules.json"));
  const examples = JSON.parse(html("data/web/examples.json"));
  const out = buildSheet(rules, examples, "ID", "2026-11-27");
  assert.match(out, /SNAP at the register: Idaho/);
  assert.match(out, /Not allowed/);
  assert.match(out, /Kit Kat/);
  const none = buildSheet(rules, examples, "MI", "2026-11-27");
  assert.match(none, /No state food restriction in effect/);
  // Mountain Dew's record understates its sugar: the Montana sheet must not print it as OK
  const mt = buildSheet(rules, examples, "MT", "2026-11-27");
  assert.match(mt, /<td>Mountain Dew<\/td><td class="st needs_human_check">CHECK<\/td>/);
});
