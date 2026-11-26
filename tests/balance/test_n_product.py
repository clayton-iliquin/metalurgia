"""N-product balance (``metalurgia.balance.n_product``), card ``balance.n_product``.

No registered source prints a worked example with three or more products and a tail
assay (see the card), so the reference layer runs the published two-product examples
through ``n_product_balance`` at N = 2; N >= 3 is checked by closure, by finite
differences of the sd and by agreement with ``reconcile`` on non-redundant data, and a
Cu-Pb-Zn case (unpublished assay data, regression only) freezes its numbers. The v0.1
functions it replaces must give the same numbers.
"""

from __future__ import annotations

import json
import warnings
from typing import Any

import numpy as np
import pytest
from hypothesis import assume, given
from hypothesis import strategies as st

from metalurgia import balance_1_concentrate, balance_2_concentrates, balance_3_concentrates
from metalurgia.balance import (
    NProductBalance,
    Survey,
    Value,
    n_product_balance,
    reconcile,
    two_product_recovery,
    two_product_split,
)

values = st.floats(min_value=0.01, max_value=100)
sds = st.floats(min_value=0, max_value=5)

# A consistent three-product node (Cu-Zn, assays in %): splits 0.03, 0.05 and 0.92.
CONCS3 = {"Cu_conc": {"Cu": 25.0, "Zn": 4.0}, "Zn_conc": {"Cu": 0.5, "Zn": 50.0}}
TAIL3 = {"Cu": 0.1, "Zn": 0.3}
SPLITS3 = {"Cu_conc": 0.03, "Zn_conc": 0.05, "tail": 0.92}
# A consistent four-product node (Cu-Pb-Zn, assays in %): splits 0.02, 0.03, 0.06, 0.89.
CONCS4 = {
    "Cu": {"Cu": 28.0, "Pb": 3.0, "Zn": 5.0},
    "Pb": {"Cu": 1.5, "Pb": 60.0, "Zn": 6.0},
    "Zn": {"Cu": 0.8, "Pb": 1.2, "Zn": 52.0},
}
TAIL4 = {"Cu": 0.08, "Pb": 0.3, "Zn": 0.4}
SPLITS4 = {"Cu": 0.02, "Pb": 0.03, "Zn": 0.06, "tail": 0.89}


def feed_of(
    concentrates: dict[str, dict[str, float]], tail: dict[str, float], splits: dict[str, float]
) -> dict[str, float]:
    """The feed that closes the balance of ``splits``."""
    products = {**concentrates, "tail": tail}
    return {c: sum(splits[k] * products[k][c] for k in products) for c in tail}


def inputs(n: int) -> dict[str, Any]:
    concs, tail, splits = (CONCS3, TAIL3, SPLITS3) if n == 3 else (CONCS4, TAIL4, SPLITS4)
    return {"feed": feed_of(concs, tail, splits), "concentrates": concs, "tail": tail}


@st.composite
def nodes(draw: st.DrawFn, n: int) -> tuple[dict[str, Any], list[float]]:
    """A random consistent node with ``n`` products and ``n - 1`` components."""
    weights = [draw(st.floats(min_value=0.05, max_value=1.0)) for _ in range(n)]
    splits = [w / sum(weights) for w in weights]
    components = [f"e{j}" for j in range(n - 1)]
    rows = [{c: draw(values) for c in components} for _ in range(n)]
    concentrates = {f"c{k}": rows[k] for k in range(n - 1)}
    tail = rows[-1]
    feed = {c: sum(s * row[c] for s, row in zip(splits, rows)) for c in components}
    return {"feed": feed, "concentrates": concentrates, "tail": tail}, splits


def well_posed(args: dict[str, Any]) -> bool:
    rows = [*args["concentrates"].values(), args["tail"]]
    a = np.vstack([np.ones(len(rows)), np.array([list(r.values()) for r in rows]).T])
    return bool(np.linalg.cond(a) < 1e4)


