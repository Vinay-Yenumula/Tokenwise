"""Model resolution and request pricing: BR-09 through BR-12."""

from __future__ import annotations

from collections import defaultdict
from datetime import date
from decimal import Decimal

from app.rules.money import MILLION
from app.rules.types import PriceRow


def price_index(prices: list[PriceRow]) -> dict[str, list[PriceRow]]:
    by_model: dict[str, list[PriceRow]] = defaultdict(list)
    for price in prices:
        by_model[price.model].append(price)
    for model in by_model:
        by_model[model].sort(key=lambda p: (p.effective_from, p.source_order))
    return by_model


def resolve_model(model: str, priced_models: set[str], aliases: dict[str, str]) -> str | None:
    """BR-09: price-sheet name first, then alias."""
    if model in priced_models:
        return model
    if model in aliases:
        return aliases[model]
    return None


def price_in_effect(model: str, utc_date: date, by_model: dict[str, list[PriceRow]]) -> PriceRow | None:
    """BR-10: latest effective_from on or before the UTC date."""
    chosen: PriceRow | None = None
    for row in by_model.get(model, []):
        if row.effective_from <= utc_date:
            chosen = row
        else:
            break
    return chosen


def request_cost(
    input_tokens: int,
    cached_input_tokens: int,
    output_tokens: int,
    price: PriceRow,
) -> Decimal:
    """BR-11: unrounded request cost. BR-12: Decimal arithmetic, no per-request rounding."""
    uncached = Decimal(input_tokens - cached_input_tokens)
    cached = Decimal(cached_input_tokens)
    output = Decimal(output_tokens)
    return (
        uncached * price.input_usd_per_mtok
        + cached * price.cached_input_usd_per_mtok
        + output * price.output_usd_per_mtok
    ) / MILLION
