"""Lazy access to optional dependencies (decision record 001).

pandas is only needed to export results as DataFrames, and openpyxl only to read the
Excel survey template (decision record 017), so each is imported on first use instead
of when ``metalurgia`` is imported.
"""

from __future__ import annotations

import importlib
from types import ModuleType

# Where pip installs metalurgia from until it is on PyPI (decision record 025). No tag,
# so that a hint never names an old release: ``main`` is the published branch.
_REPOSITORY = "git+https://github.com/clayton-iliquin/metalurgia"


def install_hint(extra: str) -> str:
    """The pip command that installs metalurgia with the optional ``extra``."""
    return f'pip install "metalurgia[{extra}] @ {_REPOSITORY}"'


_PANDAS_HINT = (
    "pandas is required for DataFrame export (to_dataframe / to_series) but is not "
    f"installed. Install the optional extra with: {install_hint('pandas')}"
)


def import_pandas() -> ModuleType:
    """Import and return :mod:`pandas`.

    Returns:
        The ``pandas`` module.

    Raises:
        ImportError: If pandas is not installed; the message says which extra to
            install.
    """
    try:
        return importlib.import_module("pandas")
    except ImportError as exc:
        raise ImportError(_PANDAS_HINT) from exc


_OPENPYXL_HINT = (
    "openpyxl is required to read the Excel survey template (read_survey_xlsx) but is not "
    f"installed. Install the optional extra with: {install_hint('excel')}, or use the "
    "CSV template (read_survey_csv)"
)


def import_openpyxl() -> ModuleType:
    """Import and return :mod:`openpyxl` (decision record 017).

    Raises:
        ImportError: If openpyxl is not installed; the message says which extra to
            install.
    """
    try:
        return importlib.import_module("openpyxl")
    except ImportError as exc:
        raise ImportError(_OPENPYXL_HINT) from exc
