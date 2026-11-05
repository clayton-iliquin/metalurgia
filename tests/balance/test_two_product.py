"""Two-product balance (``metalurgia.balance.two_product``), card ``balance.two_product``."""

from __future__ import annotations

import json

import pytest
from hypothesis import assume, given
from hypothesis import strategies as st

from metalurgia.balance import two_product_recovery, two_product_split

values = st.floats(min_value=0.01, max_value=100)
sds = st.floats(min_value=0, max_value=5)

# WILLS2016 Table ex 3.9 (p. 71): Zn plant, one node, assays in %.
WILLS_F = {"Zn": 3.93, "Cu": 0.16, "Fe": 11.57}
WILLS_C = {"Zn": 52.07, "Cu": 0.66, "Fe": 14.67}
WILLS_T = {"Zn": 0.49, "Cu": 0.14, "Fe": 13.09}


@pytest.mark.invariants
class TestInvariants:
    @given(f=values, c=values, t=values, sf=sds, sc=sds, st_=sds)
    def test_split_closes_and_recovery_is_split_times_enrichment(
        self, f: float, c: float, t: float, sf: float, sc: float, st_: float
    ) -> None:
        assume(abs(c - t) > 1e-3)
        s = two_product_split(
            feed=f, concentrate=c, tail=t, sd_feed=sf, sd_concentrate=sc, sd_tail=st_
        )
        assert s.value * c + (1 - s.value) * t == pytest.approx(f, rel=1e-9, abs=1e-9)
        r = two_product_recovery(feed=f, concentrate=c, tail=t)
        assert r.value == pytest.approx(s.value * c / f, rel=1e-9, abs=1e-12)
        assert s.sd**2 == pytest.approx(sum(s.variance_terms), rel=1e-12, abs=1e-300)

    @given(f=values, c=values, t=values)
    def test_derivatives_match_finite_differences(self, f: float, c: float, t: float) -> None:
        assume(abs(c - t) > 0.5 and f > 0.5)
        for function in (two_product_split, two_product_recovery):
            base = function(feed=f, concentrate=c, tail=t)
            for k, name in enumerate(("feed", "concentrate", "tail")):
                args = {"feed": f, "concentrate": c, "tail": t}
                h = 1e-6 * max(abs(args[name]), 1.0)
                args[name] += h
                up = function(**args).value
                args[name] -= 2 * h
                down = function(**args).value
                numeric = (up - down) / (2 * h)
                assert base.derivatives[k] == pytest.approx(numeric, rel=1e-4, abs=1e-6)

    @given(f=values, c=values, t=values, k=st.floats(min_value=1e-3, max_value=1e4))
    def test_split_does_not_depend_on_the_unit(
        self, f: float, c: float, t: float, k: float
    ) -> None:
        assume(abs(c - t) > 1e-3)
        a = two_product_recovery(feed=f, concentrate=c, tail=t, sd_feed=0.1 * f)
        b = two_product_recovery(feed=k * f, concentrate=k * c, tail=k * t, sd_feed=0.1 * k * f)
        assert b.value == pytest.approx(a.value, rel=1e-9)
        assert b.sd == pytest.approx(a.sd, rel=1e-9)