def value_at(args: dict[str, Any], where: tuple[str, ...]) -> float:
    table = args
    for key in where:
        table = table[key]
    return float(table)  # type: ignore[arg-type]


def perturbed(args: dict[str, Any], where: tuple[str, ...], h: float) -> dict[str, Any]:
    new = json.loads(json.dumps(args))
    table = new
    for key in where[:-1]:
        table = table[key]
    table[where[-1]] += h
    return new


def every_input(args: dict[str, Any]) -> list[tuple[str, ...]]:
    paths = [("feed", c) for c in args["feed"]]
    paths += [("concentrates", k, c) for k in args["concentrates"] for c in args["feed"]]
    return paths + [("tail", c) for c in args["feed"]]


def sd_args(args: dict[str, Any], where: tuple[str, ...], sd: float) -> dict[str, Any]:
    """``sd_*`` arguments with ``sd`` on the input at ``where`` and 0 elsewhere."""
    zero = {c: 0.0 for c in args["feed"]}
    sd_feed, sd_tail = dict(zero), dict(zero)
    sd_concs = {k: dict(zero) for k in args["concentrates"]}
    if where[0] == "feed":
        sd_feed[where[1]] = sd
    elif where[0] == "tail":
        sd_tail[where[1]] = sd
    else:
        sd_concs[where[1]][where[2]] = sd
    return {"sd_feed": sd_feed, "sd_concentrates": sd_concs, "sd_tail": sd_tail}


