"""Barcode values: EAN-13 check digits, in-store number ranges and Code 128 rules.

In-store EAN-13 numbers start with ``200``, a range GS1 keeps for a company's own use, so they
cannot clash with a manufacturer's code. A product that already carries a manufacturer's barcode
should be given that value instead of a new one (``source="manufacturer"``).
"""

from __future__ import annotations

import re

INSTORE_PREFIX = "200"
_INSTORE_DIGITS = 9  # 3 prefix + 9 serial + 1 check digit = 13
MAX_INSTORE_NUMBER = 10**_INSTORE_DIGITS - 1
_CODE128_OK = re.compile(r"^[\x20-\x7e]{1,40}$")


def ean13_check_digit(first12: str) -> int:
    if len(first12) != 12 or not first12.isdigit():
        raise ValueError("An EAN-13 body must be 12 digits.")
    total = sum(int(d) * (3 if i % 2 else 1) for i, d in enumerate(first12))
    return (10 - total % 10) % 10


def is_valid_ean13(value: str) -> bool:
    return len(value) == 13 and value.isdigit() and ean13_check_digit(value[:12]) == int(value[12])


def is_valid_code128(value: str) -> bool:
    return bool(_CODE128_OK.match(value))


def instore_ean13(number: int) -> str:
    if not 1 <= number <= MAX_INSTORE_NUMBER:
        raise ValueError("In-store barcode range is used up.")
    body = f"{INSTORE_PREFIX}{number:0{_INSTORE_DIGITS}d}"
    return f"{body}{ean13_check_digit(body)}"
