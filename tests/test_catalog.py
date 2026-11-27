"""The model catalog (``metalurgia.catalog``, decision record 019).

Coverage rule: every public function or class of the v2 modules belongs to exactly one
catalog entry, or to the shared interfaces (``INFRASTRUCTURE``), or to the v0.1 functions
not yet promoted (``LEGACY_UNCATALOGUED``); every entry has a model card whose
identifier, family, maturity and sources agree with the catalog.
"""

from __future__ import annotations

import dataclasses
import importlib
import inspect
import json
import pkgutil
import re
from pathlib import Path
from types import FunctionType
from typing import Any

import pytest

import metalurgia
from metalurgia import catalog
from metalurgia.core import Stream
from metalurgia.units import AccuracyStatement, ModelInfo, registered_units

MODELS_DIR = Path(__file__).resolve().parents[1] / "docs" / "models"
#: Packages whose public functions and classes are covered by the catalog. The MCP server
#: is an interface over catalogued models and is not covered.
V2_PACKAGES = ("metalurgia.core", "metalurgia.units", "metalurgia.balance", "metalurgia.calc")
V2_MODULES = ("metalurgia.conversions",)
#: ``LEGACY_UNCATALOGUED`` when the catalog was created (record 019). The list may only
#: shrink: a name promoted to an entry leaves it, and no name is ever added.
LEGACY_FROZEN = frozenset(
    "metalurgia." + name
    for name in (
        "balance_1_concentrate",
        "balance_2_concentrates",
        "balance_3_concentrates",
        "metal_recovery",
        "circulating_load",
        "hydrocyclone_balance",
        "direct_circuit_balance",
        "reverse_circuit_balance",
        "sag_circuit_balance",
        "ball_mill_power_per_tonne_balls",
        "bond_ball_mill_work_index",
        "bond_mill_power",
        "bond_rod_mill_work_index",
        "bond_specific_energy",
        "mill_critical_speed",
        "operating_work_index",
        "rod_mill_power_per_tonne_rods",
        "specific_energy_from_power",
        "wi_efficiency_ratio",
        "bank_recovery",
        "fit_garcia_zuniga",
        "fit_klimpel",
        "GranulometricCurve",
        "fit_gaudin_schumann",
        "fit_rosin_rammler",
        "density_to_solids",
        "mill_charge_level",
        "solids_to_density",
    )
)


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
    for name in module.__all__:
        obj = getattr(module, name)
        if inspect.isfunction(obj) or inspect.isclass(obj):
            out[id(obj)] = f"{module.__name__}.{name}"
    return out


def _v2_modules() -> list[Any]:
    """The v2 modules and packages, without the private (underscore) ones."""
    modules = [importlib.import_module(name) for name in V2_MODULES]
    for package_name in V2_PACKAGES:
        package = importlib.import_module(package_name)
        modules.append(package)
        for info in pkgutil.walk_packages(package.__path__, package_name + "."):
            if not any(part.startswith("_") for part in info.name.split(".")):
                modules.append(importlib.import_module(info.name))
    return modules


def _v2_callables() -> dict[int, str]:
    found: dict[int, str] = {}
    for module in _v2_modules():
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
    for path in catalog.DEPRECATED:
        owners.setdefault(id(_resolve(path)), []).append("DEPRECATED")
    return owners


def _card_text(model_id: str) -> str:
    card = MODELS_DIR / f"{model_id}.md"
    assert card.is_file(), f"missing model card {card.name}"
    return card.read_text(encoding="utf-8").replace("\r\n", "\n")


def _flow_list(value: str) -> list[str]:
    return [s.strip() for s in value.strip("[]").split(",") if s.strip()]


def _accuracy_rows(model_id: str) -> list[tuple[str, ...]]:
    """Rows of the table in the card section "Expected accuracy" (record 020)."""
    text = _card_text(model_id)
    match = re.search(r"\n## Expected accuracy\n(.*?)(?=\n## )", text, re.S)
    assert match is not None, f"{model_id}: card has no 'Expected accuracy' section"
    rows = [
        tuple(cell.strip() for cell in line.strip().strip("|").split("|"))
        for line in match.group(1).splitlines()
        if line.startswith("|")
    ]
    if not rows:
        assert "None reported" in match.group(1), f"{model_id}: say 'None reported'"
        return []
    assert rows[0] == ("Kind", "Metric", "Value", "Conditions", "Source"), rows[0]
    return rows[2:]


def _front_matter(model_id: str) -> dict[str, str]:
    match = re.match(r"---\n(.*?)\n---\n", _card_text(model_id), re.S)
    assert match is not None, f"{model_id}: card has no front matter"
    fields = dict(line.split(":", 1) for line in match.group(1).splitlines())
    return {k.strip(): v.strip() for k, v in fields.items()}


