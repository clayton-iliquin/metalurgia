"""Lazy access to optional dependencies (decision record 001).

pandas is only needed to export results as DataFrames, so it is imported on first
use instead of when ``metalurgia`` is imported.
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
