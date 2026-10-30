"""Root pytest configuration: the ``docs`` layer marker for doctests.

The doctests come from the docstrings (``--doctest-modules``) and from the Markdown guides,
model cards and READMEs (``--doctest-glob=*.md``). The marker is applied here, at the
repository root, so that it also reaches the Markdown files when only ``docs/`` (or a
README) is collected, e.g. ``pytest -m docs docs/models``: ``tests/conftest.py`` is not
loaded in that case. Everything else (legacy marker, oracle cases, hypothesis profiles)
stays in ``tests/conftest.py``. See docs/dev/conventions.md, section 6.
"""

from __future__ import annotations

import doctest
import importlib.util
import re

import pytest

# Doctest examples that need the optional pandas extra (decision 001): they are skipped,
# example by example, when pandas is not installed, so the rest of the page still runs.
_NEEDS_PANDAS = re.compile(r"to_dataframe|to_series|\bdf\b|\bseries?\.(shape|index)")


def _skip_pandas_examples(item: pytest.Item) -> None:
    for example in item.dtest.examples:  # type: ignore[attr-defined]
        if _NEEDS_PANDAS.search(example.source):
            example.options[doctest.SKIP] = True


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    """Apply the ``docs`` marker to every doctest (docstrings and Markdown files)."""
    has_pandas = importlib.util.find_spec("pandas") is not None
    for item in items:
        if type(item).__name__ == "DoctestItem":
            item.add_marker(pytest.mark.docs)
            if not has_pandas:
                _skip_pandas_examples(item)
