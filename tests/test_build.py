import csv
import json
from pathlib import Path

import pytest

from snap_rules.build import (ELIGIBILITY_COLUMNS, build_dataset, compact_findings, dedupe, expand_findings,
                              export_rules, group_findings, load_sample, parity_cases, web_record)
from snap_rules.definitions import evaluate_all

ROOT = Path(__file__).resolve().parent.parent


def test_sample_build_outputs(tmp_path):
    from datetime import date

    s = build_dataset("sample", tmp_path, on=date(2026, 11, 27), web_dir=tmp_path / "web")
    assert s["products"] == 75
    assert "ID" in s["states"] and "NE" in s["states"] and "IA" not in s["states"]  # vacated states skipped
    with open(tmp_path / "eligibility.csv", newline="") as fh:
        rows = list(csv.DictReader(fh))
    assert list(rows[0]) == ELIGIBILITY_COLUMNS
    assert {r["status"] for r in rows} == {"eligible", "restricted", "needs_human_check"}
    kk = [r for r in rows if r["upc"] == "0034000002467" and r["state"] == "NE"][0]
    assert "2027-03-01 NE-candy restricted" in kk["upcoming"]
    assert (tmp_path / "by-state" / "ID.csv").exists()
    assert json.loads((tmp_path / "summary.json").read_text())["states"]["ID"]["restricted"] > 10


def test_parquet_output(tmp_path):
    pytest.importorskip("pyarrow")
    build_dataset("sample", tmp_path, parquet=True, states=["ID"])
    import pyarrow.parquet as pq

    assert pq.read_table(tmp_path / "eligibility.parquet").num_rows == 75
    build_dataset("sample", tmp_path / "gz", parquet=True, states=["ID", "MT"], compress=True)  # reads the .csv.gz
    assert pq.read_table(tmp_path / "gz" / "eligibility.parquet").num_rows == 150


def test_compact_findings_roundtrip():
    for p in load_sample()[:20]:
        full = evaluate_all(p)
        compact = compact_findings(full)
        back = expand_findings(compact)
        for k, f in back.items():
            assert full[k] == f
        assert expand_findings(group_findings(compact)) == back  # grouped web records lose nothing


def test_web_records_store_each_reason_once():
    p = dedupe(load_sample())["0034000560028"]  # Twizzlers: nine drink definitions give the same reason
    f = web_record(p, evaluate_all(p))["f"]
    assert any("," in k for k in f)
    assert len(f) == len({tuple(v) for v in f.values()})


def test_committed_web_data_is_current():
    """data/web must be regenerated (snap-rules web) whenever rules or definitions change."""
    web = ROOT / "data" / "web"
    assert json.loads((web / "rules.json").read_text()) == export_rules()
    products = dedupe(load_sample())
    on_disk = {}
    for f in (web / "products").glob("*.json"):
        on_disk.update(json.loads(f.read_text()))
    assert set(on_disk) == set(products)
    for key, p in products.items():
        assert on_disk[key] == web_record(p, evaluate_all(p)), key


def test_parity_fixture_is_current():
    """tests/fixtures/parity.json must be regenerated (python scripts/make_parity.py) when rules change."""
    committed = json.loads((ROOT / "tests" / "fixtures" / "parity.json").read_text())
    assert committed == json.loads(json.dumps(parity_cases()))
