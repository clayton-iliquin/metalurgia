"""Bond energy, power and operating work index (``metalurgia.calc.comminution``).

Card ``comminution.bond``; also :class:`metalurgia.calc.CalcResult` and the v0.1
functions this entry replaces, which must give the same numbers.
"""

from __future__ import annotations

import dataclasses
import json
import math
import warnings
from collections.abc import Callable
from typing import Any

import pytest
from hypothesis import given
from hypothesis import strategies as st

import metalurgia
from metalurgia import ModelRangeWarning
from metalurgia.calc import (
    BOND_INFO,
    CalcResult,
    bond_power_kw,
    bond_specific_energy,
    operating_work_index,
    specific_energy_kwht,
    work_index_efficiency_ratio,
)
from metalurgia.units import ValidityIssue, ValidityReport

work_indices = st.floats(min_value=3, max_value=30)
feeds = st.floats(min_value=200, max_value=20_000)
fractions = st.floats(min_value=0.01, max_value=0.9)
flows = st.floats(min_value=1, max_value=5000)
powers = st.floats(min_value=10, max_value=30_000)
sds = st.floats(min_value=0, max_value=5)

Function = Callable[..., CalcResult]


def _quiet(function: Function, **kwargs: Any) -> CalcResult:
    return function(**kwargs, warn=False)


def _assert_derivatives(function: Function, kwargs: dict[str, float]) -> None:
    """The derivatives equal central finite differences, and sd² is Σ variance terms."""
    result = _quiet(function, **kwargs)
    assert set(result.derivatives) <= set(kwargs)
    for name, derivative in result.derivatives.items():
        h = 1e-6 * kwargs[name]
        up = _quiet(function, **{**kwargs, name: kwargs[name] + h}).value
        down = _quiet(function, **{**kwargs, name: kwargs[name] - h}).value
        assert derivative == pytest.approx((up - down) / (2 * h), rel=1e-5, abs=1e-12)
    assert result.sd**2 == pytest.approx(math.fsum(result.variance_terms.values()), rel=1e-12)


# ------------------------------------------------------------------------------ reference
@pytest.mark.reference
class TestReference:
    def test_wills2016_example_7_2_ball_mill_power(self) -> None:
        # WILLS2016 Ex. 7.2 (p. 163): F80 600 um, P80 110 um, Wi 10.5 kWh/t, 150 t/h:
        # W = 5.72 kWh/t and P = 859 kW, inside every range (no warning).
        with warnings.catch_warnings():
            warnings.simplefilter("error", ModelRangeWarning)
            w = bond_specific_energy(work_index_kwht=10.5, f80_um=600, p80_um=110)
            p = bond_power_kw(work_index_kwht=10.5, f80_um=600, p80_um=110, throughput_tph=150)
        assert w.value == pytest.approx(5.72, abs=0.005)
        assert p.value == pytest.approx(859, abs=0.5)
        assert w.validity.ok and p.validity.ok
        assert (w.quantity, p.quantity) == ("specific_energy_kwht", "power_kw")
        assert w.model_id == p.model_id == "comminution.bond"

    def test_wills2016_example_5_2_operating_work_index_warns(self) -> None:
        # WILLS2016 Ex. 5.2 (p. 119), a SAG-ball circuit: F80 165 000 um, P80 125 um,
        # W 14.6 kWh/t gives Wio 16.8 kWh/t. The feed is far coarser than the optimum
        # ball-mill feed: a range warning, not an error.
        with pytest.warns(ModelRangeWarning, match="comminution.bond: f80_to_optimum_ratio"):
            wio = operating_work_index(
                power_kw=14.6, throughput_tph=1.0, f80_um=165_000, p80_um=125
            )
        assert wio.value == pytest.approx(16.8, abs=0.05)
        assert [i.variable for i in wio.validity.issues] == ["f80_to_optimum_ratio"]
        issue = wio.validity.issues[0]
        assert (issue.kind, issue.high, issue.source) == ("range", 1.0, "KING2001")
        # The optimum feed size is taken at Wio: F0 = 4000 sqrt(14.3/Wio) um.
        assert issue.value == pytest.approx(165_000 / (4000 * math.sqrt(14.3 / wio.value)))

    def test_wills2016_example_5_2_standard_energy_and_ratio(self) -> None:
        # (b) rod Wi 14.5 kWh/t to the rod test product 1050 um: 4.1 kWh/t; ball Wi 13.8
        # kWh/t from 1050 to 125 um: 8.1 kWh/t; total 12.2 kWh/t. (c) combined Wi 14.0
        # kWh/t and Wilab:Wio = 14.0/16.8 = 0.83.
        with pytest.warns(ModelRangeWarning, match="f80_to_optimum_ratio"):
            rod = bond_specific_energy(work_index_kwht=14.5, f80_um=165_000, p80_um=1050)
        with warnings.catch_warnings():
            warnings.simplefilter("error", ModelRangeWarning)
            ball = bond_specific_energy(work_index_kwht=13.8, f80_um=1050, p80_um=125)
        assert rod.value == pytest.approx(4.1, abs=0.05)
        assert ball.value == pytest.approx(8.1, abs=0.05)
        assert rod.value + ball.value == pytest.approx(12.2, abs=0.05)
        combined = operating_work_index(
            power_kw=12.2, throughput_tph=1.0, f80_um=165_000, p80_um=125, warn=False
        )
        assert combined.value == pytest.approx(14.0, abs=0.05)
        ratio = work_index_efficiency_ratio(work_index_kwht=14.0, operating_work_index_kwht=16.8)
        assert ratio.value == pytest.approx(0.83, abs=0.005)
        assert ratio.validity.ok and ratio.quantity == "work_index_efficiency_ratio"


