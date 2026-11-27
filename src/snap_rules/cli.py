"""Command line: ``snap-rules check | states | explain | build | web``."""

from __future__ import annotations

import argparse
import json
import sys
import textwrap
from datetime import date
from pathlib import Path

from . import __version__
from .build import DISCLAIMER, build_dataset, dedupe, iter_source, load_sample, sample_codes, web_record, write_web
from .definitions import evaluate_all
from .off import TruncatedSource
from .engine import CHECK, ELIGIBLE, RESTRICTED, evaluate, not_found_verdict
from .states import FEDERAL, SOURCES_CHECKED, STATE_NAMES, STATES, _date_text, get_state, state_status
from .upc import candidates, canonical, describe

COLORS = {ELIGIBLE: "\033[32m", RESTRICTED: "\033[31m", CHECK: "\033[33m"}
MARKS = {ELIGIBLE: "OK ", RESTRICTED: "NO ", CHECK: "?? "}
RESET = "\033[0m"


class UsageError(Exception):
    """Bad command-line input: printed as one line, exit code 2."""


def _date(s: str | None) -> date:
    if not s:
        return date.today()
    try:
        return date.fromisoformat(s)
    except ValueError:
        raise UsageError(f"invalid date {s!r}: use YYYY-MM-DD, for example 2026-12-15") from None


def _state_list(text: str) -> list[str]:
    codes = [c.strip().upper() for c in text.split(",")]
    bad = [c for c in codes if c not in STATE_NAMES]
    if not codes or bad:
        shown = ", ".join(repr(c) for c in bad) if bad else repr(text)
        raise UsageError(f"unknown state code {shown}: use two-letter codes like ID or TX, a comma list, "
                         "'active' or 'all' (see: snap-rules states)")
    return list(dict.fromkeys(codes))


def _color(text: str, status: str, enabled: bool) -> str:
    return f"{COLORS[status]}{text}{RESET}" if enabled else text


def _wrap(text: str, indent: str = "    ") -> str:
    return textwrap.fill(text, width=96, initial_indent=indent, subsequent_indent=indent,
                         break_long_words=False, break_on_hyphens=False)


def _load(data: str):
    products = dedupe(iter_source(data))
    return products


def cmd_check(args: argparse.Namespace) -> int:
    on = _date(args.date)
    products = _load(args.data)
    info = describe(args.code)
    product = None
    for key in candidates(args.code):
        if key in products:
            product = products[key]
            break
    if product is None and args.online:
        from .off import fetch_product

        for code in [info["input"]] + candidates(args.code):
            product = fetch_product(code)
            if product:
                break
    if args.state.lower() == "all":
        states = sorted(STATES)
    elif args.state.lower() == "active":
        states = [c for c, s in sorted(STATES.items()) if state_status(s, on) in ("active", "upcoming")]
    else:
        states = _state_list(args.state)
    color = sys.stdout.isatty() and not args.json
    results = []
    for st in states:
        if product is None:
            v = not_found_verdict(info["input"], st, on)
        else:
            v = evaluate(product, st, on)
        results.append(v)
    if args.json:
        print(json.dumps([v.to_dict(args.mode) for v in results], indent=1))
        return 0
    if product is None:
        if not info["input"]:
            print(f"{args.code!r} has no digits, so it isn't a barcode. Type the 8, 12 or 13 digits printed under the bars.")
            print("  Verdict: needs a human check.")
            return 2
        print(f"Barcode {info['input']} ({info['format']}) is not in the dataset ({args.data}).")
        if not info["check_ok"]:
            print("  The check digit doesn't match: the barcode may have been mistyped.")
        print("  Verdict: needs a human check. Try --online to look it up on Open Food Facts,")
        print(f"  or report it: https://github.com/larcx-idea/snap-rules/issues/new?template=product.yml&upc={info['input']}")
        return 2
    print(f"{product.name or '(no name)'}  [{product.brand or 'no brand'}]  barcode {canonical(product.code)}  as of {_date_text(on)}")
    for v in results:
        line = f"  {MARKS[v.status]}{v.state_name:<16} {v.headline(args.mode)}"
        print(_color(line, v.status, color))
        reasons = v.restricted if v.status == RESTRICTED else v.check if v.status == CHECK else v.allowed
        if len(states) == 1 or args.verbose:
            for r in reasons:
                print(_wrap(f"- {r.title}: {r.text}"))
                if r.citation_url:
                    print(_wrap(f"  source: {r.citation_title} <{r.citation_url}>", "      "))
            for n in v.notes:
                print(_wrap(f"* {n}"))
        elif reasons:
            print(_wrap(reasons[0].text, "      "))
        elif v.notes:  # no rule in effect yet: say what is coming
            print(_wrap(next((n for n in v.notes if n.startswith("Starting")), v.notes[0]), "      "))
    print(_wrap(DISCLAIMER, ""))
    return 0


def cmd_states(args: argparse.Namespace) -> int:
    on = _date(args.date)
    print(f"State SNAP food restrictions as of {_date_text(on)} (sources checked {SOURCES_CHECKED})")
    order = {"active": 0, "upcoming": 1, "announced": 2, "vacated": 3, "none": 4}
    for code, s in sorted(STATES.items(), key=lambda kv: (order[state_status(kv[1], on)], kv[0])):
        st = state_status(s, on)
        cats = []
        for r in s.rules:
            rs = r.status_on(on)
            when = _date_text(r.effective, r.effective_exact) if r.effective else "TBD"
            if rs == "vacated":
                when = f"vacated {_date_text(r.vacated)}"
            cats.append(f"{r.title} [{rs}, {when}{'' if r.verification == 'transcribed' else ', ' + r.verification}]")
        print(f"  {code}  {s.name:<15} {st.upper():<9}  " + "; ".join(cats))
    print("  Federal rules apply everywhere: " + ", ".join(r.title for r in FEDERAL.rules))
    return 0


