"""Two-product balance: split, recovery and their variances (``balance.two_product``).

One node, a feed ``f`` split into a concentrate ``c`` and a tail ``t``, characterised by
one component measured on the three streams (an assay, a size fraction, a dilution
ratio…, in any consistent unit):

- mass split to the concentrate ``C/F = (f − t)/(c − t)`` (WILLS2016 Ex. 3.8;
  the yield of NAPIER2014 Ex. 3.13);
- recovery of the component to the concentrate ``R = c (f − t) / (f (c − t))``
  (WILLS2016 Ex. 3.8–3.9, Eq. 3.33);
- their variance by first-order error propagation from independent errors in ``f``,
  ``c`` and ``t`` (WILLS2016 Eq. 3.33; NAPIER2014 Eqs 3.34–3.36 and 3.42);
- for a classifier in a closed grinding circuit, the circulating load ``U/O`` from the
  split to the underflow ``U/F`` (WILLS2016 Ex. 3.15, Ex. 3.18), from size fractions or
  from percent solids through their dilution ratios (WILLS2016 Eq. 3.17).

Model card: ``docs/models/balance.two_product.md``.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

from metalurgia.core._validation import finite_float, non_negative
from metalurgia.units.base import ModelInfo

__all__ = [
    "TWO_PRODUCT_INFO",
    "TwoProductEstimate",
    "two_product_circulating_load",
    "two_product_recovery",
    "two_product_split",
]

TWO_PRODUCT_INFO = ModelInfo(
    model_id="balance.two_product",
    name="Two-product balance: split, recovery and their variances",
    family="balance",
    maturity="N2",
    sources=("WILLS2016", "NAPIER2014", "WILLS2006"),
    products=(),
    api=tuple(
        "metalurgia.balance." + name
        for name in (
            "two_product_split",
            "two_product_recovery",
            "two_product_circulating_load",
            "TwoProductEstimate",
        )
    ),
)


@dataclass(frozen=True, kw_only=True)
class TwoProductEstimate:
    """A two-product estimate with its first-order standard deviation.

    Attributes:
        value: The estimate (a fraction; a ratio for the circulating load).
        sd: Its standard deviation, ``√Σ variance_terms``.
        derivatives: ``(∂/∂f, ∂/∂c, ∂/∂t)``, in 1/(unit of the component).
        variance_terms: ``((∂/∂f * sd_f)², (∂/∂c * sd_c)², (∂/∂t * sd_t)²)``.
    """

    value: float
    sd: float
    derivatives: tuple[float, float, float]
    variance_terms: tuple[float, float, float]

    @property
    def variance_coefficients(self) -> tuple[float, float, float]:
        """Squared derivatives: the coefficients of ``Vf``, ``Vc``, ``Vt`` (WILLS2016 Eq. 3.33)."""
        fd, cd, td = self.derivatives
        return (fd * fd, cd * cd, td * td)

    def to_dict(self) -> dict[str, Any]:
        """JSON-ready representation."""
        return {
            "value": self.value,
            "sd": self.sd,
            "derivatives": list(self.derivatives),
            "variance_terms": list(self.variance_terms),
        }


def _inputs(
    feed: Any, concentrate: Any, tail: Any, sds: tuple[Any, Any, Any]
) -> tuple[float, float, float, tuple[float, float, float]]:
    f = finite_float(feed, "feed")
    c = finite_float(concentrate, "concentrate")
    t = finite_float(tail, "tail")
    if c == t:
        raise ValueError("concentrate and tail must differ: the split is undefined when c = t")
    names = ("sd_feed", "sd_concentrate", "sd_tail")
    return f, c, t, tuple(non_negative(s, n) for s, n in zip(sds, names))  # type: ignore[return-value]


def _estimate(
    value: float, derivatives: tuple[float, float, float], sds: tuple[float, ...]
) -> TwoProductEstimate:
    terms = tuple((d * s) ** 2 for d, s in zip(derivatives, sds))
    return TwoProductEstimate(
        value=value,
        sd=math.sqrt(math.fsum(terms)),
        derivatives=derivatives,
        variance_terms=terms,  # type: ignore[arg-type]
    )


def two_product_split(
    *,
    feed: float,
    concentrate: float,
    tail: float,
    sd_feed: float = 0.0,
    sd_concentrate: float = 0.0,
    sd_tail: float = 0.0,
) -> TwoProductEstimate:
    """Mass split to the concentrate, ``C/F = (f − t)/(c − t)``, and its sd.

    The component may be an assay, a size fraction, a % passing or a dilution ratio, in
    any unit common to the three values. The split is not clipped: a value outside
    [0, 1] means the component does not discriminate (WILLS2016 Table 3.2, Fe row).

    Args:
        feed, concentrate, tail: The component in the three streams.
        sd_feed, sd_concentrate, sd_tail: Their standard deviations (>= 0, default 0).

    Raises:
        ValueError: If a value is not finite, an sd is negative, or ``c = t``.

    References:
        WILLS2016 Ex. 3.8 (p. 70) and Table 3.2 (p. 72); NAPIER2014 Eq. 3.42, Ex. 3.13
        (p. 105).

    Examples:
        >>> s = two_product_split(feed=3.93, concentrate=52.07, tail=0.49)
        >>> round(s.value, 4), round(1 / s.value, 1)
        (0.0667, 15.0)
    """
    f, c, t, sds = _inputs(feed, concentrate, tail, (sd_feed, sd_concentrate, sd_tail))
    den = c - t
    value = (f - t) / den
    derivatives = (1.0 / den, -(f - t) / den**2, (f - c) / den**2)
    return _estimate(value, derivatives, sds)


def two_product_recovery(
    *,
    feed: float,
    concentrate: float,
    tail: float,
    sd_feed: float = 0.0,
    sd_concentrate: float = 0.0,
    sd_tail: float = 0.0,
) -> TwoProductEstimate:
    """Recovery of the component to the concentrate, ``R = c (f − t) / (f (c − t))``.

    Args:
        feed, concentrate, tail: Assays of the component (any common unit), ``f > 0``.
        sd_feed, sd_concentrate, sd_tail: Their standard deviations (>= 0, default 0).

    Raises:
        ValueError: If a value is not finite, an sd is negative, ``f <= 0`` or ``c = t``.

    References:
        WILLS2016 Ex. 3.8–3.9 (pp. 70–71), Eq. 3.33, Ex. 3.19 (pp. 86–87); NAPIER2014
        Eqs 3.34–3.36, Ex. 3.10 (pp. 97–98).

    Examples:
        >>> r = two_product_recovery(feed=0.4, concentrate=21, tail=0.15,
        ...                          sd_feed=0.013, sd_concentrate=0.13, sd_tail=0.006)
        >>> round(100 * r.value, 2), round(100 * r.sd, 2)
        (62.95, 1.93)
    """
    f, c, t, sds = _inputs(feed, concentrate, tail, (sd_feed, sd_concentrate, sd_tail))
    if f <= 0:
        raise ValueError(f"feed must be > 0 for a recovery, got {feed!r}")
    den = c - t
    value = c * (f - t) / (f * den)
    derivatives = (
        c * t / (f * f * den),
        -t * (f - t) / (f * den**2),
        c * (f - c) / (f * den**2),
    )
    return _estimate(value, derivatives, sds)


# The forms of the component accepted by :func:`two_product_circulating_load`.
_CL_QUANTITIES = ("component", "percent_solids")


def two_product_circulating_load(
    *,
    feed: float,
    underflow: float,
    overflow: float,
    sd_feed: float = 0.0,
    sd_underflow: float = 0.0,
    sd_overflow: float = 0.0,
    quantity: str = "component",
) -> TwoProductEstimate:
    """Circulating load ``U/O`` of a classifier in a closed grinding circuit, and its sd.

    The solids flow of the underflow (returned to the mill) divided by that of the
    overflow (the circuit product, equal to the new feed at steady state), as a ratio
    (1.6 is 160 %). It is ``s / (1 − s)``, with ``s = U/F = (f − o)/(u − o)`` the split
    to the underflow from :func:`two_product_split` (the underflow in the role of the
    concentrate), so ``U/O = (f − o)/(u − f)``. The same convention as
    :func:`metalurgia.balance.circulating_load` on a reconciled survey.

    With ``quantity="component"`` the three values are one component measured on the
    three streams: the % of a size class, a cumulative % passing or a dilution ratio
    (mass of water per mass of solids). With ``quantity="percent_solids"`` they are
    percent solids, converted to dilution ratios ``(100 − x)/x`` (WILLS2016 Eq. 3.17),
    and the sd are those of the percent solids. The load is not clipped: a negative value
    means the component does not discriminate between the products.

    Args:
        feed, underflow, overflow: The component (or the percent solids) of the
            classifier feed, underflow and overflow.
        sd_feed, sd_underflow, sd_overflow: Their standard deviations (>= 0, default 0).
        quantity: ``"component"`` (default) or ``"percent_solids"``.

    Returns:
        A :class:`TwoProductEstimate`: the load, its first-order sd, and the derivatives
        and variance terms with respect to ``(feed, underflow, overflow)`` as given.

    Raises:
        ValueError: If a value is not finite, an sd is negative, ``quantity`` is
            unknown, a percent solids is outside (0, 100], ``underflow`` equals
            ``overflow`` (no split) or ``underflow`` equals ``feed`` (no overflow).

    References:
        WILLS2016 Ex. 3.15 (pp. 84–85, CL = U/O from size fractions), Eq. 3.17 (p. 60),
        Ex. 3.18 (p. 86, split from dilution ratios) and p. 170 (definition);
        WILLS2006 Ex. 3.10 and 3.11 (p. 70, load from percent solids).

    Examples:
        >>> cl = two_product_circulating_load(feed=33, underflow=65, overflow=15,
        ...                                   quantity="percent_solids")
        >>> round(cl.value, 2)
        2.44
    """
    if quantity not in _CL_QUANTITIES:
        raise ValueError(f"quantity must be one of {list(_CL_QUANTITIES)}, got {quantity!r}")
    values = {
        "feed": finite_float(feed, "feed"),
        "underflow": finite_float(underflow, "underflow"),
        "overflow": finite_float(overflow, "overflow"),
    }
    sds = tuple(
        non_negative(s, n)
        for s, n in (
            (sd_feed, "sd_feed"),
            (sd_underflow, "sd_underflow"),
            (sd_overflow, "sd_overflow"),
        )
    )
    # d(component)/d(input): 1, or the derivative of the dilution ratio -100/x².
    scale = {name: 1.0 for name in values}
    if quantity == "percent_solids":
        for name, x in values.items():
            if not 0 < x <= 100:
                raise ValueError(f"{name} must be a percent solids in (0, 100], got {x!r}")
            scale[name] = -100.0 / (x * x)
            values[name] = (100.0 - x) / x
    f, u, o = values["feed"], values["underflow"], values["overflow"]
    if u == o:
        raise ValueError("underflow and overflow must differ: the split is undefined when u = o")
    if u == f:
        raise ValueError(
            "underflow and feed must differ: with u = f all the solids go to the underflow "
            "and the circulating load is infinite"
        )
    split = two_product_split(feed=f, concentrate=u, tail=o)
    s = split.value
    d_load = 1.0 / (1.0 - s) ** 2
    derivatives = tuple(
        d_load * d * scale[name]
        for d, name in zip(split.derivatives, ("feed", "underflow", "overflow"))
    )
    return _estimate(s / (1.0 - s), derivatives, sds)  # type: ignore[arg-type]
