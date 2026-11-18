"""The committed API reference is the one generated from the code (``docs`` layer)."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import ModuleType

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOL_PATH = REPO_ROOT / "tools" / "gen_api_reference.py"


def _load_tool() -> ModuleType:
    spec = importlib.util.spec_from_file_location("gen_api_reference", TOOL_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


tool = _load_tool()


@pytest.mark.docs
def test_committed_reference_is_up_to_date() -> None:
    committed = tool.OUTPUT.read_text(encoding="utf-8").replace("\r\n", "\n")
    assert committed == tool.generate(), (
        "docs/api-reference.md differs from the docstrings and the catalog; "
        f"regenerate it with `{tool.COMMAND}` and commit the result"
    )


@pytest.mark.docs
def test_generation_is_deterministic() -> None:
    assert tool.generate() == tool.generate()


@pytest.mark.docs
def test_reference_covers_the_catalog_and_the_public_api() -> None:
    import metalurgia
    from metalurgia import catalog

    text = tool.generate()
    for info in catalog.models():
        row = f"| [`{info.model_id}`](models/{info.model_id}.md) |"
        assert row in text and f"| {info.maturity} |" in text
        assert (REPO_ROOT / info.card).is_file(), info.card
    for name in metalurgia.__all__:
        assert f"`{name}`" in text, name
    assert "| [`classification.hydrocyclone.plitt`]" in text
    assert "verification level N0, expected accuracy: 2 statements" in text
    assert ">>>" not in text


@pytest.mark.docs
def test_check_mode_reports_a_stale_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    stale = tmp_path / "docs" / "api-reference.md"
    stale.parent.mkdir()
    stale.write_text("# old\n", encoding="utf-8")
    monkeypatch.setattr(tool, "ROOT", tmp_path)
    monkeypatch.setattr(tool, "OUTPUT", stale)
    assert tool.main(["--check"]) == 1
    assert tool.COMMAND in capsys.readouterr().out
    assert tool.main([]) == 0
    assert tool.main(["--check"]) == 0
