"""Optional dependencies: pandas is only needed for DataFrame export (decision 001)."""

from __future__ import annotations

import re
import subprocess
import sys

import pytest

from metalurgia import GranulometricCurve, hydrocyclone_balance
from metalurgia._optional import import_pandas, install_hint


@pytest.fixture
def without_pandas(monkeypatch: pytest.MonkeyPatch) -> None:
    # A None entry in sys.modules makes `import pandas` raise ImportError.
    monkeypatch.setitem(sys.modules, "pandas", None)


class TestPandasIsOptional:
    def test_package_import_does_not_load_pandas(self) -> None:
        # A fresh interpreter, so modules already imported by the test session don't count.
        code = "import sys, metalurgia; print('pandas' in sys.modules)"
        out = subprocess.run(
            [sys.executable, "-c", code], capture_output=True, text=True, check=True
        )
        assert out.stdout.strip() == "False"

    def test_missing_pandas_names_the_extra(self, without_pandas: None) -> None:
        with pytest.raises(ImportError, match=re.escape(install_hint("pandas"))):
            import_pandas()

    def test_to_dataframe_without_pandas(self, without_pandas: None) -> None:
        result = hydrocyclone_balance(
            feed_tph=500, specific_gravity=2.7, sol_feed=65, sol_underflow=75, sol_overflow=35
        )
        assert result.overflow.ore_tph > 0  # the calculation itself needs no pandas
        with pytest.raises(ImportError, match=r"metalurgia\[pandas\]"):
            result.to_dataframe()
        with pytest.raises(ImportError, match=r"metalurgia\[pandas\]"):
            result.feed.to_series()

    def test_curve_to_dataframe_without_pandas(self, without_pandas: None) -> None:
        curve = GranulometricCurve([150, 106, 75], [90.0, 70.0, 50.0])
        assert curve.d50(method="linear") == pytest.approx(75.0)
        with pytest.raises(ImportError, match=r"metalurgia\[pandas\]"):
            curve.to_dataframe()


def test_install_hints_use_the_github_form() -> None:
    # metalurgia is not on PyPI yet (decision record 025), so `pip install
    # "metalurgia[excel]"` would fail. No tag either, so that a hint never names an old
    # release.
    for extra in ("pandas", "excel", "mcp"):
        assert install_hint(extra) == (
            f'pip install "metalurgia[{extra}] @ git+https://github.com/clayton-iliquin/metalurgia"'
        )
