#!/usr/bin/env python3
"""Refresh src/snap_rules/data/sample_products.jsonl from the Open Food Facts product API.

Usage:
    python scripts/fetch_sample.py [src/snap_rules/data/sample_upcs.txt] [src/snap_rules/data/sample_products.jsonl]

Only the fields the rules need are kept. Product data comes from Open Food Facts
(https://world.openfoodfacts.org) and is available under the Open Database License.
"""

from __future__ import annotations

import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

API = "https://world.openfoodfacts.org/api/v2/product/{code}.json"
USER_AGENT = "snap-rules-sample/0.1 (+https://github.com/larcx-idea/snap-rules)"
FIELDS = [
    "code",
    "product_name",
    "product_name_en",
    "brands",
    "quantity",
    "categories_tags",
    "ingredients_text",
    "ingredients_text_en",
    "additives_tags",
    "labels_tags",
    "nutriments",
    "serving_size",
    "serving_quantity",
    "product_quantity",
    "product_quantity_unit",
    "countries_tags",
]
NUTRIMENTS = [
    "sugars_100g",
    "sugars_serving",
    "added-sugars_100g",
    "added-sugars_serving",
    "caffeine_100g",
    "caffeine_serving",
    "alcohol_100g",
    "fruits-vegetables-nuts_100g",
    "fruits-vegetables-nuts-estimate-from-ingredients_100g",
    "energy-kcal_100g",
]


def read_codes(path: Path) -> list[str]:
    codes = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.split("#", 1)[0].strip()
        if line:
            codes.append(line)
    return codes


def fetch(code: str) -> dict | None:
    url = API.format(code=code) + "?fields=" + ",".join(FIELDS)
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                data = json.load(resp)
            if data.get("status") != 1:
                return None
            return data.get("product")
        except urllib.error.HTTPError as exc:  # pragma: no cover - network
            if exc.code == 404:
                return None
            print(f"  retry {code}: {exc}", file=sys.stderr)
            time.sleep(5 + attempt * 10)
        except (urllib.error.URLError, TimeoutError) as exc:  # pragma: no cover - network
            print(f"  retry {code}: {exc}", file=sys.stderr)
            time.sleep(2 + attempt * 3)
    return None


def trim(product: dict, code: str) -> dict:
    out = {k: product.get(k) for k in FIELDS if k != "nutriments" and product.get(k) not in (None, "", [])}
    out["code"] = code
    nutr = product.get("nutriments") or {}
    kept = {k: nutr[k] for k in NUTRIMENTS if k in nutr and nutr[k] not in (None, "")}
    if kept:
        out["nutriments"] = kept
    return out


def main(argv: list[str]) -> int:
    src = Path(argv[1]) if len(argv) > 1 else Path("src/snap_rules/data/sample_upcs.txt")
    dst = Path(argv[2]) if len(argv) > 2 else Path("src/snap_rules/data/sample_products.jsonl")
    codes = read_codes(src)
    found = 0
    with dst.open("w", encoding="utf-8") as fh:
        for code in codes:
            product = fetch(code)
            if not product:
                print(f"missing: {code}", file=sys.stderr)
                continue
            fh.write(json.dumps(trim(product, code), ensure_ascii=False, sort_keys=True) + "\n")
            found += 1
            time.sleep(1.5)  # stay well under the API rate limit
    print(f"wrote {found}/{len(codes)} products to {dst}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
