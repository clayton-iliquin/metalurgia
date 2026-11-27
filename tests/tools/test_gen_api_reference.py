"""The committed API reference is the one generated from the code (``docs`` layer)."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import MappingProxyType, ModuleType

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


def _documented(a: float, b: float, *, c: float = 0.0) -> float:
    """Sum.

    Args:
        a, b: The two terms; the description of
            ``b`` wraps.
        c: An offset.

    Text after the section, kept as a paragraph.
    """
    return a + b + c


def _undocumented_param(a: float, b: float) -> float:
    """Sum.

    Args:
        a: The first term.
    """
    return a + b


def _not_an_item(a: float) -> float:
    """Identity.

    Args:
        The first argument.
    """
    return a


@pytest.mark.docs
def test_items_split_multi_names_and_end_at_unindented_text() -> None:
    parsed = tool._parse_doc(_documented)
    assert parsed["Args"] == [
        ("a, b", "The two terms; the description of ``b`` wraps."),
        ("c", "An offset."),
    ]
    assert parsed["After Args"] == "Text after the section, kept as a paragraph."
    tool._check_args(_documented, parsed)
    lines: list[str] = []
    tool._render_doc(parsed, lines, args_title="Argument")
    assert "| `a`, `b` | The two terms; the description of `b` wraps. |" in lines
    assert lines.index("Text after the section, kept as a paragraph.") > lines.index(
        "| `c` | An offset. |"
    )


@pytest.mark.docs
def test_a_parameter_missing_from_args_fails() -> None:
    with pytest.raises(ValueError, match="_undocumented_param: Args: missing b"):
        tool._check_args(_undocumented_param, tool._parse_doc(_undocumented_param))


@pytest.mark.docs
def test_a_section_without_items_fails() -> None:
    with pytest.raises(ValueError, match="_not_an_item: Args: 'The first argument.'"):
        tool._parse_doc(_not_an_item)


class _ShallowerItem:
    """Two attributes.

    Attributes:
          x: The deeper first item.
        y: A shallower second item.
    """


class _UnindentedItems:
    """One attribute.

    Attributes:
    x: An item at column 0.
    """


@pytest.mark.docs
def test_an_item_shallower_than_the_first_fails() -> None:
    with pytest.raises(ValueError, match="'y: A shallower second item.' is less indented"):
        tool._parse_doc(_ShallowerItem)


@pytest.mark.docs
def test_a_section_with_only_unindented_items_fails() -> None:
    with pytest.raises(ValueError, match="_UnindentedItems: Attributes: no indented"):
        tool._parse_doc(_UnindentedItems)


@pytest.mark.docs
def test_annotation_accepts_only_strings_and_plain_classes() -> None:
    assert tool._annotation("float | None") == "float | None"
    assert tool._annotation(float) == "float"
    assert tool._annotation(None) == "None"
    with pytest.raises(ValueError, match="neither a string nor a plain class"):
        tool._annotation(list[float])


@pytest.mark.docs
def test_a_read_only_mapping_never_shows_mappingproxy() -> None:
    import metalurgia

    short = tool._constant(metalurgia, "X", MappingProxyType({"%": 0.01}))
    assert "| `{'%': 0.01}` |" in short
    long = tool._constant(metalurgia, "X", MappingProxyType({f"k{i}": "v" * 9 for i in range(9)}))
    assert "| mapping of 9 (str) |" in long
    assert "mappingproxy" not in short + long


@pytest.mark.docs
def test_a_private_defining_module_shows_the_public_import_path() -> None:
    import metalurgia.calc
    from metalurgia.calc import CalcResult, bond_power_kw

    assert CalcResult.__module__ == "metalurgia.calc._result"
    assert tool._public_path(CalcResult, metalurgia.calc) == "metalurgia.calc.CalcResult"
    public = "metalurgia.calc.comminution.bond_power_kw"
    assert tool._public_path(bond_power_kw, metalurgia.calc) == public
    text = tool.generate()
    assert "*class* `metalurgia.calc.CalcResult`" in text
    assert "._result." not in text
