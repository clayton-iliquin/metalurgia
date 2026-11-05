"""Contract between the registered units and their model cards (decision record 012)."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

import metalurgia.units.classification  # noqa: F401  (registers the library units)
from metalurgia.balance import MODELS as BALANCE_MODELS
from metalurgia.units import ModelInfo, registered_units

MODELS_DIR = Path(__file__).resolve().parents[2] / "docs" / "models"
LIBRARY_UNITS = {
    model_id: cls
    for model_id, cls in registered_units().items()
    if cls.__module__.startswith("metalurgia.")
}
# Models that are functions, not units (decision 015): the same contract with their cards.
LIBRARY_INFOS: dict[str, ModelInfo] = {
    **{model_id: cls.info for model_id, cls in LIBRARY_UNITS.items()},
    **BALANCE_MODELS,
}


@pytest.mark.validity
@pytest.mark.parametrize("model_id", sorted(LIBRARY_INFOS))
def test_unit_has_a_model_card_with_the_same_maturity(model_id: str) -> None:
    card = MODELS_DIR / f"{model_id}.md"
    assert card.is_file(), f"missing model card {card.name}"
    text = card.read_text(encoding="utf-8")
    maturity = re.search(r"^maturity:\s*(N\d)\s*$", text, re.M)
    card_id = re.search(r"^model_id:\s*(\S+)\s*$", text, re.M)
    assert card_id is not None and card_id.group(1) == model_id
    assert maturity is not None and maturity.group(1) == LIBRARY_INFOS[model_id].maturity
    for source in LIBRARY_INFOS[model_id].sources:
        assert source in text, f"{model_id}: source {source} not cited in the card"


@pytest.mark.validity
def test_library_units_are_registered() -> None:
    expected = {
        "classification.partition.whiten",
        "classification.partition.plitt",
        "classification.hydrocyclone.plitt",
    }
    assert expected <= set(LIBRARY_UNITS)