@pytest.mark.validity
class TestCoverage:
    def test_every_listed_path_exists(self) -> None:
        listed = [p for info in catalog.models() for p in info.api]
        listed += [*catalog.INFRASTRUCTURE, *catalog.LEGACY_UNCATALOGUED]
        listed += [*catalog.DEPRECATED, *catalog.DEPRECATED.values()]
        listed += catalog.STREAM_CONTAINER_METHODS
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

    def test_every_public_module_declares_all(self) -> None:
        # Without ``__all__`` a module's functions would escape the coverage check.
        missing = [m.__name__ for m in _v2_modules() if "__all__" not in vars(m)]
        assert not missing, f"public modules without __all__: {missing}"

    def test_legacy_list_holds_only_v01_names(self) -> None:
        top_level = set(metalurgia.__all__)
        for path in catalog.LEGACY_UNCATALOGUED:
            assert path.count(".") == 1 and path.split(".")[1] in top_level, path

    def test_legacy_list_only_shrinks(self) -> None:
        legacy = catalog.LEGACY_UNCATALOGUED
        assert len(set(legacy)) == len(legacy)
        added = sorted(set(legacy) - LEGACY_FROZEN)
        assert not added, f"LEGACY_UNCATALOGUED may only shrink; new names: {added}"

    def test_deprecated_names_left_the_legacy_list_for_a_catalogued_replacement(self) -> None:
        # Record 023: a v0.1 function is deprecated only when a catalog entry replaces it.
        in_entries = {p for info in catalog.models() for p in info.api}
        for path, replacement in catalog.DEPRECATED.items():
            assert path in LEGACY_FROZEN and path not in catalog.LEGACY_UNCATALOGUED, path
            assert replacement in in_entries, replacement

    @pytest.mark.parametrize("path", sorted(catalog.DEPRECATED))
    def test_deprecated_names_warn_with_their_replacement(self, path: str) -> None:
        function = _resolve(path)
        two = {"elements": ("Cu", "Zn"), "feed_assays": (0.867, 2.896)}
        two |= {"conc1_assays": (25.0, 4.0), "conc2_assays": (0.5, 50.0)}
        three = {"elements": ("Cu", "Pb", "Zn"), "feed_assays": (1.0, 2.0, 3.0)}
        three |= {"conc1_assays": (28.0, 3.0, 5.0), "conc2_assays": (1.5, 60.0, 6.0)}
        three |= {"conc3_assays": (0.8, 1.2, 52.0), "tail_assays": (0.08, 0.3, 0.4)}
        args, kwargs = {
            "metalurgia.balance_1_concentrate": (
                (1000,),
                {"feed_humidity": 8, "element": "Cu", "feed_assay": 1.5}
                | {"concentrate_assay": 25.0, "tail_assay": 0.1},
            ),
            "metalurgia.balance_2_concentrates": (
                (1000,),
                {"feed_humidity": 8, "tail_assays": (0.1, 0.3), **two},
            ),
            "metalurgia.balance_3_concentrates": ((1000,), {"feed_humidity": 8, **three}),
            "metalurgia.circulating_load": ((40, 76, 55), {}),
            "metalurgia.metal_recovery": ((1.0, 0.1, 25.0), {}),
            "metalurgia.bond_specific_energy": ((14.4, 2500, 212), {}),
            "metalurgia.bond_mill_power": ((14.4, 2500, 212, 450), {}),
            "metalurgia.specific_energy_from_power": ((3150, 450), {}),
            "metalurgia.operating_work_index": ((3150, 450, 2500, 212), {}),
            "metalurgia.wi_efficiency_ratio": ((14.0, 16.8), {}),
            "metalurgia.bond_ball_mill_work_index": ((75, 1.22, 2540, 57), {}),
            "metalurgia.mill_critical_speed": ((4.5,), {}),
            "metalurgia.fit_garcia_zuniga": (([0.5, 1, 2, 4, 8], [28, 45, 65, 80, 86]), {}),
            "metalurgia.fit_klimpel": (([0.5, 1, 2, 4, 8], [28, 45, 65, 80, 86]), {}),
            "metalurgia.bank_recovery": ((1.0, 4.0, 4), {}),
        }[path]
        with pytest.warns(DeprecationWarning, match=re.escape(catalog.DEPRECATED[path])):
            function(*args, **kwargs)

    def test_every_stream_method_is_placed(self) -> None:
        stream = catalog.STREAM_CONTAINER_METHODS
        assert len(set(stream)) == len(stream)
        methods = {
            f"metalurgia.core.Stream.{name}"
            for name, member in vars(Stream).items()
            if not name.startswith("_")
            and isinstance(member, (FunctionType, classmethod, staticmethod))
        }
        in_entries = {p for info in catalog.models() for p in info.api if p in methods}
        unplaced = sorted(methods - in_entries - set(stream))
        assert not unplaced, f"Stream methods in no entry nor STREAM_CONTAINER_METHODS: {unplaced}"
        both = sorted(in_entries & set(stream))
        assert not both, f"Stream methods both in an entry and in the container list: {both}"
        stale = sorted(set(stream) - methods)
        assert not stale, f"STREAM_CONTAINER_METHODS names no Stream method: {stale}"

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
    assert sorted(_flow_list(card["sources"])) == sorted(info.sources)
    accuracy = info.expected_accuracy
    assert _flow_list(card["expected_accuracy"]) == sorted({s.source for s in accuracy})
    assert _accuracy_rows(model_id) == [
        (s.kind, s.metric, s.value, s.conditions, f"{s.source} ({s.locator})") for s in accuracy
    ]
    for statement in accuracy:
        if statement.kind == "literature":
            assert statement.source in info.sources, statement.source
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
        assert data["deprecated"] == catalog.DEPRECATED
        rebuilt = [ModelInfo.from_dict(entry) for entry in data["models"]]
        assert tuple(rebuilt) == catalog.models()
        cyclone = next(e for e in data["models"] if e["model_id"].endswith("hydrocyclone.plitt"))
        assert cyclone["card"] == "docs/models/classification.hydrocyclone.plitt.md"
        assert cyclone["ranges"] and cyclone["products"] == ["overflow", "underflow"]
        assert [s["source"] for s in cyclone["expected_accuracy"]] == ["ZHAO2023", "ZHAO2023"]
        assert all(e["expected_accuracy"] == [] for e in data["models"] if e is not cyclone)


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
        with pytest.raises(ValueError, match=r"sources\[1\] must be a non-empty string"):
            ModelInfo.from_dict({**base, "sources": ["WILLS2016", 3]})
        with pytest.raises(ValueError, match=r"products\[0\] must be a non-empty string"):
            ModelInfo.from_dict({**base, "products": [""]})
        with pytest.raises(ValueError, match="sources must be a list, got str"):
            ModelInfo.from_dict({**base, "sources": "WILLS2016"})
        assert ModelInfo.from_dict(base).api == ()
        with pytest.raises(ValueError, match="maturity must be one of"):
            ModelInfo.from_dict({**base, "maturity": "N3"})  # plant data: expected_accuracy

    def test_expected_accuracy(self) -> None:
        statement = {
            "kind": "literature",
            "metric": "relative error of d50c",
            "value": "under 15 %",
            "conditions": "laboratory data",
            "source": "ZHAO2023",
            "locator": "p. 8",
        }
        base = {
            "model_id": "x",
            "name": "x",
            "family": "x",
            "maturity": "N0",
            "sources": ["ZHAO2023"],
            "products": [],
        }
        info = ModelInfo.from_dict({**base, "expected_accuracy": [statement]})
        assert info.expected_accuracy == (AccuracyStatement(**statement),)
        assert ModelInfo.from_dict(info.to_dict()) == info
        assert ModelInfo.from_dict(base).expected_accuracy == ()
        with pytest.raises(ValueError, match="kind must be one of"):
            AccuracyStatement(**{**statement, "kind": "estimate"})
        with pytest.raises(ValueError, match="value must be a non-empty string"):
            AccuracyStatement(**{**statement, "value": " "})
        with pytest.raises(ValueError, match="accuracy statement has unknown keys"):
            AccuracyStatement.from_dict({**statement, "rmse": 1.0})
        with pytest.raises(ValueError, match=r"expected_accuracy\[0\] must be an Accuracy"):
            ModelInfo(**{**base, "expected_accuracy": (statement,)})  # type: ignore[arg-type]
        with pytest.raises(ValueError, match="expected_accuracy must be a list"):
            ModelInfo.from_dict({**base, "expected_accuracy": statement})

    def test_literature_accuracy_source_must_be_a_model_source(self) -> None:
        statement = AccuracyStatement(
            kind="literature",
            metric="relative error of d50c",
            value="under 15 %",
            conditions="laboratory data",
            source="ZHAO2023",
            locator="p. 8",
        )
        base = {"model_id": "x", "name": "x", "family": "x", "maturity": "N0", "products": ()}
        with pytest.raises(ValueError, match=r"expected_accuracy\[0\]\.source 'ZHAO2023'"):
            ModelInfo(**base, sources=("PLITT1976",), expected_accuracy=(statement,))
        # A plant statement names its dataset, which is not a literature source.
        plant = dataclasses.replace(statement, kind="plant", source="plant survey 2026")
        info = ModelInfo(**base, sources=("PLITT1976",), expected_accuracy=(plant,))
        assert info.expected_accuracy == (plant,)
