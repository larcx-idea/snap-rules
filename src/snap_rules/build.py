"""Dataset builds: per-state eligibility CSV/Parquet and the static web lookup data."""

from __future__ import annotations

import csv
import gzip
import json
import sys
import time
from collections import Counter, defaultdict
from collections.abc import Iterable
from dataclasses import asdict
from datetime import date
from importlib import resources
from pathlib import Path

from . import __version__
from .definitions import DEFINITIONS, GENERIC_REASONS, Finding, evaluate_all
from .engine import evaluate_findings
from .off import iter_products, load_jsonl
from .product import Product
from .states import FEDERAL, SOURCES_CHECKED, STATE_NAMES, STATES, Rule, state_status
from .upc import canonical

REPO = "larcx-idea/snap-rules"
DISCLAIMER = (
    "Not an official USDA or state determination. Verdicts come from public waiver text applied to "
    "crowd-sourced product data and can be wrong. When in doubt, check the package and your state's guidance."
)
ELIGIBILITY_COLUMNS = [
    "upc", "state", "as_of", "status", "rule_ids", "categories", "reason", "citations", "upcoming",
    "product_name", "brand",
]


# --- inputs ----------------------------------------------------------------------------------

def sample_path() -> Path:
    return Path(str(resources.files("snap_rules") / "data" / "sample_products.jsonl"))


def load_sample() -> list[Product]:
    return load_jsonl(sample_path())


def sample_codes() -> list[str]:
    text = (resources.files("snap_rules") / "data" / "sample_upcs.txt").read_text(encoding="utf-8")
    out = []
    for line in text.splitlines():
        line = line.split("#", 1)[0].strip()
        if line:
            out.append(line)
    return out


def iter_source(source: str, *, allow_truncated: bool = False, status: dict | None = None) -> Iterable[Product]:
    if source == "sample":
        return iter(load_sample())
    return iter_products(source, allow_truncated=allow_truncated, status=status)


def _quality(p: Product) -> int:
    return 2 * int(p.facts.ingredients_known) + int(bool(p.facts.specific_cats))


def dedupe(products: Iterable[Product]) -> dict[str, Product]:
    """Key products by canonical barcode, keeping the record with the most usable data."""
    out: dict[str, Product] = {}
    for p in products:
        key = canonical(p.code)
        if not key:
            continue
        cur = out.get(key)
        if cur is None or _quality(p) > _quality(cur):
            out[key] = p
    return out


# --- rules export ----------------------------------------------------------------------------

def _rule_json(r: Rule) -> dict:
    return {
        "id": r.id,
        "state": r.state,
        "category": r.category,
        "title": r.title,
        "definition": r.definition,
        "effective": r.effective.isoformat() if r.effective else None,
        "effective_exact": r.effective_exact,
        "vacated": r.vacated.isoformat() if r.vacated else None,
        "verification": r.verification,
        "note": r.note,
        "citation": asdict(r.citation),
        "restricted_examples": list(r.restricted_examples),
        "allowed_examples": list(r.allowed_examples),
    }


def export_rules() -> dict:
    return {
        "schema": 1,
        "version": __version__,
        "sources_checked": SOURCES_CHECKED,
        "repo": REPO,
        "disclaimer": DISCLAIMER,
        "generic_reasons": sorted(GENERIC_REASONS),
        "definitions": {
            k: {"title": d.title, "category": d.category, "default": d.default, "source": d.source}
            for k, d in DEFINITIONS.items()
        },
        "federal": [_rule_json(r) for r in FEDERAL.rules],
        "states": {
            code: {"name": s.name, "rules": [_rule_json(r) for r in s.rules]}
            for code, s in sorted(STATES.items())
        },
        "state_names": STATE_NAMES,
    }


# --- findings / web records ------------------------------------------------------------------

def compact_findings(findings: dict[str, Finding]) -> dict[str, list]:
    """Drop findings that just say 'not in this category' (the definition default)."""
    out = {}
    for k, f in findings.items():
        d = DEFINITIONS[k]
        if f.code == "N" and f.reason == d.default and not f.contested:
            continue
        out[k] = f.to_json()
    return out


def group_findings(compact: dict[str, list]) -> dict[str, list]:
    """Store each distinct finding once, keyed by the comma-joined definition ids that share it.

    Eight candy definitions often give the same "Not sold as candy, estimated ..." reason; grouping
    cuts the web lookup data to about a third of its size."""
    groups: dict[str, list[str]] = {}
    values: dict[str, list] = {}
    for k in sorted(compact):
        sig = json.dumps(compact[k], ensure_ascii=False)
        groups.setdefault(sig, []).append(k)
        values[sig] = compact[k]
    return {",".join(ks): values[sig] for sig, ks in groups.items()}


def expand_findings(compact: dict[str, list]) -> dict[str, Finding]:
    """Inverse of compact_findings (and group_findings): keys may be comma-joined definition ids."""
    out = {}
    for k, v in compact.items():
        f = Finding.from_json(v)
        for part in k.split(","):
            out[part] = f
    return out


