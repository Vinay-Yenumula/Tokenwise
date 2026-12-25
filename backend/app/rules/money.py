"""Exact decimal money helpers. Binary floats are never used (BR-12)."""

from __future__ import annotations

from decimal import ROUND_DOWN, ROUND_HALF_UP, Decimal, InvalidOperation

TWOPLACES = Decimal("0.01")
ONEPLACE = Decimal("0.1")
ZERO = Decimal("0")
MILLION = Decimal("1000000")


def D(value: str | int | Decimal) -> Decimal:
    """Parse a decimal from a string or int. Floats are rejected."""
    if isinstance(value, Decimal):
        return value
    if isinstance(value, float):
        raise TypeError("binary floats are not allowed for money")
    if isinstance(value, int):
        return Decimal(value)
    text = str(value).strip()
    if text == "":
        raise InvalidOperation("empty decimal")
    return Decimal(text)


def round_money(value: Decimal) -> Decimal:
    """Half-up to 2 decimal places (BR-12)."""
    return value.quantize(TWOPLACES, rounding=ROUND_HALF_UP)


def round_pct(value: Decimal) -> Decimal:
    """Half-up to 1 decimal place (BR-12, BR-18)."""
    return value.quantize(ONEPLACE, rounding=ROUND_HALF_UP)


def money_str(value: Decimal) -> str:
    return f"{round_money(value):.2f}"


def pct_str(value: Decimal) -> str:
    return f"{round_pct(value):.1f}"


def floor_cents(value: Decimal) -> int:
    """Whole cents, rounded toward zero / down for non-negative shares (BR-16)."""
    return int((value * Decimal(100)).to_integral_value(rounding=ROUND_DOWN))
