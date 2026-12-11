"""Shared price table (config/prices.json), read the same way as src/core/prices.ts."""

from __future__ import annotations

import json
from pathlib import Path

from pydantic import BaseModel

ROOT = Path(__file__).resolve().parent.parent
PRICES_PATH = ROOT / "config" / "prices.json"


class ModelPrice(BaseModel):
    input: float
    cachedInput: float
    cacheWrite: float
    output: float
    minCacheTokens: int
    cacheTtlSeconds: int


class Usage(BaseModel):
    uncachedInput: int
    cacheRead: int
    cacheWrite: int = 0
    output: int


def load_prices(path: Path = PRICES_PATH) -> dict[str, ModelPrice]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    return {k: ModelPrice.model_validate(v) for k, v in raw["models"].items()}


def reference_cost_usd(p: ModelPrice, u: Usage) -> float:
    """Reference cost of one call at published prices. Actual spend is $0 (free tiers)."""
    return (
        u.uncachedInput * p.input
        + u.cacheRead * p.cachedInput
        + u.cacheWrite * p.cacheWrite
        + u.output * p.output
    ) / 1_000_000