@pytest.mark.reference
class TestReference:
    def test_wills2016_example_3_8(self) -> None:
        # WILLS2016 Ex. 3.8 (p. 70): split 0.067, ratio of concentration 15.0, enrichment
        # ratio 13.25 and Zn recovery 0.884, from the Zn assays of Table ex 3.9.
        s = two_product_split(feed=3.93, concentrate=52.07, tail=0.49)
        r = two_product_recovery(feed=3.93, concentrate=52.07, tail=0.49)
        assert s.value == pytest.approx(0.067, abs=5e-4)
        assert 1 / s.value == pytest.approx(15.0, abs=0.05)
        assert 52.07 / 3.93 == pytest.approx(13.25, abs=0.005)
        assert r.value == pytest.approx(0.884, abs=5e-4)

    def test_wills2016_table_3_2_zn_and_fe_rows(self) -> None:
        # WILLS2016 Table 3.2 (p. 72): split computed with each assay. Zn 6.7 / 93.3 and
        # Fe -96.2 / 196.2 %. The Cu row prints 4.5 / 95.5, but (0.16 - 0.14)/(0.66 - 0.14)
        # = 3.85 %: a book erratum (both printings), so the Cu row is not used.
        for element, (conc, tail) in {"Zn": (6.7, 93.3), "Fe": (-96.2, 196.2)}.items():
            s = two_product_split(
                feed=WILLS_F[element], concentrate=WILLS_C[element], tail=WILLS_T[element]
            )
            assert 100 * s.value == pytest.approx(conc, abs=0.05), element
            assert 100 * (1 - s.value) == pytest.approx(tail, abs=0.05), element

    @pytest.mark.parametrize(
        ("element", "recovery", "coefficients"),
        [
            ("Zn", 0.884, (10.25733, 0.00026, 574.7472)),
            ("Cu", 0.159, (481789.5, 41.88541, 581801.1)),
        ],
    )
    def test_wills2016_example_3_9_variance_coefficients(
        self, element: str, recovery: float, coefficients: tuple[float, float, float]
    ) -> None:
        # WILLS2016 Ex. 3.9 (p. 71), Eq. 3.33 with the assays as fractions:
        # VR = a Vf + b Vc + c Vt. The coefficients are the squared derivatives.
        r = two_product_recovery(
            feed=WILLS_F[element] / 100,
            concentrate=WILLS_C[element] / 100,
            tail=WILLS_T[element] / 100,
        )
        assert r.value == pytest.approx(recovery, abs=5e-4)
        for got, printed in zip(r.variance_coefficients, coefficients):
            digits = len(f"{printed:.7g}".replace(".", "").lstrip("0"))
            assert got == pytest.approx(printed, rel=max(1e-5, 0.5 * 10 ** (1 - digits)))

    def test_wills2016_example_3_19(self) -> None:
        # WILLS2016 Ex. 3.19 (pp. 86-87): 5 % relative sd on each assay (fractions).
        # (a) R = 85.6 %, VR = 0.00011, sigma_R = 0.01046; (b) VR = 0.01044,
        # sigma_R = 0.102. Two printed intermediates are errata: in (a) the middle term
        # is 7.225E-07 (printed E-10), in (b) the prefactor is 3.11675E+04 (printed
        # 3.11675); the final variances agree with the equation.
        a = two_product_recovery(
            feed=0.02,
            concentrate=0.40,
            tail=0.003,
            sd_feed=0.001,
            sd_concentrate=0.02,
            sd_tail=0.00015,
        )
        assert a.value == pytest.approx(0.856, abs=5e-4)
        assert a.sd**2 == pytest.approx(0.00011, abs=5e-6)
        # Printed 0.01046: truncated, not rounded (exact 0.0104654), so one printed unit.
        assert a.sd == pytest.approx(0.01046, abs=1e-5)
        assert a.variance_terms[1] == pytest.approx(0.14492 * 7.225e-7, rel=1e-3)
        b = two_product_recovery(
            feed=0.02,
            concentrate=0.022,
            tail=0.013,
            sd_feed=0.001,
            sd_concentrate=0.0011,
            sd_tail=0.00065,
        )
        assert b.value == pytest.approx(0.856, abs=5e-4)
        assert b.sd**2 == pytest.approx(0.01044, abs=5e-6)
        assert b.sd == pytest.approx(0.102, abs=5e-4)

    @pytest.mark.parametrize(
        ("assays", "terms", "variance", "sd_pct"),
        [
            # Cu (%): feed 0.4 ± 0.013, conc 21 ± 0.13, tail 0.15 ± 0.006.
            ((0.4, 0.013, 21, 0.13, 0.15, 0.006), (1.51, 7.9e-6, 2.22), 3.73, 1.93),
            # Au (g/t): feed 1 ± 0.035, conc 50 ± 0.92, tail 0.3 ± 0.013.
            ((1, 0.035, 50, 0.92, 0.3, 0.013), (1.12, 6.1e-5, 1.66), 2.78, 1.67),
        ],
    )
    def test_napier2014_example_3_10(
        self,
        assays: tuple[float, ...],
        terms: tuple[float, float, float],
        variance: float,
        sd_pct: float,
    ) -> None:
        # NAPIER2014 Ex. 3.10 (pp. 97-98), Eqs 3.34-3.36: variance terms in %².
        f, sf, c, sc, t, st_ = assays
        r = two_product_recovery(
            feed=f, concentrate=c, tail=t, sd_feed=sf, sd_concentrate=sc, sd_tail=st_
        )
        for got, printed in zip(r.variance_terms, terms):
            assert 1e4 * got == pytest.approx(printed, rel=0.05 if printed < 1e-3 else 0.005)
        assert 1e4 * r.sd**2 == pytest.approx(variance, abs=0.005)
        assert 100 * r.sd == pytest.approx(sd_pct, abs=0.005)

    def test_napier2014_example_3_13_yield(self) -> None:
        # NAPIER2014 Ex. 3.13 (p. 105), Eq. 3.42: spiral yield from Sn (sd 0.01 each):
        # terms 11.1, 6.5, 0.6 (%²), variance 18.2, yield 76.7 % ± 4.3 %; from the
        # water-solids ratios (sd 0.025 each): terms 0.032, 0.019, 0.0016, variance
        # 0.053, yield 77.8 % ± 0.2 %.
        sn = two_product_split(
            feed=0.92, concentrate=0.99, tail=0.69, sd_feed=0.01, sd_concentrate=0.01, sd_tail=0.01
        )
        assert 100 * sn.value == pytest.approx(76.7, abs=0.05)
        assert [1e4 * x for x in sn.variance_terms] == pytest.approx([11.1, 6.5, 0.6], abs=0.05)
        assert 1e4 * sn.sd**2 == pytest.approx(18.2, abs=0.05)
        assert 100 * sn.sd == pytest.approx(4.3, abs=0.05)
        ws = two_product_split(
            feed=4.87,
            concentrate=1.77,
            tail=15.73,
            sd_feed=0.025,
            sd_concentrate=0.025,
            sd_tail=0.025,
        )
        assert 100 * ws.value == pytest.approx(77.8, abs=0.05)
        assert [1e4 * x for x in ws.variance_terms] == pytest.approx(
            [0.032, 0.019, 0.0016], abs=5e-4
        )
        assert 1e4 * ws.sd**2 == pytest.approx(0.053, abs=5e-4)
        assert 100 * ws.sd == pytest.approx(0.2, abs=0.05)


