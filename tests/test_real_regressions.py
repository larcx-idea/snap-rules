"""Regressions from real Open Food Facts records that an independent review found misjudged.

The records (tests/fixtures/off_regressions.jsonl, ODbL, Open Food Facts contributors) have no
specific category tags, so every call on them comes from the name and ingredient order.
"""

from datetime import date
from pathlib import Path

import pytest

from snap_rules import evaluate
from snap_rules.off import load_jsonl

FIXTURE = Path(__file__).parent / "fixtures" / "off_regressions.jsonl"
ON = date(2026, 11, 27)
OK, NO, CHECK = "eligible", "restricted", "needs_human_check"

SODAS = ["0011161022404", "0011213072319", "0011110016959", "0009450032135", "0012000141980"]  # HFCS root beers etc.
CHOCOLATES = ["0000609124107", "0000609346752", "0000417296003", "0009542013608"]
SWEET_TEA = "0011150511391"
SWEET_TEA_2 = "0011110489609"
NOT_DRINKS = ["0011110764157", "0011110826466", "0011110851024"]  # cocktail sauce, fruit cocktail, vinaigrette
ROOT_BEER_BARRELS = "0011822664325"
CHOCOLATE_MILK = "0011110505828"
LEMONADE_MIX = "0011110871657"


@pytest.fixture(scope="module")
def recs():
    return {p.code: p for p in load_jsonl(FIXTURE)}


def test_fixture_records_have_no_category_tags(recs):
    assert len(recs) == 17
    assert all(not p.facts.specific_cats for p in recs.values())


@pytest.mark.parametrize("code", SODAS)
def test_hfcs_sodas_are_drinks_not_solid_food(recs, code):
    f = recs[code].facts
    assert f.is_beverage().value is True  # "corn" inside "high fructose corn syrup" is not solid food
    for st in ("ID", "OK", "VA", "IN"):
        assert evaluate(recs[code], st, ON).status == NO, st
    for st in ("TX", "ND"):  # 5 g line: restricted, or a check when the serving size is missing
        assert evaluate(recs[code], st, ON).status != OK, st


@pytest.mark.parametrize("code", CHOCOLATES)
def test_uncategorised_chocolate_is_never_eligible_candy(recs, code):
    p = recs[code]
    assert p.facts.candy_category().value is not False
    for st in ("ID", "OK", "TX", "ND", "MT", "IN"):
        assert evaluate(p, st, ON).status != OK, st


def test_sweet_tea_is_not_excused_as_coffee_in_oklahoma(recs):
    for code in (SWEET_TEA, SWEET_TEA_2):
        v = evaluate(recs[code], "OK", ON)
        assert v.status == NO, code
        assert "offee" not in v.summary
        assert recs[code].facts.is_coffee().value is False


def test_condiments_named_after_drinks_are_not_drinks(recs):
    for code in NOT_DRINKS:
        assert recs[code].facts.is_beverage().value is False, code
        v = evaluate(recs[code], "ID", ON)
        assert v.status == OK, code
        assert "estimated" in v.summary


def test_sweetener_first_drink_names_are_not_trusted(recs):
    # "Root Beer Barrels" is hard candy; "Pink Lemonade" with sugar first is a powder mix
    for code in (ROOT_BEER_BARRELS, LEMONADE_MIX):
        assert recs[code].facts.is_beverage().value is None, code
        assert evaluate(recs[code], "ID", ON).status == CHECK, code


def test_chocolate_milk_stays_a_milk_drink(recs):
    p = recs[CHOCOLATE_MILK]
    assert p.facts.is_beverage().value is True
    v = evaluate(p, "ID", ON)
    assert v.status == OK and "milk" in v.summary


def test_every_verdict_has_a_reason_and_rule(recs):
    for p in recs.values():
        for st in ("ID", "IN", "MT", "ND", "OK", "TX", "VA", "NE", "SC"):
            v = evaluate(p, st, ON)
            assert v.summary.strip(), (p.code, st)
            if not v.rule_ids:  # only federal rules apply yet (Nebraska before Dec 1, 2026)
                assert "No state food restriction in effect" in v.summary, (p.code, st)
                continue
            assert all(r.citation_url.startswith("https://") for r in v.reasons), (p.code, st)


def test_estimated_calls_say_so(recs):
    for p in recs.values():
        v = evaluate(p, "ID", ON)
        if v.status == OK:
            assert "estimated" in v.summary or "milk" in v.summary, p.code
