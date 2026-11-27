"""Combine per-definition findings into a per-state verdict for a given date.

This is deliberately small: ``assets/engine.js`` re-implements exactly this function for the
web page, and a parity test keeps the two in step.

Verdict status is one of:
  eligible            no rule in effect covers the product
  restricted          at least one rule in effect covers it
  needs_human_check   the data can't settle it; a person should look at the package

Every verdict lists the rules it rests on. An eligible verdict lists the state rules that found
something specific to say ("Contains flour..."); when none did, it lists every state rule in
effect with its plain "Not sold as candy." style reason.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import date

from .definitions import DEFINITIONS, GENERIC_REASONS, Finding, N, evaluate_all
from .product import Product
from .states import FEDERAL, Rule, _date_text, get_state

ELIGIBLE = "eligible"
RESTRICTED = "restricted"
CHECK = "needs_human_check"

HEADLINES = {
    "cashier": {
        ELIGIBLE: "OK to ring up on EBT/SNAP",
        RESTRICTED: "Not SNAP-eligible: use another payment",
        CHECK: "Needs a human check",
    },
    "shopper": {
        ELIGIBLE: "You can buy this with SNAP",
        RESTRICTED: "You can't buy this with SNAP here",
        CHECK: "Not sure: check the package or ask the store",
    },
}


@dataclass
class Reason:
    rule_id: str
    category: str
    title: str
    code: str
    text: str
    verification: str
    citation_title: str
    citation_url: str


@dataclass
class Verdict:
    status: str
    state: str
    state_name: str
    on: str
    restricted: list[Reason] = field(default_factory=list)
    check: list[Reason] = field(default_factory=list)
    allowed: list[Reason] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    code: str = ""
    product_name: str = ""
    brand: str = ""

    def headline(self, mode: str = "cashier") -> str:
        return HEADLINES[mode][self.status]

    @property
    def reasons(self) -> list[Reason]:
        """The reasons behind the status: restricted, needs-check or allowed."""
        return self.restricted if self.status == RESTRICTED else self.check if self.status == CHECK else self.allowed

    @property
    def rule_ids(self) -> list[str]:
        return [r.rule_id for r in self.reasons]

    @property
    def summary(self) -> str:
        if self.status == RESTRICTED:
            return " ".join(f"{r.title}: {r.text}" for r in self.restricted)
        if self.status == CHECK:
            return " ".join(f"{r.title}: {r.text}" for r in self.check)
        if self.allowed:
            return " ".join(f"{r.title}: {r.text}" for r in self.allowed)
        return self.notes[0] if self.notes else ""

    def to_dict(self, mode: str = "cashier") -> dict:
        d = asdict(self)
        d["headline"] = self.headline(mode)
        d["rule_ids"] = self.rule_ids
        return d


def _finding_for(findings: dict[str, Finding], rule: Rule) -> Finding:
    f = findings.get(rule.definition)
    if f is None:
        return N(DEFINITIONS[rule.definition].default)
    return f


def _reason(rule: Rule, f: Finding, text: str | None = None) -> Reason:
    return Reason(rule.id, rule.category, rule.title, f.code, text or f.reason, rule.verification,
                  rule.citation.title, rule.citation.url)


def _classify(rule: Rule, f: Finding) -> str:
    """Return Y / N / ? for this rule, applying the assumed-definition policy."""
    if f.code == "?":
        return "?"
    if rule.verification != "transcribed" and f.contested:
        return "?"
    return f.code


def evaluate_findings(findings: dict[str, Finding], state_code: str, on: date) -> Verdict:
    state = get_state(state_code)
    v = Verdict(status=ELIGIBLE, state=state.code, state_name=state.name, on=on.isoformat())
    in_effect = [r for r in FEDERAL.rules + state.rules if r.applies_on(on)]
    plain: list[Reason] = []  # state rules that only said "not in this category"
    for rule in in_effect:
        f = _finding_for(findings, rule)
        c = _classify(rule, f)
        if c == "Y":
            v.restricted.append(_reason(rule, f))
        elif c == "?":
            text = f.reason
            if f.code != "?":
                text = (f"{f.reason} That call depends on wording {state.name} hasn't published or we haven't "
                        "transcribed, so check the state's guidance.")
            v.check.append(_reason(rule, f, text))
        elif rule.state != "US":
            (plain if f.reason in GENERIC_REASONS else v.allowed).append(_reason(rule, f))
    if not v.restricted and not v.check and not v.allowed:
        v.allowed = plain
    if v.restricted:
        v.status = RESTRICTED
    elif v.check:
        v.status = CHECK

    state_rules_in_effect = [r for r in in_effect if r.state != "US"]
    if not state_rules_in_effect:
        v.notes.append(f"No state food restriction in effect in {state.name} on {_date_text(on)}; only federal SNAP rules apply.")
    vacated = [r for r in state.rules if r.status_on(on) == "vacated" and r.effective is not None]
    if vacated:
        titles = " and ".join(dict.fromkeys(r.title.lower() for r in vacated))
        dates = sorted({r.vacated for r in vacated if r.vacated})
        v.notes.append(f"{state.name}'s earlier {titles} restriction was vacated on {_date_text(dates[0])} and no longer applies.")
    for rule in state.rules:
        st = rule.status_on(on)
        if st == "upcoming":
            f = _finding_for(findings, rule)
            c = _classify(rule, f)
            effect = {"Y": "this item will be restricted", "?": "this item may be affected", "N": "this item is not affected"}[c]
            v.notes.append(f"Starting {_date_text(rule.effective, rule.effective_exact)}: {state.name} {rule.title.lower()} rule; {effect}.")
        elif st == "announced":
            v.notes.append(f"{state.name}: {rule.note}")
        elif st == "active" and rule.verification != "transcribed" and rule.id not in [r.rule_id for r in v.check]:
            if rule.verification == "assumed":
                v.notes.append(f"{state.name} {rule.title.lower()}: definition assumed from the shared multistate wording.")
    # de-duplicate notes, keep order
    v.notes = list(dict.fromkeys(v.notes))
    return v


def evaluate(product: Product, state_code: str, on: date | None = None,
             findings: dict[str, Finding] | None = None) -> Verdict:
    on = on or date.today()
    findings = findings if findings is not None else evaluate_all(product)
    v = evaluate_findings(findings, state_code, on)
    v.code, v.product_name, v.brand = product.code, product.name, product.brand
    return v


def not_found_verdict(code: str, state_code: str, on: date | None = None) -> Verdict:
    on = on or date.today()
    state = get_state(state_code)
    v = Verdict(status=CHECK, state=state.code, state_name=state.name, on=on.isoformat(), code=code)
    v.check.append(Reason("not-found", "data", "Not in the dataset", "?",
                          "This barcode isn't in the dataset yet, so there is nothing to base a verdict on.",
                          "transcribed", "", ""))
    return v