# ------------------------------------------------------------------------------ invariants
@pytest.mark.invariants
class TestInvariants:
    @given(wi=work_indices, f80=feeds, frac=fractions, t=flows, s1=sds, s2=sds, s3=sds, s4=sds)
    def test_energy_and_power_derivatives(
        self,
        wi: float,
        f80: float,
        frac: float,
        t: float,
        s1: float,
        s2: float,
        s3: float,
        s4: float,
    ) -> None:
        base = {"work_index_kwht": wi, "f80_um": f80, "p80_um": frac * f80}
        sd = {"sd_work_index_kwht": s1, "sd_f80_um": s2, "sd_p80_um": s3}
        _assert_derivatives(bond_specific_energy, base)
        _assert_derivatives(bond_power_kw, {**base, "throughput_tph": t})
        w = bond_specific_energy(**base, **sd, warn=False)
        p = bond_power_kw(**base, throughput_tph=t, **sd, sd_throughput_tph=s4, warn=False)
        assert p.value == pytest.approx(w.value * t, rel=1e-12)
        assert p.validity == w.validity
        assert list(p.derivatives) == [*base, "throughput_tph"]
        assert w.sd**2 == pytest.approx(
            sum((w.derivatives[k] * s) ** 2 for k, s in zip(base, (s1, s2, s3))), rel=1e-9
        )

    @given(p=powers, t=flows, f80=feeds, frac=fractions)
    def test_operating_work_index_inverts_bond(
        self, p: float, t: float, f80: float, frac: float
    ) -> None:
        kwargs = {"power_kw": p, "throughput_tph": t, "f80_um": f80, "p80_um": frac * f80}
        _assert_derivatives(operating_work_index, kwargs)
        _assert_derivatives(specific_energy_kwht, {"power_kw": p, "throughput_tph": t})
        wio = _quiet(operating_work_index, **kwargs)
        back = _quiet(
            bond_specific_energy, work_index_kwht=wio.value, f80_um=f80, p80_um=frac * f80
        )
        assert back.value == pytest.approx(p / t, rel=1e-12)
        assert back.validity == wio.validity

    @given(wi=work_indices, wio=work_indices, s1=sds, s2=sds)
    def test_ratio_derivatives(self, wi: float, wio: float, s1: float, s2: float) -> None:
        kwargs = {"work_index_kwht": wi, "operating_work_index_kwht": wio}
        _assert_derivatives(work_index_efficiency_ratio, kwargs)
        r = work_index_efficiency_ratio(
            **kwargs, sd_work_index_kwht=s1, sd_operating_work_index_kwht=s2
        )
        assert r.value == pytest.approx(wi / wio, rel=1e-12)
        assert r.sd == pytest.approx(math.hypot(s1 / wio, wi * s2 / wio**2), rel=1e-9)

    @given(wi=work_indices, f80=feeds, frac=fractions, s=sds)
    def test_json_round_trip(self, wi: float, f80: float, frac: float, s: float) -> None:
        r = bond_specific_energy(
            work_index_kwht=wi, f80_um=f80, p80_um=frac * f80, sd_f80_um=s, warn=False
        )
        data = json.loads(json.dumps(r.to_dict(), allow_nan=False))
        assert CalcResult.from_dict(data) == r

    @given(wi=work_indices, f80=feeds, frac=fractions, t=flows, p=powers)
    def test_v01_functions_give_the_same_values(
        self, wi: float, f80: float, frac: float, t: float, p: float
    ) -> None:
        p80 = frac * f80
        bond = {"work_index_kwht": wi, "f80_um": f80, "p80_um": p80}
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", DeprecationWarning)
            old = (
                metalurgia.bond_specific_energy(wi, f80, p80),
                metalurgia.bond_mill_power(wi, f80, p80, t),
                metalurgia.specific_energy_from_power(p, t),
                metalurgia.operating_work_index(p, t, f80, p80),
                metalurgia.wi_efficiency_ratio(wi, p / t),
            )
        new = (
            _quiet(bond_specific_energy, **bond).value,
            _quiet(bond_power_kw, **bond, throughput_tph=t).value,
            specific_energy_kwht(power_kw=p, throughput_tph=t).value,
            _quiet(operating_work_index, power_kw=p, throughput_tph=t, f80_um=f80, p80_um=p80),
            work_index_efficiency_ratio(work_index_kwht=wi, operating_work_index_kwht=p / t),
        )
        assert old[:3] == pytest.approx(new[:3], rel=1e-12)
        assert old[3] == pytest.approx(new[3].value, rel=1e-12)
        assert old[4] == pytest.approx(new[4].value, rel=1e-12)