@pytest.mark.invariants
class TestInvariants:
    @pytest.mark.parametrize("n", [2, 3, 4])
    @given(data=st.data())
    def test_splits_and_recoveries_close_the_balance(self, n: int, data: st.DataObject) -> None:
        args, splits = data.draw(nodes(n))
        assume(well_posed(args))
        b = n_product_balance(**args)
        got = [v.value for v in b.splits.values()]
        assert got == pytest.approx(splits, rel=1e-9, abs=1e-12)
        assert sum(got) == pytest.approx(1.0, rel=1e-12)  # type: ignore[arg-type]
        products = [*args["concentrates"].values(), args["tail"]]
        for c, f in args["feed"].items():
            total = sum(r[c].value for r in b.recoveries.values())  # type: ignore[misc]
            assert total == pytest.approx(1.0, rel=1e-9)
            for (name, rec), row, s in zip(b.recoveries.items(), products, got):
                assert rec[c].value == pytest.approx(s * row[c] / f, rel=1e-12), name  # type: ignore[operator]
        assert all(v.sd == 0 for v in b.splits.values())

    @pytest.mark.parametrize("n", [3, 4])
    def test_sd_matches_finite_differences(self, n: int) -> None:
        # With an sd of 1 on one input only, each sd is |d(output)/d(input)|.
        args = inputs(n)
        for where in every_input(args):
            h = 1e-6 * max(abs(value_at(args, where)), 1.0)
            up = n_product_balance(**perturbed(args, where, h))
            down = n_product_balance(**perturbed(args, where, -h))
            b = n_product_balance(**args, **sd_args(args, where, 1.0))
            for k in b.splits:
                numeric = (up.splits[k].value - down.splits[k].value) / (2 * h)  # type: ignore[operator]
                assert b.splits[k].sd == pytest.approx(abs(numeric), rel=1e-5, abs=1e-9), (where, k)
                for c in args["feed"]:
                    r_up = up.recoveries[k][c].value
                    r_down = down.recoveries[k][c].value
                    numeric = (r_up - r_down) / (2 * h)  # type: ignore[operator]
                    got = b.recoveries[k][c].sd
                    assert got == pytest.approx(abs(numeric), rel=1e-5, abs=1e-9), (where, k, c)

    @pytest.mark.parametrize("n", [3, 4])
    def test_sd_adds_the_terms_in_quadrature(self, n: int) -> None:
        args = inputs(n)
        one = {w: n_product_balance(**args, **sd_args(args, w, 0.1)) for w in every_input(args)}
        sd_feed = {c: 0.1 for c in args["feed"]}
        sd_concs = {k: dict(sd_feed) for k in args["concentrates"]}
        b = n_product_balance(**args, sd_feed=sd_feed, sd_concentrates=sd_concs, sd_tail=sd_feed)
        for k, value in b.splits.items():
            expected = np.sqrt(sum(r.splits[k].sd ** 2 for r in one.values()))  # type: ignore[operator]
            assert value.sd == pytest.approx(expected, rel=1e-12)

    @given(data=st.data(), k=st.floats(min_value=1e-3, max_value=1e4))
    def test_results_do_not_depend_on_the_unit(self, data: st.DataObject, k: float) -> None:
        # Scaling one component (values and sd) on every stream changes nothing.
        args, _ = data.draw(nodes(3))
        assume(well_posed(args))
        sd = {"sd_feed": {c: 0.01 * v for c, v in args["feed"].items()}}
        base = n_product_balance(**args, **sd)
        scaled = json.loads(json.dumps({**args, **sd}))
        for table in (scaled["feed"], scaled["tail"], scaled["sd_feed"]):
            table["e0"] *= k
        for row in scaled["concentrates"].values():
            row["e0"] *= k
        other = n_product_balance(**scaled)
        for name in base.splits:
            assert other.splits[name].value == pytest.approx(base.splits[name].value, rel=1e-6)
            assert other.splits[name].sd == pytest.approx(base.splits[name].sd, rel=1e-6)

    @given(f=values, c=values, t=values, sf=sds, sc=sds, st_=sds)
    def test_two_products_equal_the_two_product_balance(
        self, f: float, c: float, t: float, sf: float, sc: float, st_: float
    ) -> None:
        assume(abs(c - t) > 1e-3)
        b = n_product_balance(
            feed={"x": f},
            concentrates={"conc": {"x": c}},
            tail={"x": t},
            sd_feed={"x": sf},
            sd_concentrates={"conc": {"x": sc}},
            sd_tail={"x": st_},
        )
        sds_ = {"sd_feed": sf, "sd_concentrate": sc, "sd_tail": st_}
        split = two_product_split(feed=f, concentrate=c, tail=t, **sds_)
        recovery = two_product_recovery(feed=f, concentrate=c, tail=t, **sds_)
        assert b.splits["conc"].value == pytest.approx(split.value, rel=1e-9, abs=1e-12)
        assert b.splits["conc"].sd == pytest.approx(split.sd, rel=1e-9, abs=1e-12)
        assert b.splits["tail"].sd == pytest.approx(split.sd, rel=1e-9, abs=1e-12)
        r = b.recoveries["conc"]["x"]
        assert r.value == pytest.approx(recovery.value, rel=1e-9, abs=1e-12)
        assert r.sd == pytest.approx(recovery.sd, rel=1e-9, abs=1e-12)

    def test_order_of_the_concentrates_does_not_matter(self) -> None:
        args = inputs(4)
        b = n_product_balance(**args)
        reordered = dict(reversed(list(args["concentrates"].items())))
        other = n_product_balance(**{**args, "concentrates": reordered})
        assert list(other.splits) == [*reordered, "tail"]
        for name, value in b.splits.items():
            assert other.splits[name].value == pytest.approx(value.value, rel=1e-12)


