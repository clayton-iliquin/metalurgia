"""The model catalog (``metalurgia.catalog``, decision record 019).

Coverage rule: every public function or class of the v2 modules belongs to exactly one
catalog entry, or to the shared interfaces (``INFRASTRUCTURE``), or to the v0.1 functions
not yet promoted (``LEGACY_UNCATALOGUED``); every entry has a model card whose
identifier, family, maturity and sources agree with the catalog.
"""

from __future__ import annotations

import importlib
import inspect
import json
import pkgutil
import re
from pathlib import Path
from typing import Any

import pytest

import metalurgia
from metalurgia import catalog
from metalurgia.units import ModelInfo, registered_units

MODELS_DIR = Path(__file__).resolve().parents[1] / "docs" / "models"
#: Packages whose public functions and classes are covered by the catalog. The MCP server
#: is an interface over catalogued models and is not covered.
V2_PACKAGES = ("metalurgia.core", "metalurgia.units", "metalurgia.balance")
V2_MODULES = ("metalurgia.conversions",)


def _resolve(path: str) -> Any:
    """The object named by a public import path (a method as ``pkg.Class.method``)."""
    parts = path.split(".")
    for cut in range(len(parts) - 1, 0, -1):
        try:
            obj: Any = importlib.import_module(".".join(parts[:cut]))
        except ImportError:
            continue
        for name in parts[cut:]:
            obj = getattr(obj, name)  # AttributeError: the path no longer exists
        return obj
    raise ImportError(path)  # pragma: no cover


def _public_callables(module: Any) -> dict[int, str]:
    out = {}
    for name in getattr(module, "__all__", ()):
        obj = getattr(module, name)
        if inspect.isfunction(obj) or inspect.isclass(obj):
            out[id(obj)] = f"{module.__name__}.{name}"
    return out


def _v2_callables() -> dict[int, str]:
    found: dict[int, str] = {}
    modules = [importlib.import_module(name) for name in V2_MODULES]
    for package_name in V2_PACKAGES:
        package = importlib.import_module(package_name)
        modules.append(package)
        for info in pkgutil.walk_packages(package.__path__, package_name + "."):
            if not any(part.startswith("_") for part in info.name.split(".")):
                modules.append(importlib.import_module(info.name))
    for module in modules:
        for key, path in _public_callables(module).items():
            found.setdefault(key, path)
    # The top-level API: the v0.1 functions and the errors.
    for key, path in _public_callables(metalurgia).items():
        found.setdefault(key, path)
    return found


def _owners() -> dict[int, list[str]]:
    owners: dict[int, list[str]] = {}
    for info in catalog.models():
        for path in info.api:
            owners.setdefault(id(_resolve(path)), []).append(info.model_id)
    for path in catalog.INFRASTRUCTURE:
        owners.setdefault(id(_resolve(path)), []).append("INFRASTRUCTURE")
    for path in catalog.LEGACY_UNCATALOGUED:
        owners.setdefault(id(_resolve(path)), []).append("LEGACY_UNCATALOGUED")
    return owners


def _front_matter(model_id: str) -> dict[str, str]:
    card = MODELS_DIR / f"{model_id}.md"
    assert card.is_file(), f"missing model card {card.name}"
    text = card.read_text(encoding="utf-8")
    match = re.match(r"---\n(.*?)\n---\n", text.replace("\r\n", "\n"), re.S)
    assert match is not None, f"{card.name} has no front matter"
    fields = dict(line.split(":", 1) for line in match.group(1).splitlines())
    return {k.strip(): v.strip() for k, v in fields.items()}


