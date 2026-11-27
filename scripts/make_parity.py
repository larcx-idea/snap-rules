#!/usr/bin/env python3
"""Regenerate tests/fixtures/parity.json: the Python engine's verdicts that assets/engine.js must match.

Run after changing rules or definitions:  python scripts/make_parity.py
"""

import json
from pathlib import Path

from snap_rules.build import parity_cases

out = Path(__file__).resolve().parent.parent / "tests" / "fixtures" / "parity.json"
cases = parity_cases()
out.write_text("[\n" + ",\n".join(json.dumps(c, ensure_ascii=False, separators=(",", ":")) for c in cases) + "\n]\n", encoding="utf-8")
print(f"wrote {len(cases)} cases to {out}")