def cmd_explain(args: argparse.Namespace) -> int:
    s = get_state(_state_list(args.state)[0])
    on = _date(args.date)
    print(f"{s.name} ({s.code}) - {state_status(s, on)} as of {_date_text(on)}")
    if not s.rules:
        print("  No state restriction on record; only federal SNAP rules apply.")
    for r in s.rules:
        print(f"\n  {r.id}: {r.title}  [{r.status_on(on)}]")
        print(f"    effective: {_date_text(r.effective, r.effective_exact)}" + (f"; vacated {_date_text(r.vacated)}" if r.vacated else ""))
        print(f"    definition: {r.definition} ({r.verification})")
        if r.note:
            print(_wrap(f"note: {r.note}"))
        print(_wrap(f"source: {r.citation.title} <{r.citation.url}>"))
        if r.citation.excerpt:
            print(_wrap(f'text: "{r.citation.excerpt}"', "      "))
    return 0


def cmd_build(args: argparse.Namespace) -> int:
    states = None if not args.states else (sorted(STATES) if args.states == "all" else _state_list(args.states))
    summary = build_dataset(
        args.source, args.out, country=None if args.country == "any" else args.country, limit=args.limit,
        on=_date(args.date), states=states, web_dir=args.web, parquet=args.parquet, progress=True, stamp=args.stamp,
        allow_truncated=True if args.allow_truncated else None, compress=args.gzip,
    )
    print(json.dumps({k: v for k, v in summary.items() if k != "web"}, indent=1))
    ext = ".csv.gz" if args.gzip else ".csv"
    print(f"wrote {args.out}/eligibility{ext}, {args.out}/by-state/*{ext}, {args.out}/products{ext}, {args.out}/summary.json"
          + (f", web data in {args.web}" if args.web else ""))
    return 0


def cmd_web(args: argparse.Namespace) -> int:
    products = _load(args.source)
    records = {k: web_record(p, evaluate_all(p)) for k, p in products.items()}
    examples = [k for k in (canonical(c) for c in sample_codes()) if k]
    m = write_web(records, Path(args.out), source="sample" if args.source == "sample" else args.source, examples=examples)
    print(f"wrote {m['count']} products in {m['shards']} shards to {args.out}")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="snap-rules", description="Per-state SNAP food-restriction eligibility with reasons and citations. " + DISCLAIMER)
    ap.add_argument("--version", action="version", version=f"snap-rules {__version__}")
    sub = ap.add_subparsers(dest="cmd", required=True)

    c = sub.add_parser("check", help="check one barcode in one or more states")
    c.add_argument("code", help="UPC-A, UPC-E, EAN-13 or EAN-8 barcode")
    c.add_argument("--state", "-s", default="active",
                   help="state code, comma list, 'active' (states with active or upcoming rules; default) or 'all'")
    c.add_argument("--date", help="evaluate as of YYYY-MM-DD (default today)")
    c.add_argument("--data", default="sample", help="'sample' (default) or an OFF CSV/JSONL export path or URL")
    c.add_argument("--online", action="store_true", help="look the barcode up on Open Food Facts if it isn't in --data")
    c.add_argument("--mode", choices=["cashier", "shopper"], default="cashier")
    c.add_argument("--verbose", "-v", action="store_true", help="show every reason and note")
    c.add_argument("--json", action="store_true")
    c.set_defaults(func=cmd_check)

    s = sub.add_parser("states", help="list states, rules and effective dates")
    s.add_argument("--date")
    s.set_defaults(func=cmd_states)

    e = sub.add_parser("explain", help="show one state's rules and citations")
    e.add_argument("state")
    e.add_argument("--date")
    e.set_defaults(func=cmd_explain)

    b = sub.add_parser("build", help="build per-state eligibility tables from an OFF export (or 'sample')")
    b.add_argument("source", help="'sample', or a path/URL to the OFF CSV (.csv/.csv.gz) or JSONL (.jsonl/.jsonl.gz) export")
    b.add_argument("--out", default="dist")
    b.add_argument("--web", help="also write static lookup data to this directory")
    b.add_argument("--country", default="en:united-states", help="OFF countries tag to keep, or 'any'")
    b.add_argument("--limit", type=int, help="stop after this many matching products")
    b.add_argument("--date", help="evaluate as of YYYY-MM-DD (default today)")
    b.add_argument("--states", help="comma list or 'all' (default: states with active or upcoming rules)")
    b.add_argument("--parquet", action="store_true", help="also write eligibility.parquet (needs pyarrow)")
    b.add_argument("--stamp", action="store_true", help="record the build date in the web manifest")
    b.add_argument("--gzip", action="store_true", help="write the CSV outputs gzip-compressed (.csv.gz)")
    b.add_argument("--allow-truncated", action="store_true",
                   help="keep going if the export ends early (partial data, for testing); the default is to stop "
                        "with an error unless --limit is set")
    b.set_defaults(func=cmd_build)

    w = sub.add_parser("web", help="regenerate the static lookup data (data/web) from 'sample' or an export")
    w.add_argument("--source", default="sample")
    w.add_argument("--out", default="data/web")
    w.set_defaults(func=cmd_web)

    args = ap.parse_args(argv)
    try:
        return args.func(args)
    except UsageError as exc:
        print(f"snap-rules {args.cmd}: error: {exc}", file=sys.stderr)
        return 2
    except TruncatedSource as exc:
        print(f"snap-rules {args.cmd}: error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