@pytest.mark.validity
class TestCoverage:
    def test_every_listed_path_exists(self) -> None:
        listed = [p for info in catalog.models() for p in info.api]
        listed += [*catalog.INFRASTRUCTURE, *catalog.LEGACY_UNCATALOGUED]
        missing = []
        for path in listed:
            try:
                _resolve(path)
            except (ImportError, AttributeError):
                missing.append(path)
        assert not missing, f"listed but no longer in the library: {missing}"

    def test_every_public_callable_has_exactly_one_owner(self) -> None:
        owners = _owners()
        public = _v2_callables()
        orphans = sorted(path for key, path in public.items() if key not in owners)
        assert not orphans, f"public functions or classes in no catalog entry: {orphans}"
        shared = {public.get(key, key): who for key, who in owners.items() if len(who) > 1}
        assert not shared, f"listed in more than one place: {shared}"

    def test_legacy_list_holds_only_v01_names(self) -> None:
        top_level = set(metalurgia.__all__)
        for path in catalog.LEGACY_UNCATALOGUED:
            assert path.count(".") == 1 and path.split(".")[1] in top_level, path

    def test_library_units_are_catalogued(self) -> None:
        for model_id, cls in registered_units().items():
            if cls.__module__.startswith("metalurgia."):
                assert catalog.get(model_id) is cls.info
                assert f"{cls.__module__.rsplit('.', 1)[0]}.{cls.__name__}" in cls.info.api


@pytest.mark.validity
@pytest.mark.parametrize("model_id", [info.model_id for info in catalog.models()])
def test_entry_matches_its_model_card(model_id: str) -> None:
    info = catalog.get(model_id)
    card = _front_matter(model_id)
    assert card["model_id"] == model_id
    assert card["maturity"] == info.maturity
    assert card["family"] == info.family
    sources = [s.strip() for s in card["sources"].strip("[]").split(",") if s.strip()]
    assert sorted(sources) == sorted(info.sources)
    assert info.api, f"{model_id} covers no public function or class"
    assert (MODELS_DIR.parents[1] / info.card).is_file()


@pytest.mark.validity
def test_every_card_is_catalogued() -> None:
    cards = {p.stem for p in MODELS_DIR.glob("*.md") if not p.name.startswith("_")}
    assert cards == {info.model_id for info in catalog.models()}


class TestApi:
    def test_models_and_families(self) -> None:
        everything = catalog.models()
        assert [i.model_id for i in everything] == sorted(i.model_id for i in everything)
        assert all(isinstance(i, ModelInfo) for i in everything)
        balance = catalog.models(family="balance")
        assert {i.model_id for i in balance} >= {"balance.reconcile.wls", "balance.two_product"}
        assert all(i.family == "balance" for i in balance)
        with pytest.raises(ValueError, match=r"family must be one of \['balance'"):
            catalog.models(family="mills")

    def test_get(self) -> None:
        from metalurgia.balance import RECONCILE_INFO

        assert catalog.get("balance.reconcile.wls") is RECONCILE_INFO
        with pytest.raises(ValueError, match="'nope' is not in the catalog; known: .*core.pulp"):
            catalog.get("nope")
        with pytest.raises(ValueError, match="is not in the catalog"):
            catalog.get(["x"])  # type: ignore[arg-type]

    def test_json_round_trip(self) -> None:
        data = json.loads(json.dumps(catalog.to_dict()))
        assert data["schema_version"] == catalog.SCHEMA_VERSION
        assert data["legacy_uncatalogued"] == list(catalog.LEGACY_UNCATALOGUED)
        rebuilt = [ModelInfo.from_dict(entry) for entry in data["models"]]
        assert tuple(rebuilt) == catalog.models()
        cyclone = next(e for e in data["models"] if e["model_id"].endswith("hydrocyclone.plitt"))
        assert cyclone["card"] == "docs/models/classification.hydrocyclone.plitt.md"
        assert cyclone["ranges"] and cyclone["products"] == ["overflow", "underflow"]


@pytest.mark.validity
class TestModelInfo:
    def test_api_paths_are_checked(self) -> None:
        base = {
            "model_id": "x",
            "name": "x",
            "family": "x",
            "maturity": "N0",
            "sources": [],
            "products": [],
        }
        with pytest.raises(ValueError, match=r"api\[0\] must be an import path"):
            ModelInfo.from_dict({**base, "api": ["numpy.mean"]})
        with pytest.raises(ValueError, match="lists a path twice"):
            ModelInfo.from_dict({**base, "api": ["metalurgia.a", "metalurgia.a"]})
        with pytest.raises(ValueError, match="card must be 'docs/models/x.md'"):
            ModelInfo.from_dict({**base, "card": "docs/models/y.md"})
        with pytest.raises(ValueError, match="model info has unknown keys"):
            ModelInfo.from_dict({**base, "extra": 1})
        assert ModelInfo.from_dict(base).api == ()
