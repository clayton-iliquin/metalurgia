"""Direct grinding circuit balance (v0.1 ``direct_circuit_balance``).

Regression layer only: the full balance is compared against a snapshot approved from
v0.1.0, so the replacement by ``Flowsheet`` + reconciliation (H3/H4) can be checked
against the same numbers.

To regenerate the snapshot after an *intended* change, run this module as a script
(``python tests/grinding/test_direct.py``), review the diff and record why in the
commit message.
"""

from __future__ import annotations

import dataclasses
import json
from pathlib import Path
from typing import Any, Callable

import pytest

from metalurgia.grinding import direct_circuit_balance

SNAPSHOT = "grinding_direct_circuit_balance_base.json"

CASE: dict[str, float] = {
    "fresh_feed": 100.0,
    "moisture": 5.0,
    "specific_gravity": 2.7,
    "sol_overflow": 40.0,
    "sol_underflow": 76.0,
    "sol_feed": 55.0,
    "sol_discharge": 75.0,
}


def balance_payload(case: dict[str, float]) -> dict[str, Any]:
    """Run the balance and return it as plain JSON-compatible data."""
    result = direct_circuit_balance(**case)
    return {
        "circulating_load": result.circulating_load,
        "streams": {name: dataclasses.asdict(s) for name, s in result.streams.items()},
    }


@pytest.mark.regression
class TestRegression:
    def test_matches_approved_snapshot(
        self, regression_snapshot: Callable[[str], Any]
    ) -> None:
        snapshot = regression_snapshot(SNAPSHOT)
        assert snapshot["inputs"] == CASE
        expected, rel = snapshot["expected"], snapshot["tolerances"]["rel"]

        actual = balance_payload(snapshot["inputs"])

        assert actual["circulating_load"] == pytest.approx(expected["circulating_load"], rel=rel)
        assert list(actual["streams"]) == list(expected["streams"])
        for name, stream in expected["streams"].items():
            assert actual["streams"][name] == pytest.approx(stream, rel=rel, abs=1e-12), name


if __name__ == "__main__":
    path = Path(__file__).parents[1] / "data" / "regression" / SNAPSHOT
    snapshot = {
        "id": "REG-grinding-direct-001",
        "function": "metalurgia.grinding.direct_circuit_balance",
        "description": "Direct ball mill - cyclone circuit, base case of the v0.1 tests",
        "approved_on": "2026-10-27",
        "approved_version": "0.1.0",
        "inputs": CASE,
        "expected": balance_payload(CASE),
        "tolerances": {"rel": 1e-9},
    }
    path.write_text(json.dumps(snapshot, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {path}")
