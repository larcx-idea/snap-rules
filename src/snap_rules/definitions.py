"""Category definitions written as predicates over product attributes.

Each definition answers one question ("is this candy under Idaho HB 109?") with a Finding:

* ``Y``  the product falls in the restricted category
* ``N``  it does not
* ``?``  the data can't settle it (missing ingredients, unstated juice content, an exception the
  state never clarified). ``?`` always becomes "needs human check".

Products with no category tags are placed from their name and ingredient order. When an ``N``
rests on such an estimate, the reason says so ("..., estimated because the product has no
category tags: ...") instead of the generic "Not sold as candy.", so it reaches the verdict.

``contested=True`` marks a call that hinges on a clause states word differently (the flour
exception, juice thresholds, drink mixes, sports drinks). States whose own definition has not
been transcribed yet treat contested calls as "needs human check" instead of trusting the
shared multistate (SST) wording.

Shared definitions are written once (the Streamlined Sales and Use Tax Agreement candy and
soft-drink definitions) and states are expressed as deltas on top of them.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from .product import Evidence, Product

NOT_CANDY = "Not sold as candy."
NOT_BEVERAGE = "Not a drink."
NOT_ENERGY = "Not an energy drink."
NOT_DESSERT = "Not a packaged dessert."
NOT_ALCOHOL = "Not an alcoholic beverage."
NOT_SUPPLEMENT = "Not labeled as a supplement."
NOT_WATCHED = "Not candy, a sweetened drink, an energy drink or a dessert."
GENERIC_REASONS = {NOT_CANDY, NOT_BEVERAGE, NOT_ENERGY, NOT_DESSERT, NOT_ALCOHOL, NOT_SUPPLEMENT, NOT_WATCHED}


@dataclass(frozen=True)
class Finding:
    code: str  # "Y", "N" or "?"
    reason: str
    contested: bool = False

    def to_json(self) -> list:
        out: list = [self.code, self.reason]
        if self.contested:
            out.append(1)
        return out

    @classmethod
    def from_json(cls, data: list) -> "Finding":
        return cls(data[0], data[1], bool(data[2]) if len(data) > 2 else False)


def Y(reason: str, contested: bool = False) -> Finding:
    return Finding("Y", reason, contested)


def N(reason: str, contested: bool = False) -> Finding:
    return Finding("N", reason, contested)


def Q(reason: str, contested: bool = False) -> Finding:
    return Finding("?", reason, contested)


@dataclass(frozen=True)
class Definition:
    id: str
    title: str
    category: str  # candy | soft_drink | energy_drink | dessert | watchlist | alcohol | supplement
    default: str  # the reason returned when the product is plainly outside the category
    func: Callable[[Product], Finding]
    source: str = ""

    def __call__(self, product: Product) -> Finding:
        return self.func(product)


DEFINITIONS: dict[str, Definition] = {}


def definition(id: str, title: str, category: str, default: str, source: str = ""):
    def wrap(func: Callable[[Product], Finding]) -> Callable[[Product], Finding]:
        DEFINITIONS[id] = Definition(id, title, category, default, func, source)
        return func

    return wrap


# --- shared gates ----------------------------------------------------------------------------

ESTIMATED = "(estimated)"


def _is_estimate(ev: Evidence) -> bool:
    return ESTIMATED in ev.detail


def _not_in(default: str, ev: Evidence) -> Finding:
    """'Not in this category'. Generic when category data settles it; when the call is an estimate
    from the name or ingredient order, the reason says so (and is kept in the verdict)."""
    if _is_estimate(ev):
        detail = ev.detail.replace(ESTIMATED, "").strip()
        return N(f"{default.rstrip('.')}, estimated because the product has no category tags: {detail}.")
    return N(default)


def _drink_gate(p: Product, default: str = NOT_BEVERAGE) -> Finding | None:
    """Common opening for beverage definitions. Returns a Finding to stop early, or None.

    When we can't tell whether the product is a drink, the ingredient list can still rule it out:
    every soft-drink definition needs a sweetener and excludes milk, and an energy drink needs a
    stimulant."""
    f = p.facts
    if f.is_alcoholic().value is True:
        return N("Alcoholic drink; the federal alcohol rule covers it.")
    bev = f.is_beverage()
    if bev.value is False:
        return _not_in(default, bev)
    if bev.value is None:
        if f.ingredients_known and default == NOT_BEVERAGE:
            milk = f.contains_milk()
            if milk.value is True:
                return N(f"Contains milk or a milk substitute ({milk.detail}), so it can't be a restricted drink.")
            if f.sweeteners().value is False:
                return N("No natural or artificial sweetener in the ingredients.")
        if f.ingredients_known and default == NOT_ENERGY and f.stimulants().value is False and not f.caffeine_listed:
            return N("No caffeine or other stimulant in the ingredients.")
        return Q(f"Can't tell whether this is a drink ({bev.detail}).")
    return None


DISPLAY_NAMES = {"dextrosa": "dextrose", "azucar": "sugar", "jarabe": "syrup", "sucre": "sugar", "miel": "honey",
                 "sucraloge": "sucralose", "ace-k": "acesulfame potassium"}


def _nice(name: str) -> str:
    return DISPLAY_NAMES.get(name, name)


def _grams(x: float) -> str:
    """Grams for a reason. One decimal near a 5 g or 10 g line, so "about 10 g" never explains a
    "more than 10 g" call."""
    if 4 <= x <= 6 or 9 <= x <= 11:
        return f"{x:.1f}"
    return f"{x:.0f}"


def _sugar_figure_suspect(p: Product) -> str:
    """When a sugar or syrup is one of the first two ingredients (and no diet sweetener explains a low
    figure), the record's low sugar number is probably a data error. Returns the sweetener name, or ''.

    Measured on 15,000 real US Open Food Facts records: about one in five regular sodas
    ("carbonated water, high fructose corn syrup, ...") lists only 2.5 to 4 g of sugar per 100 ml,
    a third or less of what the can says."""
    f = p.facts
    if f.artificial_sweeteners or f.natural_nonnutritive_sweeteners or f.sugar_alcohols:
        return ""
    lead = f.sweetener_leads()
    return _nice(lead) if lead else ""


def _sweetener_text(p: Product) -> str:
    f = p.facts
    names = f.nutritive_sweeteners + f.artificial_sweeteners + f.natural_nonnutritive_sweeteners + f.sugar_alcohols
    names = list(dict.fromkeys(DISPLAY_NAMES.get(n, n) for n in names))
    return ", ".join(names[:2]) if names else "a sweetener"


# --- federal baseline (every state) ----------------------------------------------------------

@definition("federal_alcohol", "Alcoholic beverages (federal)", "alcohol", NOT_ALCOHOL,
            "7 U.S.C. 2012(k): SNAP 'food' excludes alcoholic beverages.")
def federal_alcohol(p: Product) -> Finding:
    ev = p.facts.is_alcoholic()
    if ev.value is True:
        return Y(f"Alcoholic beverage ({ev.detail}). Alcohol is never SNAP-eligible.")
    if not p.facts.has_any_data:
        return Q("No category or ingredient data for this barcode, so we can't confirm it is an eligible food.")
    return N(NOT_ALCOHOL)


@definition("federal_supplement", "Vitamins and supplements (federal)", "supplement", NOT_SUPPLEMENT,
            "FNS: items with a Supplement Facts label are supplements and not SNAP-eligible.")
def federal_supplement(p: Product) -> Finding:
    f = p.facts
    ev = f.is_supplement()
    if ev.value is not True:
        return N(NOT_SUPPLEMENT)
    if f.is_foodlike():
        return Q(
            f"Tagged as a supplement ({ev.detail}) and also as a food. Look at the label: a "
            "'Supplement Facts' panel means not SNAP-eligible, 'Nutrition Facts' means it can be."
        )
    return Y(f"Vitamin or supplement ({ev.detail}). Items with a Supplement Facts label are not SNAP-eligible.")


# --- candy -----------------------------------------------------------------------------------

def _sst_candy(p: Product, flour_rule: str = "exclude", name: str = "the definition") -> Finding:
    """SST candy: sweetener + other ingredients, in bars/drops/pieces; no flour; no refrigeration.

    flour_rule: "exclude" (SST wording), "unclear" (state text omits the clause: flour -> ?).
    """
    f = p.facts
    if f.is_beverage().value is True:
        return N(NOT_CANDY)
    cat = f.candy_category()
    bar = f.is_snack_bar()
    flour = f.has_flour()
    if f.is_baking_ingredient().value is True and cat.value is not True:
        return N("Sold as a baking ingredient, not as candy.", contested=True)
    if cat.value is False and bar.value is not True:
        return _not_in(NOT_CANDY, cat)
    if cat.value is None and bar.value is not True:
        if flour.value is True:
            if flour_rule == "exclude":
                return N(f"Contains flour ({flour.detail}); {name} excludes any preparation containing flour.", contested=True)
            return Q(f"Contains flour ({flour.detail}) and we don't know how it is sold.", contested=True)
        if not f.ingredients_known:
            return Q("No category or ingredient data, so we can't tell whether this is candy.")
        if f.sweeteners().value is False:
            return N("No sweetener in the ingredients, so it can't be candy.")
        return Q("Sweetened, but there is no category data to tell whether it is sold as candy.")
    # candy-like
    fridge = f.requires_refrigeration()
    if fridge.value is True:
        return N(f"Kept frozen or refrigerated ({fridge.detail}); {name} only covers candy that needs no refrigeration.", contested=True)
    if flour.value is True:
        if flour_rule == "exclude":
            return N(f"Contains flour ({flour.detail}); {name} excludes any preparation containing flour.", contested=True)
        return Q(
            f"Contains flour ({flour.detail}). The state's published definition doesn't say whether the "
            "multistate flour exception applies.",
            contested=True,
        )
    if flour.value is None:
        return Q(f"Can't check the flour exception: {flour.detail}.", contested=True)
    sw = f.sweeteners()
    if sw.value is False and (f.sugars_100g is None or f.sugars_100g < 1):
        return N("No sugar or other sweetener in the ingredients.")
    if bar.value is True and cat.value is not True:
        return Q(
            f"A sweetened bar with no flour ({bar.detail}) can meet the candy definition depending on how "
            "it is sold.",
            contested=True,
        )
    detail = cat.detail if cat.value is True else bar.detail
    return Y(f"Sold as candy ({detail}), sweetened ({_sweetener_text(p)}) and contains no flour.")


@definition("sst_candy", "Candy (multistate SST definition)", "candy", NOT_CANDY,
            "Streamlined Sales and Use Tax Agreement, Library of Definitions: 'candy'.")
def sst_candy(p: Product) -> Finding:
    return _sst_candy(p, "exclude", "the multistate (SST) definition")


@definition("id_candy", "Candy (Idaho HB 109)", "candy", NOT_CANDY, "Idaho House Bill 109 (2025)")
def id_candy(p: Product) -> Finding:
    return _sst_candy(p, "exclude", "Idaho's definition")


@definition("in_candy", "Candy (Indiana)", "candy", NOT_CANDY, "Indiana FSSA Smart SNAP page")
def in_candy(p: Product) -> Finding:
    return _sst_candy(p, "unclear", "Indiana's definition")


def _marketed_candy(p: Product, *, coated: bool, bars_excluded: bool, flour: str = "ignore",
                    state: str = "The state") -> Finding:
    """'Marketed or sold as candy' style definitions (ND, OK, TX, NE, MT)."""
    f = p.facts
    if f.is_beverage().value is True:
        return N(NOT_CANDY)
    if f.is_baking_ingredient().value is True:
        return N("Sold as a baking ingredient; baking ingredients are excluded.")
    bar = f.is_snack_bar()
    cat = f.candy_category()
    if bar.value is True and cat.value is not True:
        if bars_excluded:
            return N(f"Protein, granola and cereal bars are excluded ({bar.detail}).")
        return N(f"Sold as a bar ({bar.detail}), not as candy.", contested=True)
    if cat.value is True:
        if f.requires_refrigeration().value is True:
            return N("Frozen or refrigerated treat, not shelf candy.", contested=True)
        fl = f.has_flour()
        if flour == "unclear" and fl.value is True:
            return Q(
                f"Sold as candy ({cat.detail}) but contains flour ({fl.detail}). {state}'s guidance lists candy "
                "bars without saying whether the multistate flour exception applies.",
                contested=True,
            )
        return Y(f"Sold as candy ({cat.detail}).")
    if coated:
        co = f.is_coated_snack()
        if co.value is True and f.is_dessert().value is not True:
            return Y(f"Coated in chocolate, yogurt or candy ({co.detail}); counted as candy.")
    if cat.value is False:
        return _not_in(NOT_CANDY, cat)
    if f.ingredients_known and f.sweeteners().value is False:
        return N("No sweetener in the ingredients, so it can't be candy.")
    return Q("No category data to tell whether this is sold as candy.")


@definition("nd_candy", "Candy (North Dakota)", "candy", NOT_CANDY, "ND HHS Healthy Choice Waiver page")
def nd_candy(p: Product) -> Finding:
    return _marketed_candy(p, coated=True, bars_excluded=True)


@definition("ok_candy", "Candy (Oklahoma)", "candy", NOT_CANDY, "OKDHS Healthy Food Waiver page")
def ok_candy(p: Product) -> Finding:
    if p.facts.is_dessert().value is True and p.facts.candy_category().value is not True:
        return N("Cookies, cakes and muffins are not candy under Oklahoma's guidance.")
    return _marketed_candy(p, coated=False, bars_excluded=False)


@definition("tx_candy", "Candy (Texas SB 379)", "candy", NOT_CANDY, "Texas HHS SNAP purchase restrictions page")
def tx_candy(p: Product) -> Finding:
    return _marketed_candy(p, coated=True, bars_excluded=True, flour="unclear", state="Texas")


@definition("ne_candy", "Candy (Nebraska)", "candy", NOT_CANDY, "Nebraska DHHS Healthy Choices Waiver page")
def ne_candy(p: Product) -> Finding:
    f = p.facts
    if f.is_toaster_pastry() or (f.is_dessert().value is True and f.candy_category().value is not True):
        return N("Cookies, cakes, toaster pastries, ice cream and bakery items are excluded.")
    return _marketed_candy(p, coated=False, bars_excluded=True)


@definition("mt_candy", "Candy (Montana)", "candy", NOT_CANDY, "Montana DPHHS SNAP Food Restriction page")
def mt_candy(p: Product) -> Finding:
    f = p.facts
    if f.is_snack_bar().value is True and f.candy_category().value is not True:
        return N("Granola, protein and meal-replacement bars are excluded.")
    return _marketed_candy(p, coated=True, bars_excluded=True)


# --- soft drinks -----------------------------------------------------------------------------

def _sst_soft_drink(p: Product, *, powders: str = "contested") -> Finding:
    """SST: non-alcoholic beverages with natural or artificial sweeteners; excludes milk/milk
    substitutes and drinks over 50% juice by volume."""
    stop = _drink_gate(p)
    if stop:
        return stop
    f = p.facts
    prep = f.requires_preparation()
    if prep.value is True:
        if powders == "excluded":
            return N(f"Powder or concentrate that must be prepared first ({prep.detail}); excluded.")
        return N(f"Powder or concentrate ({prep.detail}); the definition covers ready-to-drink beverages.", contested=True)
    milk = f.contains_milk()
    if milk.value is True:
        return N(f"Contains milk or a milk substitute ({milk.detail}).")
    sw = f.sweeteners()
    if sw.value is None:
        return Q("Ingredient list missing, so we can't tell whether it is sweetened.")
    if sw.value is False:
        return N("No natural or artificial sweetener in the ingredients.")
    if milk.value is None:
        return Q("Sweetened, but we can't tell whether it contains milk.")
    juice = f.juice()
    if juice.percent is None:
        return Q(f"Sweetened ({_sweetener_text(p)}), but the juice content is not stated. Drinks over 50% juice "
                 "are not soft drinks.", contested=True)
    if juice.percent > 50:
        return N(f"More than 50% juice ({juice.detail}).", contested=True)
    special = f.is_sports_drink().value is True or f.is_oral_rehydration().value is True or f.is_meal_replacement().value is True
    jtxt = "" if juice.percent == 0 else f"; {juice.detail}"
    return Y(f"Sweetened drink ({_sweetener_text(p)}) with no milk{jtxt}.", contested=special)


@definition("sst_soft_drink", "Soft drinks (multistate SST definition)", "soft_drink", NOT_BEVERAGE,
            "Streamlined Sales and Use Tax Agreement, Library of Definitions: 'soft drinks'.")
def sst_soft_drink(p: Product) -> Finding:
    return _sst_soft_drink(p)


@definition("id_soda", "Soda (Idaho HB 109)", "soft_drink", NOT_BEVERAGE, "Idaho House Bill 109 (2025)")
def id_soda(p: Product) -> Finding:
    return _sst_soft_drink(p, powders="excluded")


@definition("in_sugary_drink", "Sugary drinks (Indiana)", "soft_drink", NOT_BEVERAGE, "Indiana FSSA Smart SNAP page")
def in_sugary_drink(p: Product) -> Finding:
    stop = _drink_gate(p)
    if stop:
        return stop
    f = p.facts
    prep = f.requires_preparation()
    if prep.value is True:
        return Q(f"Powder or concentrate ({prep.detail}); Indiana's page doesn't say whether drink mixes count.", contested=True)
    milk = f.contains_milk()
    if milk.value is True:
        return N(f"Contains milk or a milk substitute ({milk.detail}).")
    sw = f.sweeteners()
    if sw.value is None:
        return Q("Ingredient list missing, so we can't tell whether it is sweetened.")
    if sw.value is False:
        if f.juice_word_present:
            return N("Sweetened only by fruit or vegetable juice, which Indiana excludes.")
        return N("No natural or artificial sweetener in the ingredients.")
    if milk.value is None:
        return Q("Sweetened, but we can't tell whether it contains milk.")
    return Y(f"Non-alcoholic drink with added sweetener ({_sweetener_text(p)}). Indiana has no juice-percentage exception.")


def _sweetened_5g(p: Product, *, state: str, powders: str, electrolyte_exempt: bool) -> Finding:
    """TX / ND style: >= 5 g added sugar or any artificial sweetener; > 50% juice and milk excluded."""
    stop = _drink_gate(p)
    if stop:
        return stop
    f = p.facts
    prep = f.requires_preparation()
    if prep.value is True and powders == "unclear":
        return Q(f"Powder or concentrate ({prep.detail}); {state}'s guidance doesn't say whether drink mixes count.", contested=True)
    milk = f.contains_milk()
    if milk.value is True:
        return N(f"Contains milk or a milk substitute ({milk.detail}).")
    if electrolyte_exempt:
        ors = f.is_oral_rehydration()
        if ors.value is True and f.is_sports_drink().value is not True:
            return N(f"Medical-grade electrolyte drink not labeled as a sports drink ({ors.detail}); excluded.")
        if f.is_meal_replacement().value is True:
            return N("Nutritional or meal-replacement drink.", contested=True)
    sw = f.sweeteners()
    if sw.value is None:
        return Q("Ingredient list missing, so we can't tell whether it is sweetened.")
    if sw.value is False:
        return N("No added sugar or sweetener in the ingredients.")
    if milk.value is None:
        return Q("Sweetened, but we can't tell whether it contains milk.")
    juice = f.juice()
    if juice.percent is not None and juice.percent > 50:
        return N(f"More than 50% juice ({juice.detail}).")
    if f.artificial_sweeteners:
        if juice.percent is None:
            return Q(f"Contains an artificial sweetener ({_nice(f.artificial_sweeteners[0])}) but the juice content is not stated.", contested=True)
        return Y(f"Contains an artificial sweetener ({_nice(f.artificial_sweeteners[0])}); any amount counts.")
    grams, how = f.added_sugar_per_serving()
    if not f.nutritive_sweeteners:
        if f.natural_nonnutritive_sweeteners or f.sugar_alcohols:
            return N(f"Sweetened only with {_sweetener_text(p)} and under 5 g added sugar.", contested=True)
        return N("No added sugar in the ingredients.")
    if juice.percent is None:
        return Q(f"Has added sugar ({_sweetener_text(p)}) but the juice content is not stated.", contested=True)
    if grams is None:
        return Q(f"Has added sugar ({_sweetener_text(p)}) but the amount per serving is not stated.", contested=True)
    if abs(grams - 5) < 0.05:
        return Q(f"Exactly 5 g added sugar per serving; {state}'s guidance is ambiguous at exactly 5 g.", contested=True)
    if grams >= 5:
        return Y(f"Added sugar at or above 5 g per serving ({how}).")
    lead = _sugar_figure_suspect(p)
    if lead:
        return Q(f"The product data gives {how}, but {lead} is one of the first two ingredients, which usually "
                 "means well over 5 g. Product sugar figures are often wrong, so check the Nutrition Facts panel.")
    return N(f"Under 5 g added sugar per serving ({how}).")


@definition("tx_sweetened_drink", "Sweetened drinks (Texas SB 379)", "soft_drink", NOT_BEVERAGE,
            "Texas HHS SNAP purchase restrictions page")
def tx_sweetened_drink(p: Product) -> Finding:
    return _sweetened_5g(p, state="Texas", powders="unclear", electrolyte_exempt=True)


@definition("nd_sweetened_drink", "Sweetened drinks (North Dakota)", "soft_drink", NOT_BEVERAGE,
            "ND HHS Healthy Choice Waiver page")
def nd_sweetened_drink(p: Product) -> Finding:
    return _sweetened_5g(p, state="North Dakota", powders="included", electrolyte_exempt=False)


@definition("ok_soft_drink", "Soft drinks (Oklahoma)", "soft_drink", NOT_BEVERAGE, "OKDHS Healthy Food Waiver page")
def ok_soft_drink(p: Product) -> Finding:
    stop = _drink_gate(p)
    if stop:
        return stop
    f = p.facts
    prep = f.requires_preparation()
    if prep.value is True:
        return Q(f"Powder or concentrate ({prep.detail}); Oklahoma excludes 'drinks prepared at home' but doesn't define mixes.", contested=True)
    milk = f.contains_milk()
    if milk.value is True:
        return N(f"Contains milk or a milk substitute ({milk.detail}).")
    sw = f.sweeteners()
    if sw.value is None:
        return Q("Ingredient list missing, so we can't tell whether it is sweetened.")
    if sw.value is False:
        return N("Not sweetened (plain water, unsweetened tea and similar are allowed).")
    if milk.value is None:
        return Q("Sweetened, but we can't tell whether it contains milk.")
    juice = f.juice()
    if juice.percent == 100:
        return N(f"100% juice ({juice.detail}).")
    if juice.percent is None:
        return Q(f"Sweetened ({_sweetener_text(p)}) but the juice content is not stated; only 100% juice is excluded.", contested=True)
    if juice.percent > 50:
        return Q(f"Sweetened and {juice.detail}; Oklahoma only names 100% juice as excluded.", contested=True)
    coffee = f.is_coffee()  # coffee only: Oklahoma lists sweetened tea as restricted
    if coffee.value is True:
        return N(f"Coffee drink ({coffee.detail}); coffee is excluded under Oklahoma's guidance.", contested=True)
    return Y(f"Sweetened beverage ({_sweetener_text(p)}).")


@definition("ne_soda", "Soda (Nebraska)", "soft_drink", NOT_BEVERAGE, "Nebraska DHHS Healthy Choices Waiver page")
def ne_soda(p: Product) -> Finding:
    stop = _drink_gate(p)
    if stop:
        return stop
    f = p.facts
    carb = f.is_carbonated()
    if carb.value is False:
        return N("Not carbonated; Nebraska's soda definition covers carbonated drinks only.")
    if carb.value is None:
        return Q("Can't tell whether it is carbonated; Nebraska's soda definition covers carbonated drinks only.")
    milk = f.contains_milk()
    if milk.value is True:
        return N(f"Contains milk or a milk substitute ({milk.detail}).")
    if f.is_sports_drink().value is True:
        return N("Marketed as a sports drink; excluded.")
    sw = f.sweeteners()
    if sw.value is None:
        return Q("Carbonated, but the ingredient list is missing so we can't confirm a sweetener.")
    if sw.value is False:
        return N("Carbonated but unsweetened (sparkling or mineral water).")
    return Y(f"Carbonated drink with a sweetening agent ({_sweetener_text(p)}).")


@definition("va_carbonated_sweet", "Sweetened carbonated drinks (Virginia)", "soft_drink", NOT_BEVERAGE,
            "Virginia DSS SNAP Healthy page")
def va_carbonated_sweet(p: Product) -> Finding:
    stop = _drink_gate(p)
    if stop:
        return stop
    f = p.facts
    carb = f.is_carbonated()
    if carb.value is False:
        return N("Not carbonated; Virginia only restricts carbonated drinks.")
    if carb.value is None:
        return Q("Can't tell whether it is carbonated; Virginia only restricts carbonated drinks.")
    milk = f.contains_milk()
    if milk.value is True:
        return N(f"Contains milk or a milk alternative ({milk.detail}).")
    if f.is_kombucha():
        return N("Kombucha is excluded.")
    if f.is_sports_drink().value is True or f.is_meal_replacement().value is True:
        return N("Sports drinks and nutritional drinks are excluded.", contested=True)
    sw = f.sweeteners()
    if sw.value is None:
        return Q("Carbonated, but the ingredient list is missing so we can't confirm a sweetener.")
    if sw.value is False:
        return N("Unsweetened seltzer or sparkling water.")
    juice = f.juice()
    if juice.percent is not None and juice.percent > 50:
        return N(f"Mostly juice ({juice.detail}); juice is excluded.", contested=True)
    if f.artificial_sweeteners or f.natural_nonnutritive_sweeteners or f.sugar_alcohols:
        return Y(f"Carbonated drink sweetened with {_sweetener_text(p)} (diet and zero-sugar sodas count).")
    grams, how = f.added_sugar_per_serving()
    if grams is not None and grams < 5:
        return Q(f"Carbonated with a little added sugar ({how}); Virginia's examples name 5 g or more.", contested=True)
    return Y(f"Carbonated drink with added sugar ({_sweetener_text(p)}).")


@definition("mt_high_sugar_beverage", "High-sugar beverages (Montana)", "soft_drink", NOT_BEVERAGE,
            "Montana DPHHS SNAP Food Restriction page")
def mt_high_sugar_beverage(p: Product) -> Finding:
    stop = _drink_gate(p)
    if stop:
        return stop
    f = p.facts
    prep = f.requires_preparation()
    if prep.value is True:
        return N(f"Powder or concentrate ({prep.detail}); Montana covers carbonated or flat-water drinks.", contested=True)
    milk = f.contains_milk()
    if milk.value is True:
        return N(f"Contains milk or a milk substitute ({milk.detail}).")
    if f.is_meal_replacement().value is True:
        return N("Meal-replacement beverage; excluded.")
    if f.is_oral_rehydration().value is True:
        return N("Medical-grade electrolyte replacement beverage; excluded.")
    sw = f.sweeteners()
    if sw.value is None:
        return Q("Ingredient list missing, so we can't tell how it is sweetened.")
    if not f.nutritive_sweeteners:
        if f.artificial_sweeteners or f.natural_nonnutritive_sweeteners or f.sugar_alcohols:
            return N(f"Artificially sweetened ({_sweetener_text(p)}); Montana excludes artificially sweetened drinks.")
        return N("No sugar or other sweetener added in the ingredients.")
    juice = f.juice()
    if juice.percent is not None and juice.percent > 50:
        return N(f"More than 50% juice ({juice.detail}).")
    per8 = f.sugar_per_8floz()
    if per8 is None:
        return Q("Sugar per serving is not stated; Montana's line is more than 10 g per 8 fl oz.")
    if juice.percent is None and per8 > 10:
        return Q(f"About {_grams(per8)} g sugar per 8 fl oz, but the juice content is not stated.", contested=True)
    if per8 > 10:
        return Y(f"About {_grams(per8)} g sugar per 8 fl oz; Montana's line is more than 10 g.")
    lead = _sugar_figure_suspect(p)
    if lead:
        return Q(f"The product data says about {_grams(per8)} g sugar per 8 fl oz, but {lead} is one of the first "
                 "two ingredients, which usually means well over Montana's 10 g line. Product sugar figures for "
                 "sodas are often wrong, so check the Nutrition Facts panel.")
    return N(f"About {_grams(per8)} g sugar per 8 fl oz, at or under Montana's 10 g line.")


# --- energy drinks ---------------------------------------------------------------------------

@definition("energy_generic", "Energy drinks (common reading)", "energy_drink", NOT_ENERGY,
            "No state text transcribed; flags drinks sold as energy drinks or containing taurine/guarana.")
def energy_generic(p: Product) -> Finding:
    stop = _drink_gate(p, NOT_ENERGY)
    if stop:
        return stop
    f = p.facts
    if f.is_coffee_or_tea().value is True and f.is_energy_drink().value is not True:
        return N("Coffee or tea drink, not an energy drink.")
    ed = f.is_energy_drink()
    st = f.stimulants()
    if ed.value is True:
        return Y(f"Sold as an energy drink ({ed.detail}).", contested=True)
    if st.value is True and any(s in st.detail for s in ("taurine", "guarana", "glucuronolactone")):
        return Y(f"Contains energy-drink stimulants ({st.detail}).", contested=True)
    return N(NOT_ENERGY)


@definition("ne_energy", "Energy drinks (Nebraska)", "energy_drink", NOT_ENERGY, "Nebraska DHHS Healthy Choices Waiver page")
def ne_energy(p: Product) -> Finding:
    stop = _drink_gate(p, NOT_ENERGY)
    if stop:
        return stop
    f = p.facts
    ed = f.is_energy_drink()
    st = f.stimulants()
    if ed.value is True:
        return Y(f"Energy drink with stimulants, formulated for energy ({ed.detail}).")
    if st.value is True and any(s in st.detail for s in ("taurine", "guarana", "glucuronolactone")):
        return Y(f"Contains stimulants ({st.detail}).")
    return N(NOT_ENERGY)


@definition("nd_energy", "Energy drinks (North Dakota)", "energy_drink", NOT_ENERGY, "ND HHS Healthy Choice Waiver page")
def nd_energy(p: Product) -> Finding:
    stop = _drink_gate(p, NOT_ENERGY)
    if stop:
        return stop
    f = p.facts
    st = f.stimulants()
    if st.value is True:
        return Y(f"Contains a listed stimulant ({st.detail}).")
    mg = f.caffeine_mg_100ml
    if mg is not None and mg * 8 * 29.5735 / 100 >= 65:
        return Y(f"About {mg * 2.366:.0f} mg caffeine per 8 oz; North Dakota's line is 65 mg.")
    if f.is_energy_drink().value is True:
        if st.value is None or mg is None:
            return Q("Sold as an energy drink, but caffeine and stimulant data are missing.")
        return N("Sold as an energy drink but under 65 mg caffeine per 8 oz and no listed stimulant.", contested=True)
    return N(NOT_ENERGY)


@definition("mt_energy", "Energy drinks (Montana)", "energy_drink", NOT_ENERGY, "Montana DPHHS SNAP Food Restriction page")
def mt_energy(p: Product) -> Finding:
    stop = _drink_gate(p, NOT_ENERGY)
    if stop:
        return stop
    f = p.facts
    if f.is_coffee_or_tea().value is True and f.is_energy_drink().value is not True:
        return N("Coffee and tea drinks are excluded from Montana's energy-drink category.")
    st = f.stimulants()
    herbal = f.herbal_stimulants()  # Montana also names yerba mate and "herbal stimulants"
    ed = f.is_energy_drink()
    if st.value is None:
        return Q("Sold as an energy drink but the ingredient list is missing.") if ed.value is True else N(NOT_ENERGY)
    if st.value is False and not herbal:
        if ed.value is True:
            return N("No taurine, guarana, glucuronolactone, ginseng, yerba mate or other listed stimulant.", contested=True)
        return N(NOT_ENERGY)
    stim = st.detail if st.value is True else ", ".join(herbal)
    mg = f.caffeine_mg_100ml
    container = f.container_ml
    if mg is None:
        return Q(f"Contains {stim}, but caffeine content is not stated (Montana's line is over 6 mg per fl oz or 140 mg per container).")
    per_oz = mg * 29.5735 / 100
    total = mg * container / 100 if container else None
    if per_oz > 6 or (total is not None and total > 140):
        if st.value is not True:
            return Q(f"About {per_oz:.1f} mg caffeine per fl oz plus {stim}. Montana names yerba mate and herbal "
                     "stimulants but excludes drinks that are substantially tea-based, so check how it is sold.")
        return Y(f"About {per_oz:.1f} mg caffeine per fl oz plus {stim}.")
    return N(f"Contains {stim} but only about {per_oz:.1f} mg caffeine per fl oz.")


# --- desserts --------------------------------------------------------------------------------

@definition("mt_prepared_dessert", "Shelf-stable prepared desserts (Montana)", "dessert", NOT_DESSERT,
            "Montana DPHHS SNAP Food Restriction page")
def mt_prepared_dessert(p: Product) -> Finding:
    f = p.facts
    if f.is_beverage().value is True or f.candy_category().value is True:
        return N(NOT_DESSERT)
    d = f.is_dessert()
    if d.value is False:
        return _not_in(NOT_DESSERT, d)
    if d.value is None:
        return Q("No category data to tell whether this is a packaged dessert.")
    if f.requires_refrigeration().value is True:
        return N("Frozen or refrigerated, not a shelf-stable dessert.", contested=True)
    if f.is_toaster_pastry():
        return Q("Toaster pastry: Montana covers desserts eaten without further preparation, and these are often toasted.", contested=True)
    return Y(f"Packaged sweet food ready to eat ({d.detail}).")


@definition("dessert_undefined", "Prepared desserts (no published definition)", "dessert", NOT_DESSERT,
            "State lists the category without a definition we could find.")
def dessert_undefined(p: Product) -> Finding:
    f = p.facts
    if f.is_beverage().value is True or f.candy_category().value is True:
        return N(NOT_DESSERT)
    d = f.is_dessert()
    if d.value is False:
        return _not_in(NOT_DESSERT, d)
    if d.value is None:
        return Q("No category data to tell whether this is a dessert.")
    return Q(f"Looks like a dessert ({d.detail}), but the state has not published a definition we could find.")


# --- watchlist (state restrictions whose definitions are not transcribed) --------------------

@definition("watchlist", "Restricted sweets and drinks (definitions not transcribed)", "watchlist", NOT_WATCHED,
            "Category list or definitions not transcribed yet.")
def watchlist(p: Product) -> Finding:
    f = p.facts
    hits = []
    if f.candy_category().value is True or f.is_snack_bar().value is True:
        hits.append("candy")
    if f.is_energy_drink().value is True:
        hits.append("energy drink")
    bev = f.is_beverage()
    if bev.value is True and f.is_alcoholic().value is not True:
        sw = f.sweeteners()
        if sw.value is True:
            # most states exclude milk and milk substitutes, but an untranscribed "sweetened beverages"
            # category might not, so a sweetened milk drink is flagged too
            hits.append("sweetened drink" if f.contains_milk().value is not True else "sweetened milk drink")
        elif sw.value is None:
            return Q("Drink with no ingredient data; the state's definitions are not transcribed here yet.")
    if f.is_dessert().value is True:
        hits.append("dessert")
    if not hits and f.candy_category().value is None and bev.value is not True and f.sweeteners().value is not False:
        hits.append("possible candy")
    if hits:
        return Q(f"May be covered ({' / '.join(hits)}); the state's definitions are not transcribed here yet.")
    if bev.value is None or (f.candy_category().value is None and not f.ingredients_known):
        return Q("Not enough product data; the state's definitions are not transcribed here yet.")
    if not f.specific_cats:
        return N(f"{NOT_WATCHED.rstrip('.')}, estimated because the product has no category tags.")
    return N(NOT_WATCHED)


def evaluate_all(product: Product) -> dict[str, Finding]:
    """Run every definition on a product."""
    return {k: d(product) for k, d in DEFINITIONS.items()}