@pytest.mark.validity
class TestValidity:
    @pytest.mark.parametrize(
        ("kwargs", "message"),
        [
            ({"concentrate": 1.0, "tail": 1.0}, "concentrate and tail must differ"),
            ({"feed": float("nan")}, "feed must be finite"),
            ({"tail": "x"}, "tail must be a number"),
            ({"sd_feed": -1}, "sd_feed must be >= 0"),
            ({"sd_tail": -1}, "sd_tail must be >= 0"),
        ],
    )
    def test_inputs_are_checked(self, kwargs: dict[str, object], message: str) -> None:
        args: dict[str, object] = {"feed": 2.0, "concentrate": 20.0, "tail": 0.5, **kwargs}
        for function in (two_product_split, two_product_recovery):
            with pytest.raises(ValueError, match=message):
                function(**args)  # type: ignore[arg-type]

    def test_recovery_needs_a_positive_feed(self) -> None:
        with pytest.raises(ValueError, match="feed must be > 0"):
            two_product_recovery(feed=0, concentrate=20, tail=0.5)
        # The split is defined for a zero feed component (all to the tail side).
        assert two_product_split(feed=0, concentrate=20, tail=0).value == 0

    def test_serialises(self) -> None:
        r = two_product_recovery(feed=2, concentrate=20, tail=0.5, sd_feed=0.1)
        data = json.loads(json.dumps(r.to_dict()))
        assert data["value"] == r.value and len(data["variance_terms"]) == 3
