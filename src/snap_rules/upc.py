"""Barcode normalisation: UPC-A, UPC-E, EAN-13, EAN-8 and GTIN-14 to one lookup key.

The canonical key is a 13-digit GTIN for UPC/EAN-13 codes (UPC-E is expanded first) and the
8 digits themselves for EAN-8. ``assets/engine.js`` implements the same rules for the web page.
"""

from __future__ import annotations

import re


def check_digit(body: str) -> int:
    """GS1 check digit for the digits *before* the check digit."""
    total = 0
    for i, ch in enumerate(reversed(body)):
        total += int(ch) * (3 if i % 2 == 0 else 1)
    return (10 - total % 10) % 10


def has_valid_check(code: str) -> bool:
    return code.isdigit() and len(code) >= 8 and check_digit(code[:-1]) == int(code[-1])


def expand_upce(code: str) -> str | None:
    """Expand an 8-digit UPC-E (number system 0/1) to a 12-digit UPC-A, or None if invalid."""
    if len(code) != 8 or not code.isdigit() or code[0] not in "01":
        return None
    ns, d, chk = code[0], code[1:7], code[7]
    d1, d2, d3, d4, d5, d6 = d
    if d6 in "012":
        body = f"{ns}{d1}{d2}{d6}0000{d3}{d4}{d5}"
    elif d6 == "3":
        body = f"{ns}{d1}{d2}{d3}00000{d4}{d5}"
    elif d6 == "4":
        body = f"{ns}{d1}{d2}{d3}{d4}00000{d5}"
    else:
        body = f"{ns}{d1}{d2}{d3}{d4}{d5}0000{d6}"
    if check_digit(body) != int(chk):
        return None
    return body + chk


def canonical(code: str) -> str | None:
    """Return the lookup key for a scanned or typed barcode, or None if it can't be one."""
    d = re.sub(r"\D", "", str(code or ""))
    if len(d) == 8:
        upca = expand_upce(d)
        if upca is not None:
            return "0" + upca
        return d
    if len(d) == 11:  # UPC-A typed without its check digit
        return "0" + d + str(check_digit(d))
    if len(d) == 12:
        return "0" + d
    if len(d) == 13:
        return d
    if len(d) == 14 and d[0] == "0":
        return d[1:]
    return None


def candidates(code: str) -> list[str]:
    """All keys worth trying for a code (an 8-digit code can be both UPC-E and EAN-8)."""
    d = re.sub(r"\D", "", str(code or ""))
    keys: list[str] = []
    key = canonical(d)
    if key:
        keys.append(key)
    if len(d) == 8 and d not in keys and has_valid_check(d):
        keys.append(d)
    return keys


def describe(code: str) -> dict:
    d = re.sub(r"\D", "", str(code or ""))
    key = canonical(d)
    fmt = {8: "UPC-E" if expand_upce(d) else "EAN-8", 11: "UPC-A (no check digit)", 12: "UPC-A", 13: "EAN-13", 14: "GTIN-14"}.get(len(d), "unknown")
    check_ok = bool(key) and (len(d) == 11 or has_valid_check(d) or (len(d) == 8 and expand_upce(d) is not None))
    return {"input": d, "key": key, "format": fmt, "check_ok": check_ok}
