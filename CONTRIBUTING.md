# Contributing

The most useful contributions, in order:

1. **Report a wrong or missing product** with the "Missing or wrong? Report it" button on the lookup page, or
   [open a product issue](https://github.com/larcx-idea/snap-rules/issues/new?template=product.yml). Say what the
   register or the state's guidance says, and link it if you can.
2. **Report a rule change** (new state, new start date, court ruling) with an official link:
   [rule issue](https://github.com/larcx-idea/snap-rules/issues/new?template=rule.yml).
3. **Transcribe a state's definitions.** South Carolina, Wyoming, Kansas, Missouri, Hawaii, Ohio and Nevada are
   tracked with dates only, and Arkansas, Florida, Louisiana and Utah use the shared multistate wording as an
   assumption. Turning any of them into "transcribed" is a small pull request.

## Adding or updating a state

1. Find the state's own published definitions (agency page, waiver approval PDF, statute). Quote the governing
   text in a `Citation` in `src/snap_rules/states.py`.
2. If the wording matches an existing definition in `src/snap_rules/definitions.py` (for example `sst_candy`,
   `sst_soft_drink`, `_marketed_candy`, `_sweetened_5g`), reuse it. Otherwise write a new `@definition` as a delta
   on the closest shared one. Return `Q(...)` (needs human check) whenever the data or the text can't settle it.
   When "not in this category" rests on an estimate from the name or ingredient order (the evidence detail says
   "(estimated)"), return `_not_in(default, evidence)` so the verdict's reason says it was estimated. If the
   definition has a sugar line, check `_sugar_figure_suspect(p)` before answering "under the line": Open Food Facts
   sugar figures for sodas are often a third of the real value.
3. Add `Rule` entries with `effective`, `effective_exact`, `verification="transcribed"`, and cheat-sheet examples.
4. Add documented cases to `tests/test_documented_cases.py`: one product the rule restricts and one it doesn't,
   each tied to a clause.
5. Regenerate the derived files and run both test suites:

   ```bash
   snap-rules web                 # data/web
   python scripts/make_parity.py  # tests/fixtures/parity.json
   pytest -q && node --test "tests/js/*.test.mjs"
   ```

When a court vacates a waiver, set `vacated=date(...)` on the rule instead of deleting it, so past dates still
evaluate correctly.

## Refreshing the sample products

`python scripts/fetch_sample.py` re-downloads the barcodes listed in `src/snap_rules/data/sample_upcs.txt` from the
Open Food Facts API. Then regenerate `data/web` and the parity fixture as above.