def web_record(p: Product, findings: dict[str, Finding]) -> dict:
    rec = {"n": p.name, "b": p.brand}
    if p.quantity:
        rec["q"] = p.quantity
    rec["f"] = group_findings(compact_findings(findings))
    return rec


def shard_of(key: str, digits: int) -> str:
    return key[-(digits + 1):-1]


def write_web(records: dict[str, dict], out_dir: Path, *, source: str, examples: Iterable[str] = (),
              shard_digits: int | None = None, built: str | None = None) -> dict:
    out_dir = Path(out_dir)
    (out_dir / "products").mkdir(parents=True, exist_ok=True)
    for old in (out_dir / "products").glob("*.json"):
        old.unlink()
    if shard_digits is None:
        shard_digits = 2 if len(records) < 50_000 else 3
    shards: dict[str, dict] = defaultdict(dict)
    for key in sorted(records):
        shards[shard_of(key, shard_digits)][key] = records[key]
    for name, recs in shards.items():
        (out_dir / "products" / f"{name}.json").write_text(
            json.dumps(recs, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n", encoding="utf-8"
        )
    ex = {k: records[k] for k in examples if k in records}
    (out_dir / "examples.json").write_text(json.dumps(ex, ensure_ascii=False, sort_keys=True, indent=0) + "\n", encoding="utf-8")
    (out_dir / "rules.json").write_text(json.dumps(export_rules(), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    manifest = {
        "schema": 1,
        "version": __version__,
        "count": len(records),
        "shard_digits": shard_digits,
        "shards": len(shards),
        "shard_names": sorted(shards),
        "source": source,
        "built": built,
        "license": "Product data: Open Food Facts contributors, ODbL 1.0. Rules: MIT.",
    }
    (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=1) + "\n", encoding="utf-8")
    return manifest


# --- eligibility tables ----------------------------------------------------------------------

def default_states(on: date) -> list[str]:
    return sorted(c for c, s in STATES.items() if state_status(s, on) in ("active", "upcoming"))


def eligibility_rows(key: str, p: Product, findings: dict[str, Finding], states: list[str], on: date) -> list[dict]:
    rows = []
    for st in states:
        v = evaluate_findings(findings, st, on)
        reasons = v.restricted if v.status == "restricted" else v.check if v.status == "needs_human_check" else v.allowed
        upcoming = []
        for rule in STATES[st].rules if st in STATES else ():
            if rule.status_on(on) == "upcoming":
                fut = evaluate_findings(findings, st, rule.effective)
                upcoming.append(f"{rule.effective.isoformat()} {rule.id} {fut.status}")
        rows.append({
            "upc": key,
            "state": st,
            "as_of": on.isoformat(),
            "status": v.status,
            "rule_ids": ";".join(r.rule_id for r in reasons),
            "categories": ";".join(dict.fromkeys(r.category for r in reasons)),
            "reason": v.summary,
            "citations": ";".join(dict.fromkeys(r.citation_url for r in reasons if r.citation_url)),
            "upcoming": ";".join(dict.fromkeys(upcoming)),
            "product_name": p.name,
            "brand": p.brand,
        })
    return rows


def _open_csv(path: Path, compress: bool):
    """A text file for csv writing; gzip-compressed (path + '.gz') when compress is set."""
    if compress:
        return gzip.open(f"{path}.gz", "wt", newline="", encoding="utf-8", compresslevel=6)
    return path.open("w", newline="", encoding="utf-8")


def build_dataset(source: str, out_dir: str | Path, *, country: str | None = "en:united-states",
                  limit: int | None = None, on: date | None = None, states: list[str] | None = None,
                  web_dir: str | Path | None = None, parquet: bool = False, progress: bool = False,
                  stamp: bool = False, allow_truncated: bool | None = None, compress: bool = False) -> dict:
    """Stream an OFF export (or "sample"), evaluate every product and write the outputs.

    A source that ends early raises :class:`snap_rules.off.TruncatedSource` before anything is
    written, unless ``allow_truncated`` is set (it defaults to True only when ``limit`` is set,
    since a limited build is partial by design). ``compress`` writes the CSVs as .csv.gz, which keeps
    a full build's disk use small."""
    on = on or date.today()
    states = states or default_states(on)
    if allow_truncated is None:
        allow_truncated = bool(limit)
    out = Path(out_dir)
    (out / "by-state").mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    scanned = 0
    stream: dict = {}
    selected: list[Product] = []
    for p in iter_source(source, allow_truncated=allow_truncated, status=stream):
        scanned += 1
        if country and source != "sample" and country not in p.countries:
            continue
        selected.append(p)
        if progress and scanned % 200_000 == 0:
            print(f"  scanned {scanned:,} rows, kept {len(selected):,}", flush=True)
        if limit and len(selected) >= limit:
            break
    products = dedupe(selected)
    del selected

    status_counts: dict[str, Counter] = {st: Counter() for st in states}
    web_records: dict[str, dict] = {}
    per_state_files = {st: _open_csv(out / "by-state" / f"{st}.csv", compress) for st in states}
    per_state_writers = {st: csv.DictWriter(fh, ELIGIBILITY_COLUMNS) for st, fh in per_state_files.items()}
    for w in per_state_writers.values():
        w.writeheader()
    all_fh = _open_csv(out / "eligibility.csv", compress)
    all_writer = csv.DictWriter(all_fh, ELIGIBILITY_COLUMNS)
    all_writer.writeheader()
    prod_fh = _open_csv(out / "products.csv", compress)
    prod_writer = csv.writer(prod_fh)
    prod_writer.writerow(["upc", "product_name", "brand", "quantity", "has_ingredients", "has_categories", "source_code"])
    data_quality = Counter()
    try:
        for i, key in enumerate(sorted(products)):
            p = products[key]
            findings = evaluate_all(p)
            data_quality["with_ingredients"] += int(p.facts.ingredients_known)
            data_quality["with_categories"] += int(bool(p.facts.specific_cats))
            prod_writer.writerow([key, p.name, p.brand, p.quantity, int(p.facts.ingredients_known),
                                  int(bool(p.facts.specific_cats)), p.code])
            for row in eligibility_rows(key, p, findings, states, on):
                all_writer.writerow(row)
                per_state_writers[row["state"]].writerow(row)
                status_counts[row["state"]][row["status"]] += 1
            if web_dir is not None:
                web_records[key] = web_record(p, findings)
            p.__dict__.pop("facts", None)  # drop cached evidence so a full build's memory stays flat
            if progress and i and i % 50_000 == 0:
                print(f"  evaluated {i:,} products", flush=True)
    finally:
        all_fh.close()
        prod_fh.close()
        for fh in per_state_files.values():
            fh.close()

    if parquet:
        write_parquet(out / ("eligibility.csv.gz" if compress else "eligibility.csv"), out / "eligibility.parquet")

    manifest = None
    if web_dir is not None:
        examples = [k for k in (canonical(c) for c in sample_codes()) if k]
        manifest = write_web(web_records, Path(web_dir),
                             source="sample" if source == "sample" else "Open Food Facts export",
                             examples=examples, built=on.isoformat() if stamp else None)
    summary = {
        "version": __version__,
        "source": source,
        "as_of": on.isoformat(),
        "rows_scanned": scanned,
        "truncated": bool(stream.get("truncated")),
        "limit": limit,
        "products": len(products),
        "with_ingredients": data_quality["with_ingredients"],
        "with_categories": data_quality["with_categories"],
        "states": {st: dict(sorted(c.items())) for st, c in status_counts.items()},
        "seconds": round(time.time() - t0, 1),
        "web": manifest,
    }
    (out / "summary.json").write_text(json.dumps(summary, indent=1) + "\n", encoding="utf-8")
    if summary["truncated"]:
        print("warning: the source ended early, so this dataset is partial (summary.json has truncated: true).",
              file=sys.stderr)
    return summary


def write_parquet(csv_path: Path, path: Path) -> None:
    """Stream the eligibility CSV (or .csv.gz) into Parquet in batches (keeps memory flat on full builds)."""
    try:
        import pyarrow as pa
        import pyarrow.csv as pacsv
        import pyarrow.parquet as pq
    except ImportError as exc:  # pragma: no cover - optional dependency
        raise SystemExit("Parquet output needs pyarrow: pip install 'snap-rules[parquet]'") from exc
    schema = pa.schema([(c, pa.string()) for c in ELIGIBILITY_COLUMNS])
    reader = pacsv.open_csv(
        csv_path,
        read_options=pacsv.ReadOptions(block_size=16 << 20),
        convert_options=pacsv.ConvertOptions(column_types={c: pa.string() for c in ELIGIBILITY_COLUMNS},
                                             strings_can_be_null=False),
    )
    with pq.ParquetWriter(path, schema, compression="zstd") as writer:
        for batch in reader:
            writer.write_table(pa.Table.from_batches([batch]).cast(schema))


# --- parity fixture (keeps assets/engine.js in step with engine.py) ---------------------------

PARITY_DATES = [date(2026, 3, 1), date(2026, 11, 27), date(2026, 12, 15), date(2027, 3, 15)]


def parity_cases(products: dict[str, Product] | None = None) -> list[list]:
    """Expected verdicts for every sample product x state x date, as compact rows:
    [key, state, date, status, restricted_ids, check_ids, allowed_ids, notes].
    ``notes`` is the full note text for a few products (to catch wording drift) and a count otherwise."""
    products = products if products is not None else dedupe(load_sample())
    full_notes = {canonical(c) for c in ("03424607", "0040000424314", "0070074676081", "04965802")}
    states = sorted(STATES) + ["MI"]
    cases = []
    for key in sorted(products):
        findings = expand_findings(group_findings(compact_findings(evaluate_all(products[key]))))
        for st in states:
            for on in PARITY_DATES:
                v = evaluate_findings(findings, st, on)
                cases.append([key, st, on.isoformat(), v.status, [r.rule_id for r in v.restricted],
                              [r.rule_id for r in v.check], [r.rule_id for r in v.allowed],
                              v.notes if key in full_notes else len(v.notes)])
    return cases
