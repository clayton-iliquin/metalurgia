"""The oracle-case loader of tests/conftest.py rejects malformed cases."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from tests.conftest import ORACLE_TOLERANCE_KEYS, load_oracle_cases

VALID_CASE: dict[str, Any] = {
    "id": "MC3-Test-001",
    "tool": "Moly-Cop Tools",
    "tool_version": "3.0",
    "source_file": "Utilities/Utilities_Slurries.xlsx",
    "extracted_on": "2026-10-27",
    "extraction": "openpyxl data_only (valores cacheados de la planilla)",
    "model_id": "conversions.slurry",
    "description": "",
    "inputs": {"solids_density_tm3": 2.8},
    "expected": {"solids_pct": 50.0},
    "tolerances": {"rel": 1e-6},
    "notes": "",
}


def _write(root: Path, **overrides: Any) -> None:
    case = {**VALID_CASE, **overrides}
    (root / "molycop").mkdir(parents=True, exist_ok=True)
    (root / "molycop" / "case.json").write_text(json.dumps(case), encoding="utf-8")


class TestLoadOracleCases:
    def test_valid_case(self, tmp_path: Path) -> None:
        _write(tmp_path)
        assert [c["id"] for c in load_oracle_cases("molycop", root=tmp_path)] == ["MC3-Test-001"]

    def test_templates_are_skipped(self, tmp_path: Path) -> None:
        _write(tmp_path)
        (tmp_path / "molycop" / "case.json").rename(tmp_path / "molycop" / "_template.json")
        assert load_oracle_cases("molycop", root=tmp_path) == []

    def test_missing_key(self, tmp_path: Path) -> None:
        case = dict(VALID_CASE)
        del case["notes"]
        (tmp_path / "molycop").mkdir()
        (tmp_path / "molycop" / "case.json").write_text(json.dumps(case), encoding="utf-8")
        with pytest.raises(ValueError, match="missing keys"):
            load_oracle_cases("molycop", root=tmp_path)

    @pytest.mark.parametrize(
        "tolerances",
        [1e-6, {}, [1e-6], {"rel": 0}, {"rel": -1e-6}, {"rel": "1e-6"}, {"abs": 1e-6}],
    )
    def test_invalid_tolerances(self, tmp_path: Path, tolerances: Any) -> None:
        _write(tmp_path, tolerances=tolerances)
        with pytest.raises(ValueError, match="tolerance"):
            load_oracle_cases("molycop", root=tmp_path)

    def test_vocabulary_comes_from_the_extraction_tool(self) -> None:
        assert ORACLE_TOLERANCE_KEYS == {"rel", "flows_rel", "psd_abs_pct", "p80_rel", "power_rel"}
