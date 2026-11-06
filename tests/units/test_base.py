"""The common unit interface (``metalurgia.units.base``), decision record 012.

A minimal test unit (a fixed-fraction splitter) exercises the interface; the real
models are tested in their own modules.
"""

from __future__ import annotations

import json
import warnings
from dataclasses import dataclass
from typing import Any

import pytest
from hypothesis import given
from hypothesis import strategies as st

from metalurgia.core import SizeSeries, Stream
from metalurgia.errors import ModelRangeWarning
from metalurgia.units import (
    ISSUE_KINDS,
    ModelInfo,
    Unit,
    UnitParams,
    UnitResult,
    ValidityIssue,
    ValidityRange,
    ValidityReport,
    check_ranges,
    unit_from_dict,
)


@dataclass(frozen=True, kw_only=True)
class _SplitterParams(UnitParams):
    fraction: float
    label: str = "test"
    weights: tuple[float, ...] = (1.0, 2.0)

    def __post_init__(self) -> None:
        if not 0 <= self.fraction <= 1:
            raise ValueError(f"fraction must be in [0, 1], got {self.fraction!r}")


@dataclass(frozen=True, kw_only=True)
class _CountParams(UnitParams):
    count: int
    weights: tuple[float, ...] = ()


class _Splitter(Unit):
    """Sends ``fraction`` of everything to ``first``; flags fractions above 0.9."""

    info = ModelInfo(
        model_id="test.splitter",
        name="Test splitter",
        family="test",
        maturity="N0",
        sources=("NONE",),
        products=("first", "second"),
        ranges=(ValidityRange(variable="fraction", low=None, high=0.9, unit="-", source="T"),),
    )
    params_type = _SplitterParams

    def _simulate(self, feed: Stream) -> UnitResult:
        f = self.params.fraction
        split = feed.split_by_fraction(fraction=f)
        n = feed.size_series.n_classes
        issues = check_ranges(self.info.ranges, {"fraction": f})
        return UnitResult(
            model_id=self.info.model_id,
            params=self.params.to_dict(),
            products={"first": split.first, "second": split.second},
            quantities={"fraction": f},
            partition={"first": [f] * n, "second": [1 - f] * n},
            curves={"size_um": list(range(n))},
            validity=ValidityReport(issues=tuple(issues)),
        )


@dataclass(frozen=True, kw_only=True)
class _BuggyParams(UnitParams):
    bug: str


class _Buggy(Unit):
    """A unit whose result breaks one conservation rule, chosen by its parameter."""

    info = ModelInfo(
        model_id="test.buggy",
        name="Buggy splitter",
        family="test",
        maturity="N0",
        sources=(),
        products=("first", "second"),
    )
    params_type = _BuggyParams

    def _simulate(self, feed: Stream) -> UnitResult:
        bug = self.params.bug
        split = feed.split_by_fraction(fraction=0.5)
        first, second = split.first, split.second
        n = feed.size_series.n_classes
        partition: dict[str, list[float]] = {"first": [0.5] * n, "second": [0.5] * n}
        if bug == "lose_solids":
            first = first.scaled(factor=0.5).with_water(water_m3h=first.water_m3h)
        elif bug == "lose_water":
            first = first.with_water(water_m3h=0.0)
        elif bug == "bad_partition":
            partition["second"] = [0.6] * n
        elif bug == "short_partition":
            partition = {"first": [0.5], "second": [0.5]}
        elif bug == "missing_partition":
            partition = {"first": [0.5] * n}
        elif bug == "other_series":
            first = Stream(
                size_series=SizeSeries(sizes_um=[10]),
                solids_tph=[1, 1],
                water_m3h=1,
                solids_density_tm3=2.7,
            )
        return UnitResult(
            model_id=self.info.model_id,
            params=self.params.to_dict(),
            products={"first": first, "second": second},
            partition=partition,
        )


FEED = Stream(
    size_series=SizeSeries(sizes_um=[1000, 500]),
    solids_tph=[10, 30, 60],
    water_m3h=50,
    solids_density_tm3=2.7,
)


@pytest.mark.invariants
class TestInvariants:
    @given(f=st.floats(min_value=0, max_value=0.9))
    def test_result_round_trips_through_json(self, f: float) -> None:
        result = _Splitter(params=_SplitterParams(fraction=f)).run(FEED)
        assert UnitResult.from_dict(json.loads(json.dumps(result.to_dict()))) == result

    @given(n=st.integers(min_value=0, max_value=1000))
    def test_integral_floats_become_int_fields(self, n: int) -> None:
        params = _CountParams.from_dict({"count": float(n), "weights": [1, 2]})
        assert params.count == n and isinstance(params.count, int)
        assert params.weights == (1, 2)
        assert _CountParams.from_dict({"count": 2.5}).count == 2.5  # not integral: kept

    @given(f=st.floats(min_value=0, max_value=1))
    def test_unit_round_trips_through_json(self, f: float) -> None:
        unit = _Splitter(params=_SplitterParams(fraction=f, weights=(f, 3.0)))
        assert unit_from_dict(json.loads(json.dumps(unit.to_dict()))) == unit