@pytest.mark.invariants
class TestAgreesWithReconcile:
    """On non-redundant data (one node, N - 1 components) ``reconcile`` adjusts nothing
    and gives the same splits, recoveries and first-order sd."""

    @pytest.mark.parametrize("n", [3, 4])
    def test_same_splits_and_zero_adjustments(self, n: int) -> None:
        args = inputs(n)
        rel = 0.02
        products = {**args["concentrates"], "tail": args["tail"]}
        streams = {"feed": args["feed"], **products}
        survey = Survey.from_dict(
            {
                "schema_version": 1,
                "name": "n-product",
                "solids_density_tm3": 2.7,
                "elements": {c: "%" for c in args["feed"]},
                "basis": {"stream": "feed", "solids_tph": 1.0},
                "streams": [
                    {
                        "id": sid,
                        "assays": {c: {"value": v, "sd": rel * v} for c, v in assays.items()},
                    }
                    for sid, assays in streams.items()
                ],
                "nodes": [{"id": "n", "inputs": ["feed"], "outputs": list(products)}],
            }
        )
        r = reconcile(survey)
        assert r.dof == 0
        b = n_product_balance(
            **args,
            sd_feed={c: rel * v for c, v in args["feed"].items()},
            sd_concentrates={
                k: {c: rel * v for c, v in row.items()} for k, row in args["concentrates"].items()
            },
            sd_tail={c: rel * v for c, v in args["tail"].items()},
        )
        node = r.node("n")
        for k in products:
            assert node.solids_split_frac[k].value == pytest.approx(b.splits[k].value, rel=1e-6)
            assert node.solids_split_frac[k].sd == pytest.approx(b.splits[k].sd, rel=1e-4)
            for c in args["feed"]:
                expected = b.recoveries[k][c]
                got = node.recovery_frac[c][k]
                assert got.value == pytest.approx(expected.value, rel=1e-6)
                assert got.sd == pytest.approx(expected.sd, rel=1e-4)
        for sid, assays in streams.items():
            for c in assays:
                m = r.measurement(f"{sid}.assays.{c}")
                assert m.adjustment == pytest.approx(0, abs=1e-9 * assays[c])


@pytest.mark.reference
class TestReference:
    """Published two-product examples, through ``n_product_balance`` at N = 2."""

    @staticmethod
    def two(f: float, c: float, t: float, sd: tuple[float, float, float] = (0, 0, 0)) -> Any:
        b = n_product_balance(
            feed={"x": f},
            concentrates={"c": {"x": c}},
            tail={"x": t},
            sd_feed={"x": sd[0]},
            sd_concentrates={"c": {"x": sd[1]}},
            sd_tail={"x": sd[2]},
        )
        return b.splits["c"], b.recoveries["c"]["x"]

    def test_wills2016_example_3_8(self) -> None:
        # WILLS2016 Ex. 3.8 (p. 70): Zn split 0.067 and Zn recovery 0.884.
        split, recovery = self.two(3.93, 52.07, 0.49)
        assert split.value == pytest.approx(0.067, abs=5e-4)
        assert recovery.value == pytest.approx(0.884, abs=5e-4)

    def test_wills2016_table_3_2_zn_and_fe_rows(self) -> None:
        # WILLS2016 Table 3.2 (p. 72): split from Zn 6.7 / 93.3 %, from Fe -96.2 / 196.2 %
        # (not clipped). The Cu row is a book erratum (see the two-product card).
        for (f, c, t), conc in {(3.93, 52.07, 0.49): 6.7, (11.57, 14.67, 13.09): -96.2}.items():
            split, _ = self.two(f, c, t)
            assert 100 * split.value == pytest.approx(conc, abs=0.05)

    def test_wills2016_example_3_19(self) -> None:
        # WILLS2016 Ex. 3.19 (pp. 86-87), 5 % relative sd on each assay (fractions):
        # (a) R = 85.6 %, sigma_R = 0.01046 (truncated); (b) sigma_R = 0.102.
        _, a = self.two(0.02, 0.40, 0.003, (0.001, 0.02, 0.00015))
        assert a.value == pytest.approx(0.856, abs=5e-4)
        assert a.sd == pytest.approx(0.01046, abs=1e-5)
        _, b = self.two(0.02, 0.022, 0.013, (0.001, 0.0011, 0.00065))
        assert b.sd == pytest.approx(0.102, abs=5e-4)

    @pytest.mark.parametrize(
        ("assays", "sd", "sd_pct"),
        [
            ((0.4, 21, 0.15), (0.013, 0.13, 0.006), 1.93),  # Cu (%)
            ((1, 50, 0.3), (0.035, 0.92, 0.013), 1.67),  # Au (g/t)
        ],
    )
    def test_napier2014_example_3_10(
        self, assays: tuple[float, float, float], sd: tuple[float, float, float], sd_pct: float
    ) -> None:
        # NAPIER2014 Ex. 3.10 (pp. 97-98), Eqs 3.34-3.36: sd of the recovery.
        _, recovery = self.two(*assays, sd)
        assert 100 * recovery.sd == pytest.approx(sd_pct, abs=0.005)

    def test_napier2014_example_3_13_yield(self) -> None:
        # NAPIER2014 Ex. 3.13 (p. 105): spiral yield from Sn, 76.7 % +/- 4.3 %.
        split, _ = self.two(0.92, 0.99, 0.69, (0.01, 0.01, 0.01))
        assert 100 * split.value == pytest.approx(76.7, abs=0.05)
        assert 100 * split.sd == pytest.approx(4.3, abs=0.05)