# ------------------------------------------------------------------------------- validity
@pytest.mark.validity
class TestValidity:
    def test_ranges_are_declared_on_derived_variables(self) -> None:
        ranges = {r.variable: (r.low, r.high, r.source) for r in BOND_INFO.ranges}
        assert ranges == {
            "p80_um": (75.0, None, "NAPIER1996"),
            "reduction_ratio": (3.0, None, "KING2001"),
            "f80_to_optimum_ratio": (None, 1.0, "KING2001"),
        }

    def test_one_warning_gathers_every_issue_and_points_at_the_caller(self) -> None:
        # Wi 10 000 kWh/t gives F0 = 4000 sqrt(14.3/10 000) = 151 um.
        kwargs = {"work_index_kwht": 10_000.0, "f80_um": 200.0, "p80_um": 70.0}
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            r = bond_specific_energy(**kwargs)
            bond_power_kw(**kwargs, throughput_tph=10.0)
            operating_work_index(power_kw=1e5, throughput_tph=1.0, f80_um=200.0, p80_um=70.0)
        assert len(caught) == 3
        for warning in caught:
            assert issubclass(warning.category, ModelRangeWarning)
            assert warning.filename == __file__
            assert str(warning.message).startswith("comminution.bond: p80_um = 70 µm")
        assert [i.variable for i in r.validity.issues] == [
            "p80_um",
            "reduction_ratio",
            "f80_to_optimum_ratio",
        ]
        assert r.value > 0

    def test_warn_false_keeps_the_report(self) -> None:
        kwargs = {"work_index_kwht": 12.0, "f80_um": 8000.0, "p80_um": 50.0}
        with warnings.catch_warnings():
            warnings.simplefilter("error", ModelRangeWarning)
            quiet = bond_specific_energy(**kwargs, warn=False)
        with pytest.warns(ModelRangeWarning):
            loud = bond_specific_energy(**kwargs)
        assert quiet == loud and not quiet.validity.ok

    def test_edges_are_inside(self) -> None:
        # Bounds are inclusive: P80 75 um, F80/P80 = 3 and F80 = F0 give no issue.
        f0 = 4000 * math.sqrt(14.3 / 14.3)
        with warnings.catch_warnings():
            warnings.simplefilter("error", ModelRangeWarning)
            r = bond_specific_energy(work_index_kwht=14.3, f80_um=f0, p80_um=75.0)
            s = bond_specific_energy(work_index_kwht=14.3, f80_um=300.0, p80_um=100.0)
        assert r.validity.ok and s.validity.ok

    @pytest.mark.parametrize(
        ("function", "kwargs", "message"),
        [
            (bond_specific_energy, {"work_index_kwht": 0}, "work_index_kwht must be > 0"),
            (bond_specific_energy, {"f80_um": -1}, "f80_um must be > 0"),
            (bond_specific_energy, {"p80_um": 0}, "p80_um must be > 0"),
            (bond_specific_energy, {"p80_um": 2000}, "p80_um must be smaller than f80_um"),
            (bond_specific_energy, {"p80_um": 1000}, "p80_um must be smaller than f80_um"),
            (bond_specific_energy, {"f80_um": math.nan}, "f80_um must be finite"),
            (bond_specific_energy, {"sd_p80_um": -1}, "sd_p80_um must be >= 0"),
            (bond_specific_energy, {"warn": 1}, "warn must be True or False"),
            (bond_power_kw, {"throughput_tph": 0}, "throughput_tph must be > 0"),
            (bond_power_kw, {"sd_throughput_tph": -1}, "sd_throughput_tph must be >= 0"),
            (specific_energy_kwht, {"power_kw": 0}, "power_kw must be > 0"),
            (specific_energy_kwht, {"throughput_tph": -5}, "throughput_tph must be > 0"),
            (operating_work_index, {"p80_um": 1000}, "p80_um must be smaller than f80_um"),
            (operating_work_index, {"sd_power_kw": -1}, "sd_power_kw must be >= 0"),
            (operating_work_index, {"warn": "no"}, "warn must be True or False"),
            (
                work_index_efficiency_ratio,
                {"operating_work_index_kwht": 0},
                "operating_work_index_kwht must be > 0",
            ),
            (work_index_efficiency_ratio, {"warn": None}, "warn must be True or False"),
        ],
    )
    def test_impossible_inputs_raise(
        self, function: Function, kwargs: dict[str, Any], message: str
    ) -> None:
        valid = {
            bond_specific_energy: {"work_index_kwht": 12, "f80_um": 1000, "p80_um": 150},
            bond_power_kw: {
                "work_index_kwht": 12,
                "f80_um": 1000,
                "p80_um": 150,
                "throughput_tph": 100,
            },
            specific_energy_kwht: {"power_kw": 1000, "throughput_tph": 100},
            operating_work_index: {
                "power_kw": 1000,
                "throughput_tph": 100,
                "f80_um": 1000,
                "p80_um": 150,
            },
            work_index_efficiency_ratio: {"work_index_kwht": 12, "operating_work_index_kwht": 14},
        }[function]
        with pytest.raises(ValueError, match=message):
            function(**{**valid, **kwargs})


