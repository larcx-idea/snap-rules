from datetime import date

from snap_rules import STATES, evaluate
from snap_rules.definitions import DEFINITIONS, Finding, evaluate_all
from snap_rules.engine import CHECK, ELIGIBLE, RESTRICTED, evaluate_findings, not_found_verdict
from snap_rules.states import all_rules, get_state, state_status
from conftest import COKE, KITKAT, PEDIALYTE, SNICKERS


def test_iowa_vacated(product):
    s = product(SNICKERS)
    assert evaluate(s, "IA", date(2026, 3, 1)).status == RESTRICTED
    assert evaluate(s, "IA", date(2026, 6, 21)).status == RESTRICTED
    v = evaluate(s, "IA", date(2026, 6, 22))
    assert v.status == ELIGIBLE
    assert any("vacated on Jun 22, 2026" in n for n in v.notes)
    assert evaluate(product(KITKAT), "IA", date(2026, 3, 1)).status == ELIGIBLE  # flour, even before vacatur


def test_nebraska_effective_dates(product):
    coke = product(COKE)
    assert evaluate(coke, "NE", date(2026, 1, 15)).status == RESTRICTED  # first waiver
    assert evaluate(coke, "NE", date(2026, 7, 1)).status == ELIGIBLE  # vacated
    v = evaluate(coke, "NE", date(2026, 11, 30))
    assert v.status == ELIGIBLE
    assert any("Starting Dec 1, 2026" in n and "will be restricted" in n for n in v.notes)
    assert evaluate(coke, "NE", date(2026, 12, 1)).status == RESTRICTED
    kk = product(KITKAT)
    assert evaluate(kk, "NE", date(2027, 2, 28)).status == ELIGIBLE
    assert evaluate(kk, "NE", date(2027, 3, 1)).status == RESTRICTED


def test_upcoming_watchlist_states(product):
    s = product(SNICKERS)
    assert evaluate(s, "WY", date(2027, 1, 31)).status == ELIGIBLE
    assert evaluate(s, "WY", date(2027, 2, 1)).status == CHECK
    # Nevada: FNS target implementation date Feb 1, 2028
    assert state_status(get_state("NV"), date(2026, 11, 27)) == "upcoming"
    assert evaluate(s, "NV", date(2028, 1, 31)).status == ELIGIBLE
    assert evaluate(s, "NV", date(2028, 2, 1)).status == CHECK


def test_fns_target_dates_for_assumed_states(product):
    # FNS page (updated Nov 12, 2026): Louisiana Feb 18, 2026; Utah Jan 1, 2026
    coke = product(COKE)
    assert evaluate(coke, "LA", date(2026, 2, 17)).status == ELIGIBLE
    assert evaluate(coke, "LA", date(2026, 2, 18)).status == RESTRICTED
    assert evaluate(coke, "UT", date(2025, 12, 31)).status == ELIGIBLE
    assert evaluate(coke, "UT", date(2026, 1, 1)).status == RESTRICTED


def test_state_without_rules(product):
    v = evaluate(product(SNICKERS), "MI", date(2026, 11, 27))
    assert v.status == ELIGIBLE
    assert "only federal SNAP rules apply" in v.notes[0]


def test_reasons_carry_citations(product):
    v = evaluate(product(PEDIALYTE), "ID", date(2026, 11, 27))
    assert v.restricted and v.restricted[0].citation_url.startswith("https://healthandwelfare.idaho.gov/")
    assert v.headline("shopper") == "You can't buy this with SNAP here"


def test_assumed_contested_becomes_check():
    findings = {"sst_candy": Finding("N", "Contains flour.", contested=True)}
    assert evaluate_findings(findings, "ID", date(2026, 11, 27)).status == ELIGIBLE  # transcribed
    assert evaluate_findings(findings, "LA", date(2026, 11, 27)).status == CHECK  # assumed


def test_not_found():
    v = not_found_verdict("012345678905", "TX")
    assert v.status == CHECK and v.check[0].rule_id == "not-found"


def test_registry_is_consistent():
    ids = [r.id for r in all_rules()]
    assert len(ids) == len(set(ids)), "rule ids must be unique"
    for r in all_rules():
        assert r.definition in DEFINITIONS, r.id
        assert r.citation.url.startswith("https://"), r.id
        assert r.verification in ("transcribed", "assumed", "untranscribed"), r.id
        if r.vacated and r.effective:
            assert r.vacated > r.effective, r.id
    active = sorted(c for c, s in STATES.items() if state_status(s, date(2026, 11, 27)) == "active")
    assert active == ["AR", "FL", "ID", "IN", "LA", "MT", "ND", "OK", "SC", "TX", "UT", "VA"]


def test_every_definition_runs_on_every_sample(products):
    for p in products.values():
        f = evaluate_all(p)
        assert set(f) == set(DEFINITIONS)
        assert all(x.code in ("Y", "N", "?") and x.reason for x in f.values())