@pytest.mark.reference
class TestReplacesV01:
    """``balance_1/2/3_concentrate(s)``: dry tonnages are splits times the dry feed and
    their distributions (%) are the recoveries."""

    @staticmethod
    def check(old: Any, new: NProductBalance, feed_dry: float, elements: list[str]) -> None:
        assert old.feed_tons_dry == pytest.approx(feed_dry, rel=1e-12)
        for stream, name in zip(old.streams[1:], new.splits):
            split = new.splits[name].value
            assert stream.mass_tons == pytest.approx(split * feed_dry, rel=1e-9, abs=1e-9)
            for e in elements:
                rec = new.recoveries[name][e].value
                assert stream.distributions[e] == pytest.approx(100 * rec, rel=1e-9, abs=1e-9)

    @given(data=st.data(), wet=st.floats(1, 1e4), moisture=st.floats(0, 20))
    def test_same_numbers(self, data: st.DataObject, wet: float, moisture: float) -> None:
        legacy = {2: balance_1_concentrate, 3: balance_2_concentrates, 4: balance_3_concentrates}
        for n, function in legacy.items():
            args, _ = data.draw(nodes(n))
            assume(well_posed(args))
            elements = list(args["feed"])
            rows = [*args["concentrates"].values(), args["tail"]]
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", DeprecationWarning)
                if n == 2:
                    old = function(
                        wet,
                        feed_humidity=moisture,
                        element=elements[0],
                        feed_assay=args["feed"][elements[0]],
                        concentrate_assay=rows[0][elements[0]],
                        tail_assay=rows[1][elements[0]],
                    )
                else:
                    names = ["conc1_assays", "conc2_assays", "conc3_assays"][: n - 1]
                    old = function(
                        wet,
                        feed_humidity=moisture,
                        elements=tuple(elements),
                        feed_assays=tuple(args["feed"].values()),
                        tail_assays=tuple(rows[-1].values()),
                        **{k: tuple(r.values()) for k, r in zip(names, rows)},
                    )
            new = n_product_balance(**args)
            self.check(old, new, wet * (1 - moisture / 100), elements)


