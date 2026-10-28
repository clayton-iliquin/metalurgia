"""Tests for tools/oracle/extract_molycop.py, using small workbooks built in a tmp dir."""

from __future__ import annotations

import datetime as dt
import importlib.util
import json
import sys
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

openpyxl = pytest.importorskip("openpyxl")

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOL_PATH = REPO_ROOT / "tools" / "oracle" / "extract_molycop.py"
SPECS_DIR = REPO_ROOT / "tools" / "oracle" / "specs"


def _load_tool() -> ModuleType:
    spec = importlib.util.spec_from_file_location("extract_molycop", TOOL_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


tool = _load_tool()

SHEET = "Intensive Properties"


@pytest.fixture
def workbook(tmp_path: Path) -> Path:
    """A miniature 'Utilities_Slurries.xlsx' with numbers, text and a formula."""
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = SHEET
    ws["C9"] = "Given"  # label: must never be extracted
    ws["K6"] = 2.8
    ws["E12"] = 1.5
    ws["E14"] = 52.94
    ws["F20"] = "=E14*2"  # formula written by openpyxl: no cached value
    ws["G20"] = "#DIV/0!"
    ws["H20"] = True
    for row, value in zip(range(26, 29), (100.0, 80.5, 41.0)):  # a column range
        ws[f"G{row}"] = value
    for column, value in zip("ABC", (1.0, 2.0, 3.0)):  # a row range
        ws[f"{column}30"] = value
    ws["G29"] = "pan"  # text right below the column range
    path = tmp_path / "Utilities_Slurries.xlsx"
    wb.save(path)
    return path


def _spec(**overrides: Any) -> dict[str, Any]:
    spec: dict[str, Any] = {
        "id": "MC3-Test-001",
        "source_file": "Utilities/Utilities_Slurries.xlsx",
        "model_id": "conversions.slurry",
        "description": "test case",
        "inputs": {
            "solids_density_tm3": {"sheet": SHEET, "cell": "K6"},
            "pulp_density_tm3": {"sheet": SHEET, "cell": "E12"},
        },
        "expected": {"solids_pct": {"sheet": SHEET, "cell": "E14"}},
        "tolerances": {"rel": 1e-6},
        "notes": "",
    }
    spec.update(overrides)
    return spec


def _write_spec(tmp_path: Path, spec: dict[str, Any]) -> Path:
    path = tmp_path / "spec.json"
    path.write_text(json.dumps(spec), encoding="utf-8")
    return path


class TestExtractCase:
    def test_case_has_roadmap_format_and_cached_numbers(self, workbook: Path) -> None:
        case = tool.extract_case(workbook, _spec(), extracted_on=dt.date(2026, 10, 27))
        assert case["id"] == "MC3-Test-001"
        assert case["tool"] == "Moly-Cop Tools"
        assert case["tool_version"] == "3.0"
        assert case["extracted_on"] == "2026-10-27"
        assert case["extraction"].startswith("openpyxl data_only")
        assert case["inputs"] == {"solids_density_tm3": 2.8, "pulp_density_tm3": 1.5}
        assert case["expected"] == {"solids_pct": 52.94}
        assert case["source_cells"]["expected"]["solids_pct"] == f"{SHEET}!E14"

    def test_only_numbers_are_written(self, workbook: Path) -> None:
        case = tool.extract_case(workbook, _spec())
        for group in ("inputs", "expected"):
            assert all(type(v) is float for v in case[group].values())

    def test_edited_copy_and_note(self, workbook: Path) -> None:
        case = tool.extract_case(workbook, _spec(notes="Base."), edited_copy=True, note="K6=2.8.")
        assert case["extraction"] == tool.EXTRACTION_EDITED
        assert case["notes"] == "Base. K6=2.8."

    def test_overrides(self, workbook: Path) -> None:
        case = tool.extract_case(workbook, _spec(), case_id="MC3-Test-002", description="d")
        assert (case["id"], case["description"]) == ("MC3-Test-002", "d")

    @pytest.mark.parametrize(
        ("cell", "message"),
        [
            ("F20", "no cached value"),  # formula: its text must never be copied
            ("C9", "does not hold a number"),  # label
            ("G20", "does not hold a number"),  # Excel error value
            ("H20", "does not hold a number"),  # boolean
            ("Z99", "is empty"),
        ],
    )
    def test_rejects_non_numeric_cells(self, workbook: Path, cell: str, message: str) -> None:
        spec = _spec(expected={"x": {"sheet": SHEET, "cell": cell}})
        with pytest.raises(tool.ExtractionError, match=message):
            tool.extract_case(workbook, spec)

    def test_rejects_unknown_sheet(self, workbook: Path) -> None:
        spec = _spec(expected={"x": {"sheet": "Nope", "cell": "A1"}})
        with pytest.raises(tool.ExtractionError, match="sheet 'Nope' not found"):
            tool.extract_case(workbook, spec)

    def test_rejects_workbook_not_matching_spec(self, workbook: Path) -> None:
        spec = _spec(source_file="Hydrocyclones/CycloSim_Single.xlsx")
        with pytest.raises(tool.ExtractionError, match="does not match"):
            tool.extract_case(workbook, spec)


class TestRanges:
    def test_column_range_is_a_list_in_sheet_order(self, workbook: Path) -> None:
        spec = _spec(expected={"passing_pct": {"sheet": SHEET, "range": "G26:G28"}})
        case = tool.extract_case(workbook, spec)
        assert case["expected"]["passing_pct"] == [100.0, 80.5, 41.0]
        assert case["source_cells"]["expected"]["passing_pct"] == f"{SHEET}!G26:G28"

    def test_row_range(self, workbook: Path) -> None:
        spec = _spec(expected={"x": {"sheet": SHEET, "range": "A30:C30"}})
        assert tool.extract_case(workbook, spec)["expected"]["x"] == [1.0, 2.0, 3.0]

    def test_range_with_text_fails(self, workbook: Path) -> None:
        spec = _spec(expected={"x": {"sheet": SHEET, "range": "G26:G29"}})
        with pytest.raises(tool.ExtractionError, match="G29 does not hold a number"):
            tool.extract_case(workbook, spec)

    @pytest.mark.parametrize("cell_range", ["G26", "G26:H27", "G28:G26", "C30:A30", "g1:g2", 5])
    def test_malformed_ranges(self, tmp_path: Path, cell_range: Any) -> None:
        spec = _spec(expected={"x": {"sheet": SHEET, "range": cell_range}})
        with pytest.raises(tool.ExtractionError, match="range"):
            tool.load_spec(_write_spec(tmp_path, spec))

    def test_column_letters_round_trip(self) -> None:
        assert tool.range_cells("Y26:AB26") == ["Y26", "Z26", "AA26", "AB26"]


class TestLoadSpec:
    def test_missing_keys(self, tmp_path: Path) -> None:
        spec = _spec()
        del spec["model_id"]
        with pytest.raises(tool.ExtractionError, match="model_id"):
            tool.load_spec(_write_spec(tmp_path, spec))

    def test_malformed_cell_reference(self, tmp_path: Path) -> None:
        spec = _spec(inputs={"x": "K6"})
        with pytest.raises(tool.ExtractionError, match="inputs.x"):
            tool.load_spec(_write_spec(tmp_path, spec))

    @pytest.mark.parametrize(
        "tolerances",
        [1e-6, {}, [1e-6], {"rel": 0}, {"rel": -1e-6}, {"rel": "1e-6"}, {"rel": True}],
    )
    def test_invalid_tolerances(self, tmp_path: Path, tolerances: Any) -> None:
        with pytest.raises(tool.ExtractionError, match="tolerance"):
            tool.load_spec(_write_spec(tmp_path, _spec(tolerances=tolerances)))

    def test_unknown_tolerance_key(self, tmp_path: Path) -> None:
        spec = _spec(tolerances={"abs": 1e-6})
        with pytest.raises(tool.ExtractionError, match="unknown tolerance keys"):
            tool.load_spec(_write_spec(tmp_path, spec))

    def test_tolerance_vocabulary_matches_roadmap(self) -> None:
        # ROADMAP 6.3; tests/conftest.py checks the stored cases against the same set.
        assert tool.TOLERANCE_KEYS == {
            "rel",
            "flows_rel",
            "psd_abs_pct",
            "p80_rel",
            "power_rel",
        }

    def test_repository_specs_are_valid(self) -> None:
        specs = sorted(SPECS_DIR.glob("*.json"))
        assert specs, "no specs in tools/oracle/specs"
        for path in specs:
            tool.load_spec(path)


class TestCli:
    def test_writes_case_json(self, workbook: Path, tmp_path: Path) -> None:
        out = tmp_path / "out" / "case.json"
        spec_path = _write_spec(tmp_path, _spec())
        code = tool.main(
            [str(workbook), str(spec_path), "-o", str(out), "--extracted-on", "2026-10-27"]
        )
        assert code == 0
        case = json.loads(out.read_text(encoding="utf-8"))
        assert case["expected"]["solids_pct"] == 52.94
        assert case["extracted_on"] == "2026-10-27"

    def test_error_exit_code(
        self, workbook: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        spec_path = _write_spec(tmp_path, _spec(expected={"x": {"sheet": SHEET, "cell": "C9"}}))
        assert tool.main([str(workbook), str(spec_path), "-o", str(tmp_path / "o.json")]) == 1
        assert "does not hold a number" in capsys.readouterr().err
        assert not (tmp_path / "o.json").exists()

    def test_invalid_tolerances_exit_code(
        self, workbook: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        spec_path = _write_spec(tmp_path, _spec(tolerances=1e-6))
        assert tool.main([str(workbook), str(spec_path), "-o", str(tmp_path / "o.json")]) == 1
        assert capsys.readouterr().err.startswith("error: ")
