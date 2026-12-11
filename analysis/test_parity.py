"""Parity: Python computes the same reference costs as src/core/core.test.ts, from the same fixture."""

import json

import pytest

from analysis.prices import ROOT, Usage, load_prices, reference_cost_usd


def test_parity_fixture_matches():
    prices = load_prices()
    fx = json.loads((ROOT / "tests" / "fixtures" / "parity.json").read_text(encoding="utf-8"))
    for c in fx["cases"]:
        got = reference_cost_usd(prices[c["model"]], Usage.model_validate(c["usage"]))
        assert got == pytest.approx(c["expectedUsd"], abs=1e-9)


def test_price_gap_at_least_3x_on_input_and_output():
    prices = load_prices()
    a = prices["google/gemini-4-hydrogen"]
    b = prices["openrouter/nvidia/nemotron-3-ultra-550b-a55b:free"]
    assert a.input / b.input >= 3
    assert a.output / b.output >= 3
