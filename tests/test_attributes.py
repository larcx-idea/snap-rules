from snap_rules.product import Product
from conftest import (BUTTERFINGER, COKE, DIET_COKE, FRAPPUCCINO, KITKAT, LACROIX, OCEAN_SPRAY, PEDIALYTE,
                      SNAPPLE, SNICKERS, TROPICANA, TWIZZLERS, YOOHOO)


def facts(**kw):
    kw.setdefault("code", "0000000000000")
    return Product(**kw).facts


def test_flour_detection(product):
    assert product(KITKAT).facts.has_flour().value is True
    assert product(SNICKERS).facts.has_flour().value is False
    assert product(TWIZZLERS).facts.has_flour().value is True
    assert "peanut flour" in product(BUTTERFINGER).facts.has_flour().detail
    assert facts(ingredients_text="").has_flour().value is None
    # a wafer with no flour listed can't be settled either way
    assert facts(ingredients_text="sugar, wafer, cocoa butter").has_flour().value is None
    # Spanish labels count too
    assert facts(ingredients_text="azúcar, harina de trigo, cacao").has_flour().value is True


def test_sweeteners(product):
    assert product(COKE).facts.sweeteners().value is True
    assert "aspartame" in product(DIET_COKE).facts.artificial_sweeteners
    assert product(LACROIX).facts.sweeteners().value is False
    assert facts(ingredients_text="").sweeteners().value is None
    # additive codes are enough when the text is OCR noise
    assert facts(ingredients_text="watr, flavr", additives=("en:e955",)).sweeteners().value is True
    assert facts(ingredients_text="sugar alcohol free water, salt").nutritive_sweeteners == []


def test_juice_estimates(product):
    assert product(TROPICANA).facts.juice().percent == 100
    oc = product(OCEAN_SPRAY).facts.juice()
    assert oc.percent is not None and oc.percent < 50 and oc.estimated
    assert product(SNAPPLE).facts.juice().percent < 50
    assert product(COKE).facts.juice().percent == 0
    assert facts(name="Fruit punch 10% juice", ingredients_text="water, sugar, apple juice").juice().percent == 10


def test_milk_carbonation_and_categories(product):
    assert product(FRAPPUCCINO).facts.contains_milk().value is True
    assert product(YOOHOO).facts.contains_milk().value is True
    assert product(COKE).facts.is_carbonated().value is True
    assert product(PEDIALYTE).facts.is_carbonated().value is False
    assert product(PEDIALYTE).facts.is_oral_rehydration().value is True
    assert product(SNICKERS).facts.candy_category().value is True
    assert product(COKE).facts.is_beverage().value is True
    assert product(SNICKERS).facts.is_beverage().value is False


def test_bad_label_data_is_ignored():
    f = facts(ingredients_text="water, cane sugar", sugars_100g=25, added_sugars_100g=2300)
    assert f.added_sugars_100g is None
    f = facts(ingredients_text="water, high fructose corn syrup", sugars_100g=10, added_sugars_100g=0)
    assert f.added_sugars_100g is None  # syrup listed but zero added sugar: data error
    f = facts(ingredients_text="carbonated water, caffeine", caffeine_mg_100g=0)
    assert f.caffeine_mg_100ml is None


def test_uncategorised_products_use_ingredient_order():
    # candy-like: sweetener first
    assert facts(name="Gummy things", ingredients_text="corn syrup, sugar, gelatin").candy_category().value is True
    assert facts(ingredients_text="corn syrup, sugar, gelatin, citric acid").candy_category().value is None
    # sugar is minor: not candy
    assert facts(ingredients_text="tomatoes, water, sugar, salt").candy_category().value is False
    # a marinade named after juice is not a drink
    f = facts(name="Lemon Pepper With Lemon Juice",
              ingredients_text="water, lemon juice from concentrate, high fructose corn syrup, salt, vinegar, soybean oil")
    assert f.is_beverage().value is False
    # beer bratwurst is food, not alcohol
    assert facts(name="Beer Bratwurst Sausage", ingredients_text="pork, beer, salt").is_alcoholic().value is False


def test_sweetener_phrases_are_not_solid_food():
    # "corn" inside "high fructose corn syrup" used to make sodas "solid food"
    f = facts(name="Sangrita Blast", ingredients_text="carbonated water, high fructose corn syrup, citric acid, caramel color")
    assert f.is_beverage().value is True
    assert "estimated" in f.is_beverage().detail
    f = facts(ingredients_text="water, corn syrup, citric acid, natural flavor")
    assert f.is_beverage().value is None  # liquid first, no category: can't tell
    f = facts(ingredients_text="water, corn, salt, sugar")
    assert f.is_beverage().value is False  # real corn is solid food


def test_single_ingredient_chocolate_is_not_ruled_out():
    f = facts(name="Solid Milk Chocolate", ingredients_text="milk chocolate (sugar, milk, cocoa butter, chocolate, soy lecithin)")
    assert f.candy_category().value is None
    assert facts(ingredients_text="sugar").candy_category().value is False  # a sweetener alone isn't a confection
    f = facts(name="Milk Chocolate With Caramelized Almonds", ingredients_text="sugar, cocoa butter, cocoa mass, almonds")
    assert f.candy_category().value is None
    assert f.is_beverage().value is False
    assert facts(name="Chocolate Syrup", ingredients_text="corn syrup, sugar, cocoa").candy_category().value is False


def test_coffee_is_not_tea():
    assert facts(name="Southern Style Sweet Tea", ingredients_text="water, sugar, tea").is_coffee().value is False
    assert facts(name="Iced Coffee", ingredients_text="brewed coffee, sugar").is_coffee().value is True
    assert facts(name="Chai Tea Latte", ingredients_text="water, black tea, sugar").is_coffee().value is False
    assert facts(categories=("en:iced-coffees",)).is_coffee().value is True
