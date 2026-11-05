"""The v2 example notebooks run top to bottom (``docs`` layer).

``examples/streams_and_classification.ipynb`` and ``examples/mass_balance.ipynb`` are
executed cell by cell in one namespace,
as a kernel would, with a non-interactive matplotlib backend. Its comparisons with the
books are printed, not asserted: the reference tests of each model assert them. The
v0.1 notebooks are not executed here.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

EXAMPLES_DIR = Path(__file__).resolve().parents[1] / "examples"
V2_NOTEBOOKS = ["streams_and_classification.ipynb", "mass_balance.ipynb"]


def _code_cells(path: Path) -> list[dict[str, Any]]:
    notebook = json.loads(path.read_text(encoding="utf-8"))
    return [cell for cell in notebook["cells"] if cell["cell_type"] == "code"]


@pytest.mark.docs
@pytest.mark.parametrize("name", V2_NOTEBOOKS)
def test_notebook_runs_top_to_bottom(name: str) -> None:
    matplotlib = pytest.importorskip("matplotlib")  # in the dev extra, for the examples
    matplotlib.use("Agg")
    path = EXAMPLES_DIR / name
    namespace: dict[str, Any] = {"__name__": "__main__"}
    for index, cell in enumerate(_code_cells(path)):
        source = "".join(cell["source"])
        exec(compile(source, f"{name}[cell {index}]", "exec"), namespace)  # noqa: S102
    matplotlib.pyplot.close("all")


@pytest.mark.docs
@pytest.mark.parametrize("name", V2_NOTEBOOKS)
def test_notebook_is_stored_without_outputs(name: str) -> None:
    # The examples are versioned without outputs, like the v0.1 notebooks.
    for cell in _code_cells(EXAMPLES_DIR / name):
        assert cell["outputs"] == [] and cell["execution_count"] is None
