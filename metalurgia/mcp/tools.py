"""The tools of the MCP server as plain functions: JSON in, JSON out (decision 018).

They do not import the ``mcp`` SDK, so they run (and are tested) without the optional
extra; :mod:`metalurgia.mcp.server` registers them on the server. Invalid input raises
``ValueError`` with the library's message (the field path, or the sheet and cell of the
template), which the server turns into a tool error.
"""

from __future__ import annotations

import json
import zipfile
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any, TypeVar
from xml.etree.ElementTree import ParseError

from metalurgia.balance import (
    QUANTITIES,
    SCHEMA_VERSION,
    TEMPLATE_TABLES,
    Survey,
    read_survey_csv,
)
from metalurgia.balance import analyze_survey as _analyze
from metalurgia.balance import reconcile as _reconcile
from metalurgia.balance.template import _build, _xlsx_tables

_T = TypeVar("_T")

__all__ = [
    "ANALYZE_DESCRIPTION",
    "FORMAT_DESCRIPTION",
    "RECONCILE_DESCRIPTION",
    "analyze_survey",
    "load_survey",
    "reconcile_survey",
    "survey_format",
]

_INPUT = (
    "Give the survey either inline as `survey` (the JSON object of `survey_format`, "
    "schema_version 1) or as `path`, never both: a `.xlsx` workbook (the template, one "
    "sheet per table), a directory of CSV files (one file per table, same names) or a "
    "`.json` file. Use an absolute path; a relative one is resolved from the server's "
    "working directory. Units: solids flow t/h, water flow m3/h, % solids by mass, % "
    "retained (or % passing) per sieve, sieve apertures in micrometres, assays in %, g/t "
    "or ppm as declared per element, densities t/m3. Every measurement needs a standard "
    "deviation (sd), given with the value or through the survey's error model; the only "
    "preset is `napier1996_sizing` for % retained. Invalid input returns a tool error "
    "whose message starts with the field path, or names the file, row and column (CSV) or "
    "the sheet and cell (Excel) to fix."
)

RECONCILE_DESCRIPTION = (
    "Reconcile a plant survey (mass balance) by weighted least squares: adjust the "
    "measurements as little as their sd allow so that every node balance closes, and "
    "estimate the unmeasured quantities with their sd. " + _INPUT + " `alpha` (0 to 1, "
    "default 0.05) is the significance level of the global chi-square test and of the "
    "measurement tests. `bounds` (default true) keeps estimates physical (flows >= 0, "
    "percentages in 0 to 100) and reports clipped ones. `include_covariance` (default "
    "false) adds the full covariance matrix, which is large. The result has "
    "`global_test.passed` (false: the data are inconsistent with their sd), "
    "`measurements` (measured, reconciled, adjustment, `flagged` = suspect gross error), "
    "`estimates`, `streams` and `nodes` (splits and recoveries as fractions, with sd), "
    "`unobservable` (keys the data do not determine) and `validity`. `validity.ok` false "
    "means there are issues to read, not that the call failed; issue kinds: "
    "`inconsistent` (global test fails), `gross_error` (one measurement fails its test), "
    "`unobservable`, `clipped` (an estimate held at a physical bound) and "
    "`poorly_determined` (an estimate, split or recovery whose sd exceeds its value: the "
    "survey does not determine it usefully; add or improve measurements). A balance that "
    "cannot be solved returns a tool error naming the balances involved."
)

ANALYZE_DESCRIPTION = (
    "Check what a survey can determine before reconciling it, or before sampling, to "
    "validate a sampling plan: degrees of freedom (`dof`, redundancy; 0 means nothing "
    "can be checked), constraints per family, measured keys that are `redundant` "
    "(adjustable and testable) or `non_redundant` (taken as given), and unmeasured keys "
    "that are `observable` or `unobservable` (the plan does not determine them). The "
    "measured values themselves do not matter for this check, only which quantities are "
    "measured, but they must be valid numbers with an sd. " + _INPUT
)

FORMAT_DESCRIPTION = (
    "Describe how to write a survey for `reconcile_survey` and `analyze_survey`: the "
    "JSON schema (schema_version 1) with units and the measurement forms, and the layout "
    "of the Excel/CSV template (tables, columns, rows). Takes no arguments."
)


