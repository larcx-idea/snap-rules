"""Regressions from the second independent review, on real Open Food Facts records.

tests/fixtures/off_review_regressions.jsonl holds the exact records the reviewer named (ODbL, Open
Food Facts contributors), taken from the first 15,000 US products of the live export on Nov 27, 2026.
"""

from datetime import date
from pathlib import Path

import pytest

from snap_rules import Product, evaluate
from snap_rules.off import load_jsonl

FIXTURES = Path(__file__).parent / "fixtures"
ON = date(2026, 11, 27)
OK, NO, CHECK = "eligible", "restricted", "needs_human_check"
RULE_STATES = ("ID", "IN", "MT", "ND", "OK", "TX", "VA", "UT", "LA", "FL", "AR")

# Regular sodas whose records list a third of the real sugar (about 3 g per 100 ml).
LOW_SUGAR_SODAS = {"0012000140525": "Pepsi Soda", "0011161022527": "Cola", "0011110493408": "Tonic Water"}
OLD_FIXTURE_SODAS = ["0011161022404", "0011213072319"]  # Topco and Spartan root beer (off_regressions.jsonl)
SOYMILKS = ["0008273000253", "0011110429506", "0011150950053", "0011150950077", "0011150950091"]
SOLID_FOODS = {
    "0011110080691": "Cocktail Shrimp",
    "0011225127915": "Lean Cooked Ham & Water Product",
    "0015900000531": "Deli Sliced Cooked Ham And Water Product",
    "0015400074599": "Peaches Slices Packed In Water",
    "0015400012485": "Fruit Cocktail",
}
PEAR_JUICE = "0019646005508"
LIGHT_SPARKLING = "0012000152153"  # sugar second, 0.56 g/100 ml in the record


@pytest.fixture(scope="module")
def recs():
    out = {p.code: p for p in load_jsonl(FIXTURES / "off_review_regressions.jsonl")}
    out.update({p.code: p for p in load_jsonl(FIXTURES / "off_regressions.jsonl")})
    return out


def test_fixture_is_complete(recs):
    for code in list(LOW_SUGAR_SODAS) + OLD_FIXTURE_SODAS + SOYMILKS + list(SOLID_FOODS) + [PEAR_JUICE, LIGHT_SPARKLING]:
        assert code in recs, code


@pytest.mark.parametrize("code", list(LOW_SUGAR_SODAS) + OLD_FIXTURE_SODAS)
def test_implausibly_low_soda_sugar_is_never_eligible_in_montana(recs, code):
    p = recs[code]
    assert p.facts.sugar_per_8floz() <= 10  # the record really does understate the sugar
    v = evaluate(p, "MT", ON)
    assert v.status == CHECK, v.summary
    assert "Nutrition Facts" in v.summary and "first two ingredients" in v.summary
    for st in ("ID", "OK", "IN", "VA"):  # states without a sugar line still restrict it
        assert evaluate(p, st, ON).status == NO, st


def test_mountain_dew_sample_is_not_ok_in_montana(product):
    # the sample Mountain Dew record lists 3.65 g/100 ml; it was "OK" on the printable MT cheat sheet
    v = evaluate(product("01208500"), "MT", ON)
    assert v.status == CHECK


def test_low_sugar_figure_with_sugar_second_needs_a_check_in_5g_states(recs):
    p = recs[LIGHT_SPARKLING]
    for st in ("TX", "ND"):
        v = evaluate(p, st, ON)
        assert v.status == CHECK, (st, v.summary)
    assert evaluate(p, "MT", ON).status == CHECK


def test_diet_sweetener_explains_low_sugar():
    # sugar second but sucralose too: a mid-calorie drink, so the low figure is plausible
    p = Product(code="1", name="Lemon Soda", categories=("en:sodas",),
                ingredients_text="carbonated water, sugar, citric acid, sucralose", sugars_100g=2.0, serving_quantity=355)
    assert evaluate(p, "MT", ON).status == OK


def test_sugar_far_down_the_list_is_trusted():
    p = Product(code="2", name="Sparkling Water", categories=("en:sodas",),
                ingredients_text="carbonated water, natural flavor, citric acid, cane sugar", sugars_100g=1.0,
                serving_quantity=355)
    assert evaluate(p, "MT", ON).status == OK


