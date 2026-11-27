import gzip
import json
from pathlib import Path

import pytest

from snap_rules.build import build_dataset
from snap_rules.cli import main
from snap_rules.off import TruncatedSource, detect_format, iter_products, product_from_json

FIXTURE = Path(__file__).parent / "fixtures" / "off_export_excerpt.csv"


def test_csv_export_rows_parse():
    products = {p.code: p for p in iter_products(str(FIXTURE))}
    assert len(products) == 9
    soda = products["0009450042233"]
    assert "en:sodas" in soda.categories
    assert soda.ingredients_text.lower().startswith("carbonated water")
    assert "en:united-states" in soda.countries


def _cut_export(tmp_path):
    gz = tmp_path / "export.csv.gz"
    gz.write_bytes(gzip.compress(FIXTURE.read_bytes()))
    cut = tmp_path / "cut.csv.gz"
    data = gz.read_bytes()
    cut.write_bytes(data[: len(data) // 2])  # a dropped download
    return gz, cut


def test_gzip_and_truncated_streams(tmp_path, capsys):
    gz, cut = _cut_export(tmp_path)
    assert len(list(iter_products(str(gz)))) == 9
    with pytest.raises(TruncatedSource, match="ended early"):
        list(iter_products(str(cut)))  # a partial export is never passed off as complete
    status = {}
    partial = list(iter_products(str(cut), allow_truncated=True, status=status))
    assert 0 < len(partial) < 9 and status == {"truncated": True}
    assert "partial data" in capsys.readouterr().err


def test_truncated_export_fails_the_build(tmp_path, capsys):
    _, cut = _cut_export(tmp_path)
    out = tmp_path / "out"
    with pytest.raises(TruncatedSource):
        build_dataset(str(cut), out, country=None, states=["ID"])
    assert not (out / "summary.json").exists()  # nothing published
    # the CLI turns it into one error line and a non-zero exit
    assert main(["build", str(cut), "--out", str(out), "--country", "any", "--states", "ID"]) == 1
    err = capsys.readouterr().err
    assert err.startswith("snap-rules build: error:") and err.count("\n") == 1
    # a limited test build (or --allow-truncated) keeps the partial data and says so
    s = build_dataset(str(cut), out, country=None, states=["ID"], limit=100)
    assert s["truncated"] is True and 0 < s["products"] < 9
    assert json.loads((out / "summary.json").read_text())["truncated"] is True
    s = build_dataset(str(FIXTURE), tmp_path / "full", states=["ID"])
    assert s["truncated"] is False


def test_gzip_outputs(tmp_path):
    s = build_dataset(str(FIXTURE), tmp_path / "out", states=["ID"], compress=True)
    assert s["products"] == 5
    with gzip.open(tmp_path / "out" / "by-state" / "ID.csv.gz", "rt") as fh:
        assert fh.readline().startswith("upc,state,as_of,status")
    assert (tmp_path / "out" / "eligibility.csv.gz").exists() and not (tmp_path / "out" / "eligibility.csv").exists()


def test_jsonl_and_api_records(tmp_path):
    rec = {
        "code": "0049000006346",
        "product_name": "Cola",
        "categories_tags": ["en:beverages", "en:sodas"],
        "ingredients_text": "carbonated water, high fructose corn syrup",
        "nutriments": {"sugars_100g": 10.6, "caffeine_100g": 0.0095},
        "serving_quantity": "355",
        "countries_tags": ["en:united-states"],
    }
    p = product_from_json(rec)
    assert p.caffeine_mg_100g == 9.5 and p.serving_quantity == 355
    path = tmp_path / "dump.jsonl"
    path.write_text(json.dumps(rec) + "\n{broken json\n\n" + json.dumps({**rec, "code": "x"}) + "\n")
    assert [q.code for q in iter_products(str(path))] == ["0049000006346", "x"]
    assert detect_format("a.jsonl.gz") == "jsonl" and detect_format("a.csv.gz") == "csv"


def test_build_from_real_export_rows(tmp_path):
    summary = build_dataset(str(FIXTURE), tmp_path / "out", web_dir=tmp_path / "web", states=["ID", "VA"])
    # 9 rows: 2 German candies and 2 French items are filtered out as non-US
    assert summary["rows_scanned"] == 9 and summary["products"] == 5
    import csv

    with open(tmp_path / "out" / "by-state" / "ID.csv", newline="") as fh:
        by_upc = {r["upc"]: r for r in csv.DictReader(fh)}
    assert set(by_upc) == {"0009450042233", "0011110006042", "0012000171321", "0000281756504", "0011110728432"}
    assert by_upc["0009450042233"]["status"] == "restricted"  # soda with HFCS
    assert by_upc["0012000171321"]["status"] == "eligible"  # unsweetened sparkling water
    assert by_upc["0011110728432"]["status"] == "eligible"  # a marinade, not a drink
    assert by_upc["0000281756504"]["status"] == "eligible"  # chocolates made with soya flour
    manifest = json.loads((tmp_path / "web" / "manifest.json").read_text())
    assert manifest["count"] == 5