def load_survey(survey: Mapping[str, Any] | None = None, path: str | None = None) -> Survey:
    """Build a :class:`~metalurgia.balance.Survey` from inline JSON or a file path.

    Args:
        survey: The survey as a JSON object (``schema_version`` 1).
        path: A ``.xlsx`` workbook, a directory of template CSV files or a ``.json``
            file.

    Raises:
        ValueError: If both or neither are given, the path does not exist or has an
            unknown kind, the file cannot be opened or decoded (a corrupt or non-zip
            workbook, a locked file, no permission: the message names the path and the
            exception type, never the file content), or the survey is invalid (the
            library's message).
    """
    if (survey is None) == (path is None):
        raise ValueError("give exactly one of survey (inline JSON) or path (file)")
    if survey is not None:
        if not isinstance(survey, Mapping):
            raise ValueError(f"survey must be a JSON object, got {type(survey).__name__}")
        return Survey.from_dict(survey)
    if not isinstance(path, str) or not path.strip():
        raise ValueError(f"path must be a non-empty string, got {path!r}")
    p = Path(path).expanduser()
    if not p.exists():
        raise ValueError(f"path {path!r} does not exist (resolved to {p.resolve()})")
    if p.is_dir():
        return _read(path, "a directory of template CSV files", lambda: read_survey_csv(p))
    suffix = p.suffix.lower()
    if suffix == ".xlsx":
        # A zip that is not a workbook: openpyxl raises KeyError (a missing part) or
        # ParseError (a part that is not XML). Only the workbook loading is wrapped, so a
        # KeyError from building the survey is not reported as an unreadable file.
        tables = _read(
            path,
            "a valid .xlsx workbook",
            lambda: _xlsx_tables(p),
            extra=(KeyError, ParseError),
        )
        return _build(tables)
    if suffix == ".json":
        text = _read(path, "a UTF-8 JSON file", lambda: p.read_text(encoding="utf-8"))
        try:
            data = json.loads(text)
        except json.JSONDecodeError as exc:
            raise ValueError(f"path {path!r} is not valid UTF-8 JSON: {exc}") from exc
        if not isinstance(data, Mapping):
            raise ValueError(f"path {path!r} must hold a JSON object")
        return Survey.from_dict(data)
    raise ValueError(
        f"path {path!r} must be a .xlsx workbook, a directory of CSV files or a .json file"
    )


def _file_errors() -> tuple[type[Exception], ...]:
    """Exceptions of reading a file that are not the library's ``ValueError``."""
    errors: tuple[type[Exception], ...] = (OSError, zipfile.BadZipFile, UnicodeDecodeError)
    try:
        from openpyxl.utils.exceptions import InvalidFileException
    except ImportError:  # pragma: no cover - openpyxl comes with the extra
        return errors
    return (*errors, InvalidFileException)


def _read(
    path: str,
    expected: str,
    read: Callable[[], _T],
    *,
    extra: tuple[type[Exception], ...] = (),
) -> _T:
    """Run ``read``; turn a file that cannot be opened or decoded into a ``ValueError``.

    ``extra`` adds exception types of the reader that mean a malformed file. The message
    names the path, the exception type and (for ``OSError``) the system reason, never the
    content of the file.
    """
    try:
        return read()
    except (*_file_errors(), *extra) as exc:
        reason = f": {exc.strerror}" if isinstance(exc, OSError) and exc.strerror else ""
        raise ValueError(
            f"path {path!r} could not be read ({type(exc).__name__}{reason}); it must be "
            f"{expected}, readable and not locked by another program"
        ) from exc


def reconcile_survey(
    survey: Mapping[str, Any] | None = None,
    path: str | None = None,
    alpha: float = 0.05,
    bounds: bool = True,
    include_covariance: bool = False,
) -> dict[str, Any]:
    """Reconcile a survey: :func:`metalurgia.balance.reconcile` as JSON."""
    result = _reconcile(load_survey(survey, path), alpha=alpha, bounds=bounds)
    return result.to_dict(covariance=include_covariance)


def analyze_survey(
    survey: Mapping[str, Any] | None = None, path: str | None = None
) -> dict[str, Any]:
    """Degrees of freedom, observability and redundancy of a survey, as JSON."""
    return _analyze(load_survey(survey, path)).to_dict()


