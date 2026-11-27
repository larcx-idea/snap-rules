"""Product model and the attribute extractors the rules are written against.

Every extractor returns an :class:`Evidence` with a tri-state value:
``True`` / ``False`` when the data supports a call, ``None`` when it does not.
Rules must treat ``None`` as "cannot tell" and never guess.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from functools import cached_property

ML_PER_FL_OZ = 29.5735


@dataclass(frozen=True)
class Evidence:
    value: bool | None
    detail: str = ""

    def __bool__(self) -> bool:  # pragma: no cover - guard against accidental truthiness
        raise TypeError("Evidence is tri-state; compare .value explicitly")


@dataclass(frozen=True)
class Juice:
    percent: float | None
    detail: str = ""
    estimated: bool = False


@dataclass
class Product:
    """The subset of product attributes the rules use. Usually built from Open Food Facts."""

    code: str
    name: str = ""
    brand: str = ""
    quantity: str = ""
    categories: tuple[str, ...] = ()
    ingredients_text: str = ""
    additives: tuple[str, ...] = ()
    labels: tuple[str, ...] = ()
    sugars_100g: float | None = None
    added_sugars_100g: float | None = None
    caffeine_mg_100g: float | None = None
    alcohol_100g: float | None = None
    fruit_estimate_100g: float | None = None
    serving_quantity: float | None = None
    product_quantity: float | None = None
    product_quantity_unit: str = ""
    countries: tuple[str, ...] = ()
    extra: dict = field(default_factory=dict, compare=False, repr=False)

    @cached_property
    def facts(self) -> "Facts":
        return Facts(self)


def _fold(text: str) -> str:
    """Lowercase, strip accents, collapse whitespace."""
    text = unicodedata.normalize("NFKD", text or "")
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    return re.sub(r"\s+", " ", text.lower()).strip()


def _any_cat(cats: set[str], wanted: set[str]) -> str | None:
    for c in sorted(cats & wanted):
        return c
    return None


def _pretty_cat(tag: str) -> str:
    return tag.split(":", 1)[-1].replace("-", " ")


# --- vocabularies -----------------------------------------------------------------------------

FLOUR_RE = re.compile(r"\b((?:[a-z]+ )?(?:flour|harina|farine))\b")
FLOUR_HINT_RE = re.compile(r"\b(wafer|wafers|biscuit|biscuits|cookie|cookies|pretzel|pretzels|cracker|crackers|cake)\b")

NUTRITIVE_RE = re.compile(
    r"\b("
    r"high fructose corn syrup|corn syrup solids|corn syrup|glucose syrup|glucose-fructose syrup|"
    r"invert sugar|cane sugar|beet sugar|brown sugar|powdered sugar|coconut sugar|sugar|sugars|"
    r"dextrose|fructose|glucose|sucrose|maltose|honey|agave(?: syrup| nectar)?|maple syrup|molasses|"
    r"rice syrup|tapioca syrup|cassava syrup|date syrup|malt syrup|evaporated cane juice|cane juice|"
    r"treacle|syrup|azucar|jarabe|sucre|miel|dextrosa"
    r")\b"
)
ARTIFICIAL_RE = re.compile(
    r"\b(sucralose|aspartame|acesulfame(?: potassium| k)?|ace-k|saccharin|neotame|advantame|cyclamate|sucraloge)\b"
)
NATURAL_NONNUTRITIVE_RE = re.compile(
    r"\b(stevia|steviol glycosides?|rebaudioside(?: [a-z])?|reb a|monk fruit(?: extract)?|luo han guo|mogrosides?|thaumatin)\b"
)
SUGAR_ALCOHOL_RE = re.compile(r"\b(erythritol|xylitol|sorbitol|maltitol|isomalt|mannitol|lactitol|allulose|tagatose)\b")
ARTIFICIAL_ADDITIVES = {"en:e950", "en:e951", "en:e952", "en:e954", "en:e955", "en:e961", "en:e962", "en:e969"}
NATURAL_NN_ADDITIVES = {"en:e960", "en:e960a", "en:e957"}
SUGAR_ALCOHOL_ADDITIVES = {"en:e420", "en:e421", "en:e953", "en:e965", "en:e966", "en:e967", "en:e968"}

MILK_RE = re.compile(
    r"\b(milk|milks|cream|whey|casein|caseinate|buttermilk|half and half|half & half|milkfat|yogurt|yoghurt|kefir|"
    r"(?:almond|soy|oat|rice|coconut|cashew|hemp|pea|flax|macadamia)\s?milk|leche)\b"
)
# A milk substitute named as one ("Plain Soymilk", "Oat Beverage") even when its ingredient list only says
# "filtered water, whole organic soybeans, ...". Every state definition excludes milk substitutes.
# ("... drink" names are left out: "coconut drink", "rice drink" or "almond drink" are also sweetened drinks.)
PLANT_MILK_NAME_RE = re.compile(
    r"\b((?:soy|almond|oat|cashew|hemp|pea|flax|macadamia|pistachio|walnut|hazelnut|plant[- ]based|"
    r"non-?dairy|dairy[- ]free)\s?(?:milk|beverage)|(?:rice|coconut)\s?milk(?: beverage)?|"
    r"soymilk|almondmilk|oatmilk|ricemilk|coconutmilk)\b"
)
PLANT_BASE_FIRST_RE = re.compile(r"^(?:organic )?(oat|almond|soy|cashew) base\b")
# The base of a plant milk, listed right after water ("filtered water, whole organic soybeans").
PLANT_BASE_RE = re.compile(
    r"^(?:whole |organic |whole organic |hulled |dehulled |ground |raw |gluten-free |rolled |whole grain )*"
    r"(soybeans?|soy beans|almonds?|almond butter|oats|oat base|oat flour|cashews?|cashew butter|hemp seeds?|"
    r"pea protein|macadamia nuts?|hazelnuts?|walnuts?|pistachios?)$"
)
JUICE_WORD_RE = re.compile(r"\b(juices?|jugos?|coconut water|nectar)\b")
JUICE_PCT_RE = re.compile(
    r"(\d{1,3}(?:\.\d+)?)\s?%\s?(?:real |pure |fruit |vegetable |fruit and vegetable |natural )*(?:fruit )?juices?\b"
)
JUICE_PCT_RE2 = re.compile(r"\bjuice(?: content)?:?\s?(\d{1,3}(?:\.\d+)?)\s?%")
CARBONATION_RE = re.compile(r"\b(carbonated|carbon dioxide|sparkling water|soda water|seltzer|agua carbonatada)\b")
STIMULANT_RE = re.compile(r"\b(taurine|guarana|glucuronolactone|ginseng|panax)\b")
# Herbal stimulants some states name as well (Montana: "yerba mate, or other stimulants, including herbal
# stimulants"). Kept apart because other states' lists don't name them.
HERBAL_STIMULANT_RE = re.compile(r"\b(yerba mate|guayusa|mate extract|mate tea|green coffee bean extract|green coffee extract)\b")
CAFFEINE_RE = re.compile(r"\bcaffeine\b")
WATER_FIRST_RE = re.compile(
    r"^(?:filtered |purified |reverse osmosis |spring |pure |triple filtered |carbonated |sparkling )*water\b"
)

BEVERAGE_CATS = {
    "en:beverages", "en:non-alcoholic-beverages", "en:soft-drinks", "en:sodas", "en:carbonated-drinks",
    "en:waters", "en:juices", "en:fruit-juices", "en:energy-drinks", "en:sports-drinks", "en:iced-teas",
    "en:tea-based-beverages", "en:coffee-drinks", "en:iced-coffees", "en:milks", "en:dairy-drinks",
    "en:sweetened-beverages", "en:artificially-sweetened-beverages", "en:fruit-based-beverages",
    "en:kombuchas", "en:colas", "en:flavored-waters", "en:spring-waters", "en:mineral-waters",
    "en:plant-based-milk-alternatives", "en:milk-substitutes", "en:flavoured-milks", "en:chocolate-milks",
    "en:nectars", "en:smoothies", "en:lemonade", "en:still-fruit-soft-drinks", "en:alcoholic-beverages",
}
PREPARATION_CATS = {
    "en:beverage-preparations", "en:tea-bags", "en:tea-leaves", "en:coffees", "en:ground-coffees",
    "en:coffee-beans", "en:instant-coffees", "en:instant-beverages", "en:powdered-drink-mixes",
    "en:drink-mixes", "en:syrups", "en:cordials", "en:drink-concentrates", "en:concentrated-juices",
    "en:powdered-beverages", "en:cocoa-and-chocolate-powders", "en:hot-chocolate-powders",
}
CANDY_CATS = {
    "en:candies", "en:confectioneries", "en:chocolate-candies", "en:candy-chocolate-bars", "en:bonbons",
    "en:chewing-gums", "en:chewing-gum", "en:gummies", "en:gummy-candies", "en:lollipops",
    "en:hard-candies", "en:marshmallows", "en:licorice", "en:liquorice", "en:liquorice-candies",
    "en:caramels", "en:toffees", "en:mints", "en:breath-mints", "en:jelly-beans", "en:dragees",
    "en:pralines", "en:nougats", "en:fudge", "en:candy-canes", "en:cotton-candy", "en:chocolates",
    "en:milk-chocolates", "en:dark-chocolates", "en:white-chocolates", "en:chocolate-bars",
    "en:filled-chocolates", "en:peanut-butter-cups", "en:chocolate-covered-nuts",
    "en:chocolate-covered-raisins", "en:fruit-chews", "en:sour-candies", "en:jellies-candies",
}
NOT_CANDY_CATS = {
    "en:chocolate-chips", "en:cooking-chocolates", "en:baking-chocolates", "en:cocoa-powders",
    "en:chocolate-spreads", "en:chocolate-biscuits", "en:chocolate-cakes", "en:chocolate-cereals",
    "en:ice-creams", "en:frozen-desserts", "en:biscuits-and-cakes", "en:breakfast-cereals",
}
CANDY_NAME_RE = re.compile(
    r"\b(candy|candies|candy bar|chocolate bar|gummies|gummy|lollipops?|licorice|liquorice|taffy|caramels|"
    r"chewing gum|bubble gum|gum|mints|toffee|jelly beans|truffles|fruit chews|hard candy|m&m'?s)\b"
)
# Words that make a name look like a sweet even when it also names a food ("Milk Chocolate With Almonds").
SWEET_NAME_RE = re.compile(
    r"\b(chocolates?|choc|truffles?|bonbons?|pralines?|fudge|toffee|nougat|caramels?|marshmallows?|"
    r"confections?|confectionery|brittle|bark|peanut butter cups?)\b"
)
# Food words a sweet name can contain and still be candy ("Milk Chocolate With Almonds", "Chocolate
# Jelly Rings", "Dark Chocolate Coffee Beans"). Words like syrup, spread or granola still win.
SWEET_OK_FOOD = {"nuts", "almonds", "peanuts", "cashews", "cheese", "popcorn", "chips", "beans", "jelly", "sugar",
                 "honey", "yogurt", "rice", "crackers"}
CANDYISH_RE = re.compile(r"chocolate|candy|candies|confection|caramel|fudge|nougat|marshmallow|toffee|coating")
SNACK_BAR_CATS = {
    "en:cereal-bars", "en:granola-bars", "en:protein-bars", "en:energy-bars", "en:nutrition-bars",
    "en:fruit-bars", "en:nut-bars", "en:meal-replacement-bars", "en:breakfast-bars", "en:snack-bars",
}
SNACK_BAR_NAME_RE = re.compile(r"\b(protein bar|granola bar|cereal bar|energy bar|nutrition bar|rxbar|meal replacement bar)\b")
DESSERT_CATS = {
    "en:desserts", "en:biscuits-and-cakes", "en:biscuits", "en:cookies", "en:cakes", "en:pastries",
    "en:sweet-pastries", "en:snack-cakes", "en:donuts", "en:doughnuts", "en:pies", "en:sweet-pies",
    "en:brownies", "en:puddings", "en:dairy-desserts", "en:ice-creams", "en:frozen-desserts",
    "en:ice-creams-and-sorbets", "en:toaster-pastries", "en:muffins", "en:cupcakes", "en:sweet-rolls",
    "en:cinnamon-rolls", "en:sponge-cakes", "en:filled-biscuits", "en:sandwich-cookies",
}
DESSERT_NAME_RE = re.compile(
    r"\b(cookies?|cakes?|cupcakes?|pies|brownies?|donuts?|doughnuts?|pudding|honey buns?|danish|"
    r"pastr(?:y|ies)|muffins?|toaster pastries|snack cakes?|creme pies|twinkies|ice cream)\b"
)
FROZEN_CATS = {
    "en:frozen-foods", "en:frozen-desserts", "en:ice-creams", "en:ice-creams-and-sorbets",
    "en:frozen-sticks", "en:ice-cream-bars", "en:yogurts", "en:refrigerated-foods",
}
BAKING_CATS = {
    "en:chocolate-chips", "en:baking-decorations", "en:sprinkles", "en:sugars", "en:honeys",
    "en:maple-syrups", "en:cocoa-powders", "en:cooking-helpers", "en:baking-chocolates",
    "en:cooking-chocolates", "en:baking-mixes", "en:flours",
}
BAKING_NAME_RE = re.compile(r"\b(baking chips|morsels|sprinkles|melting wafers|baking chocolate|chocolate chips)\b")
ALCOHOL_CATS = {
    "en:alcoholic-beverages", "en:beers", "en:wines", "en:spirits", "en:ciders", "en:hard-seltzers",
    "en:liqueurs", "en:malt-beverages", "en:sparkling-wines", "en:lagers", "en:ales",
}
ALCOHOL_NAME_RE = re.compile(
    r"\b(hard seltzer|hard cider|hard lemonade|hard tea|malt beverage|lager|ipa|stout|vodka|whiskey|whisky|tequila|"
    r"rum|wine|merlot|cabernet|chardonnay|(?<!root )(?<!ginger )beer)\b"
)
NON_ALCOHOLIC_NAME_RE = re.compile(r"non-?alcoholic|alcohol[- ]free|\b0\.0\b")
# Major US beer and malt-drink brands, for records with no category or ingredient data. Not trusted when
# the name also says "zero" or "NA" ("Bud Light Zero", "Heineken 0.0" are non-alcoholic).
ALCOHOL_BRAND_RE = re.compile(
    r"\b(bud light|budweiser|busch light|natural light|michelob ultra|coors light|coors banquet|miller lite|"
    r"miller high life|pabst blue ribbon|keystone light|corona extra|modelo especial|heineken|twisted tea|"
    r"smirnoff ice|mike's hard|white claw|high noon)\b"
)
ALCOHOL_BRAND_EXCEPT_RE = re.compile(r"\b(zero|n/a|na|non|free)\b")
SUPPLEMENT_CATS = {"en:dietary-supplements", "en:vitamins", "en:food-supplements", "en:multivitamins"}
SUPPLEMENT_NAME_RE = re.compile(
    r"\b(dietary supplement|supplement|multivitamin|softgels?|capsules?)\b|\bvitamin [a-z0-9]+\b.*\b\d+\s?(?:mcg|mg|iu)\b"
)
FOODLIKE_CATS = BEVERAGE_CATS | SNACK_BAR_CATS | {"en:snacks", "en:bars", "en:sweet-snacks", "en:meals"}
ENERGY_CATS = {"en:energy-drinks", "en:energy-shots", "en:energy-drink-with-sugar", "en:energy-drinks-without-sugar"}
SPORTS_CATS = {"en:sports-drinks", "en:isotonic-drinks"}
SPORTS_NAME_RE = re.compile(r"\b(sports drink|thirst quencher|gatorade|powerade|bodyarmor|body armor)\b")
ORS_CATS = {"en:oral-rehydration-solutions", "en:electrolyte-solutions", "en:rehydration-solutions"}
ORS_NAME_RE = re.compile(
    r"\b(pedialyte|oral electrolyte|oral rehydration|rehydration solution|electrolyte solution|advance(?:d)? rehydration)\b"
)
MEAL_CATS = {"en:meal-replacements", "en:meal-replacement-drinks", "en:nutritional-drinks", "en:meal-replacement-shakes"}
MEAL_NAME_RE = re.compile(r"\b(nutrition shake|nutritional shake|meal replacement|nutrition drink|nutritional drink)\b")
INFANT_CATS = {"en:infant-formulas", "en:baby-milks", "en:infant-milks"}
COFFEE_TEA_CATS = {"en:coffee-drinks", "en:iced-coffees", "en:tea-based-beverages", "en:iced-teas", "en:teas", "en:coffees"}
WATER_CATS = {"en:waters", "en:spring-waters", "en:mineral-waters", "en:sparkling-waters", "en:carbonated-waters", "en:flavored-waters", "en:still-waters"}
SODA_CATS = {"en:sodas", "en:colas", "en:soft-drinks", "en:flavoured-soft-drinks", "en:still-fruit-soft-drinks", "en:carbonated-drinks", "en:lemonade"}
JUICE_100_CATS = {"en:fruit-juices", "en:orange-juices", "en:apple-juices", "en:100-fruit-juices", "en:vegetable-juices", "en:grape-juices", "en:squeezed-juices", "en:juices-from-concentrate"}
JUICE_DRINK_CATS = {"en:nectars", "en:fruit-juice-drinks", "en:juice-drinks", "en:fruit-drinks"}
CARBONATED_CATS = {"en:carbonated-drinks", "en:sodas", "en:colas", "en:sparkling-waters", "en:carbonated-waters", "en:flavored-sparkling-waters"}
STILL_CATS = {"en:non-carbonated-drinks", "en:still-waters", "en:still-fruit-soft-drinks", "en:juices", "en:fruit-juices"}
BEVERAGE_NAME_RE = re.compile(
    r"\b(drinks?|sodas?|cola|juice|lemonade|limeade|tea|water|shake|milk|(?:almond|soy|oat|rice|coconut|cashew)milk|"
    r"smoothie|kombucha|seltzer|beverages?|punch|frappuccino|latte|cocktail|root beer|ginger ale|ginger beer|"
    r"soft drinks?|tonic)\b"
)
COFFEE_CATS = {"en:coffee-drinks", "en:iced-coffees", "en:coffees", "en:cold-brew-coffees"}
COFFEE_RE = re.compile(r"\b(coffee|espresso|frappuccino|cappuccino|cold brew|latte)\b")
# Condiments named after a drink ("Cocktail Sauce", "Tea & Sage Fruit Spread") are not drinks.
CONDIMENT_NAME_RE = re.compile(
    r"\b(sauces?|spreads?|dressing|marinade|gravy|soups?|broth|salsa|dip|ketchup|mustard|mayo|mayonnaise|jam|"
    r"preserves|seasoning|vinegar|frosting|icing|gelatin|syrups?|glaze|rub)\b"
)
PREP_NAME_RE = re.compile(r"\b(drink mix|powder|powdered|concentrate|water enhancer|tea bags|k-cup|pods|instant|hydration multiplier|sticks)\b")
LIQUID_FIRST_RE = re.compile(
    r"^(?:[a-z%\-]+ ){0,4}(water|juices?|milk|coffee|tea|kombucha|almondmilk|soymilk|oatmilk)(?: from concentrate)?$"
)
FOOD_NAME_RE = re.compile(
    r"\b(soups?|sauces?|broth|stock|beans|chili|noodles?|pasta|dressing|gravy|salsa|stew|curry|marinade|ketchup|"
    r"mustard|mayo|mayonnaise|dip|pickles?|vegetables|tuna|chicken|beef|pork|turkey|rice|tofu|bread|yogurt|cheese|"
    r"frozen|meal|entree|dinner|pizza|burrito|syrup|jam|jelly|preserves|spread|seasoning|vinegar|oil|sausages?|"
    r"bratwurst|brats|ham|bacon|jerky|creamer|ices|sorbet|gelato|cereal|oatmeal|granola|crackers|chips|popcorn|"
    r"nuts|almonds|peanuts|cashews|trail mix|sugar|honey|flour|baking|frosting|icing|sherbet|gelatin|whip|"
    r"whipped topping)\b"
)
SOLID_RE = re.compile(
    r"\b(chicken|beef|pork|turkey|fish|tuna|noodles|pasta|flour|rice|beans|potatoes|cheese|eggs?|carrots|celery|"
    r"onions|tomatoes|peas|corn(?! syrup| maltodextrin| starch| dextrin)|vegetables|meat|cream|butter)\b"
)
# Solid food as the first ingredient: a name like "Cocktail Shrimp", "Fruit Cocktail" or "Ham & Water
# Product" has a drink word in it, but the product is not a drink.
SOLID_FIRST_RE = re.compile(
    r"\b(chicken|beef|pork|turkey|ham|bacon|sausages?|fish|tuna|salmon|sardines|shrimp|crab|crabmeat|clams|"
    r"oysters|lobster|meat|noodles|pasta|flour|rice|beans|potatoes|cheese|eggs?|carrots|celery|onions|tomatoes|"
    r"peas|vegetables|butter|peaches|pears|cherries|pineapple|mandarin oranges|apricots|grapes|diced|sliced|"
    r"halves|chunks|segments)\b"
)
# Names of solid foods that contain a drink word. Checked on the product name only, never the brand
# (a brand such as "Turkey Hill" also sells tea and lemonade).
SOLID_NAME_RE = re.compile(
    r"\b(ham|bacon|sausages?|shrimp|crab|salmon|sardines|tuna|clams|oysters|chicken|beef|pork|"
    r"water product|packed in (?:light |heavy )?(?:water|juice|syrup)|in (?:light |heavy )?syrup|fruit cocktail|"
    r"peaches|pears|mandarin oranges|pineapple (?:chunks|tidbits|slices)|cling)\b"
)
CARBONATED_FIRST_RE = re.compile(r"^(?:[a-z]+ )*(carbonated|sparkling|soda) water$|^(seltzer|club soda)(?: water)?$")
GENERIC_CATS = {
    "en:null", "en:undefined", "en:snacks", "en:sweet-snacks", "en:sugary-snacks", "en:specific-products",
    "en:products-for-specific-diets", "en:plant-based-foods-and-beverages", "en:plant-based-foods",
    "en:beverages-and-beverages-preparations", "en:fermented-foods", "en:products-without-gluten",
}


def _num(value) -> float | None:
    try:
        f = float(value)
    except (TypeError, ValueError):
        return None
    if f != f:  # NaN
        return None
    return f


class Facts:
    """Derived, cached attribute evidence for one product."""

    def __init__(self, product: Product):
        self.p = product
        self.cats = {c.strip().lower() for c in product.categories if c and c.strip()}
        self.raw_cats = " ".join(sorted(self.cats))
        self.ing = _fold(product.ingredients_text)
        self.name = _fold(f"{product.name} {product.brand}")
        self.additives = {a.lower() for a in product.additives}

    # --- data quality ---------------------------------------------------------------------
    @cached_property
    def specific_cats(self) -> set[str]:
        """Category tags that actually say what the product is (not 'snacks' or 'null')."""
        return {c for c in self.cats if c.startswith("en:") and c not in GENERIC_CATS}

    @cached_property
    def has_any_data(self) -> bool:
        return bool(self.specific_cats) or self.ingredients_known

    @cached_property
    def ingredients_known(self) -> bool:
        return len(re.sub(r"[^a-z]", "", self.ing)) >= 4

    @cached_property
    def first_ingredient(self) -> str:
        if not self.ingredients_known:
            return ""
        text = re.sub(r"^(ingredients?|ingredientes)\s*:\s*", "", self.ing)
        return re.split(r"[,;(\[.]", text, maxsplit=1)[0].strip()

    @cached_property
    def top_ingredients(self) -> list[str]:
        """Top-level ingredients in label order (sub-ingredients in brackets folded in)."""
        if not self.ingredients_known:
            return []
        text = re.sub(r"^(ingredients?|ingredientes)\s*:\s*", "", self.ing)
        out, depth, cur = [], 0, []
        for ch in text:
            if ch in "([{":
                depth += 1
            elif ch in ")]}":
                depth = max(0, depth - 1)
            if ch in ",;" and depth == 0:
                out.append("".join(cur).strip())
                cur = []
            else:
                cur.append(ch)
        out.append("".join(cur).strip())
        cleaned = []
        for item in out:
            item = re.sub(r"^(and |contains (?:less than )?\d+%? (?:or less )?of:?\s*|less than \d+% of:?\s*)", "", item).strip(" .:")
            if item:
                cleaned.append(item)
        return cleaned

    def _solid_first(self) -> str:
        """The first ingredient when it is plainly solid food (shrimp, ham, diced peaches), else ''."""
        if not self.ingredients_known:
            return ""
        first = self.first_ingredient
        if LIQUID_FIRST_RE.match(first) or CARBONATED_FIRST_RE.match(first):
            return ""
        if re.search(r"\b(juices?|water|milk|tea|coffee|nectar|drink|beverage|puree|concentrate)\b", first):
            return ""  # "pear juice pressed from ... pears" is still juice
        if SOLID_FIRST_RE.search(NUTRITIVE_RE.sub(" ", first)):
            return first[:40].rstrip(": ")
        return ""

    def sweetener_leads(self) -> str:
        """The nutritive sweetener (sugar, syrup...) heading the first or second ingredient, else ''.

        A regular soda lists "carbonated water, high fructose corn syrup" and carries 10 g or more of
        sugar per 100 ml; a record that says 3 g/100 ml for such a drink is very likely a data error."""
        for item in self.top_ingredients[:2]:
            head = re.split(r"[(\[]", item, maxsplit=1)[0]
            if re.search(r"\b(no|free|without|less)\b", head):
                continue
            m = NUTRITIVE_RE.search(head)
            if m:
                return m.group(1)
        return ""

    def _leads_with_sweet(self, n: int = 2) -> bool:
        """Sweetener or candy component leads the ingredient list (first item), or a candy component
        (chocolate, coating, caramel...) is within the first n items."""
        for i, item in enumerate(self.top_ingredients[:n]):
            head = re.split(r"[(\[]", item, maxsplit=1)[0]
            if CANDYISH_RE.search(head):
                return True
            if i == 0 and (NUTRITIVE_RE.search(head) or SUGAR_ALCOHOL_RE.search(head)):
                return True
        return False

    def _sugar(self, value: float | None) -> float | None:
        if value is None or value < 0 or value > 100:
            return None
        return value

    @cached_property
    def sugars_100g(self) -> float | None:
        return self._sugar(self.p.sugars_100g)

    @cached_property
    def added_sugars_100g(self) -> float | None:
        added = self._sugar(self.p.added_sugars_100g)
        total = self.sugars_100g
        if added is None:
            return None
        if total is not None and added > total + 1:
            return None  # inconsistent label data, don't trust it
        if added == 0 and self.nutritive_sweeteners and total and total > 1:
            return None  # a sugar or syrup is listed but added sugar is zero: data error
        return added

    @cached_property
    def serving_ml(self) -> float | None:
        q = _num(self.p.serving_quantity)
        if q is None or q <= 0 or q > 5000:
            return None
        return q

    def per_serving(self, per100: float | None) -> float | None:
        if per100 is None or self.serving_ml is None:
            return None
        return per100 * self.serving_ml / 100.0

    @cached_property
    def caffeine_mg_100ml(self) -> float | None:
        mg = _num(self.p.caffeine_mg_100g)
        if mg is None or mg < 0 or mg > 1000:
            return None
        if mg == 0 and CAFFEINE_RE.search(self.ing):
            return None  # caffeine is an ingredient, so a zero value is a data error
        return mg

    @cached_property
    def caffeine_listed(self) -> bool:
        """Caffeine, or an ingredient that carries it, is listed (or the label gives caffeine)."""
        if re.search(r"\b(caffeine|coffee|espresso|tea|matcha|guarana|yerba mate|mate|kola|cola nut|cocoa)\b", self.ing):
            return True
        mg = _num(self.p.caffeine_mg_100g)
        return mg is not None and mg > 0

    @cached_property
    def container_ml(self) -> float | None:
        q = _num(self.p.product_quantity)
        unit = (self.p.product_quantity_unit or "").lower()
        if q is None or q <= 0 or q > 5000:
            return None
        if unit and unit not in ("ml", "g"):
            return None
        return q

    # --- sweeteners -----------------------------------------------------------------------
    @cached_property
    def nutritive_sweeteners(self) -> list[str]:
        if not self.ingredients_known:
            return []
        found = []
        for m in NUTRITIVE_RE.finditer(self.ing):
            word = m.group(1)
            if word in ("sugar", "sugars"):
                tail = self.ing[m.end(): m.end() + 9]
                head = self.ing[max(0, m.start() - 6): m.start()]
                if tail.startswith(" alcohol") or head.endswith("no ") or tail.startswith(" free"):
                    continue
            if word not in found:
                found.append(word)
        return found

    @cached_property
    def artificial_sweeteners(self) -> list[str]:
        found = [m.group(1) for m in ARTIFICIAL_RE.finditer(self.ing)]
        if not found and self.additives & ARTIFICIAL_ADDITIVES:
            found = ["artificial sweetener (" + ", ".join(sorted(self.additives & ARTIFICIAL_ADDITIVES)).replace("en:", "").upper() + ")"]
        return list(dict.fromkeys(found))

    @cached_property
    def natural_nonnutritive_sweeteners(self) -> list[str]:
        found = [m.group(1) for m in NATURAL_NONNUTRITIVE_RE.finditer(self.ing)]
        if not found and self.additives & NATURAL_NN_ADDITIVES:
            found = ["steviol glycosides"]
        return list(dict.fromkeys(found))

    @cached_property
    def sugar_alcohols(self) -> list[str]:
        found = [m.group(1) for m in SUGAR_ALCOHOL_RE.finditer(self.ing)]
        if not found and self.additives & SUGAR_ALCOHOL_ADDITIVES:
            found = ["sugar alcohol"]
        return list(dict.fromkeys(found))

    def sweeteners(self) -> Evidence:
        """Any natural or artificial sweetener. None when the ingredient list is missing."""
        names = self.nutritive_sweeteners + self.artificial_sweeteners + self.natural_nonnutritive_sweeteners + self.sugar_alcohols
        if names:
            return Evidence(True, ", ".join(names[:3]))
        if not self.ingredients_known:
            if self.additives & (ARTIFICIAL_ADDITIVES | NATURAL_NN_ADDITIVES | SUGAR_ALCOHOL_ADDITIVES):
                return Evidence(True, "sweetener additive")
            return Evidence(None, "ingredient list missing")
        return Evidence(False, "no sweetener in the ingredient list")

    @cached_property
    def juice_word_present(self) -> bool:
        return bool(JUICE_WORD_RE.search(self.ing))

    # --- flour ----------------------------------------------------------------------------
    def has_flour(self) -> Evidence:
        if not self.ingredients_known:
            return Evidence(None, "ingredient list missing")
        m = FLOUR_RE.search(self.ing)
        if m:
            return Evidence(True, f'"{m.group(1).strip()}"')
        hint = FLOUR_HINT_RE.search(self.ing)
        if hint:
            return Evidence(None, f'lists "{hint.group(1)}" without saying whether it contains flour')
        return Evidence(False, "no flour in the ingredient list")

    # --- categories -----------------------------------------------------------------------
    def is_alcoholic(self) -> Evidence:
        c = _any_cat(self.cats, ALCOHOL_CATS)
        if c:
            return Evidence(True, _pretty_cat(c))
        if NON_ALCOHOLIC_NAME_RE.search(self.name):
            return Evidence(False)
        drinkish = self.is_beverage().value is not False and not FOOD_NAME_RE.search(self.name)
        if not drinkish:
            return Evidence(False)
        alc = _num(self.p.alcohol_100g)
        if alc is not None and 0.5 <= alc <= 80:
            return Evidence(True, f"{alc:g}% alcohol")
        m = ALCOHOL_NAME_RE.search(self.name)
        if not m and not ALCOHOL_BRAND_EXCEPT_RE.search(self.name):
            m = ALCOHOL_BRAND_RE.search(self.name)
        if m and not self.cats & (BEVERAGE_CATS - ALCOHOL_CATS):
            return Evidence(True, f'name says "{m.group(1)}"')
        for item in self.top_ingredients[:3]:
            head = re.split(r"[(\[]", item, maxsplit=1)[0]
            if re.search(r"\b(alcohol|vodka|rum|whiskey|tequila|wine|beer|malt beverage)\b", head) and "sugar alcohol" not in head:
                return Evidence(True, f'"{head.strip()}" is a main ingredient')
        return Evidence(False)

    def is_supplement(self) -> Evidence:
        c = _any_cat(self.cats, SUPPLEMENT_CATS)
        if c:
            return Evidence(True, _pretty_cat(c))
        m = SUPPLEMENT_NAME_RE.search(self.name)
        if m:
            return Evidence(True, f'name says "{m.group(0)}"')
        return Evidence(False)

    def is_foodlike(self) -> bool:
        return bool(self.cats & FOODLIKE_CATS)

    def requires_preparation(self) -> Evidence:
        c = _any_cat(self.cats, PREPARATION_CATS)
        if c:
            return Evidence(True, _pretty_cat(c))
        m = PREP_NAME_RE.search(self.name)
        if m:
            return Evidence(True, f'name says "{m.group(1)}"')
        return Evidence(False)

    def is_beverage(self) -> Evidence:
        """Ready-to-drink or preparation beverage. Alcohol counts as a beverage here.

        Without category tags the call is made from the name and the ingredient order, and the
        detail says "(estimated)" so rules can carry that into the reason they give."""
        c = _any_cat(self.cats, BEVERAGE_CATS | PREPARATION_CATS | SPORTS_CATS | ORS_CATS | MEAL_CATS)
        if c:
            return Evidence(True, _pretty_cat(c))
        if ORS_NAME_RE.search(self.name) or SPORTS_NAME_RE.search(self.name) or MEAL_NAME_RE.search(self.name):
            return Evidence(True, "name")
        if self.specific_cats:
            return Evidence(False, "categories are not beverages")
        m = BEVERAGE_NAME_RE.search(self.name)
        seasonings = [
            s.group(1) for s in (
                re.search(r"\b(salt|vinegar|oil|garlic|spices?|pepper|onions?|soy sauce|mustard)\b", re.split(r"[(\[]", i, maxsplit=1)[0])
                for i in self.top_ingredients[:6]
            ) if s
        ]
        seasoning = len(seasonings) >= 2
        # "Milk & Dark Chocolate" or "Malted Milk Balls" name a sweet, not a drink: when the name also
        # has a sweet word, trust a drink word only if the ingredient list starts with a liquid.
        sweet_solid = bool(SWEET_NAME_RE.search(self.name)) and self.ingredients_known and not LIQUID_FIRST_RE.match(self.first_ingredient)
        if (m and not seasoning and not sweet_solid and not CANDY_NAME_RE.search(self.name)
                and not DESSERT_NAME_RE.search(self.name) and not CONDIMENT_NAME_RE.search(self.name)):
            if not (m.group(1) == "milk" and re.search(r"milk chocolate|milky way", self.name)):
                first = self.first_ingredient
                head = re.split(r"[(\[:]", first, maxsplit=1)[0].strip()
                solid = self._solid_first()
                if solid:
                    return Evidence(False, f'the name says "{m.group(1)}" but the first ingredient, "{solid}", is solid food (estimated)')
                # only with an ingredient list: with none, "can't tell" (a human check) is the safer call
                food_name = SOLID_NAME_RE.search(_fold(self.p.name)) if self.ingredients_known else None
                if food_name and not LIQUID_FIRST_RE.match(first):
                    return Evidence(False, f'the name says "{food_name.group(1)}", a solid food (estimated)')
                if (self.ingredients_known and not LIQUID_FIRST_RE.match(first) and not PREP_NAME_RE.search(self.name)
                        and (NUTRITIVE_RE.fullmatch(head) or SUGAR_ALCOHOL_RE.fullmatch(head) or CANDYISH_RE.search(head))):
                    # "Root Beer Barrels", "Lemonade Mix": sugar first, so a sweet or a drink mix
                    return Evidence(None, f'the name says "{m.group(1)}" but the first ingredient is "{head}"')
                return Evidence(True, f'name says "{m.group(1)}" (estimated)')
        food = FOOD_NAME_RE.search(self.name) or DESSERT_NAME_RE.search(self.name)
        if food:
            return Evidence(False, f'the name says "{food.group(1)}" (estimated)')
        if self.ingredients_known:
            first = self.first_ingredient
            if not LIQUID_FIRST_RE.match(first):
                return Evidence(False, f'the first ingredient, "{first[:40].rstrip(": ")}", is not a liquid (estimated)')
            if CARBONATED_FIRST_RE.match(first):
                return Evidence(True, f'the first ingredient is "{first}" (estimated)')
            if seasoning:
                return Evidence(False, f'seasonings ({" and ".join(seasonings[:2])}) are main ingredients, as in a sauce or marinade (estimated)')
            for item in self.top_ingredients[:5]:
                # sweeteners such as "high fructose corn syrup" are not solid food
                s = SOLID_RE.search(NUTRITIVE_RE.sub(" ", item))
                if s:
                    return Evidence(False, f'solid food such as "{s.group(1)}" is a main ingredient (estimated)')
            return Evidence(None, "first ingredient is a liquid but there is no category")
        return Evidence(None, "no category, name or ingredient data")

    def candy_category(self) -> Evidence:
        """Sold as candy? Without category tags the call comes from the name and ingredient order;
        "False" details then say "(estimated)", and anything that looks sweet stays None."""
        bad = _any_cat(self.cats, NOT_CANDY_CATS)
        good = _any_cat(self.cats, CANDY_CATS)
        if good and not bad:
            return Evidence(True, f"category: {_pretty_cat(good)}")
        if bad:
            return Evidence(False, f"category: {_pretty_cat(bad)}")
        if self.specific_cats:
            return Evidence(False, "not in a candy category")
        m = CANDY_NAME_RE.search(self.name)
        dessert = DESSERT_NAME_RE.search(self.name)
        if m and not dessert:
            return Evidence(True, f'name says "{m.group(1)}"')
        if dessert:
            return Evidence(False, f'the name says "{dessert.group(1)}", a baked good or dessert (estimated)')
        sweet_name = SWEET_NAME_RE.search(self.name)
        # "Milk Chocolate With Almonds" is still a sweet; "Chocolate Syrup" is not candy.
        food = next((x.group(1) for x in FOOD_NAME_RE.finditer(self.name)
                     if not (sweet_name and x.group(1) in SWEET_OK_FOOD)), None)
        if food:
            return Evidence(False, f'the name says "{food}", another kind of food (estimated)')
        if self.ingredients_known:
            tops = self.top_ingredients
            if self._leads_with_sweet(2):
                if len(tops) == 1 and not CANDYISH_RE.search(tops[0]):
                    return Evidence(False, f'a single sweetener ("{tops[0][:40]}"), not a mix of ingredients (estimated)')
                return Evidence(None, "no category data; a sweetener or chocolate leads the ingredients")
            if sweet_name:
                return Evidence(None, f'no category data; the name says "{sweet_name.group(1)}"')
            if len(tops) == 1:
                return Evidence(False, f'a single ingredient ("{tops[0][:40]}") (estimated)')
            return Evidence(False, "no sweetener or chocolate leads the ingredients (estimated)")
        return Evidence(None, "no category data")

    def is_snack_bar(self) -> Evidence:
        c = _any_cat(self.cats, SNACK_BAR_CATS)
        if c:
            return Evidence(True, _pretty_cat(c))
        if SNACK_BAR_NAME_RE.search(self.name):
            return Evidence(True, "name")
        return Evidence(False)

    def is_protein_or_meal_bar(self) -> bool:
        return bool(self.cats & {"en:protein-bars", "en:meal-replacement-bars", "en:energy-bars"}) or bool(
            re.search(r"protein bar|rxbar|meal replacement", self.name)
        )

    def is_dessert(self) -> Evidence:
        c = _any_cat(self.cats, DESSERT_CATS)
        if c:
            return Evidence(True, _pretty_cat(c))
        if self.specific_cats:
            return Evidence(False)
        m = DESSERT_NAME_RE.search(self.name)
        if m:
            return Evidence(True, f'name says "{m.group(1)}"')
        if self.ingredients_known:
            top = " ".join(self.top_ingredients[:3])
            if FLOUR_RE.search(top) and self._leads_with_sweet(3):
                return Evidence(None, "no category; flour and sugar lead the ingredients, so it may be a dessert")
            return Evidence(False, "flour and sweeteners don't lead the ingredients (estimated)")
        return Evidence(None, "no category data")

    def is_toaster_pastry(self) -> bool:
        return "en:toaster-pastries" in self.cats or bool(re.search(r"pop-?tarts?|toaster pastr", self.name))

    def requires_refrigeration(self) -> Evidence:
        c = _any_cat(self.cats, FROZEN_CATS)
        if c:
            return Evidence(True, _pretty_cat(c))
        if re.search(r"\b(ice cream|frozen|keep refrigerated)\b", self.name):
            return Evidence(True, "name")
        return Evidence(False)

    def is_baking_ingredient(self) -> Evidence:
        c = _any_cat(self.cats, BAKING_CATS)
        if c:
            return Evidence(True, _pretty_cat(c))
        m = BAKING_NAME_RE.search(self.name)
        if m and not DESSERT_NAME_RE.search(self.name):  # "Chocolate Chip Cookies" are cookies
            return Evidence(True, f'name says "{m.group(1)}"')
        return Evidence(False)

    def is_coated_snack(self) -> Evidence:
        """Nuts, fruit or pretzels coated in chocolate, yogurt or candy (some states count these as candy)."""
        if self.cats & {"en:chocolate-covered-nuts", "en:chocolate-covered-raisins", "en:chocolate-covered-fruits"}:
            return Evidence(True, "chocolate-covered category")
        m = re.search(r"\b(chocolate|yogurt|yoghurt|candy|caramel)[ -](covered|coated|dipped)\b", self.name)
        if m:
            return Evidence(True, f'name says "{m.group(0)}"')
        return Evidence(False)

    def is_energy_drink(self) -> Evidence:
        c = _any_cat(self.cats, ENERGY_CATS)
        if c:
            return Evidence(True, _pretty_cat(c))
        if re.search(r"\benergy (drink|shot)\b", self.name):
            return Evidence(True, "name")
        return Evidence(False)

    def stimulants(self) -> Evidence:
        if not self.ingredients_known:
            return Evidence(None, "ingredient list missing")
        found = list(dict.fromkeys(m.group(1) for m in STIMULANT_RE.finditer(self.ing)))
        if found:
            return Evidence(True, ", ".join(found))
        return Evidence(False)

    def herbal_stimulants(self) -> list[str]:
        """Herbal stimulants some states also name (yerba mate, guayusa)."""
        return list(dict.fromkeys(m.group(1) for m in HERBAL_STIMULANT_RE.finditer(self.ing)))

    def is_sports_drink(self) -> Evidence:
        c = _any_cat(self.cats, SPORTS_CATS)
        if c:
            return Evidence(True, _pretty_cat(c))
        m = SPORTS_NAME_RE.search(self.name)
        if m:
            return Evidence(True, f'name says "{m.group(1)}"')
        return Evidence(False)

    def is_oral_rehydration(self) -> Evidence:
        c = _any_cat(self.cats, ORS_CATS)
        if c:
            return Evidence(True, _pretty_cat(c))
        m = ORS_NAME_RE.search(self.name)
        if m:
            return Evidence(True, f'name says "{m.group(1)}"')
        return Evidence(False)

    def is_meal_replacement(self) -> Evidence:
        c = _any_cat(self.cats, MEAL_CATS | INFANT_CATS)
        if c:
            return Evidence(True, _pretty_cat(c))
        m = MEAL_NAME_RE.search(self.name) or re.search(r"\b(nutrition drink)\b", self.raw_cats)
        if m:
            return Evidence(True, f'"{m.group(1)}"')
        return Evidence(False)

    def is_kombucha(self) -> bool:
        return "en:kombuchas" in self.cats or "kombucha" in self.name or "kombucha" in self.ing

    def is_coffee_or_tea(self) -> Evidence:
        c = _any_cat(self.cats, COFFEE_TEA_CATS)
        if c:
            return Evidence(True, _pretty_cat(c))
        if re.search(r"\b(coffee|tea|espresso|frappuccino|latte)\b", self.first_ingredient + " " + self.name):
            return Evidence(True, "coffee or tea")
        return Evidence(False)

    def is_coffee(self) -> Evidence:
        """Coffee drinks only (not tea): coffee categories, or coffee named in the name or first ingredient."""
        c = _any_cat(self.cats, COFFEE_CATS)
        if c:
            return Evidence(True, _pretty_cat(c))
        text = self.first_ingredient + " " + self.name
        m = COFFEE_RE.search(text)
        if m and not (m.group(1) == "latte" and re.search(r"\b(tea|chai|matcha)\b", text)):
            return Evidence(True, f'"{m.group(1)}"')
        return Evidence(False)

    def is_water(self) -> bool:
        return bool(self.cats & WATER_CATS)

    def contains_milk(self) -> Evidence:
        c = _any_cat(self.cats, {"en:milks", "en:dairy-drinks", "en:plant-based-milk-alternatives", "en:milk-substitutes", "en:flavoured-milks", "en:chocolate-milks", "en:dairies", "en:yogurt-drinks", "en:milkshakes"})
        if self.ingredients_known:
            m = MILK_RE.search(self.ing)
            if m:
                return Evidence(True, f'"{m.group(1)}"')
            if c:
                return Evidence(True, _pretty_cat(c))
            m = PLANT_MILK_NAME_RE.search(_fold(self.p.name))
            if m:
                return Evidence(True, f'name says "{m.group(1)}"')
            tops = self.top_ingredients
            m = PLANT_BASE_FIRST_RE.match(tops[0]) if tops else None
            if m:
                return Evidence(True, f'"{m.group(0)}", as in a plant milk')
            if tops and WATER_FIRST_RE.match(tops[0]):
                for item in tops[1:2]:  # the base comes right after water; "water, sugar, almonds" is a sweet drink
                    head = re.split(r"[(\[]", item, maxsplit=1)[0].strip()
                    if PLANT_BASE_RE.match(head):
                        return Evidence(True, f'water and "{head}", as in a plant milk')
            return Evidence(False)
        if c:
            return Evidence(True, _pretty_cat(c))
        m = re.search(r"\b((?:almond|soy|oat|rice|coconut|chocolate|whole|skim|lowfat|low fat|2%)?\s?milk)\b", self.name)
        if m:
            return Evidence(True, f'name says "{m.group(1).strip()}"')
        return Evidence(None, "ingredient list missing")

    def is_carbonated(self) -> Evidence:
        if self.ingredients_known:
            m = CARBONATION_RE.search(self.ing)
            if m:
                return Evidence(True, f'"{m.group(1)}"')
            if "en:e290" in self.additives:
                return Evidence(True, "carbon dioxide")
            return Evidence(False, "no carbonation in the ingredient list")
        c = _any_cat(self.cats, CARBONATED_CATS)
        if c:
            return Evidence(True, _pretty_cat(c))
        c = _any_cat(self.cats, STILL_CATS)
        if c:
            return Evidence(False, _pretty_cat(c))
        if re.search(r"\b(sparkling|soda|seltzer|carbonated|cola)\b", self.name):
            return Evidence(True, "name")
        return Evidence(None, "ingredient list missing")

    # --- juice ----------------------------------------------------------------------------
    def juice(self) -> Juice:
        """Juice content by volume, explicit when stated, otherwise estimated conservatively."""
        texts = [self.name, self.ing, " ".join(self.p.labels).lower()]
        for text in texts:
            m = JUICE_PCT_RE.search(text) or JUICE_PCT_RE2.search(text)
            if m:
                pct = float(m.group(1))
                if 0 <= pct <= 100:
                    return Juice(pct, f"label says {pct:g}% juice")
        if "100% juice" in self.name or "en:100-percent-juice" in self.p.labels:
            return Juice(100.0, "label says 100% juice")
        if not self.ingredients_known:
            if self.cats & JUICE_100_CATS and not self.cats & JUICE_DRINK_CATS:
                return Juice(100.0, "sold as fruit juice", estimated=True)
            if self.cats & (SODA_CATS | WATER_CATS | ENERGY_CATS | SPORTS_CATS):
                return Juice(0.0, "sold as a soft drink, not juice", estimated=True)
            return Juice(None, "juice content not stated")
        if not self.juice_word_present:
            return Juice(0.0, "no juice in the ingredient list")
        first = self.first_ingredient
        if JUICE_WORD_RE.search(first) and "coconut water" not in first:
            if not self.nutritive_sweeteners and not self.artificial_sweeteners:
                return Juice(100.0, f'first and only main ingredient is "{first}"', estimated=True)
            return Juice(None, "juice is the first ingredient but sweeteners are added")
        if self.cats & (SODA_CATS | ENERGY_CATS | SPORTS_CATS | WATER_CATS) and not self.cats & (JUICE_100_CATS | JUICE_DRINK_CATS):
            return Juice(0.0, "sold as a soft drink; juice is a minor ingredient", estimated=True)
        j = JUICE_WORD_RE.search(self.ing)
        s = NUTRITIVE_RE.search(self.ing)
        if s and j and s.start() < j.start() and s.group(1) not in ("fructose", "glucose"):
            return Juice(30.0, f'"{s.group(1)}" is listed before the juice, so juice is a minor ingredient', estimated=True)
        if WATER_FIRST_RE.match(first) and j:
            after = self.ing[j.start(): j.start() + 40]
            seg = self.ing[: j.end() + 20]
            if "from concentrate" in seg or not re.search(r"concentrate", after):
                return Juice(30.0, "water is listed before the juice, so juice is under half", estimated=True)
        est = _num(self.p.fruit_estimate_100g)
        if est is not None and est < 35:
            return Juice(est, f"Open Food Facts estimates about {est:.0f}% fruit", estimated=True)
        return Juice(None, "juice content not stated")

    # --- sugar per amount -----------------------------------------------------------------
    def sugar_per_8floz(self) -> float | None:
        s = self.sugars_100g
        if s is None:
            return None
        return s * (8 * ML_PER_FL_OZ) / 100.0

    def added_sugar_per_serving(self) -> tuple[float | None, str]:
        """Added sugar per serving in grams, with a note on how it was derived."""
        added = self.added_sugars_100g
        if added is not None:
            v = self.per_serving(added)
            if v is not None:
                return v, f"{v:.0f} g added sugar per serving"
        total = self.sugars_100g
        if total is not None and self.nutritive_sweeteners and not self.juice_word_present and self.contains_milk().value is False:
            v = self.per_serving(total)
            if v is not None:
                return v, f"{v:.0f} g sugar per serving, all of it added"
        if total is not None and not self.nutritive_sweeteners and self.ingredients_known:
            return 0.0, "no added sugar in the ingredient list"
        return None, "added sugar per serving not stated"
