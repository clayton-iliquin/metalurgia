"""Lazy access to optional dependencies (decision record 001).

pandas is only needed to export results as DataFrames, and openpyxl only to read the
Excel survey template (decision record 017), so each is imported on first use instead
of when ``metalurgia`` is imported.
"""

from __future__ import annotations

import importlib
from types import ModuleType

_PANDAS_HINT = (
    "pandas is required for DataFrame export (to_dataframe / to_series) but is not "
    'installed. Install the optional extra with: pip install "metalurgia[pandas]"'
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
    'installed. Install the optional extra with: pip install "metalurgia[excel]", or use '
    "the CSV template (read_survey_csv)"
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