def survey_format() -> dict[str, Any]:
    """How to write a survey: JSON schema summary and the template layout."""
    measurement = (
        "null (not measured), a bare number (sd from the error_model), "
        '{"value": v, "sd": s} (absolute sd, same unit), {"value": v, "rel_sd": r} '
        '(sd = r * value) or {"value": v, "fixed": true} (exact)'
    )
    return {
        "json": {
            "schema_version": SCHEMA_VERSION,
            "top_level": {
                "schema_version": f"required, {SCHEMA_VERSION}",
                "name": "required, text",
                "solids_density_tm3": "required, solids density in t/m3 (e.g. 2.8)",
                "sizes_um": "sieve apertures in micrometres, descending; needed for sizing",
                "psd_basis": "'retained' (default) or 'passing'",
                "elements": 'assayed elements and units, e.g. {"Cu": "%", "Au": "g/t"}',
                "basis": (
                    'optional scale when no flow is measured: {"stream": id, "solids_tph": value}'
                ),
                "error_model": (
                    "sd of bare-number measurements, per quantity: {abs, rel, cap} "
                    "(sd = min(cap, abs + rel * |value|)) or "
                    '{"preset": "napier1996_sizing"} for retained_pct; assays per '
                    'element under "assays"'
                ),
                "streams": "required, list of streams",
                "nodes": "required, list of balance nodes",
            },
            "stream": {
                "id": "required, unique id",
                "name": "optional text",
                "kind": "'slurry' (default) or 'water'",
                "solids_density_tm3": "optional, overrides the survey density",
                "solids_tph": "measurement, solids flow in t/h",
                "water_m3h": "measurement, water flow in m3/h",
                "solids_pct": "measurement, % solids by mass",
                "retained_pct": (
                    "list of measurements, one per sieve plus the pan "
                    "(len(sizes_um) + 1), % retained"
                ),
                "passing_pct": (
                    "with psd_basis 'passing': one bare number per sieve, cumulative % "
                    "passing (sd from error_model.retained_pct)"
                ),
                "assays": 'measurement per element, e.g. {"Cu": {"value": 0.76, "sd": 0.02}}',
            },
            "node": {
                "id": "required, unique id",
                "inputs": "required, list of stream ids",
                "outputs": "required, list of stream ids",
                "conserve": (
                    'optional, what the node conserves: {"solids": bool, "water": bool, '
                    '"sizes": bool, "elements": "all" | "none" | ["Cu", ...]} '
                    "(default: everything)"
                ),
            },
            "measurement": measurement,
            "quantities": list(QUANTITIES),
            "rule": (
                "every measurement needs an sd, given or from error_model; a "
                "measurement without one is an error"
            ),
        },
        "template": {
            "tables": list(TEMPLATE_TABLES),
            "required": list(TEMPLATE_TABLES[:4]),
            "files": (
                "Excel: one sheet per table (.xlsx); CSV: one file per table named "
                "<table>.csv in one directory, ',' separator, '.' decimals, UTF-8"
            ),
            "layout": {
                "survey": (
                    "columns key, value; keys name, solids_density_tm3, psd_basis, and "
                    "optionally basis_stream, basis_solids_tph"
                ),
                "streams": "columns id, name, kind, solids_density_tm3 (last may be blank)",
                "nodes": (
                    "columns id, inputs, outputs, solids, water, sizes, elements; inputs "
                    "and outputs are ids separated by ';'; solids, water, sizes TRUE/FALSE "
                    "(blank TRUE); elements 'all', 'Cu;Fe' or 'none' (blank 'all')"
                ),
                "elements": "columns element, unit (%, g/t or ppm); optional",
                "measured": (
                    "columns quantity, size_um, unit, then one column per stream id; rows "
                    "solids_tph (t/h), water_m3h (m3/h), solids_pct (%), assay:<element>, "
                    "then one retained_pct row per sieve (size_um = aperture retained on) "
                    "and a last row with size_um = pan (passing_pct rows if psd_basis = "
                    "passing); a blank cell is not measured"
                ),
                "sd": (
                    "optional, same shape as measured: an absolute sd, or 'fixed'; blank "
                    "takes the error model; only on measured cells"
                ),
                "error_model": (
                    "optional, columns quantity, abs, rel, cap, preset; rows solids_tph, "
                    "water_m3h, solids_pct, retained_pct (preset napier1996_sizing), "
                    "assay:<element>"
                ),
            },
            "notes": (
                "Excel cells formatted as a percentage and formulas without a saved value "
                "are refused, naming the cell; TRUE/FALSE may be VERDADERO/FALSO"
            ),
        },
    }