@pytest.mark.parametrize("code", SOYMILKS)
def test_soymilk_is_a_milk_substitute_everywhere(recs, code):
    p = recs[code]
    assert p.facts.contains_milk().value is True
    for st in RULE_STATES:
        v = evaluate(p, st, ON)
        assert v.status != NO, (st, v.summary)
    assert evaluate(p, "ID", ON).status == OK


def test_plant_milk_recognised_from_water_and_base():
    p = Product(code="3", name="Original", ingredients_text="filtered water, almonds, cane sugar, sea salt")
    assert p.facts.contains_milk().value is True
    soda = Product(code="4", name="Original", ingredients_text="carbonated water, cane sugar, natural flavor")
    assert soda.facts.contains_milk().value is False
    # a sweet almond or coconut drink (sugar before the nuts) is not taken for a plant milk
    sweet = Product(code="4b", name="Almond Drink", ingredients_text="water, sugar, almond, flavor")
    assert sweet.facts.contains_milk().value is False
    coco = Product(code="4c", name="Coconut Drink", ingredients_text="water, sugar, coconut, flavor")
    assert coco.facts.contains_milk().value is False
    oat = Product(code="4e", name="Oat Drink", ingredients_text="oat base (water, oats), rapeseed oil, sea salt")
    assert oat.facts.contains_milk().value is True


def test_solid_food_name_without_ingredients_stays_a_check():
    p = Product(code="4d", name="Cocktail Shrimp")  # no ingredient list: can't rule out a drink
    assert p.facts.is_beverage().value is True
    assert evaluate(p, "ID", ON).status == CHECK


@pytest.mark.parametrize("code", list(SOLID_FOODS))
def test_solid_foods_named_like_drinks_are_not_drinks(recs, code):
    p = recs[code]
    assert p.facts.is_beverage().value is False, SOLID_FOODS[code]
    for st in RULE_STATES:
        v = evaluate(p, st, ON)
        assert v.status != NO, (st, v.summary)
        assert not any(r.category == "soft_drink" for r in v.restricted), st
    v = evaluate(p, "ID", ON)
    assert v.status == OK and "estimated" in v.summary


def test_juice_pressed_from_fruit_is_still_a_drink(recs):
    # "pear juice pressed from ... pears": the word "pears" must not make it solid food
    assert recs[PEAR_JUICE].facts.is_beverage().value is True


def test_brand_named_tea_is_still_a_drink():
    # the solid-food name check reads the product name, never the brand ("Turkey Hill" sells tea)
    p = Product(code="5", name="Sweet Tea", brand="Turkey Hill", ingredients_text="brewed tea, sugar, citric acid")
    assert p.facts.is_beverage().value is True
    assert evaluate(p, "OK", ON).status == NO


def test_beer_brand_with_no_data_is_alcohol(product):
    for st in ("ID", "MI"):
        assert evaluate(product("01811524"), st, ON).status == NO  # Bud Light
    zero = Product(code="6", name="Bud Light Zero", brand="Budweiser")
    assert zero.facts.is_alcoholic().value is not True


def test_montana_names_yerba_mate():
    p = Product(code="7", name="Yerba Mate Energy", categories=("en:beverages",),
                ingredients_text="brewed yerba mate (filtered water, yerba mate), cane sugar, citric acid",
                sugars_100g=4.0, caffeine_mg_100g=33.0, serving_quantity=458, product_quantity=458,
                product_quantity_unit="ml")
    v = evaluate(p, "MT", ON)
    assert v.status == CHECK
    assert any(r.category == "energy_drink" and "yerba mate" in r.text for r in v.check)


def test_grams_near_the_line_are_not_rounded_onto_it():
    # 4.3 g/100 ml is 10.2 g per 8 fl oz: "about 10 g" would contradict "more than 10 g"
    p = Product(code="8", name="Lemon Drink", categories=("en:sodas",),
                ingredients_text="water, natural flavor, citric acid, cane sugar", sugars_100g=4.3, serving_quantity=591)
    v = evaluate(p, "MT", ON)
    assert v.status == NO and "10.2 g" in v.summary


def test_unsweetened_juice_reason_in_montana(product):
    v = evaluate(product("0048500202753"), "MT", ON)  # Tropicana
    assert v.status == OK
    assert "flavored water" not in v.summary