@pytest.mark.regression
class TestRegression:
    """A Cu-Pb-Zn case (four products, assays in %, 4000 t dry feed), unpublished assay
    data, regression only: the numbers are this function's own, checked against v0.1
    ``balance_3_concentrates``."""

    FEED = {"Cu": 0.89, "Pb": 1.83, "Zn": 5.66}
    CONCS = {
        "Cu_conc": {"Cu": 24.29, "Pb": 7.45, "Zn": 6.99},
        "Pb_conc": {"Cu": 0.85, "Pb": 60.97, "Zn": 8.90},
        "Zn_conc": {"Cu": 2.74, "Pb": 0.82, "Zn": 56.14},
    }
    TAIL = {"Cu": 0.11, "Pb": 0.17, "Zn": 0.66}
    # Dry tonnes and recoveries (%) of each product.
    TONNES = {"Cu_conc": 89.563, "Pb_conc": 94.893, "Zn_conc": 336.178, "tail": 3479.367}
    RECOVERIES = {
        "Cu_conc": {"Cu": 61.109, "Pb": 9.115, "Zn": 2.765},
        "Pb_conc": {"Cu": 2.266, "Pb": 79.038, "Zn": 3.730},
        "Zn_conc": {"Cu": 25.874, "Pb": 3.766, "Zn": 83.361},
        "tail": {"Cu": 10.751, "Pb": 8.080, "Zn": 10.143},
    }

    def test_cu_pb_zn_assay_case(self) -> None:
        b = n_product_balance(feed=self.FEED, concentrates=self.CONCS, tail=self.TAIL)
        for name, tonnes in self.TONNES.items():
            assert 4000 * b.splits[name].value == pytest.approx(tonnes, abs=5e-4)
            for c, rec in self.RECOVERIES[name].items():
                assert 100 * b.recoveries[name][c].value == pytest.approx(rec, abs=5e-4)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", DeprecationWarning)
            old = balance_3_concentrates(
                4000,
                feed_humidity=0,
                elements=("Cu", "Pb", "Zn"),
                feed_assays=tuple(self.FEED.values()),
                conc1_assays=tuple(self.CONCS["Cu_conc"].values()),
                conc2_assays=tuple(self.CONCS["Pb_conc"].values()),
                conc3_assays=tuple(self.CONCS["Zn_conc"].values()),
                tail_assays=tuple(self.TAIL.values()),
            )
        TestReplacesV01.check(old, b, 4000.0, ["Cu", "Pb", "Zn"])


