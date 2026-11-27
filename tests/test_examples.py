"""The v2 example notebooks run top to bottom (``docs`` layer).

``examples/streams_and_classification.ipynb``, ``examples/mass_balance.ipynb`` and the
demo notebooks ``examples/demo_en.ipynb`` and ``examples/demo_es.ipynb`` are executed
cell by cell in one namespace, as a kernel would, with a non-interactive matplotlib
backend. Their comparisons with the books are printed, not asserted: the reference tests
of each model assert them. The first cell of a demo installs the library only on Colab,
so here it does nothing and nothing is downloaded; the demos plot only when matplotlib is
installed. The v0.1 notebooks are not executed here.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

EXAMPLES_DIR = Path(__file__).resolve().parents[1] / "examples"
DEMO_NOTEBOOKS = ["demo_en.ipynb", "demo_es.ipynb"]
V2_NOTEBOOKS = ["streams_and_classification.ipynb", "mass_balance.ipynb", *DEMO_NOTEBOOKS]


def _code_cells(path: Path) -> list[dict[str, Any]]:
    notebook = json.loads(path.read_text(encoding="utf-8"))
    return [cell for cell in notebook["cells"] if cell["cell_type"] == "code"]


@pytest.mark.docs
@pytest.mark.parametrize("name", V2_NOTEBOOKS)
def test_notebook_runs_top_to_bottom(name: str) -> None:
    if name in DEMO_NOTEBOOKS:
        try:  # the demos skip their figure without matplotlib
            import matplotlib
        except ImportError:
            matplotlib = None
    else:
        matplotlib = pytest.importorskip("matplotlib")  # in the dev extra, for the examples
    if matplotlib is not None:
        matplotlib.use("Agg")
    path = EXAMPLES_DIR / name
    namespace: dict[str, Any] = {"__name__": "__main__"}
    for index, cell in enumerate(_code_cells(path)):
        source = "".join(cell["source"])
        exec(compile(source, f"{name}[cell {index}]", "exec"), namespace)  # noqa: S102
    if matplotlib is not None:
        import matplotlib.pyplot as plt

        plt.close("all")


@pytest.mark.docs
@pytest.mark.parametrize("name", V2_NOTEBOOKS)
def test_notebook_is_stored_without_outputs(name: str) -> None:
    # The examples are versioned without outputs, like the v0.1 notebooks.
    for cell in _code_cells(EXAMPLES_DIR / name):
        assert cell["outputs"] == [] and cell["execution_count"] is None


@pytest.mark.docs
def test_demo_notebooks_share_their_code() -> None:
    # The Spanish demo translates the text of the English one; the code is the same.
    english, spanish = (_code_cells(EXAMPLES_DIR / name) for name in DEMO_NOTEBOOKS)
    assert [cell["source"] for cell in spanish] == [cell["source"] for cell in english]