@pytest.mark.validity
class TestValidity:
    def test_out_of_range_warns_once_and_reports(self) -> None:
        unit = _Splitter(params=_SplitterParams(fraction=0.95))
        with pytest.warns(ModelRangeWarning, match="test.splitter: fraction = 0.95") as caught:
            result = unit.run(FEED)
        assert len(caught) == 1
        assert caught[0].filename == __file__  # stacklevel points at the caller of run
        assert not result.validity.ok
        (issue,) = result.validity.issues
        assert (issue.variable, issue.value, issue.low, issue.high) == ("fraction", 0.95, None, 0.9)
        assert issue.kind == "range"
        assert result.product("first").total_solids_tph == pytest.approx(95.0)

    @pytest.mark.parametrize(
        "bug, message",
        [
            ("lose_solids", "feed solids"),
            ("lose_water", "feed water"),
            ("bad_partition", "add up to 1"),
            ("short_partition", "one per size class"),
            ("missing_partition", "one vector per product"),
            ("other_series", "size series"),
        ],
    )
    def test_run_refuses_a_result_that_does_not_conserve(self, bug: str, message: str) -> None:
        with pytest.raises(RuntimeError, match=f"internal error in test.buggy: .*{message}"):
            _Buggy(params=_BuggyParams(bug=bug)).run(FEED)

    def test_warn_false_keeps_the_report_and_emits_nothing(self) -> None:
        unit = _Splitter(params=_SplitterParams(fraction=0.95))
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            quiet = unit.run(FEED, warn=False)
        with pytest.warns(ModelRangeWarning):
            loud = unit.run(FEED)
        assert quiet == loud and not quiet.validity.ok
        with pytest.raises(RuntimeError, match="internal error"):
            _Buggy(params=_BuggyParams(bug="lose_water")).run(FEED, warn=False)
        with pytest.raises(ValueError, match="warn must be True or False"):
            unit.run(FEED, warn=1)  # type: ignore[arg-type]
        with pytest.raises(TypeError):
            unit.run(FEED, False)  # type: ignore[misc]

    def test_in_range_does_not_warn(self) -> None:
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            assert _Splitter(params=_SplitterParams(fraction=0.5)).run(FEED).validity.ok

    def test_run_requires_a_stream(self) -> None:
        with pytest.raises(ValueError, match="feed must be a Stream"):
            _Splitter(params=_SplitterParams(fraction=0.5)).run({"a": FEED})  # type: ignore[arg-type]

    def test_params_type_is_checked_and_keywords_required(self) -> None:
        with pytest.raises(ValueError, match="params must be a _SplitterParams"):
            _Splitter(params=object())  # type: ignore[arg-type]
        with pytest.raises(TypeError):
            _Splitter(_SplitterParams(fraction=0.5))  # type: ignore[misc]

    def test_with_params_returns_a_new_unit(self) -> None:
        unit = _Splitter(params=_SplitterParams(fraction=0.5))
        other = unit.with_params(fraction=0.2)
        assert unit.params.fraction == 0.5 and other.params.fraction == 0.2
        assert other != unit
        assert hash(unit) == hash(_Splitter(params=_SplitterParams(fraction=0.5)))
        assert "fraction=0.5" in repr(unit)
        assert unit != 1

    def test_unknown_product_lists_the_names(self) -> None:
        result = _Splitter(params=_SplitterParams(fraction=0.5)).run(FEED)
        with pytest.raises(ValueError, match=r"products: \['first', 'second'\]"):
            result.product("overflow")

    def test_result_arrays_are_read_only(self) -> None:
        result = _Splitter(params=_SplitterParams(fraction=0.5)).run(FEED)
        with pytest.raises(ValueError):
            result.partition["first"][0] = 1.0
        with pytest.raises(TypeError):
            result.quantities["fraction"] = 1.0  # type: ignore[index]

    @pytest.mark.parametrize(
        "mutate, message",
        [
            (lambda d: d.pop("validity"), "missing keys"),
            (lambda d: d.update(extra=1), "unknown keys"),
            (lambda d: d["validity"].update(ok=False), "ok must be true exactly"),
            (lambda d: d.update(products={}), "products must be a non-empty"),
            (lambda d: d.update(products=[]), "products must be a mapping"),
            (lambda d: d["quantities"].update(x="a"), r"quantities\['x'\]"),
            (lambda d: d.update(partition=[1]), "partition must be a mapping"),
            (lambda d: d["validity"].update(issues="x"), "issues must be a list"),
        ],
    )
    def test_result_from_dict_rejects_bad_payloads(self, mutate: Any, message: str) -> None:
        data = _Splitter(params=_SplitterParams(fraction=0.5)).run(FEED).to_dict()
        mutate(data)
        with pytest.raises(ValueError, match=message):
            UnitResult.from_dict(data)

    def test_result_constructor_checks(self) -> None:
        with pytest.raises(ValueError, match=r"products\['a'\] must be a Stream"):
            UnitResult(model_id="x", params={}, products={"a": 1})  # type: ignore[dict-item]
        with pytest.raises(ValueError, match="validity must be"):
            UnitResult(
                model_id="x",
                params={},
                products={"a": FEED},
                validity=None,  # type: ignore[arg-type]
            )
        with pytest.raises(ValueError, match="params and quantities"):
            UnitResult(model_id="x", params=[], products={"a": FEED})  # type: ignore[arg-type]
        with pytest.raises(ValueError, match="issues must hold"):
            ValidityReport(issues=("bad",))  # type: ignore[arg-type]
        assert UnitResult(model_id="x", params={}, products={"a": FEED}) != 1

    @pytest.mark.parametrize(
        "data, message",
        [
            ({"model_id": "nope", "params": {}}, "not a registered unit"),
            ({"model_id": "test.splitter"}, "missing keys"),
            ({"model_id": "test.splitter", "params": {}}, r"missing keys: \['fraction'\]"),
            ({"model_id": "test.splitter", "params": {"fraction": 0.5, "x": 1}}, "unknown"),
            ({"model_id": "test.splitter", "params": {"fraction": 2}}, "fraction must be"),
        ],
    )
    def test_unit_from_dict_rejects_bad_payloads(self, data: Any, message: str) -> None:
        with pytest.raises(ValueError, match=message):
            unit_from_dict(data)

    def test_duplicate_model_id_is_refused(self) -> None:
        with pytest.raises(ValueError, match="already registered"):

            class _Again(_Splitter):
                info = _Splitter.info

    def test_same_name_from_another_package_is_a_duplicate(self) -> None:
        # Same class name and same last module component, but another package: refused.
        namespace = {
            "__module__": "otherpackage.test_base",
            "__qualname__": "_Splitter",
            "info": _Splitter.info,
            "params_type": _SplitterParams,
            "_simulate": _Splitter._simulate,
        }
        with pytest.raises(ValueError, match="already registered by .*_Splitter"):
            type("_Splitter", (Unit,), namespace)

    def test_second_import_of_the_same_module_keeps_the_first_class(self) -> None:
        import importlib.util
        import sys

        from metalurgia.units import registered_units
        from metalurgia.units.classification import partition

        spec = importlib.util.spec_from_file_location("partition_copy", partition.__file__)
        assert spec is not None and spec.loader is not None
        copy = importlib.util.module_from_spec(spec)
        sys.modules["partition_copy"] = copy
        try:
            spec.loader.exec_module(copy)
        finally:
            del sys.modules["partition_copy"]
        registered = registered_units()["classification.partition.plitt"]
        assert registered is partition.PlittClassifier

    def test_model_info(self) -> None:
        with pytest.raises(ValueError, match="maturity must be one of"):
            ModelInfo(model_id="x", name="x", family="x", maturity="N9", sources=(), products=())
        data = _Splitter.info.to_dict()
        assert data["ranges"][0]["high"] == 0.9 and data["products"] == ["first", "second"]

    def test_check_ranges(self) -> None:
        r = ValidityRange(variable="x", low=1.0, high=None, unit="m", source="S")
        assert check_ranges([r], {"x": 1.0}) == []
        assert check_ranges([r], {"y": 0.0}) == []
        (issue,) = check_ranges([r], {"x": 0.5})
        assert "[1, inf]" in issue.message
        assert ValidityIssue.from_dict(issue.to_dict()) == issue
        assert issue.to_dict()["kind"] == "range"

    def test_issue_kind_is_checked(self) -> None:
        fields = {"variable": "x", "value": 1.0, "low": None, "high": None}
        fields.update(source="S", message="m")
        with pytest.raises(ValueError, match="kind must be one of"):
            ValidityIssue(kind="other", **fields)  # type: ignore[arg-type]
        data = ValidityIssue(kind="clipped", **fields).to_dict()  # type: ignore[arg-type]
        del data["kind"]
        with pytest.raises(ValueError, match="missing keys"):
            ValidityIssue.from_dict(data)

    def test_balance_issue_kinds_are_accepted(self) -> None:
        # Decision 015, section 5: the kinds added for the mass balance (H4a).
        assert ISSUE_KINDS == (
            "range",
            "clipped",
            "inconsistent",
            "gross_error",
            "unobservable",
            "model_mismatch",
            "poorly_determined",
        )
        for kind in ISSUE_KINDS[2:]:
            issue = ValidityIssue(
                kind=kind, variable="v", value=1.0, low=None, high=2.0, source="S", message="m"
            )
            assert ValidityIssue.from_dict(issue.to_dict()) == issue