@pytest.mark.validity
class TestValidity:
    @pytest.mark.parametrize(
        ("change", "message"),
        [
            ({"feed": [1.0]}, "feed must be a mapping, got list"),
            ({"concentrates": {}}, "concentrates must name at least one concentrate"),
            (
                {"concentrates": {"tail": {"Cu": 1, "Zn": 1}}},
                "must not have a product named 'tail'",
            ),
            (
                {"feed": {"Cu": 1.0}},
                r"feed gives the components \['Cu'\] for 3 products; .* exactly 2",
            ),
            (
                {"feed": {"Cu": 1.0, "Zn": 2.0, "Fe": 3.0}},
                r"feed gives the components .* exactly 2 .* redundant: use .*reconcile",
            ),
            ({"tail": {"Cu": 0.1}}, r"tail must have the components of feed .* missing \['Zn'\]"),
            (
                {"concentrates": {"Cu_conc": {"Cu": 25.0, "Zn": 4.0}, "x": {"Cu": 1, "Fe": 1}}},
                r"concentrates.x must have .*; missing \['Zn'\], unknown \['Fe'\]",
            ),
            ({"tail": {"Cu": "a", "Zn": 0.3}}, "tail.Cu must be a number"),
            ({"feed": {"Cu": float("nan"), "Zn": 1}}, "feed.Cu must be finite"),
            ({"feed": {"Cu": 0.0, "Zn": 1}}, r"feed.Cu must be > 0 for a recovery"),
            ({"tail": {"Cu": 25.0, "Zn": 4.0}}, r"concentrates and tail do not differ enough"),
            ({"sd_feed": {"Cu": -1, "Zn": 0}}, "sd_feed.Cu must be >= 0"),
            ({"sd_tail": {"Cu": 0}}, r"sd_tail must have the components of feed"),
            ({"sd_concentrates": {"Cu_conc": {"Cu": 0, "Zn": 0}}}, "sd_concentrates must have"),
            (
                {
                    "sd_concentrates": {
                        "Cu_conc": {"Cu": 0, "Zn": 0},
                        "Zn_conc": {"Cu": -1, "Zn": 0},
                    }
                },
                r"sd_concentrates.Zn_conc.Cu must be >= 0",
            ),
        ],
    )
    def test_inputs_are_checked(self, change: dict[str, Any], message: str) -> None:
        args = {**inputs(3), **change}
        with pytest.raises(ValueError, match=message):
            n_product_balance(**args)

    def test_sd_concentrates_must_name_the_same_products(self) -> None:
        args = inputs(3)
        concs = {"Cu_conc": CONCS3["Cu_conc"], "other": CONCS3["Zn_conc"]}
        with pytest.raises(ValueError, match=r"sd_concentrates must have the products"):
            n_product_balance(**args, sd_concentrates={k: {"Cu": 0, "Zn": 0} for k in concs})

    def test_nearly_singular_system_is_refused(self) -> None:
        # Zn is twice Cu in every product but for 1e-13: rank 3, condition number
        # ~1e14, splits are noise. Refused above 1e12, the limit of v0.1.
        concs = {"c1": {"Cu": 2.0, "Zn": 4.0}, "c2": {"Cu": 1.0, "Zn": 2.0 + 1e-13}}
        args = {"feed": {"Cu": 1.0, "Zn": 2.0}, "concentrates": concs}
        message = r"concentrates and tail .* nearly singular \(condition number .* > 1e\+12"
        with pytest.raises(ValueError, match=message + r".*\['c1', 'c2', 'tail'\] are nearly"):
            n_product_balance(**args, tail={"Cu": 0.5, "Zn": 1.0})
        # Only the near-duplicate products are named.
        near = {**CONCS3, "Zn_conc": dict(CONCS3["Cu_conc"])}
        near["Zn_conc"]["Zn"] += 1e-11
        with pytest.raises(ValueError, match=r"\['Cu_conc', 'Zn_conc'\] are nearly a mixture"):
            n_product_balance(**{**inputs(3), "concentrates": near})

    @pytest.mark.parametrize("k", [1e-14, 1e-12, 1e12, 1e14])
    def test_condition_limit_does_not_depend_on_the_unit(self, k: float) -> None:
        # Both checks apply to the row-scaled system: scaling one component by up to
        # 1e14 (unscaled condition number above 1e12, unscaled rank deficient at 1e14)
        # changes no split and is not refused.
        args = json.loads(json.dumps(inputs(4)))
        for table in (args["feed"], args["tail"], *args["concentrates"].values()):
            table["Zn"] *= k
        b = n_product_balance(**args)
        for name, split in SPLITS4.items():
            assert b.splits[name].value == pytest.approx(split, rel=1e-9)

    def test_component_zero_in_every_product_is_singular(self) -> None:
        args = json.loads(json.dumps(inputs(3)))
        for table in (args["tail"], *args["concentrates"].values()):
            table["Zn"] = 0.0
        with pytest.raises(ValueError, match=r"products is singular \(a product"):
            n_product_balance(**args)

    def test_inconsistent_assays_give_a_split_outside_0_1(self) -> None:
        # Not clipped: an inconsistent feed gives a negative split (like WILLS2016
        # Table 3.2, Fe row, at N = 2).
        args = inputs(3)
        b = n_product_balance(**{**args, "feed": {"Cu": 0.08, "Zn": 2.0}})
        assert b.splits["Cu_conc"].value < 0

    def test_round_trips_through_json(self) -> None:
        args = inputs(4)
        b = n_product_balance(**args, sd_feed={c: 0.01 for c in args["feed"]})
        data = json.loads(json.dumps(b.to_dict()))
        assert NProductBalance.from_dict(data) == b
        assert data["splits"]["tail"] == b.splits["tail"].to_dict()
        assert b != NProductBalance(splits={}, recoveries={})
        with pytest.raises(ValueError, match="n-product is missing keys"):
            NProductBalance.from_dict({"splits": {}})

    def test_is_immutable(self) -> None:
        b = n_product_balance(**inputs(3))
        with pytest.raises(TypeError):
            b.splits["tail"] = Value(value=0.0, sd=0.0)  # type: ignore[index]
        with pytest.raises(TypeError):
            b.recoveries["tail"]["Cu"] = Value(value=0.0, sd=0.0)  # type: ignore[index]
