"""The tools of the MCP server as plain functions: JSON in, JSON out (decision 018).

MCP-1: :func:`survey_format`, :func:`analyze_survey`, :func:`reconcile_survey`. MCP-2
(decision 022): :func:`list_models` and :func:`get_model` (the model catalog, decision
019) and :func:`fit_cyclone_partition` (a partition curve fitted to a reconciled survey).

They do not import the ``mcp`` SDK, so they run (and are tested) without the optional
extra; :mod:`metalurgia.mcp.server` registers them on the server. Invalid input raises
``ValueError`` with the library's message (the field path, or the sheet and cell of the
template), which the server turns into a tool error.
"""

from __future__ import annotations

import json
import math
import zipfile
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any, TypeVar
from xml.etree.ElementTree import ParseError

import numpy as np

from metalurgia import catalog
from metalurgia.balance import (
    QUANTITIES,
    SCHEMA_VERSION,
    TEMPLATE_TABLES,
    Survey,
    read_survey_csv,
)
from metalurgia.balance import analyze_survey as _analyze
from metalurgia.balance import fit_node_partition as _fit_node_partition
from metalurgia.balance import reconcile as _reconcile
from metalurgia.balance.template import _build, _xlsx_tables
from metalurgia.units import ModelInfo
from metalurgia.units.classification import SplitSummary

_T = TypeVar("_T")

