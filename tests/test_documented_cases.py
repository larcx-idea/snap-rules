"""Documented cases: each maps to a clause in a state's published text (see states.py citations)."""

from datetime import date

from conftest import (ARIZONA, BUD_LIGHT, BUTTERFINGER, CAPRI_SUN, COKE, DIET_COKE, DORITOS, FIVE_HOUR, FRAPPUCCINO,
                      GATORADE, GATORADE_ZERO, KITKAT, KLONDIKE, KOMBUCHA, LACROIX, LIQUID_IV, MONSTER, MONSTER_ULTRA,
                      NATURE_VALLEY, OCEAN_SPRAY, OREO, PEDIALYTE, POPTARTS, PRETZEL_MMS, QUEST, REESES, RED_BULL, RXBAR,
                      SNAPPLE, SNICKERS, TRIDENT, TROPICANA, TWIX, TWIZZLERS, VITAMIN, WHITE_CLAW, YOOHOO)

OK, NO, CHECK = "eligible", "restricted", "needs_human_check"


def test_idaho_flour_exception(status):
    # Idaho HB 109: candy "shall not include any preparation containing flour"
    assert status(SNICKERS, "ID") == NO
    assert status(REESES, "ID") == NO
    assert status(KITKAT, "ID") == OK
    assert status(TWIX, "ID") == OK
    assert status(TWIZZLERS, "ID") == OK
    assert status(BUTTERFINGER, "ID") == OK  # peanut flour is flour
    assert status(PRETZEL_MMS, "ID") == OK
    assert status(TRIDENT, "ID") == NO  # sugar-free gum still has sweeteners


def test_idaho_soda(status):
    assert status(COKE, "ID") == NO
    assert status(DIET_COKE, "ID") == NO
    assert status(GATORADE, "ID") == NO
    assert status(PEDIALYTE, "ID") == NO  # no medical exemption in Idaho
    assert status(LIQUID_IV, "ID") == OK  # powders that require preparation are excluded
    assert status(TROPICANA, "ID") == OK  # >50% juice
    assert status(OCEAN_SPRAY, "ID") == NO  # juice cocktail, juice listed after water
    assert status(FRAPPUCCINO, "ID") == OK  # contains milk
    assert status(YOOHOO, "ID") == OK  # whey and nonfat milk
    assert status(LACROIX, "ID") == OK  # unsweetened


def test_pedialyte_differs_by_state(status):
    assert status(PEDIALYTE, "ID") == NO
    assert status(PEDIALYTE, "NE", date(2026, 12, 15)) == OK  # Nebraska soda must be carbonated
    assert status(PEDIALYTE, "TX") == OK  # medical-grade electrolyte drink
    assert status(PEDIALYTE, "MT") == OK  # medical electrolyte replacement excluded
    assert status(PEDIALYTE, "VA") == OK  # not carbonated
    assert status(PEDIALYTE, "ND") == NO  # any artificial sweetener; no electrolyte exception


def test_kitkat_differs_by_state(status):
    assert status(KITKAT, "ID") == OK  # flour exception
    assert status(KITKAT, "ND") == NO  # "marketed or sold as candy"
    assert status(KITKAT, "OK") == NO
    assert status(KITKAT, "MT") == NO
    assert status(KITKAT, "TX") == CHECK  # Texas guidance silent on flour
    assert status(KITKAT, "IN") == CHECK  # Indiana page omits the flour clause
    assert status(KITKAT, "VA") == OK  # Virginia restricts drinks only
    assert status(KITKAT, "NE", date(2027, 3, 15)) == NO  # Nebraska candy: no flour exception


def test_montana(status):
    assert status(COKE, "MT") == NO  # >10 g sugar per 8 fl oz
    assert status(DIET_COKE, "MT") == OK  # artificially sweetened drinks excluded
    assert status(RED_BULL, "MT") == NO  # caffeine + taurine
    assert status(MONSTER_ULTRA, "MT") == CHECK  # no caffeine figure in the data
    assert status(OREO, "MT") == NO  # shelf-stable prepared dessert
    assert status(KLONDIKE, "MT") == OK  # frozen, not shelf-stable
    assert status(POPTARTS, "MT") == CHECK  # usually toasted
    assert status(RXBAR, "MT") == OK  # protein bars excluded


def test_texas_and_north_dakota_5g_line(status):
    assert status(DIET_COKE, "TX") == NO  # any artificial sweetener
    assert status(GATORADE_ZERO, "TX") == NO
    assert status(GATORADE, "TX") == NO  # 21 g added sugar per serving
    assert status(ARIZONA, "ND") == NO
    assert status(SNAPPLE, "TX") == NO
    assert status(LIQUID_IV, "ND") == NO  # ND includes drink mixes
    assert status(LIQUID_IV, "TX") == CHECK  # TX silent on mixes


def test_virginia_carbonated_only(status):
    assert status(COKE, "VA") == NO
    assert status(DIET_COKE, "VA") == NO
    assert status(RED_BULL, "VA") == NO
    assert status(ARIZONA, "VA") == OK
    assert status(GATORADE, "VA") == OK
    assert status(KOMBUCHA, "VA") == OK
    assert status(SNICKERS, "VA") == OK


def test_oklahoma_and_indiana(status):
    assert status(OREO, "OK") == OK  # cookies are not candy
    assert status(MONSTER, "OK") == NO
    assert status(TROPICANA, "IN") == OK  # sweetened only by juice
    assert status(SNAPPLE, "IN") == NO  # no juice-percentage exception
    assert status(NATURE_VALLEY, "IN") == CHECK  # sweetened bar, flour clause unclear


def test_assumed_definitions_send_contested_calls_to_a_human(status):
    assert status(COKE, "UT") == NO  # plain soda is a soft drink under any wording
    assert status(GATORADE, "UT") == CHECK  # sports drinks are treated differently across states
    assert status(KITKAT, "FL") == CHECK  # flour exception not confirmed for Florida
    assert status(SNICKERS, "FL") == NO
    assert status(OREO, "FL") == CHECK  # "prepared desserts" has no published definition


def test_untranscribed_states_never_guess(status):
    assert status(SNICKERS, "SC") == CHECK
    assert status(DORITOS, "SC") == OK
    assert status(TROPICANA, "SC") == OK


def test_federal_rules_everywhere(status):
    for st in ("ID", "MI", "NE", "CA"):
        assert status(WHITE_CLAW, st) == NO
        assert status(VITAMIN, st) == NO
        assert status(FIVE_HOUR, st) == NO  # tagged as a dietary supplement
        assert status(QUEST, st) == CHECK  # tagged as supplement and food: read the label


def test_missing_data_is_never_eligible(status):
    from snap_rules import Product, evaluate

    assert status(CAPRI_SUN, "ID") == CHECK
    blank = Product(code="0000000000000", name="Mystery Item")  # no category or ingredient data at all
    for st in ("ID", "MT", "MI"):
        assert evaluate(blank, st, date(2026, 11, 27)).status == CHECK, st


def test_beer_brand_name_with_no_other_data(status):
    # Bud Light's record has a name and nothing else; the brand name alone says beer
    assert status(BUD_LIGHT, "ID") == NO
    assert status(BUD_LIGHT, "MI") == NO
