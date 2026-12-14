"""One set of rules for every Indian delivery address: account, checkout and quotes."""

from __future__ import annotations

from django.core.exceptions import ValidationError
from django.core.validators import RegexValidator

from tax.states import GST_STATES

PIN_CODE_REGEX = r"^[1-9][0-9]{5}$"
PIN_CODE_ERROR = "PIN code must be a 6-digit number that does not start with 0."
validate_pin_code = RegexValidator(PIN_CODE_REGEX, PIN_CODE_ERROR)


def _key(value: str) -> str:
    return " ".join(value.lower().replace("&", " and ").split())


_STATES = {_key(name): name for name in GST_STATES.values()} | {
    "orissa": "Odisha",
    "pondicherry": "Puducherry",
    "new delhi": "Delhi",
    "uttaranchal": "Uttarakhand",
}


def clean_state(value: str) -> str:
    """The official state name for a name or GST code. GST depends on it, so a typo is an error."""
    text = (value or "").strip()
    name = GST_STATES.get(text) or _STATES.get(_key(text))
    if name is None:
        raise ValidationError("Choose a state or union territory from the list.")
    return name


def clean_delivery_address(data: dict[str, str]) -> dict[str, str]:
    """Trim every value and check the PIN code and state."""
    cleaned = {key: str(value).strip() for key, value in data.items()}
    validate_pin_code(cleaned["pin_code"])
    return {**cleaned, "state": clean_state(cleaned["state"])}
