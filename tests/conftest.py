"""Shared pytest configuration: layer markers, oracle cases and hypothesis profiles.

See docs/dev/conventions.md for how the test layers are organised and run.
"""

from __future__ import annotations

import json
import os
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from hypothesis import HealthCheck, settings

TESTS_DIR = Path(__file__).parent
DATA_DIR = TESTS_DIR / "data"
ORACLE_DIR = DATA_DIR / "oracle"
REGRESSION_DIR = DATA_DIR / "regression"

# v0.1 test modules, kept green until the code they cover is ported (ROADMAP section 9).
# Every test collected from them gets the `legacy` marker. Remove a module from this set
# when it is ported or retired; new tests never go into these files.
LEGACY_TEST_MODULES = frozenset(
    {
        "test_comminution.py",
        "test_concentration.py",
        "test_conversions.py",
        "test_flotation.py",
        "test_granulometry.py",
        "test_grinding.py",
        "test_hydrocyclone.py",
        "test_recovery.py",
    }
)

# Keys every oracle case must have (ROADMAP section 6.3).
ORACLE_CASE_KEYS = frozenset(
    {
        "id",
        "tool",
        "tool_version",
        "source_file",
        "extracted_on",
        "extraction",
        "model_id",
        "description",
        "inputs",
        "expected",
        "tolerances",
        "notes",
    }
)
# Tolerance keys allowed in an oracle case (ROADMAP 6.3): `rel` for a single relative
# tolerance on every output, or the per-quantity keys.
ORACLE_TOLERANCE_KEYS = frozenset({"rel", "flows_rel", "psd_abs_pct", "p80_rel", "power_rel"})

# --------------------------------------------------------------------------- hypothesis
# `dev` keeps the local loop fast; `ci` explores more and never fails on timing.
# Select with HYPOTHESIS_PROFILE=ci (the CI workflow does).
settings.register_profile("dev", max_examples=50)
settings.register_profile(
    "ci",
    max_examples=500,
    deadline=None,
    print_blob=True,
    suppress_health_check=[HealthCheck.too_slow],
)
settings.load_profile(os.environ.get("HYPOTHESIS_PROFILE", "dev"))


# ------------------------------------------------------------------------------ markers
def _is_legacy(path: Path) -> bool:
    return path.parent == TESTS_DIR and path.name in LEGACY_TEST_MODULES


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    """Apply `legacy` to v0.1 test modules and `docs` to doctests."""
    for item in items:
        if type(item).__name__ == "DoctestItem":  # collected by --doctest-modules
            item.add_marker(pytest.mark.docs)
        elif _is_legacy(Path(str(item.path))):
            item.add_marker(pytest.mark.legacy)


# ------------------------------------------------------------------------- oracle cases
def load_oracle_cases(tool: str, model_id: str | None = None) -> list[dict[str, Any]]:
    """Load the oracle cases stored as JSON under ``tests/data/oracle/<tool>/``.

    Files whose name starts with ``_`` (templates) are skipped.

    Args:
        tool: Sub-directory of ``tests/data/oracle`` (e.g. ``"molycop"``).
        model_id: If given, keep only the cases whose ``model_id`` matches.

    Returns:
        The cases, sorted by file name.

    Raises:
        ValueError: If a case file lacks one of the keys required by ROADMAP 6.3 or uses
            a tolerance key that is not allowed.
    """
    cases = []
    for path in sorted((ORACLE_DIR / tool).glob("*.json")):
        if path.name.startswith("_"):
            continue
        case = json.loads(path.read_text(encoding="utf-8"))
        missing = ORACLE_CASE_KEYS - case.keys()
        if missing:
            raise ValueError(f"oracle case {path} is missing keys: {sorted(missing)}")
        unknown = set(case["tolerances"]) - ORACLE_TOLERANCE_KEYS
        if unknown:
            raise ValueError(f"oracle case {path} has unknown tolerance keys: {sorted(unknown)}")
        if model_id is None or case["model_id"] == model_id:
            cases.append(case)
    return cases


def pytest_generate_tests(metafunc: pytest.Metafunc) -> None:
    """Parametrize tests that request ``oracle_case`` with the matching JSON cases.

    The selection comes from the ``oracle`` marker keywords::

        @pytest.mark.oracle(tool="molycop", model_id="conversions.slurry")
        def test_matches(oracle_case): ...

    The marker may sit on the test or on its class. A selection that matches no case
    fails loudly instead of silently running zero tests.
    """
    if "oracle_case" not in metafunc.fixturenames:
        return
    marker = metafunc.definition.get_closest_marker("oracle")
    if marker is None or "tool" not in marker.kwargs:
        raise pytest.UsageError(
            f"{metafunc.definition.nodeid} requests oracle_case but has no "
            '@pytest.mark.oracle(tool="...") selection'
        )
    tool = marker.kwargs["tool"]
    model_id = marker.kwargs.get("model_id")
    cases = load_oracle_cases(tool, model_id)
    if not cases:
        raise pytest.UsageError(
            f"no oracle cases for tool={tool!r}, model_id={model_id!r} in {ORACLE_DIR / tool}"
        )
    metafunc.parametrize("oracle_case", cases, ids=[case["id"] for case in cases])


# ------------------------------------------------------------------------ regression data
@pytest.fixture
def regression_snapshot() -> Callable[[str], Any]:
    """Return a loader for approved snapshots stored in ``tests/data/regression/``."""

    def load(name: str) -> Any:
        return json.loads((REGRESSION_DIR / name).read_text(encoding="utf-8"))

    return load
