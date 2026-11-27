"""Open Food Facts adapters: API/JSONL records and the bulk CSV (tab-separated) export.

Product data from Open Food Facts is available under the Open Database License (ODbL).
"""

from __future__ import annotations

import csv
import gzip
import http.client
import io
import json
import sys
import urllib.request
import zlib
from collections.abc import Iterator
from pathlib import Path
from typing import IO

from .product import Product

OFF_CSV_URL = "https://static.openfoodfacts.org/data/en.openfoodfacts.org.products.csv.gz"
OFF_JSONL_URL = "https://static.openfoodfacts.org/data/openfoodfacts-products.jsonl.gz"
OFF_API = "https://world.openfoodfacts.org/api/v2/product/{code}.json"
USER_AGENT = "snap-rules/0.1 (+https://github.com/larcx-idea/snap-rules)"
# What a dropped download or a cut-off .gz file raises while it is being read.
STREAM_ERRORS = (csv.Error, EOFError, OSError, zlib.error, http.client.HTTPException)


class TruncatedSource(Exception):
    """The export ended early (a dropped download or a damaged file), so the product list is incomplete."""


def _f(value) -> float | None:
    if value in (None, ""):
        return None
    try:
        v = float(value)
    except (TypeError, ValueError):
        return None
    return None if v != v else v


def _split_tags(value) -> tuple[str, ...]:
    if not value:
        return ()
    if isinstance(value, (list, tuple)):
        return tuple(str(v).strip() for v in value if str(v).strip())
    return tuple(t.strip() for t in str(value).split(",") if t.strip())


def _caffeine_mg(value) -> float | None:
    """OFF stores nutriments in grams per 100 g/ml; return milligrams."""
    g = _f(value)
    return None if g is None else round(g * 1000, 3)


def product_from_json(rec: dict) -> Product:
    """Build a Product from an OFF API product object or a JSONL dump line."""
    nutr = rec.get("nutriments") or {}
    name = rec.get("product_name_en") or rec.get("product_name") or rec.get("abbreviated_product_name") or ""
    ingredients = rec.get("ingredients_text_en") or rec.get("ingredients_text") or ""
    return Product(
        code=str(rec.get("code") or rec.get("_id") or "").strip(),
        name=str(name).strip(),
        brand=str(rec.get("brands") or "").strip(),
        quantity=str(rec.get("quantity") or "").strip(),
        categories=_split_tags(rec.get("categories_tags")),
        ingredients_text=str(ingredients),
        additives=_split_tags(rec.get("additives_tags")),
        labels=_split_tags(rec.get("labels_tags")),
        sugars_100g=_f(nutr.get("sugars_100g")),
        added_sugars_100g=_f(nutr.get("added-sugars_100g")),
        caffeine_mg_100g=_caffeine_mg(nutr.get("caffeine_100g")),
        alcohol_100g=_f(nutr.get("alcohol_100g")),
        fruit_estimate_100g=_f(
            nutr.get("fruits-vegetables-nuts-estimate-from-ingredients_100g")
            or nutr.get("fruits-vegetables-legumes-estimate-from-ingredients_100g")
        ),
        serving_quantity=_f(rec.get("serving_quantity")),
        product_quantity=_f(rec.get("product_quantity")),
        product_quantity_unit=str(rec.get("product_quantity_unit") or ""),
        countries=_split_tags(rec.get("countries_tags")),
    )


def product_from_csv_row(row: dict) -> Product:
    """Build a Product from one row of the OFF bulk CSV export."""
    g = row.get
    return Product(
        code=(g("code") or "").strip(),
        name=(g("product_name") or g("abbreviated_product_name") or "").strip(),
        brand=(g("brands") or "").strip(),
        quantity=(g("quantity") or "").strip(),
        categories=_split_tags(g("categories_tags")),
        ingredients_text=g("ingredients_text") or "",
        additives=_split_tags(g("additives_tags")),
        labels=_split_tags(g("labels_tags")),
        sugars_100g=_f(g("sugars_100g")),
        added_sugars_100g=_f(g("added-sugars_100g")),
        caffeine_mg_100g=_caffeine_mg(g("caffeine_100g")),
        alcohol_100g=_f(g("alcohol_100g")),
        fruit_estimate_100g=_f(g("fruits-vegetables-nuts-estimate-from-ingredients_100g")),
        serving_quantity=_f(g("serving_quantity")),
        product_quantity=_f(g("product_quantity")),
        product_quantity_unit="",
        countries=_split_tags(g("countries_tags")),
    )


