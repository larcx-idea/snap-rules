"""State-by-state rule registry, versioned by effective date.

Each Rule points at one definition in ``definitions.py`` and carries the citation it rests on.

verification:
  "transcribed"   definitions encoded from the state's own published text (see citation)
  "assumed"       the state lists the category but we have not transcribed its definition, so the
                  shared multistate (SST) wording is assumed; calls that hinge on contested clauses
                  become "needs human check"
  "untranscribed" the state's restriction is known, its definitions are not encoded at all, so
                  anything that might be covered becomes "needs human check"

Dates: ``effective`` is the first day the rule applies. ``effective_exact=False`` means the
start day is approximate ("beginning November 2026"). Dates for states whose own pages are not
transcribed are FNS's "Target Implementation Date" (FNS page updated Nov 12, 2026).
``vacated`` is the day a court set the waiver aside; the rule stops applying that day.

Sources were last checked on SOURCES_CHECKED. Courts and waivers keep moving: please open an
issue or PR when something changes.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

SOURCES_CHECKED = "2026-11-27"
FNS_WAIVERS = "https://www.fns.usda.gov/snap/waivers/foodrestriction"
VACATED_2026 = date(2026, 6, 22)
VACATUR_NOTE = (
    "On June 22, 2026 the U.S. District Court for D.C. (Aragon et al. v. Rollins et al., 1:26-cv-00861) "
    "vacated USDA's approval of this waiver; FNS lists it as vacated."
)


@dataclass(frozen=True)
class Citation:
    title: str
    url: str
    excerpt: str = ""


@dataclass(frozen=True)
class Rule:
    id: str
    state: str
    category: str
    title: str
    definition: str
    effective: date | None
    citation: Citation
    verification: str = "transcribed"
    effective_exact: bool = True
    vacated: date | None = None
    note: str = ""
    restricted_examples: tuple[str, ...] = ()
    allowed_examples: tuple[str, ...] = ()

    def applies_on(self, on: date) -> bool:
        if self.effective is None or on < self.effective:
            return False
        if self.vacated is not None and on >= self.vacated:
            return False
        return True

    def status_on(self, on: date) -> str:
        if self.vacated is not None and on >= self.vacated:
            return "vacated"
        if self.effective is None:
            return "announced"
        if on < self.effective:
            return "upcoming"
        return "active"


@dataclass(frozen=True)
class State:
    code: str
    name: str
    rules: tuple[Rule, ...] = field(default_factory=tuple)
    note: str = ""


def _date_text(d: date | None, exact: bool = True) -> str:
    if d is None:
        return "date not announced"
    text = f"{d:%b} {d.day}, {d.year}"
    return text if exact else f"{text} (approximate)"


# --- citations --------------------------------------------------------------------------------

FEDERAL_ELIGIBLE = Citation(
    "USDA FNS: What can SNAP buy?",
    "https://www.fns.usda.gov/snap/eligible-food-items",
    "SNAP households cannot use benefits to buy beer, wine, liquor, cigarettes or tobacco, vitamins, "
    "medicines and supplements (anything with a Supplement Facts label), live animals, hot foods, or non-food items.",
)
FEDERAL_STATUTE = Citation(
    "7 U.S.C. 2012(k), definition of 'food'",
    "https://www.law.cornell.edu/uscode/text/7/2012",
    "'Food' means any food or food product for home consumption except alcoholic beverages, tobacco, and hot foods.",
)
SST_NOTE = (
    "Shared multistate wording (Streamlined Sales and Use Tax Agreement). Candy: 'a preparation of sugar, "
    "honey, or other natural or artificial sweeteners in combination with chocolate, fruits, nuts or other "
    "ingredients or flavorings in the form of bars, drops, or pieces', excluding any preparation containing "
    "flour or requiring refrigeration. Soft drinks: 'non-alcoholic beverages that contain natural or artificial "
    "sweeteners', excluding beverages with milk or milk products, soy, rice or similar milk substitutes, or "
    "greater than 50% vegetable or fruit juice by volume."
)
IDAHO = Citation(
    "Idaho DHW SNAP retailer information page (Idaho House Bill 109, 2025)",
    "https://healthandwelfare.idaho.gov/providers/snap-candy-and-soda-restrictions/idaho-snap-retailer-information-page",
    "Candy: 'a preparation of sugar, honey, or other natural or artificial sweeteners' combined with chocolate, "
    "fruits, nuts, or other ingredients or flavorings in 'the form of confections, bars, drops, or pieces'; shall "
    "not include any preparation containing flour and shall require no refrigeration. Soda: 'any nonalcoholic "
    "beverage that contains natural or artificial sweeteners', except beverages that contain milk or milk "
    "substitutes, are greater than 50% juice by volume, or require preparation (powders, concentrates). No "
    "medical exemptions. The state calls its matrices 'not product specific'.",
)
INDIANA = Citation(
    "Indiana FSSA Smart SNAP page (Executive Order 25-55; FNS approval May 22, 2025)",
    "https://www.in.gov/fssa/dfr/snap-food-assistance/smart-snap/",
    "Candy: a preparation of sugar, honey, or other natural or artificial sweeteners in combination with "
    "chocolate, fruits, nuts or other ingredients or flavorings, in bars, drops, or pieces, excluding any "
    "preparation requiring refrigeration (the page does not mention flour). Sugary drinks: non-alcoholic "
    "beverages that contain natural or artificial sweeteners, excluding milk or milk products, soy, rice or "
    "similar milk substitutes, and drinks exclusively naturally sweetened with fruit or vegetable juice.",
)
TEXAS = Citation(
    "Texas HHS SNAP purchase restrictions (Senate Bill 379, 89th Legislature)",
    "https://www.hhs.texas.gov/services/food/snap-food-benefits/snap-purchase-restrictions",
    "Sweetened drinks: nonalcoholic beverages made with water containing 5 grams or more of added sugar or any "
    "amount of artificial sweetener. Allowed: milk and milk substitutes, more than 50% juice, natural sweeteners "
    "(stevia, monk fruit) under 5 g added sugar, medical-grade electrolyte drinks not labeled as sports drinks. "
    "Candy: candy bars, gum, taffy, and nuts, raisins or fruit that are candied, crystallized, glazed or coated.",
)
OKLAHOMA = Citation(
    "OKDHS Healthy Food Waiver page",
    "https://oklahoma.gov/okdhs/ebt/healthyfoodwaiver.html",
    "Candy: items marketed or sold as candy (chocolate bars, hard candies, gummies, caramels, taffy, licorice, "
    "mints, chewing gum); cookies, cakes, muffins, chocolate chips and cocoa powder are not candy. Soft drinks: "
    "sweetened beverages including soda, energy drinks, sweetened tea and lemonade and flavored sweetened water; "
    "milk, milk substitutes, plain water, 100% juice, coffee and drinks prepared at home are not soft drinks.",
)
NORTH_DAKOTA = Citation(
    "ND HHS SNAP Healthy Choice Waiver page",
    "https://www.hhs.nd.gov/snap-healthy-choice-waiver",
    "Sweetened drinks: five grams or more of added sugar or any amount of artificial sweetener and/or less than "
    "50% juice, including drink mixes. Energy drinks, shots or mixes: 65 mg or more caffeine per 8 oz, or "
    "stimulants such as fortified caffeine, guarana, glucuronolactone, ginseng or taurine. Candy: products "
    "marketed or sold as candy, plus non-bakery items coated in chocolate, yogurt or candy coating. Protein, "
    "granola and cereal bars and baking ingredients are allowed.",
)
MONTANA = Citation(
    "Montana DPHHS SNAP Food Restriction page",
    "https://dphhs.mt.gov/hcsd/snap/SNAP-Food-Restriction",
    "Candy: a shelf-stable preparation of sugar, honey, or other nutritive or non-nutritive sweeteners in "
    "combination with chocolate, fruits, nuts, or other ingredients or flavorings, in bars, drops, or pieces, with "
    "no flour exception (excludes baking ingredients, unsweetened fruit snacks, granola, nut/fruit trail mix, protein and meal-"
    "replacement bars). High-sugar beverages: carbonated or flat-water drinks with more than 10 g sugar per 8 fl "
    "oz (excludes artificially sweetened drinks, over 50% juice, meal replacements, medical electrolyte drinks, "
    "milk and substitutes). Energy drinks: more than 6 mg caffeine per fl oz or 140 mg per container plus a "
    "stimulant: taurine, guarana, glucuronolactone, ginseng, yerba mate, or other stimulants including herbal "
    "stimulants (coffee, tea and substantially coffee- or tea-based drinks excluded). Shelf-stable prepared desserts: "
    "pre-packaged sweet food intended for immediate consumption (not store-made bakery items).",
)
VIRGINIA = Citation(
    "Virginia DSS SNAP Healthy page",
    "https://www.dss.virginia.gov/relief/food-assistance/snap/snap-healthy/",
    "Carbonated sweetened drinks: any beverage made with carbonated water and flavored or sweetened with added "
    "sugar or artificial sweeteners (soda, diet and zero-sugar soda, carbonated energy drinks). Still allowed: "
    "milk and milk alternatives, juice, iced tea and coffee, lemonade, non-carbonated energy drinks, unsweetened "
    "seltzer, kombucha, infant formula, nutritional shakes, sports drinks.",
)
NEBRASKA = Citation(
    "Nebraska DHHS Healthy Choices Waiver page",
    "https://dhhs.ne.gov/Pages/Healthy-Choices-Waiver.aspx",
    "Soda: 'any carbonated non-alcoholic beverage that contains water, a sweetening agent'. Energy drinks: "
    "carbonated or non-carbonated beverages with a stimulant (caffeine, guarana, glucuronolactone, taurine) "
    "formulated to enhance energy. Candy: a preparation of sugar, honey, or other sweeteners combined with "
    "chocolate, fruits, nuts or other ingredients, typically eaten by itself. Excluded: sports drinks, medically "
    "necessary nutritional products, milk and substitutes, mineral water, meal substitutes, baking ingredients, "
    "protein/granola/cereal bars, toaster pastries, ice cream, cookies, cakes and bakery items. The page says the "
    "new waiver is pending USDA approval.",
)
NEBRASKA_VACATED = Citation(
    "Nebraska DHHS SNAP page",
    "https://dhhs.ne.gov/Pages/SNAP.aspx",
    "On June 22, 2026, a federal court in D.C. ordered the approval of Nebraska's food restriction waivers vacated; "
    "DHHS is working to remove the soda and energy drink restrictions.",
)
FLORIDA = Citation(
    "Florida Healthy SNAP",
    "https://healthysnap.myflfamilies.com/",
    "Restricted from April 20, 2026: soda, energy drinks, candy, and ultra-processed prepared desserts. The page "
    "lists the categories without definitions.",
)
FNS_SUMMARY = Citation(
    "USDA FNS SNAP Food Restriction Waivers (state summary table, updated Nov 12, 2026)",
    FNS_WAIVERS,
    "One line per state: target implementation date and restricted categories; no product-level guidance.",
)
IOWA = Citation(
    "Iowa waiver (all items taxable under Iowa sales-tax law, which uses the SST definitions); vacated",
    FNS_WAIVERS,
    "Iowa restricted foods that are taxable in Iowa, including candy and soft drinks as defined in Iowa Code ch. 423.",
)

# --- example lists for the printable cheat sheet --------------------------------------------

SST_CANDY_RESTRICTED = ("Chocolate bars without flour (Snickers, Reese's, Hershey's)", "Gummies, hard candy, gum, mints")
SST_CANDY_ALLOWED = ("Candy that contains flour (Kit Kat, Twix, Twizzlers)", "Granola bars with flour, cookies, ice cream bars")
SST_SODA_RESTRICTED = ("Regular and diet soda", "Sweetened tea, lemonade, sports drinks, energy drinks", "Juice drinks that are half juice or less")
SST_SODA_ALLOWED = ("Milk and milk substitutes, chocolate milk", "Drinks over 50% juice, 100% juice", "Plain or unsweetened sparkling water")


def _r(state: str, key: str, category: str, title: str, definition: str, effective: date | None, citation: Citation, **kw) -> Rule:
    return Rule(id=f"{state}-{key}", state=state, category=category, title=title, definition=definition,
                effective=effective, citation=citation, **kw)


def _watch(state: str, effective: date | None, note: str, exact: bool = True, vacated: date | None = None) -> Rule:
    return _r(state, "watchlist", "watchlist", "Sweets and drinks (definitions not transcribed)", "watchlist", effective,
              FNS_SUMMARY, verification="untranscribed", effective_exact=exact, vacated=vacated, note=note,
              restricted_examples=("Possibly candy, sweetened drinks, energy drinks or desserts: check state guidance",),
              allowed_examples=("Staple foods (bread, milk, meat, produce, plain water)",))


FEDERAL = State(
    "US",
    "Federal SNAP rules",
    (
        _r("US", "alcohol", "alcohol", "Alcoholic beverages", "federal_alcohol", date(1964, 8, 31), FEDERAL_STATUTE,
           restricted_examples=("Beer, wine, hard seltzer, liquor",)),
        _r("US", "supplement", "supplement", "Vitamins and supplements", "federal_supplement", date(1964, 8, 31), FEDERAL_ELIGIBLE,
           restricted_examples=("Anything with a 'Supplement Facts' label (vitamins, many energy shots)",),
           allowed_examples=("Energy drinks and protein bars with a 'Nutrition Facts' label (unless a state rule covers them)",)),
    ),
)

STATES: dict[str, State] = {s.code: s for s in [
    State("AR", "Arkansas", (
        _r("AR", "soft-drink", "soft_drink", "Soda, juice drinks under 50% juice, other unhealthy drinks", "sst_soft_drink",
           date(2026, 7, 1), FNS_SUMMARY, verification="assumed",
           note="FNS lists soda, fruit and vegetable drinks with less than 50% natural juice, and 'unhealthy drinks'. "
                "Arkansas' own definitions are not transcribed; the SST soft-drink wording is assumed.",
           restricted_examples=SST_SODA_RESTRICTED, allowed_examples=SST_SODA_ALLOWED),
        _r("AR", "energy", "energy_drink", "Energy drinks", "energy_generic", date(2026, 7, 1), FNS_SUMMARY,
           verification="assumed",
           note="The FNS summary lists energy drinks for Arkansas. No Arkansas definition is transcribed, so drinks "
                "sold as energy drinks or containing taurine or guarana are flagged for a human check.",
           restricted_examples=("Energy drinks",)),
        _r("AR", "candy", "candy", "Candy", "sst_candy", date(2026, 7, 1), FNS_SUMMARY, verification="assumed",
           note="Definition assumed from the SST wording.",
           restricted_examples=SST_CANDY_RESTRICTED, allowed_examples=("Check flour-containing candy with the state",)),
    )),
    State("FL", "Florida", (
        _r("FL", "soda", "soft_drink", "Soda", "sst_soft_drink", date(2026, 4, 20), FLORIDA, verification="assumed",
           note="Florida lists the category without a definition; SST wording assumed.",
           restricted_examples=("Regular and diet soda",), allowed_examples=("Milk, 100% juice, plain water",)),
        _r("FL", "energy", "energy_drink", "Energy drinks", "energy_generic", date(2026, 4, 20), FLORIDA, verification="assumed",
           note="No definition published; drinks sold as energy drinks or containing taurine/guarana are flagged.",
           restricted_examples=("Energy drinks (Red Bull, Monster, Celsius)",)),
        _r("FL", "candy", "candy", "Candy", "sst_candy", date(2026, 4, 20), FLORIDA, verification="assumed",
           note="No definition published; SST wording assumed.",
           restricted_examples=SST_CANDY_RESTRICTED, allowed_examples=("Check flour-containing candy with the state",)),
        _r("FL", "dessert", "dessert", "Ultra-processed prepared desserts", "dessert_undefined", date(2026, 4, 20), FLORIDA,
           verification="untranscribed", note="Listed by name only; every packaged dessert is flagged for a human check.",
           restricted_examples=("Possibly packaged cakes, cookies, pastries: check state guidance",)),
    )),
    State("ID", "Idaho", (
        _r("ID", "candy", "candy", "Candy", "id_candy", date(2026, 2, 15), IDAHO,
           restricted_examples=SST_CANDY_RESTRICTED, allowed_examples=SST_CANDY_ALLOWED),
        _r("ID", "soda", "soft_drink", "Soda", "id_soda", date(2026, 2, 15), IDAHO,
           restricted_examples=SST_SODA_RESTRICTED + ("Electrolyte drinks like Pedialyte (no medical exemption)",),
           allowed_examples=SST_SODA_ALLOWED + ("Powders and concentrates that must be mixed",)),
    )),
    State("IN", "Indiana", (
        _r("IN", "candy", "candy", "Candy", "in_candy", date(2026, 1, 1), INDIANA,
           note="Indiana's page omits the flour exception, so flour-containing candy is flagged for a human check.",
           restricted_examples=SST_CANDY_RESTRICTED, allowed_examples=("Refrigerated treats", "Cookies, granola bars")),
        _r("IN", "sugary-drink", "soft_drink", "Sugary drinks", "in_sugary_drink", date(2026, 1, 1), INDIANA,
           restricted_examples=("Soda, sports drinks, energy drinks", "Juice drinks with added sugar (no juice-% exception)"),
           allowed_examples=("Milk and milk substitutes", "100% juice and drinks sweetened only by juice", "Unsweetened water")),
    )),
    State("LA", "Louisiana", (
        _r("LA", "soft-drink", "soft_drink", "Soft drinks", "sst_soft_drink", date(2026, 2, 18), FNS_SUMMARY,
           verification="assumed",
           note="FNS target implementation date Feb 18, 2026; Louisiana's own definitions are not transcribed.",
           restricted_examples=SST_SODA_RESTRICTED, allowed_examples=SST_SODA_ALLOWED),
        _r("LA", "energy", "energy_drink", "Energy drinks", "energy_generic", date(2026, 2, 18), FNS_SUMMARY,
           verification="assumed", restricted_examples=("Energy drinks",)),
        _r("LA", "candy", "candy", "Candy", "sst_candy", date(2026, 2, 18), FNS_SUMMARY,
           verification="assumed",
           restricted_examples=SST_CANDY_RESTRICTED, allowed_examples=("Check flour-containing candy with the state",)),
    )),
    State("MT", "Montana", (
        _r("MT", "candy", "candy", "Candy", "mt_candy", date(2026, 11, 1), MONTANA,
           restricted_examples=("Candy bars (with or without flour), gummies, gum, mints",),
           allowed_examples=("Baking ingredients", "Granola, protein and meal-replacement bars", "Nut or fruit trail mix")),
        _r("MT", "beverage", "soft_drink", "High-sugar beverages", "mt_high_sugar_beverage", date(2026, 11, 1), MONTANA,
           restricted_examples=("Regular soda, sweet tea, lemonade, sports drinks over 10 g sugar per 8 fl oz",),
           allowed_examples=("Diet and zero-sugar drinks", "Over 50% juice", "Milk, meal replacements, Pedialyte-type drinks")),
        _r("MT", "energy", "energy_drink", "Energy drinks", "mt_energy", date(2026, 11, 1), MONTANA,
           restricted_examples=("Energy drinks with taurine, guarana or ginseng and high caffeine",),
           allowed_examples=("Coffee and tea drinks (unless high in sugar)",)),
        _r("MT", "dessert", "dessert", "Shelf-stable prepared desserts", "mt_prepared_dessert", date(2026, 11, 1), MONTANA,
           restricted_examples=("Packaged cookies, snack cakes, honey buns, pudding cups",),
           allowed_examples=("Store-made bakery items", "Frozen desserts (not shelf-stable)")),
    )),
    State("ND", "North Dakota", (
        _r("ND", "sweetened-drink", "soft_drink", "Sweetened drinks", "nd_sweetened_drink", date(2026, 11, 1), NORTH_DAKOTA,
           effective_exact=False, note="The state says 'beginning November 2026' without a day.",
           restricted_examples=("Soda (regular and diet), sweet tea, sports drinks, drink mixes",),
           allowed_examples=("Over 50% juice", "Milk and substitutes", "Unsweetened drinks")),
        _r("ND", "energy", "energy_drink", "Energy drinks, shots and mixes", "nd_energy", date(2026, 11, 1), NORTH_DAKOTA,
           effective_exact=False, restricted_examples=("65 mg+ caffeine per 8 oz, or taurine, guarana, ginseng",)),
        _r("ND", "candy", "candy", "Candy", "nd_candy", date(2026, 11, 1), NORTH_DAKOTA, effective_exact=False,
           restricted_examples=("Anything sold as candy, including Kit Kat and Twix", "Chocolate- or yogurt-covered snacks"),
           allowed_examples=("Protein, granola and cereal bars", "Baking ingredients (chocolate chips, honey)")),
    )),
    State("OK", "Oklahoma", (
        _r("OK", "soft-drink", "soft_drink", "Soft drinks", "ok_soft_drink", date(2026, 2, 15), OKLAHOMA,
           restricted_examples=("Soda, energy drinks, sweet tea, lemonade, flavored sweetened water",),
           allowed_examples=("Milk and substitutes", "Plain water", "100% juice", "Coffee")),
        _r("OK", "candy", "candy", "Candy", "ok_candy", date(2026, 2, 15), OKLAHOMA,
           restricted_examples=("Anything sold as candy, including gum and mints",),
           allowed_examples=("Cookies, cakes, muffins", "Chocolate chips, cocoa powder")),
    )),
    State("SC", "South Carolina", (
        _watch("SC", date(2026, 11, 1), "FNS target implementation date Nov 1, 2026 (candy, energy drinks, soft drinks "
               "and sweetened beverages); South Carolina's definitions are not transcribed yet."),
    )),
    State("TX", "Texas", (
        _r("TX", "sweetened-drink", "soft_drink", "Sweetened drinks", "tx_sweetened_drink", date(2026, 4, 1), TEXAS,
           restricted_examples=("Drinks with 5 g+ added sugar", "Any drink with artificial sweetener (diet soda)"),
           allowed_examples=("Milk and substitutes", "Over 50% juice", "Stevia/monk fruit drinks under 5 g added sugar",
                             "Medical electrolyte drinks not labeled sports drinks")),
        _r("TX", "candy", "candy", "Candy", "tx_candy", date(2026, 4, 1), TEXAS,
           note="Texas guidance doesn't address the flour exception, so flour-containing candy is flagged.",
           restricted_examples=("Candy bars, gum, taffy", "Candied or chocolate/yogurt-coated nuts and fruit"),
           allowed_examples=("Granola bars", "Popcorn and chips")),
    )),
    State("UT", "Utah", (
        _r("UT", "soft-drink", "soft_drink", "Soft drinks", "sst_soft_drink", date(2026, 1, 1), FNS_SUMMARY,
           verification="assumed",
           note="FNS target implementation date Jan 1, 2026; Utah's own definition is not transcribed.",
           restricted_examples=SST_SODA_RESTRICTED, allowed_examples=SST_SODA_ALLOWED),
    )),
    State("VA", "Virginia", (
        _r("VA", "carbonated", "soft_drink", "Sweetened carbonated drinks", "va_carbonated_sweet", date(2026, 11, 1), VIRGINIA,
           restricted_examples=("Soda, diet and zero-sugar soda", "Carbonated energy drinks"),
           allowed_examples=("Iced tea, lemonade, juice, sports drinks", "Non-carbonated energy drinks", "Unsweetened seltzer, kombucha", "Candy (no candy rule)")),
    )),
    State("NE", "Nebraska", (
        _r("NE", "soda-2026", "soft_drink", "Soda (first waiver)", "ne_soda", date(2026, 1, 1), NEBRASKA_VACATED,
           effective_exact=False, vacated=VACATED_2026, note=VACATUR_NOTE),
        _r("NE", "energy-2026", "energy_drink", "Energy drinks (first waiver)", "ne_energy", date(2026, 1, 1), NEBRASKA_VACATED,
           effective_exact=False, vacated=VACATED_2026, note=VACATUR_NOTE),
        _r("NE", "soda", "soft_drink", "Soda and soft drinks", "ne_soda", date(2026, 12, 1), NEBRASKA,
           note="The Nebraska DHHS page said the new waiver was pending USDA approval (checked Nov 27, 2026); the FNS "
                "waiver table (updated Nov 12, 2026) already lists Nebraska among approved waivers.",
           restricted_examples=("Carbonated drinks with sugar or sweetener (regular and diet soda)",),
           allowed_examples=("Non-carbonated drinks (sweet tea, Pedialyte)", "Sports drinks", "Milk, mineral water")),
        _r("NE", "energy", "energy_drink", "Energy drinks", "ne_energy", date(2026, 12, 1), NEBRASKA,
           note="The state page said approval was pending; the FNS waiver table lists Nebraska as approved.",
           restricted_examples=("Energy drinks with caffeine, taurine, guarana",)),
        _r("NE", "candy", "candy", "Candy", "ne_candy", date(2027, 3, 1), NEBRASKA,
           note="The state page said approval was pending; the FNS waiver table lists Nebraska as approved. No flour "
                "exception: Kit Kat and Twix count as candy.",
           restricted_examples=("Candy bars (including Kit Kat, Twix), gummies, gum",),
           allowed_examples=("Baking ingredients, plain marshmallows", "Protein/granola/cereal bars", "Cookies, cakes, ice cream, toaster pastries")),
    )),
    # --- vacated June 22, 2026 ---------------------------------------------------------------
    State("IA", "Iowa", (
        _r("IA", "candy", "candy", "Candy (taxable food)", "sst_candy", date(2026, 1, 1), IOWA, vacated=VACATED_2026, note=VACATUR_NOTE),
        _r("IA", "soft-drink", "soft_drink", "Soft drinks (taxable food)", "sst_soft_drink", date(2026, 1, 1), IOWA, vacated=VACATED_2026, note=VACATUR_NOTE),
    )),
    State("CO", "Colorado", (
        _r("CO", "soft-drink", "soft_drink", "Soft drinks", "sst_soft_drink", None, FNS_SUMMARY, verification="assumed",
           vacated=VACATED_2026, note=VACATUR_NOTE),
    )),
    State("TN", "Tennessee", (_watch("TN", None, VACATUR_NOTE, vacated=VACATED_2026),)),
    State("WV", "West Virginia", (
        _r("WV", "soft-drink", "soft_drink", "Soda", "sst_soft_drink", None, FNS_SUMMARY, verification="assumed",
           vacated=VACATED_2026, note=VACATUR_NOTE),
    )),
    # --- announced -----------------------------------------------------------------------------
    State("WY", "Wyoming", (_watch("WY", date(2027, 2, 1), "Scheduled to start Feb 1, 2027."),)),
    State("KS", "Kansas", (_watch("KS", date(2027, 2, 15), "Scheduled to start Feb 15, 2027."),)),
    State("MO", "Missouri", (_watch("MO", date(2027, 2, 15), "Scheduled to start Feb 15, 2027."),)),
    State("HI", "Hawaii", (_watch("HI", date(2027, 4, 1), "Scheduled to start Apr 1, 2027."),)),
    State("OH", "Ohio", (_watch("OH", date(2027, 4, 1), "Scheduled to start Apr 1, 2027."),)),
    State("NV", "Nevada", (_watch("NV", date(2028, 2, 1), "Scheduled to start Feb 1, 2028 (candy and sugar-sweetened beverages)."),)),
]}

STATE_NAMES = {
    "AL": "Alabama", "AK": "Alaska", "AZ": "Arizona", "AR": "Arkansas", "CA": "California", "CO": "Colorado",
    "CT": "Connecticut", "DE": "Delaware", "DC": "District of Columbia", "FL": "Florida", "GA": "Georgia",
    "HI": "Hawaii", "ID": "Idaho", "IL": "Illinois", "IN": "Indiana", "IA": "Iowa", "KS": "Kansas",
    "KY": "Kentucky", "LA": "Louisiana", "ME": "Maine", "MD": "Maryland", "MA": "Massachusetts", "MI": "Michigan",
    "MN": "Minnesota", "MS": "Mississippi", "MO": "Missouri", "MT": "Montana", "NE": "Nebraska", "NV": "Nevada",
    "NH": "New Hampshire", "NJ": "New Jersey", "NM": "New Mexico", "NY": "New York", "NC": "North Carolina",
    "ND": "North Dakota", "OH": "Ohio", "OK": "Oklahoma", "OR": "Oregon", "PA": "Pennsylvania",
    "RI": "Rhode Island", "SC": "South Carolina", "SD": "South Dakota", "TN": "Tennessee", "TX": "Texas",
    "UT": "Utah", "VT": "Vermont", "VA": "Virginia", "WA": "Washington", "WV": "West Virginia",
    "WI": "Wisconsin", "WY": "Wyoming", "GU": "Guam", "VI": "U.S. Virgin Islands",
}


def get_state(code: str) -> State:
    code = code.upper()
    if code in STATES:
        return STATES[code]
    if code not in STATE_NAMES:
        raise KeyError(f"Unknown state code: {code}")
    return State(code, STATE_NAMES[code], ())


def state_status(state: State, on: date) -> str:
    statuses = {r.status_on(on) for r in state.rules}
    if "active" in statuses:
        return "active"
    if "upcoming" in statuses:
        return "upcoming"
    if "announced" in statuses:
        return "announced"
    if "vacated" in statuses:
        return "vacated"
    return "none"


def all_rules() -> list[Rule]:
    rules = list(FEDERAL.rules)
    for s in STATES.values():
        rules.extend(s.rules)
    return rules
