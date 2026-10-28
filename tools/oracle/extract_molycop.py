"""Extract an oracle case from a Moly-Cop Tools workbook into a JSON test case.

The workbook is read with ``openpyxl`` in ``data_only`` mode, i.e. the values Excel
cached the last time the workbook was saved. Only the numbers at the cells named in the
spec file are copied; formulas, labels and any other text are never read into the case
(ROADMAP section 4.2). A named cell that is empty, holds text or an Excel error, or has
no cached value makes the extraction fail. A spec entry names either one cell
(``{"sheet": ..., "cell": "K6"}``, extracted as a number) or a one-row or one-column range
(``{"sheet": ..., "range": "G26:G50"}``, extracted as a list of numbers in sheet order).

Usage::

    python tools/oracle/extract_molycop.py WORKBOOK SPEC [-o OUT] [--id ID]
        [--description TEXT] [--extracted-on YYYY-MM-DD]
        [--edited-copy] [--note TEXT]

``WORKBOOK`` is the path to the Moly-Cop workbook (it stays outside the repository);
``SPEC`` is a JSON file in ``tools/oracle/specs/``. The case is written to ``OUT``, or
by default to ``tests/data/oracle/molycop/<id>.json``. See docs/dev/oraculos.md.

Spec format::

    {
      "id": "MC3-Slurries-001",
      "source_file": "Utilities/Utilities_Slurries.xlsx",
      "model_id": "core.pulp",
      "description": "...",
      "inputs":   {"<name>": {"sheet": "<sheet title>", "cell": "K6"}, ...},
      "expected": {"<name>": {"sheet": "<sheet title>", "cell": "E14"},
                   "<name>": {"sheet": "<sheet title>", "range": "G26:G50"}, ...},
      "tolerances": {"rel": 1e-6},
      "notes": ""
    }
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import re
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path, PurePosixPath
from typing import Any

TOOL = "Moly-Cop Tools"
TOOL_VERSION = "3.0"
EXTRACTION = "openpyxl data_only (valores cacheados de la planilla)"
# Cases generated from an edited copy (docs/dev/oraculos.md, section 3).
EXTRACTION_EDITED = "Excel recalculation (COM) of an edited copy, then openpyxl data_only"
REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OUT_DIR = REPO_ROOT / "tests" / "data" / "oracle" / "molycop"

_REQUIRED_SPEC_KEYS = ("id", "source_file", "model_id", "inputs", "expected", "tolerances")
# Tolerance keys allowed in an oracle case (ROADMAP 6.3): `rel` for a single relative
# tolerance on every output, or the per-quantity keys.
TOLERANCE_KEYS = frozenset({"rel", "flows_rel", "psd_abs_pct", "p80_rel", "power_rel"})
_CELL = re.compile(r"^([A-Z]{1,3})([1-9][0-9]*)$")


class ExtractionError(Exception):
    """The spec is invalid or a named cell does not hold a usable number."""


def validate_tolerances(tolerances: Any, where: str) -> None:
    """Check that ``tolerances`` is a non-empty mapping of allowed keys to positive numbers.

    Shared by this tool (specs) and ``tests/conftest.py`` (stored cases), so both use the
    same vocabulary (:data:`TOLERANCE_KEYS`, ROADMAP 6.3).

    Args:
        tolerances: The ``tolerances`` value read from a spec or a case.
        where: Description of its origin, used in error messages.

    Raises:
        ExtractionError: If it is not a non-empty mapping, has a key outside
            :data:`TOLERANCE_KEYS`, or a value that is not a finite number > 0.
    """
    if not isinstance(tolerances, Mapping) or not tolerances:
        raise ExtractionError(
            f"{where}: tolerances must be a non-empty mapping of tolerance keys to "
            f"positive numbers, got {tolerances!r}"
        )
    unknown = set(tolerances) - TOLERANCE_KEYS
    if unknown:
        raise ExtractionError(
            f"{where}: unknown tolerance keys {sorted(unknown)}; allowed: {sorted(TOLERANCE_KEYS)}"
        )
    for key, value in tolerances.items():
        is_number = isinstance(value, (int, float)) and not isinstance(value, bool)
        if not is_number or not math.isfinite(value) or value <= 0:
            raise ExtractionError(
                f"{where}: tolerance {key!r} must be a finite number > 0, got {value!r}"
            )


def load_spec(path: Path) -> dict[str, Any]:
    """Read and validate a spec file.

    Args:
        path: Path to the JSON spec.

    Returns:
        The spec as a dictionary.

    Raises:
        ExtractionError: If a required key is missing, the tolerances are invalid (see
            :func:`validate_tolerances`) or a cell reference is malformed.
    """
    spec = json.loads(path.read_text(encoding="utf-8"))
    missing = [key for key in _REQUIRED_SPEC_KEYS if key not in spec]
    if missing:
        raise ExtractionError(f"spec {path} is missing keys: {missing}")
    validate_tolerances(spec["tolerances"], f"spec {path}")
    for group in ("inputs", "expected"):
        refs = spec[group]
        if not isinstance(refs, Mapping) or not refs:
            raise ExtractionError(f"spec {group!r} must be a non-empty mapping of names to cells")
        for name, ref in refs.items():
            if not isinstance(ref, Mapping) or set(ref) not in (
                {"sheet", "cell"},
                {"sheet", "range"},
            ):
                raise ExtractionError(
                    f"spec {group}.{name} must be {{'sheet': ..., 'cell': ...}} or "
                    f"{{'sheet': ..., 'range': ...}}, got {ref!r}"
                )
            if "range" in ref:
                range_cells(ref["range"])  # validates the range text
    return spec


def _split_cell(cell: str) -> tuple[str, int]:
    match = _CELL.match(cell)
    if match is None:
        raise ExtractionError(f"malformed cell reference {cell!r} in range")
    return match.group(1), int(match.group(2))


def _column_index(letters: str) -> int:
    index = 0
    for letter in letters:
        index = index * 26 + ord(letter) - ord("A") + 1
    return index


def _column_letters(index: int) -> str:
    letters = ""
    while index:
        index, rest = divmod(index - 1, 26)
        letters = chr(ord("A") + rest) + letters
    return letters


def range_cells(cell_range: Any) -> list[str]:
    """Expand a one-row or one-column range such as ``"G26:G50"`` into its cells.

    Raises:
        ExtractionError: If the text is not ``<cell>:<cell>``, spans more than one row and
            one column, or runs backwards.
    """
    if not isinstance(cell_range, str) or cell_range.count(":") != 1:
        raise ExtractionError(f"malformed range {cell_range!r}; expected e.g. 'G26:G50'")
    (col_a, row_a), (col_b, row_b) = (_split_cell(c) for c in cell_range.split(":"))
    first, last = _column_index(col_a), _column_index(col_b)
    if first != last and row_a != row_b:
        raise ExtractionError(f"range {cell_range!r} must be a single row or a single column")
    if last < first or row_b < row_a:
        raise ExtractionError(f"range {cell_range!r} must run top-down or left-right")
    if first == last:
        return [f"{col_a}{row}" for row in range(row_a, row_b + 1)]
    return [f"{_column_letters(col)}{row_a}" for col in range(first, last + 1)]


def read_value(workbook: Any, ref: Mapping[str, str]) -> float | list[float]:
    """Read one spec entry: a number for ``cell``, a list of numbers for ``range``."""
    if "range" in ref:
        return [read_number(workbook, ref["sheet"], cell) for cell in range_cells(ref["range"])]
    return read_number(workbook, ref["sheet"], ref["cell"])


def read_number(workbook: Any, sheet: str, cell: str) -> float:
    """Return the cached numeric value of one cell.

    Args:
        workbook: An ``openpyxl`` workbook opened with ``data_only=True``.
        sheet: Sheet title.
        cell: Cell coordinate, e.g. ``"K6"``.

    Returns:
        The value as a float.

    Raises:
        ExtractionError: If the sheet does not exist, or the cell is empty, holds text
            (including Excel errors such as ``#DIV/0!``) or a non-finite number.
    """
    if sheet not in workbook.sheetnames:
        raise ExtractionError(f"sheet {sheet!r} not found; available: {workbook.sheetnames}")
    value = workbook[sheet][cell].value
    where = f"{sheet}!{cell}"
    if value is None:
        raise ExtractionError(
            f"{where} is empty or has no cached value; open the workbook in Excel, "
            "recalculate and save it before extracting"
        )
    # bool is a subclass of int, but a TRUE/FALSE cell is not a measurement.
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ExtractionError(
            f"{where} does not hold a number (got {type(value).__name__}); "
            "only numeric cells can be extracted"
        )
    number = float(value)
    if not math.isfinite(number):
        raise ExtractionError(f"{where} holds a non-finite number")
    return number


def extract_case(
    workbook_path: Path,
    spec: Mapping[str, Any],
    *,
    case_id: str | None = None,
    description: str | None = None,
    extracted_on: dt.date | None = None,
    edited_copy: bool = False,
    note: str | None = None,
) -> dict[str, Any]:
    """Build an oracle case (ROADMAP 6.3 format) from a workbook and a spec.

    Args:
        workbook_path: Path to the Moly-Cop workbook.
        spec: Validated spec (see :func:`load_spec`).
        case_id: Overrides ``spec["id"]`` (use it for new cases from edited inputs).
        description: Overrides ``spec["description"]``.
        extracted_on: Extraction date; defaults to today.
        edited_copy: The workbook is a copy whose inputs were edited and recalculated in
            Excel; recorded in the ``extraction`` field.
        note: Text appended to the spec notes (e.g. the edited cells and their values).

    Returns:
        The case as a JSON-serialisable dictionary.

    Raises:
        ExtractionError: If the workbook name does not match ``spec["source_file"]`` or
            a named cell is unusable.
    """
    import openpyxl  # dev-only dependency, imported lazily so --help works without it

    expected_name = PurePosixPath(spec["source_file"]).name
    if workbook_path.name != expected_name:
        raise ExtractionError(
            f"workbook {workbook_path.name!r} does not match spec source_file "
            f"{spec['source_file']!r}"
        )

    workbook = openpyxl.load_workbook(workbook_path, data_only=True, read_only=False)
    try:
        values = {
            group: {name: read_value(workbook, ref) for name, ref in spec[group].items()}
            for group in ("inputs", "expected")
        }
    finally:
        workbook.close()

    source_cells = {
        group: {
            name: f"{ref['sheet']}!{ref.get('cell') or ref['range']}"
            for name, ref in spec[group].items()
        }
        for group in ("inputs", "expected")
    }
    return {
        "id": case_id or spec["id"],
        "tool": TOOL,
        "tool_version": TOOL_VERSION,
        "source_file": spec["source_file"],
        "extracted_on": (extracted_on or dt.date.today()).isoformat(),
        "extraction": EXTRACTION_EDITED if edited_copy else EXTRACTION,
        "model_id": spec["model_id"],
        "description": description if description is not None else spec.get("description", ""),
        "inputs": values["inputs"],
        "expected": values["expected"],
        "tolerances": dict(spec["tolerances"]),
        "notes": " ".join(part for part in (spec.get("notes", ""), note) if part),
        "source_cells": source_cells,
    }


def write_case(case: Mapping[str, Any], out: Path) -> None:
    """Write a case as pretty-printed UTF-8 JSON (trailing newline)."""
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(case, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def _parse_args(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Extract a Moly-Cop Tools oracle case (cached cell values) to JSON."
    )
    parser.add_argument("workbook", type=Path, help="path to the Moly-Cop .xlsx workbook")
    parser.add_argument("spec", type=Path, help="spec JSON (tools/oracle/specs/*.json)")
    parser.add_argument("-o", "--out", type=Path, help="output JSON path")
    parser.add_argument("--id", dest="case_id", help="case id (overrides the spec id)")
    parser.add_argument("--description", help="case description (overrides the spec)")
    parser.add_argument(
        "--edited-copy",
        action="store_true",
        help="the workbook is an edited copy recalculated in Excel (recorded in 'extraction')",
    )
    parser.add_argument("--note", help="text appended to the notes (e.g. the edited cells)")
    parser.add_argument(
        "--extracted-on",
        type=dt.date.fromisoformat,
        help="extraction date YYYY-MM-DD (default: today)",
    )
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    """Command-line entry point. Returns the process exit code."""
    args = _parse_args(argv)
    try:
        spec = load_spec(args.spec)
        case = extract_case(
            args.workbook,
            spec,
            case_id=args.case_id,
            description=args.description,
            extracted_on=args.extracted_on,
            edited_copy=args.edited_copy,
            note=args.note,
        )
    except (ExtractionError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    out = args.out or DEFAULT_OUT_DIR / f"{case['id']}.json"
    write_case(case, out)
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