# --- streaming readers -----------------------------------------------------------------------

def _open_binary(source: str) -> IO[bytes]:
    if source.startswith(("http://", "https://")):
        req = urllib.request.Request(source, headers={"User-Agent": USER_AGENT})
        return urllib.request.urlopen(req, timeout=120)  # noqa: S310 - user-supplied dataset URL
    return open(source, "rb")


def open_text(source: str) -> IO[str]:
    raw = _open_binary(source)
    name = source.split("?", 1)[0]
    if name.endswith(".gz"):
        raw = gzip.GzipFile(fileobj=raw)  # type: ignore[assignment]
    return io.TextIOWrapper(raw, encoding="utf-8", errors="replace", newline="")


def detect_format(source: str) -> str:
    name = source.split("?", 1)[0].lower()
    if name.endswith((".jsonl", ".jsonl.gz", ".json", ".json.gz", ".ndjson", ".ndjson.gz")):
        return "jsonl"
    return "csv"


def iter_products(source: str, fmt: str | None = None, *, allow_truncated: bool = False,
                  status: dict | None = None) -> Iterator[Product]:
    """Stream Products from an OFF CSV/JSONL export (path or URL, optionally .gz).

    Malformed JSONL lines are skipped (the bulk dumps contain a few). If the stream ends early (a
    dropped download or a cut-off .gz file), :class:`TruncatedSource` is raised, so a partial export
    is never mistaken for a complete one. With ``allow_truncated=True`` (for test runs on partial
    downloads) the products read so far are kept, a warning is printed, and ``status["truncated"]``
    is set when a ``status`` dict is passed.
    """
    fmt = fmt or detect_format(source)
    rows = 0
    fh = open_text(source)
    try:
        if fmt == "jsonl":
            for line in fh:
                rows += 1
                line = line.strip()
                if not line:
                    continue
                try:
                    rec = json.loads(line)
                except json.JSONDecodeError:
                    continue
                yield product_from_json(rec)
        else:
            csv.field_size_limit(min(sys.maxsize, 2**31 - 1))
            reader = csv.DictReader(fh, delimiter="\t", quoting=csv.QUOTE_NONE)
            for row in reader:
                rows += 1
                if not row.get("code"):
                    continue
                yield product_from_csv_row(row)
    except STREAM_ERRORS as exc:
        message = (f"the export stream ended early after {rows:,} rows ({type(exc).__name__}: {exc}); "
                   "the download probably dropped or the file is damaged")
        if not allow_truncated:
            raise TruncatedSource(f"{message}. Stopped instead of using partial data: re-run, or pass "
                                  "--allow-truncated to snap-rules build to use the partial data for testing.") from exc
        if status is not None:
            status["truncated"] = True
        print(f"warning: {message}; keeping the {rows:,} rows read so far (partial data).", file=sys.stderr)
    finally:
        fh.close()


def load_jsonl(path: str | Path) -> list[Product]:
    return list(iter_products(str(path), "jsonl"))


def fetch_product(code: str, timeout: float = 20.0) -> Product | None:
    """Look one barcode up on the Open Food Facts API (network; optional)."""
    url = OFF_API.format(code=code)
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310
            data = json.load(resp)
    except Exception:  # pragma: no cover - network
        return None
    if data.get("status") != 1 or not data.get("product"):
        return None
    rec = dict(data["product"])
    rec["code"] = code
    return product_from_json(rec)