@pytest.mark.validity
class TestCalcResult:
    @staticmethod
    def _data() -> dict[str, Any]:
        r = bond_specific_energy(
            work_index_kwht=12, f80_um=8000, p80_um=50, sd_p80_um=1.0, warn=False
        )
        return r.to_dict()

    def test_round_trip_keeps_the_issues(self) -> None:
        data = self._data()
        assert data["validity"]["ok"] is False
        rebuilt = CalcResult.from_dict(data)
        assert rebuilt.to_dict() == data
        assert isinstance(rebuilt.validity.issues[0], ValidityIssue)
        assert list(rebuilt.derivatives) == ["work_index_kwht", "f80_um", "p80_um"]

    def test_mappings_are_read_only_and_the_result_unhashable(self) -> None:
        r = CalcResult.from_dict(self._data())
        with pytest.raises(TypeError):
            r.derivatives["f80_um"] = 0.0  # type: ignore[index]
        with pytest.raises(TypeError):
            hash(r)

    @pytest.mark.parametrize(
        ("change", "message"),
        [
            ({"extra": 1}, "calc result has unknown keys"),
            ({"model_id": ""}, "model_id must be a non-empty string"),
            ({"quantity": 3}, "quantity must be a non-empty string"),
            ({"value": math.inf}, "value must be finite"),
            ({"sd": -0.1}, "sd must be >= 0"),
            ({"derivatives": [1.0]}, "derivatives must be a mapping"),
            ({"derivatives": {"": 1.0}}, "derivatives key must be a non-empty string"),
            ({"variance_terms": {"x": 1.0}}, "variance_terms must name the arguments"),
            ({"validity": {"ok": True}}, "validity is missing keys"),
        ],
    )
    def test_from_dict_checks(self, change: dict[str, Any], message: str) -> None:
        with pytest.raises(ValueError, match=message):
            CalcResult.from_dict({**self._data(), **change})

    def test_negative_variance_term_and_wrong_validity(self) -> None:
        data = self._data()
        terms = {**data["variance_terms"], "p80_um": -1.0}
        with pytest.raises(ValueError, match=r"variance_terms\.p80_um must be >= 0"):
            CalcResult.from_dict({**data, "variance_terms": terms})
        clean = CalcResult.from_dict({**data, "validity": {"ok": True, "issues": []}})
        assert clean.validity == ValidityReport()
        with pytest.raises(ValueError, match="validity must be a ValidityReport"):
            dataclasses.replace(clean, validity=None)

    def test_variance_terms_must_add_up_to_sd_squared(self) -> None:
        data = self._data()
        assert data["sd"] > 0
        for sd in (0.0, data["sd"] * (1 + 1e-6)):
            with pytest.raises(ValueError, match="variance_terms must add up to sd²"):
                CalcResult.from_dict({**data, "sd": sd})
        # The rounding of the square root is inside the tolerance.
        rebuilt = CalcResult.from_dict({**data, "sd": data["sd"] * (1 + 1e-12)})
        assert rebuilt.sd == pytest.approx(data["sd"], rel=1e-12)
        zero = {name: 0.0 for name in data["variance_terms"]}
        assert CalcResult.from_dict({**data, "sd": 0.0, "variance_terms": zero}).sd == 0.0


