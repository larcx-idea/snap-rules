# Open SNAP Rules

**Free, open, barcode-level SNAP food-restriction eligibility for every state with a waiver.** Each verdict comes
with a plain-English reason and the rule it rests on, with a link to the source (or, where no state rule is in
effect yet, a note saying so and when one starts). There's also a phone scanner a cashier can use at a
store with a standalone EBT terminal.

> **Not an official USDA or state determination, and not legal advice.** Verdicts apply published waiver text to
> crowd-sourced product data and can be wrong. When in doubt, read the package and follow your state's guidance.

## The problem

Since 2026, a growing list of states has used USDA waivers to stop SNAP from buying soda, candy, energy drinks
and, in some states, desserts. Every state words its definitions differently. Some exempt candy made with
flour, some count diet soda, some only cover carbonated drinks. Nobody publishes the answer for individual
products:

- Idaho calls its own candy and soda matrices "general guidelines" that are "not product specific", and tells
  retailers to update their POS systems.
  ([Idaho DHW retailer page](https://healthandwelfare.idaho.gov/providers/snap-candy-and-soda-restrictions/idaho-snap-retailer-information-page))
- USDA's waiver page lists each state in one line, with contact emails. It has no product or UPC guidance.
  ([USDA FNS food restriction waivers](https://www.fns.usda.gov/snap/waivers/foodrestriction))
- North Dakota's waiver started "beginning November 2026". It ships category definitions with gram and
  milligram thresholds, but no product list or lookup.
  ([ND HHS Healthy Choice Waiver](https://www.hhs.nd.gov/snap-healthy-choice-waiver))
- The map keeps moving. On June 22, 2026 a federal court vacated USDA's approval of Nebraska's first waiver.
  Nebraska has filed a new one with new dates.
  ([Nebraska DHHS SNAP page](https://dhhs.ne.gov/Pages/SNAP.aspx))

**Who this is for:** the owner of a rural convenience store or bodega where a large share of sales are SNAP. The
store runs a standalone EBT terminal with no integrated POS pricebook, and teenage cashiers have to decide item by
item. It also works for **SNAP shoppers** who want to know "can I buy this with EBT in my state?", and for **small
POS vendors** who want a free, embeddable rules library.

## What's in the repo

| Piece | Where |
| --- | --- |
| **Rules as code.** Each state's definitions are Python predicates over product attributes (category, ingredient list, flour, sweeteners, juice %, milk, carbonation, caffeine, sugar per serving, ingredient order). Each one cites the text it encodes and is versioned by effective date, with a `vacated` status. | `src/snap_rules/definitions.py`, `src/snap_rules/states.py` |
| **Three-state output.** `eligible`, `restricted` or `needs_human_check`. A missing ingredient list, unstated juice share or sugar amount, a sugar figure that contradicts the ingredient list, or a clause the state never clarified gives "needs human check". Products with no category tags (about two thirds of US records) are placed from their name and ingredient order instead. An "eligible" that rests on those estimates says "estimated" in its reason; untagged products that look like candy, or where we can't tell whether it's a drink, get "needs human check". | `src/snap_rules/engine.py`, `src/snap_rules/product.py` |
| **Dataset builder.** Streams the Open Food Facts bulk export, keeps US products, and writes per-state CSV and Parquet files (UPC, state, status, reason, rule ids, citation, upcoming changes). A GitHub Action publishes them as release assets. | `snap-rules build`, `.github/workflows/dataset.yml` |
| **Phone lookup page.** Static GitHub Pages site. Type or camera-scan a UPC (BarcodeDetector, with a ZXing fallback for iPhone), pick a state, and see the verdict, the reason and the source. Has a cashier mode and a shopper mode. | `index.html`, `assets/` |
| **"Missing or wrong?" button.** Opens a prefilled GitHub issue with the barcode, the state and the verdict shown. | `.github/ISSUE_TEMPLATE/product.yml` |
| **Printable register cheat sheet** for each state: what's restricted, what's still allowed, common items and upcoming changes. | `cheatsheet.html?state=ID` |

## 60-second quickstart

You need Python 3.10 or later. There are no runtime dependencies.

```bash
git clone https://github.com/larcx-idea/snap-rules && cd snap-rules

# Kit Kat in Idaho (works offline with the bundled 75-product sample)
uvx --from . snap-rules check 03424607 --state ID        # or: pip install . && snap-rules check ...

# One product across every state with an active or upcoming rule
uvx --from . snap-rules check 0070074676081 --date 2026-12-15

# The phone lookup page and cheat sheet
python -m http.server 8000      # then open http://localhost:8000 and http://localhost:8000/cheatsheet.html?state=MT
```

Real output from a clean checkout:

```text
$ snap-rules check 03424607 --state ID
Kit Kat  [Kit Kat]  barcode 0034000002467  as of Nov 27, 2026
  OK Idaho            OK to ring up on EBT/SNAP
    - Candy: Contains flour ("wheat flour"); Idaho's definition excludes any preparation
    containing flour.
        source: Idaho DHW SNAP retailer information page (Idaho House Bill 109, 2025)
      <https://healthandwelfare.idaho.gov/providers/snap-candy-and-soda-restrictions/idaho-snap-retailer-information-page>
Not an official USDA or state determination. ...

$ snap-rules check 0070074676081 --date 2026-12-15        # Pedialyte (excerpt)
  NO Idaho            Not SNAP-eligible: use another payment
      Sweetened drink (dextrose, sucralose) with no milk.
  OK Montana          OK to ring up on EBT/SNAP
      Medical-grade electrolyte replacement beverage; excluded.
  NO North Dakota     Not SNAP-eligible: use another payment
      Contains an artificial sweetener (sucralose); any amount counts.
  OK Nebraska         OK to ring up on EBT/SNAP
      Not carbonated; Nebraska's soda definition covers carbonated drinks only.
  OK Texas            OK to ring up on EBT/SNAP
      Medical-grade electrolyte drink not labeled as a sports drink (name says "pedialyte"); excluded.
  ?? Utah             Needs a human check
      Sweetened drink (dextrose, sucralose) with no milk. That call depends on wording Utah
      hasn't published or we haven't transcribed, so check the state's guidance.
```

Other commands:

```bash
snap-rules states                    # every state, status, effective dates, verification level
snap-rules explain NE                # one state's rules with the quoted source text
snap-rules check 0040000424314 --state ID --mode shopper --json
snap-rules check 0011161022404 --online --state ID   # not in the sample (a root beer)? look it up on Open Food Facts
snap-rules build sample --out dist       # per-state CSVs from the sample
```

## Examples (all are tests)

| Product | State | Verdict | Why |
| --- | --- | --- | --- |
| Snickers | Idaho | restricted | Sold as candy, sweetened, no flour |
| Kit Kat, Twix, Twizzlers | Idaho | eligible | Contain wheat flour, and HB 109 "shall not include any preparation containing flour" |
| Kit Kat | North Dakota, Oklahoma | restricted | These states define candy as items "marketed or sold as candy" |
| Kit Kat | Montana | restricted | Montana's candy definition (a shelf-stable preparation of sweeteners in bars, drops or pieces) has no flour exception |
| Kit Kat | Texas, Indiana | needs human check | Their published guidance doesn't say whether the flour exception applies |
| Kit Kat | Nebraska | eligible until Feb 28, 2027, restricted from Mar 1, 2027 | Candy rule starts later and has no flour exception |
| Pedialyte | Idaho / Nebraska / Texas | restricted / eligible / eligible | Idaho has no medical exemption. Nebraska's soda must be carbonated. Texas exempts medical-grade electrolyte drinks. |
| Diet Coke | Montana / Texas | eligible / restricted | Montana excludes artificially sweetened drinks. Texas restricts any amount of artificial sweetener. |
| Mountain Dew, store-brand colas and root beers whose records list about 3 g sugar per 100 ml | Montana | needs human check | High fructose corn syrup is the second ingredient, so a figure under Montana's 10 g per 8 fl oz line is treated as a data error |
| Snickers | Iowa | restricted on Mar 1, 2026, eligible now | Iowa's waiver was vacated on Jun 22, 2026 |
| Oreo | Montana / Oklahoma | restricted / eligible | Montana restricts shelf-stable prepared desserts. Oklahoma says cookies are not candy. |
| Capri-Sun (no ingredient data) | any rule state | needs human check | Without an ingredient list we can't tell whether a drink is sweetened |
| Root beer, ginger ale with no category tags (real Open Food Facts records) | Idaho, Oklahoma, Virginia, Indiana | restricted | Carbonated water and high fructose corn syrup lead the ingredients, so it is judged a sweetened drink (estimated) |
| Plain milk or white chocolate bar with no category tags | Idaho, Oklahoma, Texas | needs human check | Chocolate leads the ingredients but nothing says how it is sold |
| Sweet tea with no category tags | Oklahoma | restricted | Oklahoma excludes coffee, not sweetened tea |
| Cocktail sauce, fruit cocktail in syrup, vinaigrette | Idaho | eligible (estimated) | Named like a drink, but sauces, syrups and seasonings lead the ingredients |
| Cocktail shrimp, canned peaches "packed in water", deli ham "and water product" with no category tags | every rule state | eligible (estimated) | Named like a drink, but solid food leads the ingredients or the name |
| Soymilk with no category tags (water, soybeans, sugar) | every rule state | eligible | Milk substitutes are excluded from every soft-drink definition |
| White Claw, vitamins, Bud Light (name only, no other data) | every state | restricted | Federal rules: alcohol and Supplement Facts items are never SNAP-eligible |

## State coverage (sources checked Nov 27, 2026)

| Level | States | Meaning |
| --- | --- | --- |
| **Transcribed** from the state's own page | ID, IN, MT, ND, OK, TX, VA, NE (new waiver) | Definitions encoded clause by clause, with quotes in `states.py` |
| **Assumed** definition | AR, FL, LA, UT | The category list is known but the state's definition isn't transcribed, so the shared multistate (SST) wording is used. Any call that hinges on a clause states word differently (flour, juice share, sports drinks, mixes, energy drinks) becomes "needs human check". |
| **Dates only** | SC (active), WY, KS, MO, HI, OH (2027), NV (2028) | Anything that might be covered becomes "needs human check" once the rule starts |
| **Vacated** Jun 22, 2026 | IA, CO, TN, WV, NE (first waiver) | Kept with their dates so past dates still evaluate correctly |

Federal rules (alcohol, supplements) apply in every state.

## Build the full dataset

```bash
pip install ".[parquet]"
snap-rules build https://static.openfoodfacts.org/data/en.openfoodfacts.org.products.csv.gz \
  --out dist --web dist/web --parquet --stamp --gzip
```

Outputs: `dist/eligibility.csv` (one row per product per state), `dist/by-state/XX.csv`, `dist/eligibility.parquet`,
`dist/products.csv` and `dist/summary.json` (with `--gzip`, the CSVs are written as `.csv.gz`). Columns: `upc, state,
as_of, status, rule_ids, categories, reason, citations, upcoming, product_name, brand`. The `upcoming` column flags
changes that are coming, for example `2027-03-01 NE-candy restricted`.

If the download drops or the file is cut off, the build stops with an error and writes nothing, so a partial
export is never published as if it were complete. A build with `--limit` (or `--allow-truncated`) keeps the partial
data instead, warns, and records `"truncated": true` in `summary.json`.

The `Build dataset from Open Food Facts` workflow runs this weekly and attaches the files to a GitHub Release. It
refuses to publish if the stream was truncated or if it found fewer than 100,000 US products, and a manual run
with a limit is kept as a workflow artifact, never as a release. The Pages workflow then deploys the latest release
to the lookup page (after pushing, set the repository's Pages source to "GitHub Actions"). Until the first release,
the page uses the bundled 75-product sample.

**The full build has not been run yet.** Everything below was measured on 15,000 products. The lookup data takes
about 0.8 KB per product and the gzipped CSVs about 0.65 KB per product, so a full US build should fit GitHub
Pages' 1 GB site limit up to roughly 1.1 million products. The Pages workflow checks the size and refuses to deploy
data over 900 MB, leaving the current site up.

**Measured on real data.** The first 15,000 US products of the Open Food Facts CSV export (streamed Nov 27, 2026)
built in about 12 seconds on a laptop. In Idaho that gave 87.1% eligible, 8.8% restricted and 4.1% needs human
check. In Montana, which restricts four categories, it gave 79.8% / 14.3% / 5.9%. Only 32.6% of those products had
any category tags. The rest are placed from their name and ingredient order, and those rows say "estimated" in the
`reason` column (8,502 of Idaho's 13,065 eligible rows). Every eligible row names the state rules it was checked
against, with citations, except in states where no rule has started yet; there the reason says so and the
`upcoming` column gives the start date.

## Use it as a library

```python
from datetime import date
from snap_rules import Product, evaluate

p = Product(code="0000000000000", name="Peach soda", categories=("en:sodas",),
            ingredients_text="carbonated water, cane sugar, natural flavor", sugars_100g=11)
v = evaluate(p, "MT", date(2026, 11, 27))
print(v.status, v.restricted[0].text, v.restricted[0].citation_url)
```

JavaScript POS or web apps can use `assets/engine.js` (no dependencies) with `data/web/rules.json` and the
per-product findings (each distinct finding is stored once under its comma-joined definition ids; `evaluate`
expands them). A parity test keeps it in step with the Python engine on 7,200 product × state × date cases.

## Limitations (read these)

- **Not official.** No state or USDA reviewed this. A wrong "eligible" could cost a store, so missing data and
  unclear clauses give "needs human check" by design, and calls estimated from ingredient order are labelled. Even
  so, verdicts are only as good as the product data.
- **Product data has errors, often.** Open Food Facts is crowd-sourced. In the 15,000-product test, 33 of 153
  regular sodas (carbonated water, then a sugar or syrup, no juice or diet sweetener) listed under 4.1 g of sugar per
  100 ml, about a third of what the can says; Mountain Dew's record says 3.65 g. Read literally, Montana's
  "more than 10 g per 8 fl oz" rule would call those sodas eligible. So when a sugar or syrup is one of the first two
  ingredients but the record's sugar figure falls under a state's line (Montana's 10 g per 8 fl oz, or 5 g per
  serving in Texas and North Dakota), the verdict is "needs human check", not "eligible". Other errors, such as a
  wrong sugar figure on a drink where sugar is further down the list, a missing ingredient, or OCR noise, still pass
  straight through. The report button exists for exactly this.
- **Long-tail coverage hasn't been measured properly.** 75 of 76 hand-picked convenience-store barcodes were in
  Open Food Facts, but they were found through Open Food Facts search, so that number is biased. Regional brands,
  private label and single-serve sizes are the open question.
- **Heuristics for uncategorized products.** About two thirds of US Open Food Facts records have no category tags.
  For those, the name and ingredient order rule out candy, desserts and drinks: if no sweetener or chocolate leads
  the ingredients it's not candy, a sauce or a food named like a drink is not a drink, and carbonated water first
  means a drink. These calls say "estimated" in the reason. Uncategorized products that look like candy (chocolate
  or a sweetener first) or that may be a drink mix (sugar first under a drink name) go to "needs human check"
  rather than being guessed. Solid food first (shrimp, ham, diced peaches) or a solid food in the name ("Cocktail
  Shrimp", "Ham & Water Product", "Peaches Packed In Water") means not a drink, and water followed by soybeans,
  almonds or oats, or a name like "soymilk", means a milk substitute. The heuristics still make mistakes in both
  directions: a wrong "eligible" on an uncategorized product is the most likely error, but wrong "restricted" calls
  on staple foods also happen (before a fix, 10 products in the 15,000-product test, among them canned fruit, deli
  ham, cocktail shrimp and soymilk, were restricted as soda in Idaho). Every estimated call says so in its reason.
- **State facts and where they come from.** The USDA FNS waiver page (updated Nov 12, 2026, read on Nov 27, 2026)
  confirms the June 22, 2026 vacatur (Aragon et al. v. Rollins et al., D.D.C.) for Colorado, Iowa, Tennessee and
  West Virginia, and gives the target dates used here for Louisiana (Feb 18, 2026), Utah (Jan 1, 2026), South
  Carolina (Nov 1, 2026), the 2027 states and Nevada (Feb 1, 2028). Those are FNS's target implementation dates,
  not state-confirmed start days. Nebraska's first-waiver vacatur and its new dates come from Nebraska DHHS, whose
  page said the new waiver was still pending USDA approval, while the FNS table already lists Nebraska as approved.
  The FNS summary also lists energy drinks for Arkansas, so Arkansas has an assumed energy-drink rule. The FNS and Texas HHS pages return HTTP 403 to scripts
  without a browser user agent, so automated link checks will flag them; both open in a browser.
- **Not covered:** hot foods, tobacco, non-food items, store-made items without barcodes, and state rules on
  prepared foods beyond desserts.
- **Thresholds depend on label data.** Sugar per serving, caffeine and juice share rely on the nutrition data in the
  record. When it's missing, the answer is "needs human check".
- **Web page:** the camera needs HTTPS (GitHub Pages provides it) and permission. On iPhone the scanner library is
  loaded from jsDelivr. Nothing else leaves the device, and the Open Food Facts name lookup only runs when you tap it.

## Feedback wanted

This is a v0 and we want to hear how you would use it. **Please [open an issue](https://github.com/larcx-idea/snap-rules/issues/new)
describing your use case.** Are you a store owner, a cashier, a SNAP shopper, a POS vendor or a grocer
association? Which state are you in? What would make this trustworthy enough to use at the register? Reports of wrong
verdicts (with what the register or the state said) are the most valuable thing you can send. If you're a POS or
software vendor and want a feed or an API, say so in an issue.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Transcribing one state's definitions is a small pull request: a citation,
a definition (usually a delta on a shared one), and two documented test cases.

## License and data

Code and rule encodings are MIT (see `LICENSE`). Product data comes from [Open Food Facts](https://world.openfoodfacts.org),
© Open Food Facts contributors, under the ODbL 1.0. The eligibility tables are a derivative database under the same
license (see `DATA_LICENSE.md`).

Built with AI agents (Claude Code) as part of the larcx-idea open-source factory. Reviewed by an independent agent
before release; please report anything wrong.