__all__ = [
    "ANALYZE_DESCRIPTION",
    "FIT_PARTITION_DESCRIPTION",
    "FORMAT_DESCRIPTION",
    "GET_MODEL_DESCRIPTION",
    "LIST_MODELS_DESCRIPTION",
    "RECONCILE_DESCRIPTION",
    "analyze_survey",
    "fit_cyclone_partition",
    "get_model",
    "list_models",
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

_LEVELS = (
    "Read two things separately. `verification_level` (N0, N1, N2) says how faithfully "
    "the code reproduces its published source: N0 implemented with invariant and "
    "validity tests; N1 also reproduces a worked example of a paper or book; N2 also "
    "matches a reference software in at least 3 cases. It says nothing about how well "
    "the model predicts a plant. `expected_accuracy` lists the errors against measured "
    "data that a registered source reports (metric, value as reported, conditions, "
    "source and page); an empty list means that no source reports an error, not that "
    "the error is zero. No model of the library is validated on plant data."
)

LIST_MODELS_DESCRIPTION = (
    "List the models of the metalurgia library (the model catalog). Use it to find "
    "which model computes something before calling another tool, or when the user asks "
    "what the library can do or how far a model can be trusted. `family` (optional) "
    "keeps one family ("
    + ", ".join(sorted({info.family for info in catalog.models()}))
    + "); an unknown family returns a tool error listing the families. Each entry has "
    "`model_id`, `name`, `family`, `verification_level`, `n_expected_accuracy` "
    "(number of reported error statements), `sources` (keys of the library's reference "
    "list) and `card` (path of the model card in the repository); `families` lists every "
    "family. Call get_model for the full entry. " + _LEVELS
)

GET_MODEL_DESCRIPTION = (
    "Return the full catalog entry of one model by `model_id` (from list_models): "
    "`name`, `family`, `verification_level`, `sources`, `products` (the product streams "
    "of a unit), `ranges` (declared validity ranges: variable, low, high, unit, source), "
    "`expected_accuracy` (each statement with kind, metric, value as reported, "
    "conditions, source and locator), `api` (the public functions and classes it "
    "covers) and `card`. Use it to quote a model's limits and accuracy to the user. An "
    "unknown id returns a tool error listing the valid ids. " + _LEVELS
)

FIT_PARTITION_DESCRIPTION = (
    "Fit a partition (classification) curve to a cyclone, or another classifier node "
    "with two outputs, of a plant survey. The survey is reconciled first (as "
    "reconcile_survey with its defaults); then the size partition of `node` to `product` "
    "(the output that takes the coarse solids: the underflow of a cyclone) is fitted "
    "with `model` 'plitt' (default) or 'whiten'. `bypass_frac` fixes the fines bypass "
    "to `product` (0 to below 1); omit it to fit it. Use it after reconcile_survey when "
    "the user wants the cut size, sharpness or bypass of a classifier, or parameters to "
    "simulate it. The survey needs sizing on the feed and the products. "
    + _INPUT
    + " The result has `fit` (`d50c_um` corrected cut size in micrometres, `sharpness` "
    "(Plitt m or Whiten alpha), `bypass_frac`, `std_errors` with their sd, `at_bound` "
    "(a bypass held at 0 means the curve does not describe the fines), `n_points`, "
    "`residual_std`), `params` (unit parameters with the fitted curve and the "
    "reconciled water recovery to `product`; null with `params_note` when the feed "
    "carries no water), `summary` (the node split: class sizes, partition per class "
    "with its sd, solids and water to `product`), `models` (the catalog entries used: "
    "the curve, `balance.compare` and `balance.reconcile.wls`, each with `model_id`, "
    "`verification_level` and `expected_accuracy`), `reconciliation` (`global_test`, "
    "`unobservable` and `validity` of the balance) and `warnings` (hints such as a "
    "`product` that looks like the fine output or a d50c below the measured sizes; "
    "empty when none). Read "
    "`reconciliation.validity` before trusting the fit: suspect gross errors in the "
    "sizing carry over to the partition, and `summary.partition_sd` shows how well the "
    "survey determines each partition value. An unknown node, a product that is not an "
    "output of the node, or streams without sizing return a tool error. " + _LEVELS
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


# --------------------------------------------------------------- MCP-2: catalog and fit
def _json(value: Any) -> Any:
    """Plain JSON: non-finite floats become ``None`` and tuples become lists."""
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    if isinstance(value, Mapping):
        return {str(k): _json(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json(v) for v in value]
    return value


def _model(info: ModelInfo) -> dict[str, Any]:
    """A catalog entry as JSON, with ``maturity`` named ``verification_level`` (record 020)."""
    data = info.to_dict()
    level = data.pop("maturity")
    return {"model_id": data.pop("model_id"), "verification_level": level, **data}


def list_models(family: str | None = None) -> dict[str, Any]:
    """The catalog entries (:func:`metalurgia.catalog.models`), summarised, as JSON."""
    entries = catalog.models(family=family)
    return {
        "families": sorted({info.family for info in catalog.models()}),
        "models": [
            {
                "model_id": info.model_id,
                "name": info.name,
                "family": info.family,
                "verification_level": info.maturity,
                "n_expected_accuracy": len(info.expected_accuracy),
                "sources": list(info.sources),
                "card": info.card,
            }
            for info in entries
        ],
    }


def get_model(model_id: str) -> dict[str, Any]:
    """The full catalog entry of ``model_id`` (:func:`metalurgia.catalog.get`), as JSON."""
    return _model(catalog.get(model_id))


def _partition_warnings(summary: SplitSummary, d50c_um: float, product: str) -> list[str]:
    """Hints on the fit: a ``product`` that looks like the fine output, an extrapolated d50c.

    The fine-output hint compares the mean partition of the coarser half of the classes
    with a finite partition against the finer half (the middle class of an odd count is
    left out), so one noisy, nearly empty top class does not raise it.
    """
    size = np.asarray(summary.size_um, dtype=float)
    partition = np.asarray(summary.partition_frac, dtype=float)
    keep = np.isfinite(partition)
    if keep.sum() < 2:
        return []
    order = np.argsort(size[keep])
    size, partition = size[keep][order], partition[keep][order]
    half = len(partition) // 2
    out = []
    if float(partition[-half:].mean()) < float(partition[:half].mean()):
        out.append(
            f"the partition falls as size grows: {product!r} looks like the fine output "
            "(overflow); the partition curve describes the output that takes the coarse "
            "solids (underflow)"
        )
    if math.isfinite(d50c_um) and d50c_um < float(size[0]):
        out.append("d50c is below the measured sizes, so it is extrapolated")
    return out


def fit_cyclone_partition(
    survey: Mapping[str, Any] | None = None,
    path: str | None = None,
    *,
    node: str,
    product: str,
    model: str = "plitt",
    bypass_frac: float | None = None,
) -> dict[str, Any]:
    """Reconcile a survey, then :func:`metalurgia.balance.fit_node_partition`, as JSON."""
    if model not in ("plitt", "whiten"):
        raise ValueError(f"model must be 'plitt' or 'whiten', got {model!r}")
    result = _reconcile(load_survey(survey, path))
    fitted = _fit_node_partition(
        result, node=node, product=product, model=model, bypass_frac=bypass_frac
    )
    out: dict[str, Any] = {"node": node, "product": product, "fit": fitted.fit.to_dict()}
    if math.isnan(fitted.summary.water_to_underflow_frac):
        out["params"] = None
        out["params_note"] = (
            "the feed carries no water, so the survey does not fix the water recovery "
            "that the unit parameters need"
        )
    else:
        params = fitted.to_params()
        out["params"] = {"class": type(params).__name__, **params.to_dict()}
    out["summary"] = fitted.summary.to_dict()
    out["models"] = [
        _model(catalog.get(f"classification.partition.{model}")),
        _model(catalog.get("balance.compare")),
        _model(catalog.get("balance.reconcile.wls")),
    ]
    data = result.to_dict()
    out["reconciliation"] = {
        "global_test": data["global_test"],
        "unobservable": data["unobservable"],
        "validity": data["validity"],
    }
    out["warnings"] = _partition_warnings(fitted.summary, fitted.fit.d50c_um, product)
    converted: dict[str, Any] = _json(out)
    return converted