# --------------------------------------------------------------------------------- oracle
@pytest.mark.oracle(tool="molycop", model_id="comminution.bond")
class TestOracle:
    """Moly-Cop ``Bond_s Law`` workbooks (values only; ROADMAP 4.2).

    ``Bond_Op. Work Index`` (``MC3-Bond-OpWI-*``): specific energy and operating work
    index from power, throughput, F80 and P80. ``Bond_Mill Sizing``
    (``MC3-Bond-Sizing-*``): specific energy and power for a design throughput.
    ``Bond_Mill Throughput`` (``MC3-Bond-Throughput-001``): the throughput a power
    allows, checked as the power and the specific energy of that throughput.
    """

    def test_case(self, oracle_case: dict[str, Any]) -> None:
        i, e = oracle_case["inputs"], oracle_case["expected"]
        rel = oracle_case["tolerances"]["rel"]
        bond = {k: i[k] for k in ("f80_um", "p80_um")}
        if "OpWI" in oracle_case["id"]:
            flow = {"power_kw": i["power_kw"], "throughput_tph": i["throughput_tph"]}
            w = specific_energy_kwht(**flow)
            wio = operating_work_index(**flow, **bond)
            assert w.value == pytest.approx(e["specific_energy_kwht"], rel=rel)
            assert wio.value == pytest.approx(e["operating_work_index_kwht"], rel=rel)
            assert wio.validity.ok  # the edge cases -002 and -003 are inside
            return
        w = bond_specific_energy(work_index_kwht=i["work_index_kwht"], **bond, warn=False)
        assert w.value == pytest.approx(e["specific_energy_kwht"], rel=rel)
        if "Sizing" in oracle_case["id"]:
            p = bond_power_kw(
                work_index_kwht=i["work_index_kwht"],
                **bond,
                throughput_tph=i["throughput_tph"],
                warn=False,
            )
            assert p.value == pytest.approx(e["power_kw"], rel=rel)
            # The base case feed is coarser than the optimum feed size (F80/F0 = 1.44).
            beyond = [x.variable for x in p.validity.issues] == ["f80_to_optimum_ratio"]
            assert beyond is oracle_case["id"].endswith("-001")
            return
        p = bond_power_kw(
            work_index_kwht=i["work_index_kwht"],
            **bond,
            throughput_tph=e["throughput_tph"],
            warn=False,
        )
        assert p.value == pytest.approx(i["power_kw"], rel=rel)
        t = specific_energy_kwht(power_kw=i["power_kw"], throughput_tph=e["throughput_tph"])
        assert t.value == pytest.approx(e["specific_energy_kwht"], rel=rel)
