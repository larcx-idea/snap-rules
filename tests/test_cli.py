import json

from snap_rules.cli import main


def test_check_single_state(capsys):
    assert main(["check", "03424607", "--state", "ID", "--date", "2026-11-27"]) == 0
    out = capsys.readouterr().out
    assert "Kit Kat" in out and "OK to ring up" in out and "flour" in out
    assert "Not an official USDA or state determination" in out


def test_check_json_all_states(capsys):
    assert main(["check", "0070074676081", "--state", "ID,NE,TX", "--date", "2026-12-15", "--json"]) == 0
    data = {v["state"]: v for v in json.loads(capsys.readouterr().out)}
    assert data["ID"]["status"] == "restricted"
    assert data["NE"]["status"] == "eligible"
    assert data["TX"]["status"] == "eligible"
    assert data["ID"]["restricted"][0]["citation_url"].startswith("https://")


def test_check_shopper_mode(capsys):
    main(["check", "0040000424314", "--state", "ID", "--mode", "shopper", "--date", "2026-11-27"])
    assert "You can't buy this with SNAP here" in capsys.readouterr().out


def test_unknown_barcode(capsys):
    assert main(["check", "012345678905", "--state", "TX"]) == 2
    out = capsys.readouterr().out
    assert "not in the dataset" in out and "issues/new" in out


def test_non_digit_barcode_message(capsys):
    assert main(["check", "abc", "--state", "ID"]) == 2
    out = capsys.readouterr().out
    assert "'abc' has no digits" in out and "Barcode  (" not in out


def test_states_and_explain(capsys):
    assert main(["states", "--date", "2026-11-27"]) == 0
    out = capsys.readouterr().out
    assert "ID  Idaho" in out and "VACATED" in out
    assert main(["explain", "NE", "--date", "2026-11-27"]) == 0
    out = capsys.readouterr().out
    assert "NE-candy" in out and "dhhs.ne.gov" in out


def test_build_and_web(tmp_path, capsys):
    assert main(["build", "sample", "--out", str(tmp_path / "d"), "--states", "ID", "--date", "2026-11-27"]) == 0
    assert (tmp_path / "d" / "by-state" / "ID.csv").exists()
    assert main(["web", "--out", str(tmp_path / "w")]) == 0
    assert (tmp_path / "w" / "rules.json").exists()


def test_bad_input_is_one_line_error(capsys):
    for argv in (["check", "03424607", "--state", "XX"], ["check", "03424607", "--state", ""],
                 ["check", "03424607", "--state", "ID, ,MT"], ["check", "03424607", "--date", "2026-13-01"],
                 ["explain", "ZZ"], ["states", "--date", "tomorrow"]):
        assert main(argv) == 2, argv
        err = capsys.readouterr().err
        assert err.startswith("snap-rules ") and "error:" in err and err.count("\n") == 1, argv
        assert "Traceback" not in err


def test_json_headline_follows_mode(capsys):
    main(["check", "0040000424314", "--state", "ID", "--mode", "shopper", "--json", "--date", "2026-11-27"])
    assert json.loads(capsys.readouterr().out)[0]["headline"] == "You can't buy this with SNAP here"


def test_multi_state_shows_upcoming_note(capsys):
    main(["check", "0040000424314", "--state", "ID,WY", "--date", "2026-12-15"])
    out = capsys.readouterr().out
    assert "Starting Feb 1, 2027" in out


def test_eligible_verdicts_carry_rules(capsys):
    # a plain categorised food: every state rule in effect is listed with its citation
    main(["check", "0028400516464", "--state", "ID", "--json", "--date", "2026-11-27"])
    v = json.loads(capsys.readouterr().out)[0]
    assert v["status"] == "eligible" and v["rule_ids"] == ["ID-candy", "ID-soda"]
    assert all(r["citation_url"].startswith("https://") for r in v["allowed"])
